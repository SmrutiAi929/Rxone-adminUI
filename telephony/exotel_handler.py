"""
Exotel WebSocket Protocol Handler for RxOne Healthcare Agents.

Exotel protocol differs from Waybeo:
- Event: 'connected' (handshake)
- Event: 'start' with stream_sid, call_sid, account_sid
- Event: 'media' with base64 encoded audio in 'payload' field
- Event: 'stop' (call end)
- Outbound: 'media' with base64 audio
- Outbound: 'clear' to clear audio buffer
- Outbound: 'call_control' with 'hangup' action

Audio format: 8kHz μ-law (mulaw) encoded, base64 encoded
"""

from __future__ import annotations

import asyncio
import base64
import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

import websockets
from websockets.exceptions import ConnectionClosed

from audio_processor import AudioProcessor, AudioRates
from gemini_live import GeminiLiveSession, GeminiSessionConfig
from data_storage import AgentDataStorage
from rxone_payload_builder import RxOnePayloadBuilder
from admin_client import AdminClient
from config import Config


@dataclass
class ExotelSession:
    """Exotel telephony session state."""
    call_sid: str
    stream_sid: str
    account_sid: str
    agent: str
    client_ws: websockets.WebSocketServerProtocol
    gemini: GeminiLiveSession
    input_buffer: list[int]
    output_buffer: list[int]
    closed: bool = False
    # Transcript capture
    conversation: List[Dict[str, Any]] = field(default_factory=list)
    start_time: Optional[datetime] = None
    call_start_time: float = field(default_factory=time.time)
    caller_phone: Optional[str] = None
    # Extracted appointment data (from Gemini function call)
    appointment_data: Optional[Dict[str, Any]] = None
    caller_name: Optional[str] = None
    # Call control
    call_ending: bool = False
    hangup_sent: bool = False


def _decode_mulaw_to_pcm16(mulaw_b64: str) -> List[int]:
    """
    Decode μ-law base64 audio to PCM16 samples.
    
    Exotel sends audio as base64-encoded μ-law.
    We need to decode to PCM16 for Gemini.
    """
    import audioop
    
    # Decode base64
    mulaw_bytes = base64.b64decode(mulaw_b64)
    
    # Convert μ-law to linear PCM (16-bit)
    pcm_bytes = audioop.ulaw2lin(mulaw_bytes, 2)  # 2 = 16-bit samples
    
    # Convert bytes to int16 samples
    samples = []
    for i in range(0, len(pcm_bytes), 2):
        if i + 1 < len(pcm_bytes):
            # Little-endian int16
            sample = int.from_bytes(pcm_bytes[i:i+2], byteorder='little', signed=True)
            samples.append(sample)
    
    return samples


def _encode_pcm16_to_mulaw(samples: List[int]) -> str:
    """
    Encode PCM16 samples to μ-law base64.
    
    Gemini outputs PCM16, we need to encode to μ-law for Exotel.
    """
    import audioop
    
    # Convert int16 samples to bytes
    pcm_bytes = bytearray()
    for sample in samples:
        # Clamp to int16 range
        sample = max(-32768, min(32767, sample))
        # Little-endian int16
        pcm_bytes.extend(sample.to_bytes(2, byteorder='little', signed=True))
    
    # Convert PCM to μ-law
    mulaw_bytes = audioop.lin2ulaw(bytes(pcm_bytes), 2)  # 2 = 16-bit samples
    
    # Encode to base64
    return base64.b64encode(mulaw_bytes).decode('ascii')


def _extract_function_call(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Extract function call from Gemini Live message.
    
    For RxOne healthcare agents, we look for:
    - capture_booking_details(): Appointment booking data
    """
    server_content = msg.get("serverContent", {})
    model_turn = server_content.get("modelTurn", {})
    parts = model_turn.get("parts", [])
    
    for part in parts:
        if isinstance(part, dict) and "functionCall" in part:
            func_call = part["functionCall"]
            return {
                "name": func_call.get("name"),
                "args": func_call.get("args", {}),
            }
    
    # Alternative: check toolCall at root level
    tool_call = msg.get("toolCall")
    if tool_call:
        func_calls = tool_call.get("functionCalls", [])
        if func_calls:
            return {
                "name": func_calls[0].get("name"),
                "args": func_calls[0].get("args", {}),
            }
    
    return None


def _extract_transcription(msg: Dict[str, Any], debug: bool = False) -> Optional[Dict[str, Any]]:
    """Extract transcription from Gemini message."""
    server_content = msg.get("serverContent", {})
    
    # Input transcription (user speech)
    input_trans = server_content.get("inputTranscription", {})
    if input_trans and input_trans.get("text"):
        return {
            "speaker": "user",
            "text": input_trans["text"],
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
    
    # Output transcription (agent speech)
    output_trans = server_content.get("outputTranscription", {})
    if output_trans and output_trans.get("text"):
        return {
            "speaker": "agent",
            "text": output_trans["text"],
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
    
    return None


def _extract_audio_b64_from_gemini_message(msg: Dict[str, Any]) -> Optional[str]:
    """Extract base64 audio from Gemini message."""
    parts = msg.get("serverContent", {}).get("modelTurn", {}).get("parts") or []
    if not parts:
        return None
    inline = parts[0].get("inlineData") if isinstance(parts[0], dict) else None
    if inline and isinstance(inline, dict):
        return inline.get("data")
    return None


def _is_interrupted(msg: Dict[str, Any]) -> bool:
    """Check if Gemini was interrupted (barge-in)."""
    return bool(msg.get("serverContent", {}).get("interrupted"))


async def send_exotel_hangup(session: ExotelSession, cfg: Config, reason: str = "Call completed") -> bool:
    """
    Send hangup command to Exotel.
    
    Exotel format:
    {
        "event": "call_control",
        "stream_sid": "...",
        "action": "hangup",
        "reason": "..."
    }
    """
    try:
        hangup_payload = {
            "event": "call_control",
            "stream_sid": session.stream_sid,
            "action": "hangup",
            "reason": reason,
        }
        await session.client_ws.send(json.dumps(hangup_payload))
        print(f"[{session.call_sid}] 📞 Exotel hangup sent: {reason}")
        return True
    except Exception as e:
        if cfg.DEBUG:
            print(f"[{session.call_sid}] ❌ Failed to send Exotel hangup: {e}")
        return False


async def _audio_sender_exotel(session: ExotelSession, cfg: Config) -> None:
    """
    Send audio to Exotel at real-time rate.
    
    Exotel format:
    {
        "event": "media",
        "stream_sid": "...",
        "media": {
            "payload": "<base64 μ-law audio>"
        }
    }
    """
    chunk_samples = cfg.AUDIO_BUFFER_SAMPLES_OUTPUT
    chunk_duration = cfg.AUDIO_BUFFER_MS_OUTPUT / 1000.0
    next_send_time: float | None = None

    try:
        while not session.closed:
            if len(session.output_buffer) >= chunk_samples:
                now = time.monotonic()

                if next_send_time is not None:
                    wait = next_send_time - now
                    if wait > 0:
                        await asyncio.sleep(wait)
                        if len(session.output_buffer) < chunk_samples:
                            next_send_time = None
                            continue

                chunk = session.output_buffer[:chunk_samples]
                session.output_buffer = session.output_buffer[chunk_samples:]

                # Encode PCM16 to μ-law base64 for Exotel
                mulaw_b64 = _encode_pcm16_to_mulaw(chunk)

                payload = {
                    "event": "media",
                    "stream_sid": session.stream_sid,
                    "media": {
                        "payload": mulaw_b64
                    },
                }
                
                if session.client_ws.open:
                    await session.client_ws.send(json.dumps(payload))

                if next_send_time is None:
                    next_send_time = time.monotonic() + chunk_duration
                else:
                    next_send_time += chunk_duration
                    if next_send_time < time.monotonic() - chunk_duration:
                        next_send_time = time.monotonic() + chunk_duration
            else:
                next_send_time = None
                await asyncio.sleep(0.005)
    except Exception as e:
        if cfg.DEBUG:
            print(f"[{session.call_sid}] ❌ Exotel audio sender error: {e}")


async def _gemini_reader_exotel(
    session: ExotelSession, audio_processor: AudioProcessor, cfg: Config
) -> None:
    """
    Read messages from Gemini Live for Exotel session.
    
    Handles:
    - Audio output (buffer for drip-feed sender)
    - Transcriptions
    - Function calls (capture_booking_details for appointments)
    - Barge-in (interrupted)
    """
    try:
        async for msg in session.gemini.messages():
            if cfg.DEBUG:
                if msg.get("setupComplete"):
                    print(f"[{session.call_sid}] 🏁 Gemini setupComplete")

            # Handle barge-in
            if _is_interrupted(msg):
                if cfg.LOG_TRANSCRIPTS:
                    print(f"[{session.call_sid}] 🛑 Gemini interrupted → clearing output buffer")
                session.output_buffer.clear()

                # Send clear event to Exotel
                try:
                    clear_payload = {
                        "event": "clear",
                        "stream_sid": session.stream_sid,
                    }
                    await session.client_ws.send(json.dumps(clear_payload))
                except Exception:
                    pass
                continue

            # Handle function calls (appointment booking)
            func_call = _extract_function_call(msg)
            if func_call and not session.hangup_sent:
                func_name = func_call.get("name")
                func_args = func_call.get("args", {})
                
                if func_name == "capture_booking_details":
                    print(f"[{session.call_sid}] 📋 Appointment booking captured")
                    session.appointment_data = func_args
                    
                    # Extract caller name if present
                    if "caller_name" in func_args:
                        session.caller_name = func_args["caller_name"]
                    
                    # Log appointment details
                    if cfg.DEBUG:
                        print(f"[{session.call_sid}] 📋 Patient: {func_args.get('patient_name')}")
                        print(f"[{session.call_sid}] 📋 Doctor: {func_args.get('doctor_name')}")
                        print(f"[{session.call_sid}] 📋 Date/Time: {func_args.get('appointment_date')} {func_args.get('appointment_time')}")

            # Handle turnComplete - if call is ending, trigger hangup
            server_content = msg.get("serverContent", {})
            if server_content.get("turnComplete") and session.call_ending and not session.hangup_sent:
                print(f"[{session.call_sid}] ✅ Goodbye message complete - triggering hangup")
                asyncio.create_task(_handle_exotel_call_end(session, cfg))

            # Capture transcription
            transcription = _extract_transcription(msg, debug=cfg.DEBUG)
            if transcription:
                session.conversation.append(transcription)
                speaker = transcription["speaker"]
                text = transcription.get("text", "")
                
                if cfg.LOG_TRANSCRIPTS:
                    display_text = text[:80] + "..." if len(text) > 80 else text
                    print(f"[{session.call_sid}] 📝 {speaker}: {display_text}")

            # Buffer audio for drip-feed sender
            audio_b64 = _extract_audio_b64_from_gemini_message(msg)
            if not audio_b64:
                continue

            samples_8k = audio_processor.process_output_gemini_b64_to_8k_samples(audio_b64)

            # Crossfade to prevent clicks
            XFADE = 8
            if session.output_buffer and len(samples_8k) > XFADE:
                buf_len = len(session.output_buffer)
                for i in range(min(XFADE, buf_len)):
                    alpha = (i + 1) / XFADE
                    idx = buf_len - XFADE + i
                    if idx >= 0:
                        session.output_buffer[idx] = int(
                            session.output_buffer[idx] * (1 - alpha) + samples_8k[i] * alpha
                        )
                session.output_buffer.extend(samples_8k[XFADE:])
            else:
                session.output_buffer.extend(samples_8k)
    except Exception as e:
        if cfg.DEBUG:
            print(f"[{session.call_sid}] ❌ Gemini reader error: {e}")


async def _handle_exotel_call_end(session: ExotelSession, cfg: Config) -> None:
    """Handle end of Exotel call - send hangup after audio drains."""
    if session.hangup_sent:
        return

    try:
        # Wait for output buffer to drain
        wait_time = 0
        while len(session.output_buffer) > 0 and wait_time < 5.0:
            await asyncio.sleep(0.1)
            wait_time += 0.1
        
        # Extra delay for audio delivery
        await asyncio.sleep(0.5)
        
        session.hangup_sent = True
        await send_exotel_hangup(session, cfg, "Call completed")
            
    except Exception as e:
        if cfg.DEBUG:
            print(f"[{session.call_sid}] ❌ Error handling call end: {e}")


async def _save_exotel_call_data(session: ExotelSession, cfg: Config) -> None:
    """
    Save Exotel call data using RxOne payload format.
    """
    if session.call_sid == "UNKNOWN":
        return

    if not session.conversation:
        if cfg.DEBUG:
            print(f"[{session.call_sid}] ⚠️ No conversation to save")
        return

    end_time = datetime.utcnow()
    duration_sec = int((end_time - session.start_time).total_seconds()) if session.start_time else 0

    print(f"[{session.call_sid}] 💾 Saving RxOne call data ({len(session.conversation)} entries, {duration_sec}s)")

    try:
        # Initialize storage and payload builder
        storage = AgentDataStorage(session.agent, cfg)
        payload_builder = RxOnePayloadBuilder(
            agent=session.agent,
            call_sid=session.call_sid,
            caller_phone=session.caller_phone,
            exotel_raw_data={
                "stream_sid": session.stream_sid,
                "account_sid": session.account_sid,
            },
        )
        admin_client = AdminClient(cfg)

        # Save transcript
        transcript_path = storage.save_transcript(
            call_id=session.call_sid,
            conversation=session.conversation,
            metadata={
                "agent": session.agent,
                "duration_sec": duration_sec,
                "start_time": session.start_time.isoformat() + "Z" if session.start_time else None,
                "end_time": end_time.isoformat() + "Z",
                "stream_sid": session.stream_sid,
                "account_sid": session.account_sid,
            },
        )
        
        if not transcript_path:
            print(f"[{session.call_sid}] ❌ Transcript save failed")
            return

        # Build RxOne payload
        rxone_payload = payload_builder.build_payload(
            conversation=session.conversation,
            extracted_data=session.appointment_data,
            start_time=session.start_time,
            end_time=end_time,
            duration_sec=duration_sec,
            caller_name=session.caller_name,
        )

        # Save payload to local file
        storage.save_si_payload(session.call_sid, rxone_payload)

        # Push to Admin UI database
        await admin_client.push_call_data(rxone_payload, session.call_sid)

        # Deliver to RxOne webhook if configured
        agent_config = admin_client.fetch_agent_config(session.agent)
        if agent_config:
            si_endpoint = agent_config.get("siEndpointUrl")
            si_auth = agent_config.get("siAuthHeader")
            if si_endpoint:
                print(f"[{session.call_sid}] 📤 Delivering to RxOne webhook: {si_endpoint[:50]}...")
                await admin_client.push_to_si_webhook(
                    payload=rxone_payload,
                    endpoint_url=si_endpoint,
                    auth_header=si_auth,
                    call_id=session.call_sid,
                )

    except Exception as e:
        print(f"[{session.call_sid}] ❌ Error saving RxOne call data: {e}")


async def handle_exotel_client(client_ws, path: str, cfg: Config):
    """
    Handle Exotel WebSocket connection for RxOne healthcare agents.
    
    Exotel protocol:
    1. Client sends 'connected' event (handshake)
    2. Client sends 'start' event with stream_sid, call_sid, account_sid
    3. Client sends 'media' events with base64 μ-law audio
    4. Client sends 'stop' event when call ends
    """
    from urllib.parse import urlparse, parse_qs
    
    # Extract agent from query params
    parsed_url = urlparse(path or "")
    query_params = parse_qs(parsed_url.query)
    agent = query_params.get("agent", ["artemis-demo"])[0]
    
    # Validate agent (RxOne agents only)
    rxone_agents = {"artemis", "artemis-demo", "giva", "gsdm", "rova"}
    if agent.lower() not in rxone_agents:
        print(f"[exotel] ❌ Rejecting non-RxOne agent: {agent}")
        await client_ws.close(code=1008, reason=f"Invalid agent: {agent}")
        return
    
    print(f"[exotel] 🎯 RxOne Agent: {agent}")
    
    # Audio processor setup
    rates = AudioRates(
        telephony_sr=cfg.TELEPHONY_SR,
        gemini_input_sr=cfg.GEMINI_INPUT_SR,
        gemini_output_sr=cfg.GEMINI_OUTPUT_SR,
    )
    audio_processor = AudioProcessor(rates)
    
    # Load prompt from Admin UI API
    import urllib.request
    admin_api_base = cfg.ADMIN_API_BASE or "http://127.0.0.1:3100"
    url = f"{admin_api_base}/api/telephony/prompt/{agent.lower()}"
    
    try:
        req = urllib.request.Request(url, method="GET")
        req.add_header("Accept", "application/json")
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                prompt = data.get("systemInstructions", "")
                print(f"[exotel] ✅ Loaded prompt from API for {agent}")
            else:
                prompt = "You are a helpful hospital receptionist."
    except Exception as e:
        print(f"[exotel] ⚠️ API unavailable for {agent}: {e}")
        prompt = "You are a helpful hospital receptionist."
    
    # Gemini configuration
    service_url = (
        "wss://us-central1-aiplatform.googleapis.com/ws/"
        "google.cloud.aiplatform.v1beta1.LlmBidiService/BidiGenerateContent"
    )
    gemini_cfg = GeminiSessionConfig(
        service_url=service_url,
        model_uri=cfg.model_uri,
        voice="Shimmer",  # Female voice for healthcare
        system_instructions=prompt,
        temperature=1.0,
        enable_affective_dialog=True,
        enable_input_transcription=True,
        enable_output_transcription=True,
        vad_silence_ms=150,
        vad_prefix_ms=100,
        activity_handling="START_OF_ACTIVITY_INTERRUPTS",
    )
    
    gemini = GeminiLiveSession(gemini_cfg)
    
    # Wait for 'connected' handshake
    try:
        first = await asyncio.wait_for(client_ws.recv(), timeout=10.0)
        connected_msg = json.loads(first)
        if connected_msg.get("event") != "connected":
            await client_ws.close(code=1008, reason="Expected 'connected' event")
            return
        print(f"[exotel] 🤝 Exotel connected handshake received")
    except asyncio.TimeoutError:
        await client_ws.close(code=1008, reason="Timeout waiting for 'connected'")
        return
    
    # Wait for 'start' event
    try:
        second = await asyncio.wait_for(client_ws.recv(), timeout=10.0)
        start_msg = json.loads(second)
        if start_msg.get("event") != "start":
            await client_ws.close(code=1008, reason="Expected 'start' event")
            return
        
        stream_sid = start_msg.get("stream_sid") or start_msg.get("streamSid") or "UNKNOWN"
        call_sid = start_msg.get("call_sid") or start_msg.get("callSid") or "UNKNOWN"
        account_sid = start_msg.get("account_sid") or start_msg.get("accountSid") or "UNKNOWN"
        caller_phone = start_msg.get("from") or start_msg.get("caller") or None
        
        print(f"[{call_sid}] 🎬 Exotel start event: stream_sid={stream_sid}")
        
    except asyncio.TimeoutError:
        await client_ws.close(code=1008, reason="Timeout waiting for 'start'")
        return
    
    # Create session
    session = ExotelSession(
        call_sid=call_sid,
        stream_sid=stream_sid,
        account_sid=account_sid,
        agent=agent,
        client_ws=client_ws,
        gemini=gemini,
        input_buffer=[],
        output_buffer=[],
        conversation=[],
        start_time=datetime.utcnow(),
        caller_phone=caller_phone,
    )
    
    try:
        # Connect to Gemini
        print(f"[{call_sid}] 🚀 Connecting to Gemini...")
        await session.gemini.connect()
        print(f"[{call_sid}] ✅ Connected to Gemini Live")
        
        # Start audio sender and Gemini reader
        sender_task = asyncio.create_task(_audio_sender_exotel(session, cfg))
        gemini_task = asyncio.create_task(_gemini_reader_exotel(session, audio_processor, cfg))
        
        # Trigger greeting
        await session.gemini.trigger_greeting()
        print(f"[{call_sid}] 🎙️ Greeting triggered")
        
        # Process media events
        async for raw in client_ws:
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue
            
            event = msg.get("event")
            
            if event == "stop":
                print(f"[{call_sid}] 📞 Exotel stop event received")
                if not session.hangup_sent:
                    session.hangup_sent = True
                break
            
            if event == "media":
                # Exotel sends base64 μ-law audio in 'media.payload'
                media = msg.get("media", {})
                mulaw_b64 = media.get("payload")
                if not mulaw_b64:
                    continue
                
                # Decode μ-law to PCM16
                samples = _decode_mulaw_to_pcm16(mulaw_b64)
                if not samples:
                    continue
                
                session.input_buffer.extend(samples)
                
                # Send to Gemini in chunks
                while len(session.input_buffer) >= cfg.AUDIO_BUFFER_SAMPLES_INPUT:
                    chunk = session.input_buffer[:cfg.AUDIO_BUFFER_SAMPLES_INPUT]
                    session.input_buffer = session.input_buffer[cfg.AUDIO_BUFFER_SAMPLES_INPUT:]
                    
                    samples_np = audio_processor.waybeo_samples_to_np(chunk)
                    audio_b64 = audio_processor.process_input_8k_to_gemini_16k_b64(samples_np)
                    await session.gemini.send_audio_b64_pcm16(audio_b64)
        
        session.closed = True
        gemini_task.cancel()
        sender_task.cancel()
        
        try:
            await gemini_task
        except asyncio.CancelledError:
            pass
        try:
            await sender_task
        except asyncio.CancelledError:
            pass
        
        # Save call data
        await _save_exotel_call_data(session, cfg)
        
    except ConnectionClosed:
        await _save_exotel_call_data(session, cfg)
    except Exception as e:
        if cfg.DEBUG:
            print(f"[{call_sid}] ❌ Exotel handler error: {e}")
        await _save_exotel_call_data(session, cfg)
    finally:
        session.closed = True
        try:
            await session.gemini.close()
        except Exception:
            pass
