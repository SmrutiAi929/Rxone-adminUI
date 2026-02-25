"""
Waybeo Telephony WebSocket service (Gemini Live backend) - MVP.

Protocol assumption matches the working singleinterface telephony service:
Client sends JSON messages with:
- event: "start" | "media" | "stop"
- ucid: string (call/session id)
- data.samples: number[] (int16 PCM samples at 8kHz)

This service bridges telephony audio to Gemini Live:
- Waybeo 8kHz -> resample -> Gemini 16kHz PCM16 base64
- Gemini audio output (assumed 24kHz PCM16 base64) -> resample -> Waybeo 8kHz samples

Multi-agent support:
- Routes to different prompts based on ?agent=xxx query parameter
- Supported agents: spotlight (Kia), tata, skoda
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta

# IST timezone (UTC+5:30) for log timestamps
IST = timezone(timedelta(hours=5, minutes=30))

def _now_ist() -> datetime:
    """Get current time in IST."""
    return datetime.now(IST)

def _ist_str() -> str:
    """Get IST timestamp string for logs."""
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse, parse_qs

import base64 as b64_mod

import aiohttp
import aiohttp.web
import numpy as np
import websockets
from websockets.exceptions import ConnectionClosed

from config import Config
from audio_processor import AudioProcessor, AudioRates
from gemini_live import GeminiLiveSession, GeminiSessionConfig
from data_storage import AgentDataStorage
from payload_builder import SIPayloadBuilder, RxOnePayloadBuilder
from payload_template_renderer import render_payload_template
from admin_client import AdminClient
from gemini_extractor import (
    GeminiExtractor,
    build_response_data_from_extraction,
    build_extracted_map,
)
import doctor_utils as dr_utils


@dataclass
class TelephonySession:
    ucid: str
    agent: str
    client_ws: websockets.WebSocketServerProtocol
    gemini: GeminiLiveSession
    input_buffer: list[int]
    output_buffer: list[int]
    closed: bool = False
    # Transcript capture
    conversation: List[Dict[str, Any]] = field(default_factory=list)
    start_time: Optional[datetime] = None
    call_start_time: float = field(default_factory=time.time)  # For safeguard timing
    customer_number: Optional[str] = None
    store_code: Optional[str] = None
    # Waybeo call metadata from start event
    waybeo_headers: Optional[Dict[str, str]] = None
    vmn: Optional[str] = None  # Virtual Mobile Number (the Kia number the customer called)
    # Transfer/hangup state (set by Gemini 2.5 Live function calls)
    transfer_number: Optional[str] = None
    user_wants_transfer: Optional[bool] = None
    call_ending: bool = False
    hangup_sent: bool = False
    # Recent turn tracking (for transfer question validation)
    last_user_text: Optional[str] = None
    last_user_at: Optional[float] = None
    last_agent_text: Optional[str] = None
    transfer_question_asked_at: Optional[float] = None
    transfer_question_answered: bool = False
    last_transfer_answer_text: Optional[str] = None
    # Accumulates agent text within a single turn (reset at turnComplete)
    # Needed because Gemini sends transcription in small chunks
    current_turn_agent_text: str = ""
    # Call control event tracking (for Admin UI)
    call_control_event: Optional[Dict[str, Any]] = None
    waybeo_payload: Optional[Dict[str, Any]] = None
    # Webhook response tracking (for Admin UI display)
    si_webhook_response: Optional[Dict[str, Any]] = None
    waybeo_webhook_response: Optional[Dict[str, Any]] = None
    # Language enforcement state
    language_state: str = "hindi"            # Current expected language (hindi or english)
    current_turn_user_text: str = ""         # Accumulated user text for current turn
    language_correction_pending: bool = False # Set after mismatch injection
    # Exotel uses base64 audio in media events; Waybeo uses samples array
    is_exotel: bool = False
    stream_sid: Optional[str] = None  # Exotel stream_sid from start event
    # Accumulated text for logging (to avoid word-by-word spam)
    _last_logged_speaker: Optional[str] = None
    _accumulated_text: str = ""
    # Audio flush timeout tracking (for timeout-based flush to reduce latency)
    last_audio_time: float = field(default_factory=time.time)
    # Artemis: booking details from capture_booking_details tool (caller_name, patient_name, etc.)
    captured_booking: Optional[Dict[str, Any]] = None


# ────────────────────────────────────────────────────────────────────────────
# Function Call Handling (Gemini 2.5 Live)
# ────────────────────────────────────────────────────────────────────────────
# 
# Gemini 2.5 Live handles all call control decisions via function calling:
# 1. Agent asks: "Would you like to talk to an agent?"
# 2. User responds Yes/No
# 3. Gemini calls transfer_call() or end_call() based on user response
#
# No pattern matching, no silence detection - Gemini makes all decisions.
# ────────────────────────────────────────────────────────────────────────────


def _extract_function_call(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Extract function call from Gemini Live 2.5 message.
    
    Gemini calls transfer_call() or end_call() based on conversation.
    Returns dict with name, args, and id (for sending function responses back).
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
                "id": func_call.get("id", ""),
            }
    
    # Alternative: check toolCall at root level
    tool_call = msg.get("toolCall")
    if tool_call:
        func_calls = tool_call.get("functionCalls", [])
        if func_calls:
            return {
                "name": func_calls[0].get("name"),
                "args": func_calls[0].get("args", {}),
                "id": func_calls[0].get("id", ""),
            }
    
    return None


def _normalize_text(text: Optional[str]) -> str:
    """Normalize text for pattern matching: lowercase, strip, collapse whitespace."""
    if not text:
        return ""
    # Collapse multiple spaces into single space (handles accumulated chunks with double spaces)
    return re.sub(r'\s+', ' ', text.strip().lower())


def _is_affirmative(text: Optional[str]) -> bool:
    normalized = _normalize_text(text)
    return normalized in {
        "yes",
        "y",
        "yeah",
        "yep",
        "haan",
        "ha",
        "han",
        "ji",
        "haa",
        "bilkul",
        "haan ji",
    }


def _is_negative(text: Optional[str]) -> bool:
    normalized = _normalize_text(text)
    return normalized in {
        "no",
        "n",
        "nope",
        "nah",
        "nahi",
        "nahin",
        "nahi ji",
        "mat",
    }


def _is_explicit_transfer_request(text: Optional[str]) -> bool:
    normalized = _normalize_text(text)
    if not normalized:
        return False
    transfer_phrases = [
        "talk to a person",
        "talk to someone",
        "talk to sales",
        "talk to agent",
        "talk to dealer",
        "connect me to",
        "connect to dealer",
        "connect to sales",
        "speak to",
        "kisi se baat",
        "agent se baat",
        "dealer se baat",
        "sales team se baat",
        "insaan se baat",
        "baat karao",
        "baat karni hai",
    ]
    return any(phrase in normalized for phrase in transfer_phrases)


def _is_transfer_question(text: Optional[str]) -> bool:
    normalized = _normalize_text(text)
    if not normalized:
        return False
    return (
        "sales team" in normalized
        or "speak with our sales" in normalized
        or "sales team se baat" in normalized
        or "sales team se baat karna chahenge" in normalized
        or "sales team se baat karna chahenge?" in normalized
    )


def _is_goodbye_message(text: Optional[str]) -> bool:
    """
    Detect if the agent is saying a goodbye/sign-off message.

    Used as a safety-net to trigger hangup when Gemini forgets to call
    end_call() AND the transfer question was never properly detected.

    Only matches phrases that appear at call endings — NOT generic
    "thank you" that could appear mid-conversation.
    """
    if not text:
        return False
    normalized = text.lower().strip()
    goodbye_phrases = [
        "have a great day",
        "have a good day",
        "have a nice day",
        "shubh rahe",           # Hindi: "have a good day" (from GitHub repo)
        "shubh din",            # Hindi: "good day" (shubh din - what bot actually says)
        "din shubh",           # Hindi: "good day" (from GitHub repo)
        "din shubh ho",        # Hindi: "may your day be good"
        "aapka din shubh",     # Hindi: "your day be good"
        "namaste aur dhanyawad",
        "call karne ke liye dhanyawad",
        "thank you for calling",
        "thanks for calling",
        "goodbye",
        "good bye",
        "bye",                 # Added from GitHub repo
        "alvida",
    ]
    return any(phrase in normalized for phrase in goodbye_phrases)


# ────────────────────────────────────────────────────────────────────────────
# Runtime Language Detection & Enforcement
# ────────────────────────────────────────────────────────────────────────────
# Prompt-based language lock is NOT sufficient for Gemini Live Audio because
# the model uses audio context (accent/prosody) to decide output language.
# This runtime layer detects language mismatches and injects corrections.
# ────────────────────────────────────────────────────────────────────────────

# Common Hindi words in Latin script (Romanized Hindi)
_HINDI_WORDS = frozenset({
    "mein", "hai", "hain", "ho", "hoon", "hun", "tha", "thi",
    "kya", "aur", "nahi", "haan", "ji", "naa",
    "chahiye", "chahenge", "chahte", "chahti",
    "karni", "karna", "karte", "karti", "karo",
    "batao", "bata", "batana", "bataye",
    "mujhe", "humko", "hamein", "unko",
    "humare", "aapka", "aapke", "aapki", "tumhara",
    "toh", "theek", "accha", "bahut",
    "abhi", "kal", "aaj", "parso",
    "dena", "denge", "dijiye",
    "lena", "lenge", "lijiye",
    "suno", "suniye", "dekho", "dekhiye",
    "apna", "apni", "apne",
    "yeh", "woh", "koi", "kuch",
    "lekin", "ya", "phir", "agar",
    "dhanyawad", "shukriya", "namaste",
    "baat", "gaadi", "paisa", "naam",
    "ka", "ki", "ke", "ko", "se", "pe", "par", "tak",
    "mera", "teri", "uska", "uski",
    "kaisa", "kaisi", "kaise", "kitna", "kitni",
    "jaldi", "dhire", "achha",
    "swagat", "madad", "sakti", "sakta",
})


def _is_data_response(text: str) -> bool:
    """
    Detect if text is a data-point response (name, yes/no, date/time,
    car model, address, email).  These should NEVER trigger a language
    switch, even if they exceed the 4-word threshold.
    """
    tl = text.lower().strip()
    if not tl:
        return False

    # ── 1. Yes/No / affirmative / negative responses ──
    # "yes", "yeah day after tomorrow", "no thanks", "sure why not"
    _YES_NO_STARTS = (
        "yes", "no", "yeah", "yep", "nah", "ok", "okay", "sure",
        "haan", "nahi", "nahin", "ji", "bilkul", "theek", "hmm",
        "accha", "right",
    )
    for prefix in _YES_NO_STARTS:
        if tl == prefix or tl.startswith(prefix + " ") or tl.startswith(prefix + ","):
            return True

    # ── 2. Name-giving phrases ──
    # "My name is Rohit Sharma", "I am Rohit", "naam Rohit hai"
    _NAME_PATTERNS = (
        "my name is", "my name's", "i am ", "i'm ", "this is ",
        "naam ", "mera naam", "it's ", "call me ",
    )
    for p in _NAME_PATTERNS:
        if p in tl:
            return True

    # ── 3. Date/time responses (test-drive scheduling) ──
    # "day after tomorrow", "next Monday", "this Saturday"
    _DATE_WORDS = {
        "tomorrow", "today", "yesterday",
        "monday", "tuesday", "wednesday", "thursday",
        "friday", "saturday", "sunday",
        "kal", "aaj", "parso",
        "next week", "this week", "day after",
    }
    for dw in _DATE_WORDS:
        if dw in tl:
            return True

    # ── 4. Address / location indicators ──
    # "42 MG Road Koramangala Bangalore"
    _ADDR_WORDS = {
        "road", "street", "nagar", "colony", "sector", "marg",
        "lane", "avenue", "block", "phase", "floor", "flat",
        "building", "chowk", "bazaar", "market", "pin code",
        "pincode", "area",
    }
    for aw in _ADDR_WORDS:
        if aw in tl:
            return True

    # ── 5. Phone number responses ──
    # "9876543210", "my number is 9876543210"
    digits = sum(1 for c in tl if c.isdigit())
    if digits >= 7:  # Likely a phone number
        return True

    return False


# Common English words in healthcare/booking context (not noise)
_COMMON_ENGLISH_WORDS = frozenset({
    "the", "is", "are", "what", "your", "name", "patient", "doctor", "gender", "age",
    "male", "female", "thank", "appointment", "booking", "please", "have", "need",
    "want", "call", "number", "yes", "no", "ok", "okay", "and", "for", "with", "from",
})


def _is_likely_gibberish_or_noise(text: str) -> bool:
    """
    Detect if transcription is likely STT noise/gibberish (e.g. background sound
    or misrecognized audio). Such text should NOT trigger a language switch
    (treat as Category A). Example: "Pechę, du meine, wo so mit".
    """
    if not text or len(text.strip()) < 10:
        return False
    words = [w.strip(".,!?;:\"'()").lower() for w in text.split() if len(w.strip(".,!?;:\"'()")) > 1]
    if len(words) < 4:
        return False
    # Count how many words are recognizable Hindi or common English
    recognizable = sum(
        1 for w in words
        if w in _HINDI_WORDS or w in _COMMON_ENGLISH_WORDS
    )
    # If 4+ words but fewer than 2 recognizable, treat as noise (don't switch language)
    if recognizable < 2:
        return True
    # Diacritics like ę, ö, ü often indicate European-language STT misrecognition
    if any(c in text for c in "ęėøōöüäæß"):
        return True
    return False


def _detect_language(text: str) -> tuple:
    """
    Detect language and category from transcription text.
    Returns (language, category):
      ("hindi", "A"|"B"), ("english", "A"|"B"), ("unknown", "A")

    Category A: Names, single words, car models, emails, data responses,
               or likely noise/gibberish — do NOT change language state.
    Category B: Full conversational sentence (4+ meaningful words,
               NOT a data response) — CHANGES language state.
    """
    if not text or not text.strip():
        return ("unknown", "A")

    # ── Always Category A: likely STT noise/gibberish (no real speech) ──
    # Avoids switching language on e.g. "Pechę, du meine, wo so mit"
    if _is_likely_gibberish_or_noise(text):
        return ("unknown", "A")

    # ── Always Category A: emails, phone numbers, single-word items ──
    # Emails contain @ or common domain fragments — NEVER switch language for them
    text_lower = text.lower()
    if "@" in text or any(d in text_lower for d in [
        "gmail", "yahoo", "hotmail", "outlook", ".com", ".in", ".co"
    ]):
        return ("unknown", "A")

    # ── Always Category A: data-point responses ──
    # Names, yes/no, dates, addresses, car models — these are answers
    # to data-collection questions, NOT language switches.
    if _is_data_response(text):
        return ("unknown", "A")

    # Check for Devanagari script → likely Hindi
    has_devanagari = any("\u0900" <= c <= "\u097F" for c in text)

    # Split into meaningful words (filter single chars & punctuation)
    words = [w.strip(".,!?;:\"'()@") for w in text.split()]
    meaningful = [w for w in words if len(w) > 1]

    if has_devanagari:
        # Even with Devanagari, require 4+ meaningful words that are NOT
        # just a name/email (which may be transcribed in Devanagari).
        if len(meaningful) < 4:
            return ("hindi", "A")
        # Check if it looks like a sentence (has verb-like Hindi words)
        has_sentence_words = any(
            w in _HINDI_WORDS
            for w in (w.strip(".,!?;:\"'()") for w in text.split())
            if len(w) > 2
        )
        return ("hindi", "B") if has_sentence_words else ("hindi", "A")

    # All Latin script — check word count for category
    if len(meaningful) < 4:
        return ("unknown", "A")  # Too short → Category A (names, models, etc.)

    # Count Hindi words in Romanized text
    hindi_count = sum(1 for w in meaningful if w.lower() in _HINDI_WORDS)
    hindi_ratio = hindi_count / max(len(meaningful), 1)

    if hindi_ratio >= 0.25 or hindi_count >= 3:
        return ("hindi", "B")
    else:
        return ("english", "B")


def _detect_agent_language(text: str) -> str:
    """
    Detect which language the agent is speaking from accumulated turn text.
    Agent output is often in Devanagari script (e.g. आप किस तरह की मदद चाहते हैं?).
    If we only check Romanized _HINDI_WORDS we wrongly classify Devanagari as 'english'
    and trigger false language correction + buffer clear → skipped words.
    """
    if not text or not text.strip():
        return "unknown"

    # Devanagari script (Hindi, etc.): U+0900–U+097F
    devanagari_chars = sum(1 for c in text if "\u0900" <= c <= "\u097F")
    total_chars = len([c for c in text if c.strip()])
    if total_chars > 0 and (devanagari_chars / total_chars) >= 0.15:
        return "hindi"

    words = [w.strip(".,!?;:\"'()").lower() for w in text.split() if len(w.strip(".,!?;:\"'()")) > 1]
    if not words:
        return "unknown"

    hindi_count = sum(1 for w in words if w in _HINDI_WORDS)
    total = len(words)
    if total == 0:
        return "unknown"

    if hindi_count / total >= 0.20:
        return "hindi"
    return "english"


# ────────────────────────────────────────────────────────────────────────────
# Telephony Control Events (Waybeo/Ozonetel)
# ────────────────────────────────────────────────────────────────────────────

async def _waybeo_api_command(session: TelephonySession, command: str, cfg: "Config") -> bool:
    """
    Send a command to Waybeo via their HTTP API.
    
    Waybeo expects POST to their bot-call endpoint with:
    {"command": "hangup_call"|"transfer_call", "callId": "<ucid>"}
    
    Args:
        session: Current telephony session
        command: "hangup_call" or "transfer_call"
        cfg: Config instance
    
    Returns:
        True if API call succeeded
    """
    if not cfg.WAYBEO_AUTH_TOKEN:
        print(f"[{session.ucid}] ⚠️ WAYBEO_AUTH_TOKEN not configured - cannot send {command}")
        return False
    
    api_url = cfg.WAYBEO_API_URL
    payload = {
        "command": command,
        "callId": session.ucid,
    }
    
    try:
        async with aiohttp.ClientSession() as http_session:
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {cfg.WAYBEO_AUTH_TOKEN}",
            }
            print(f"[{session.ucid}] 🔄 Waybeo API → {command} (POST {api_url})")
            async with http_session.post(api_url, json=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                resp_text = await resp.text()
                if resp.status < 300:
                    print(f"[{session.ucid}] ✅ Waybeo {command} API success: HTTP {resp.status}")
                    return True
                else:
                    print(f"[{session.ucid}] ❌ Waybeo {command} API failed: HTTP {resp.status} - {resp_text[:200]}")
                    return False
    except Exception as e:
        print(f"[{session.ucid}] ❌ Waybeo {command} API error: {e}")
        return False


async def send_transfer_event(session: TelephonySession, transfer_number: Optional[str], cfg: "Config") -> bool:
    """
    Send transfer command to Waybeo via HTTP API.
    
    Uses Waybeo's bot-call HTTP endpoint (same as singleinterface).
    WebSocket stays open - Waybeo closes it after transfer completes.
    
    Args:
        session: Current telephony session
        transfer_number: Optional phone number (legacy WS fallback only)
        cfg: Config instance
        
    Returns:
        True if event sent successfully
    """
    try:
        # Primary: Use Waybeo HTTP API (correct protocol)
        api_success = await _waybeo_api_command(session, "transfer_call", cfg)
        
        if api_success:
            print(f"[{_ist_str()}] [{session.ucid}] 📞 Transfer sent via Waybeo API")
            return True
        
        # Fallback: Send WebSocket event (legacy, may not work). Requires number.
        if transfer_number:
            print(f"[{session.ucid}] ⚠️ Waybeo API failed, trying WebSocket fallback...")
            transfer_payload = {
                "event": "transfer",
                "ucid": session.ucid,
                "phone": transfer_number,
                "reason": "Customer requested transfer to dealer",
            }
            await session.client_ws.send(json.dumps(transfer_payload))
            print(f"[{session.ucid}] 📞 Transfer event sent via WebSocket → {transfer_number}")
            return True

        print(f"[{session.ucid}] ⚠️ Waybeo API failed and no transfer number configured for WS fallback")
        return False
    except Exception as e:
        if cfg.DEBUG:
            print(f"[{session.ucid}] ❌ Failed to send transfer event: {e}")
        return False


def is_websocket_open(ws) -> bool:
    """Check if WebSocket connection is open (works with websockets 16.0)."""
    try:
        # Try different methods depending on websockets version
        if hasattr(ws, 'closed'):
            return not ws.closed
        elif hasattr(ws, 'open'):
            return ws.open
        elif hasattr(ws, 'close_code'):
            # If close_code is None, connection is still open
            return ws.close_code is None
        else:
            # Default to assuming open if we can't determine
            return True
    except:
        # If any error checking, assume closed for safety
        return False


async def send_hangup_event(session: TelephonySession, cfg: "Config", reason: str = "Call completed") -> bool:
    """
    Send hangup/disconnect signal to the telephony client.
    
    Uses Exotel call_control hangup method (matching GitHub repo).
    
    Args:
        session: Current telephony session
        cfg: Config instance
        reason: Reason for hangup
        
    Returns:
        True if hangup was sent successfully
    """
    if not is_websocket_open(session.client_ws):
        return False
    
    try:
        # Exotel: Send call_control hangup to end the call
        stop_payload = {
            "type": "call_control",
            "action": "hangup"
        }
        await session.client_ws.send(json.dumps(stop_payload))
        print(f"[{session.ucid}] 📴 Sent call_control hangup to Exotel: {reason}")
        
        # Small delay before closing connection
        await asyncio.sleep(0.5)
        
        # Close the WebSocket connection
        print(f"[{session.ucid}] 📴 Closing WebSocket to end Exotel call")
        await session.client_ws.close(code=1000, reason=reason)
        
        return True
    except Exception as e:
        print(f"[{session.ucid}] ❌ Error sending hangup: {e}")
        if cfg.DEBUG:
            import traceback
            traceback.print_exc()
        return False


# Supported agents and their prompt files (fallback if API unavailable)
AGENT_PROMPTS = {
    "spotlight": "kia_prompt.txt",  # Kia v2 (Gemini Live) - active testing
    "tata": "tata_prompt.txt",
    "skoda": "skoda_prompt.txt",
    "giva": "giva_prompt.txt",  # RxOne - GIVA agent
    "gsdm": "gsdm_prompt.txt",  # RxOne - GSDM agent
    "rova": "rova_prompt.txt",  # RxOne - ROVA agent
    "artemis": "artemis_demo_prompt.txt",   # Artemis: same instructions as Artemis Demo (01143146492)
    "artemis-demo": "artemis_demo_prompt.txt",  # Artemis Demo (01140847007)
}

VALID_AGENTS = set(AGENT_PROMPTS.keys())

# Hardcoded VMN to Agent mappings (fallback when database mappings not available)
# These match the actual VMN numbers used by RxOne/Exotel
VMN_TO_AGENT_MAP = {
    "07941057770": "gsdm",      # GSDM number
    "07948222444": "giva",      # GIVA number (normalized from 079-482-22444)
    "+917941057770": "gsdm",    # GSDM with country code
    "+917948222444": "giva",    # GIVA with country code
    "917941057770": "gsdm",     # GSDM without +
    "917948222444": "giva",     # GIVA without +
    # Artemis: 011 4314 6492 — same instructions/DR/UI as Artemis Demo; only payload user_id/agent_id differ
    "01143146492": "artemis",
    "011 4314 6492": "artemis",
    "+911143146492": "artemis",
    # Artemis Demo: 01140847007
    "01140847007": "artemis-demo",
    "011 4084 7007": "artemis-demo",
    "+911140847007": "artemis-demo",
}

# Admin UI API URL for fetching prompts (runs on same VM)
ADMIN_API_BASE = os.getenv("ADMIN_API_BASE", "http://127.0.0.1:3100")

# Module-level cache for agent config (includes VMN mappings, prompt, webhook endpoints)
_agent_config_cache: Dict[str, Dict[str, Any]] = {}


def clear_agent_cache(agent: Optional[str] = None) -> Dict[str, Any]:
    """
    Clear cached agent configuration to force reload from Admin UI.

    Args:
        agent: Specific agent slug to clear (e.g., "artemis", "giva"), or None to clear all

    Returns:
        Dict with status and count of cleared entries
    """
    global _agent_config_cache

    if agent:
        agent_lower = agent.lower()
        if agent_lower in _agent_config_cache:
            del _agent_config_cache[agent_lower]
            print(f"[telephony] 🔄 Cache cleared for agent: {agent}")
            return {"status": "success", "agent": agent, "cleared": 1}
        print(f"[telephony] ℹ️ No cached config found for agent: {agent}")
        return {"status": "not_found", "agent": agent, "cleared": 0}
    else:
        count = len(_agent_config_cache)
        _agent_config_cache.clear()
        print(f"[telephony] 🔄 Cache cleared for all agents ({count} entries)")
        return {"status": "success", "cleared": count}


def _fetch_agent_config_from_api(agent: str) -> Optional[Dict[str, Any]]:
    """
    Fetch full agent config from Admin UI API (includes VMN mappings).
    Caches result for the session lifetime.
    Returns None if API is unavailable or agent not found.
    """
    import urllib.request
    import urllib.error
    
    # Return cached config if available
    agent_lower = agent.lower()
    if agent_lower in _agent_config_cache:
        return _agent_config_cache[agent_lower]
    
    url = f"{ADMIN_API_BASE}/api/telephony/prompt/{agent_lower}"
    try:
        req = urllib.request.Request(url, method="GET")
        req.add_header("Accept", "application/json")
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                _agent_config_cache[agent_lower] = data
                return data
    except urllib.error.HTTPError as e:
        print(f"[telephony] ⚠️ API error for {agent}: HTTP {e.code}")
    except Exception as e:
        print(f"[telephony] ⚠️ API unavailable for {agent}: {e}")
    return None


def _fetch_prompt_from_api(agent: str) -> Optional[str]:
    """
    Fetch system instructions from Admin UI API.
    Returns None if API is unavailable or agent not found.
    """
    config = _fetch_agent_config_from_api(agent)
    if config:
        instructions = config.get("systemInstructions", "")
        if instructions and instructions.strip():
            print(f"[telephony] ✅ Loaded prompt from API for agent: {agent}")
            vmn_count = len(config.get("vmnMappings", {}))
            if vmn_count > 0:
                print(f"[telephony] 📞 VMN mappings loaded: {vmn_count} entries")
            return instructions
    return None


def _normalize_vmn(vmn: str) -> str:
    """
    Normalize VMN: remove dashes, spaces, ensure consistent format.
    Handles Indian numbers: 079... → +9179...
    """
    if not vmn:
        return ""
    # Remove dashes, spaces, parentheses
    normalized = vmn.replace("-", "").replace(" ", "").replace("(", "").replace(")", "")
    
    # Handle Indian numbers: if starts with 0, replace with +91
    if normalized.startswith("0") and len(normalized) == 11:
        normalized = "+91" + normalized[1:]
        print(f"[telephony] 🔄 Normalized Indian VMN: {vmn} → {normalized}")
    
    return normalized


def _resolve_agent_from_vmn(vmn: Optional[str]) -> Optional[str]:
    """
    Resolve agent slug from VMN.
    Priority: 1) Hardcoded VMN map (immediate), 2) Database VMN mappings (Admin UI)
    
    Used for RxOne/Exotel where agent is not in query params.
    
    Args:
        vmn: Virtual Mobile Number from start event (may have dashes/spaces, with/without +)
        
    Returns:
        Agent slug (e.g., "giva", "gsdm") or None if no mapping found
    """
    if not vmn:
        return None
    
    # Normalize VMN (remove dashes, spaces, handle Indian numbers)
    vmn_normalized = _normalize_vmn(vmn)
    
    # First check hardcoded mappings (fast, no API call)
    if vmn in VMN_TO_AGENT_MAP:
        agent = VMN_TO_AGENT_MAP[vmn]
        print(f"[telephony] ✅ Hardcoded mapping: VMN '{vmn}' → '{agent}'")
        return agent
    
    if vmn_normalized in VMN_TO_AGENT_MAP:
        agent = VMN_TO_AGENT_MAP[vmn_normalized]
        print(f"[telephony] ✅ Hardcoded mapping: VMN '{vmn}' (normalized: '{vmn_normalized}') → '{agent}'")
        return agent
    
    # Ensure normalized VMN has + prefix for database lookup
    if not vmn_normalized.startswith("+"):
        vmn_with_plus = f"+{vmn_normalized}"
    else:
        vmn_with_plus = vmn_normalized
    
    if vmn_with_plus in VMN_TO_AGENT_MAP:
        agent = VMN_TO_AGENT_MAP[vmn_with_plus]
        print(f"[telephony] ✅ Hardcoded mapping: VMN '{vmn}' (normalized: '{vmn_with_plus}') → '{agent}'")
        return agent
    
    # Fallback: Check database VMN mappings from Admin UI
    print(f"[telephony] 🔍 Checking database VMN mappings for '{vmn}' (normalized: '{vmn_with_plus}')")
    for agent_slug in ["giva", "gsdm", "rova", "artemis", "artemis-demo", "spotlight"]:
        config = _fetch_agent_config_from_api(agent_slug)
        if not config:
            continue
        
        vmn_mappings = config.get("vmnMappings", {})
        if not vmn_mappings:
            continue
        
        # Check normalized format with +
        if vmn_with_plus in vmn_mappings:
            print(f"[telephony] ✅ Database mapping: VMN '{vmn}' (normalized: '{vmn_with_plus}') → '{agent_slug}'")
            return agent_slug
        
        # Also try without +
        vmn_no_plus = vmn_with_plus[1:] if vmn_with_plus.startswith("+") else vmn_with_plus
        if vmn_no_plus in vmn_mappings:
            print(f"[telephony] ✅ Database mapping: VMN '{vmn}' (normalized: '{vmn_no_plus}') → '{agent_slug}'")
            return agent_slug
    
    print(f"[telephony] ❌ No agent found for VMN '{vmn}' (checked hardcoded and database mappings)")
    return None


def _lookup_store_code_by_vmn(agent: str, vmn: Optional[str]) -> Optional[str]:
    """
    Look up hospital code from VMN using the agent's VMN→HospitalCode mapping.
    
    IMPORTANT: Admin UI stores VMNs with + prefix (e.g., "+917941057770")
    
    Args:
        agent: Agent slug (e.g., "giva", "gsdm")
        vmn: Virtual Mobile Number from Exotel/Waybeo start event (may have dashes/spaces, with/without +)
        
    Returns:
        Hospital code string or None if no mapping found
    """
    if not vmn:
        return None
    
    config = _fetch_agent_config_from_api(agent)
    if not config:
        return None
    
    vmn_mappings = config.get("vmnMappings", {})
    if not vmn_mappings:
        return None
    
    # Normalize VMN (remove dashes, spaces) and ensure + prefix (Admin UI stores with +)
    vmn_normalized = _normalize_vmn(vmn)
    if not vmn_normalized.startswith("+"):
        vmn_normalized = f"+{vmn_normalized}"
    
    # Admin UI stores VMNs with + prefix, so check normalized format with +
    hospital_code = vmn_mappings.get(vmn_normalized)
    if hospital_code:
        print(f"[telephony] 🏪 VMN {vmn} (normalized: '{vmn_normalized}') → Hospital Code: {hospital_code}")
        return hospital_code
    
    # Also try without + (in case stored differently)
    vmn_no_plus = vmn_normalized[1:] if vmn_normalized.startswith("+") else vmn_normalized
    hospital_code = vmn_mappings.get(vmn_no_plus)
    if hospital_code:
        print(f"[telephony] 🏪 VMN {vmn} (normalized: '{vmn_no_plus}') → Hospital Code: {hospital_code}")
        return hospital_code
    
    print(f"[telephony] ⚠️ No hospital code mapping found for VMN: {vmn} (normalized: '{vmn_normalized}')")
    return None


def _read_prompt_from_file(agent: str) -> str:
    """Load prompt from local .txt file (fallback)."""
    agent_lower = agent.lower()
    prompt_filename = AGENT_PROMPTS.get(agent_lower, "kia_prompt.txt")
    prompt_file = os.path.join(os.path.dirname(__file__), prompt_filename)
    
    try:
        with open(prompt_file, "r", encoding="utf-8") as f:
            print(f"[telephony] 📄 Loaded prompt from file: {prompt_filename}")
            return f.read()
    except FileNotFoundError:
        return f"You are a helpful {agent} sales assistant. Be concise and friendly."
    except Exception:
        return "You are a helpful sales assistant. Be concise and friendly."


# Agents that must say the full greeting clearly without skipping lines (GSDM, GIVA, ROVA)
CLEAR_SPEECH_AGENTS = ("gsdm", "giva", "rova", "artemis", "artemis-demo")

CLEAR_SPEECH_PREFIX = """CRITICAL — SPEECH AND GREETING (MUST FOLLOW):
- Say the opening greeting EXACTLY as written, line by line, in order. Do NOT skip ANY line.
- Example: If the greeting includes "Gujarat sarkar ki taraf se" or similar, you MUST say that FIRST. Do NOT jump to "aap kis tarah ki madad chahte hain" or "how can I help" without saying every line before it.
- Speak at a clear, moderate pace. Pronounce every word clearly so the caller hears the full message.
- Do NOT abbreviate, summarize, or skip. Say the complete greeting word-for-word, then ask how you can help.
- In the rest of the conversation also, do not skip lines from your script or prompt; say each part fully.

"""


def _read_prompt_text(agent: str = "spotlight") -> str:
    """
    Load prompt for the specified agent.
    Priority: 1) Admin UI API (database), 2) Local .txt file (fallback)
    For GSDM/GIVA/ROVA/Artemis, prepends instruction to say the full greeting clearly without skipping.
    """
    # Try API first (allows editing via Admin UI)
    api_prompt = _fetch_prompt_from_api(agent)
    if api_prompt:
        base_prompt = api_prompt
    else:
        base_prompt = _read_prompt_from_file(agent)

    # Prepend clear-speech rule for healthcare/RxOne agents so bot does not skip lines
    if agent.lower() in CLEAR_SPEECH_AGENTS:
        return CLEAR_SPEECH_PREFIX + base_prompt
    return base_prompt


def _extract_audio_b64_from_gemini_message(msg: Dict[str, Any]) -> Optional[str]:
    """Extract base64 audio data from Gemini message."""
    server_content = msg.get("serverContent", {})
    model_turn = server_content.get("modelTurn", {})
    parts = model_turn.get("parts") or []
    
    if not parts:
        return None
    
    # Try first part's inlineData
    part = parts[0] if isinstance(parts[0], dict) else None
    if part:
        inline = part.get("inlineData")
        if inline and isinstance(inline, dict):
            audio_data = inline.get("data")
            if audio_data:
                return audio_data
    
    # Debug: log structure if no audio found (but only for Exotel and occasionally)
    return None


def _is_interrupted(msg: Dict[str, Any]) -> bool:
    return bool(msg.get("serverContent", {}).get("interrupted"))


def _extract_transcription(msg: Dict[str, Any], debug: bool = False) -> Optional[Dict[str, Any]]:
    """
    Extract transcription text from Gemini message.
    
    Input transcription: serverContent.inputTranscription.text (user speech)
    Output transcription: serverContent.outputTranscription.text (agent speech)
    
    IMPORTANT: Agent speech contains corrected/confirmed data that should be
    used for extraction, as the agent confirms and corrects user input.
    """
    server_content = msg.get("serverContent", {})
    
    # Debug: log all keys in serverContent to see what Gemini is sending
    if debug and server_content:
        keys = list(server_content.keys())
        if keys and keys != ["modelTurn"]:  # Don't spam for audio-only messages
            print(f"[DEBUG] serverContent keys: {keys}")
    
    # Input transcription (user speech - raw, may have errors)
    input_trans = server_content.get("inputTranscription", {})
    if input_trans and input_trans.get("text"):
        return {
            "speaker": "customer",
            "text": input_trans["text"],
            "timestamp": _now_ist().isoformat(),
        }
    
    # Output transcription (agent speech - contains confirmed/corrected data)
    output_trans = server_content.get("outputTranscription", {})
    if output_trans and output_trans.get("text"):
        return {
            "speaker": "agent",
            "text": output_trans["text"],
            "timestamp": _now_ist().isoformat(),
        }
    
    # Fallback: Check modelTurn for text parts (older API format)
    model_turn = server_content.get("modelTurn", {})
    parts = model_turn.get("parts", [])
    for part in parts:
        if isinstance(part, dict) and part.get("text"):
            return {
                "speaker": "agent",
                "text": part["text"],
                "timestamp": _now_ist().isoformat(),
            }
    
    return None


async def _audio_sender(
    session: TelephonySession, cfg: Config, audio_processor: AudioProcessor
) -> None:
    """
    Drip-feed audio chunks to telephony at real-time rate.

    WHY THIS IS CRITICAL FOR BARGE-IN:
    Gemini generates audio faster than real-time and delivers it in bursts.
    If we forward all chunks instantly, the telephony provider (Waybeo) queues
    up several seconds of audio. When the user interrupts, clearing our local
    buffer does nothing — Waybeo keeps playing its queued audio.

    By pacing output at real-time rate (one 100ms chunk every 100ms), the local
    output_buffer acts as the playback queue. On barge-in, clearing the buffer
    immediately stops audio delivery — max overshoot is one chunk (~100ms).
    """
    import time

    chunk_samples = cfg.AUDIO_BUFFER_SAMPLES_OUTPUT
    chunk_duration = cfg.AUDIO_BUFFER_MS_OUTPUT / 1000.0  # seconds
    next_send_time: float | None = None

    print(f"[{session.ucid}] 🎯 Audio sender task started: chunk_samples={chunk_samples}, chunk_duration={chunk_duration}s, is_exotel={session.is_exotel}")

    try:
        while not session.closed:
            buffer_size = len(session.output_buffer)
            
            if buffer_size >= chunk_samples:
                # We have enough samples - send a chunk
                now = time.monotonic()

                # Pace: if we have a scheduled time, wait until then
                if next_send_time is not None:
                    wait = next_send_time - now
                    if wait > 0:
                        await asyncio.sleep(wait)
                        # Re-check buffer — may have been cleared by barge-in
                        if len(session.output_buffer) < chunk_samples:
                            next_send_time = None
                            continue

                chunk = session.output_buffer[:chunk_samples]
                session.output_buffer = session.output_buffer[chunk_samples:]

                if session.is_exotel:
                    # Exotel: send base64-encoded PCM audio
                    chunk_np = np.array(chunk, dtype=np.int16)
                    payload_b64 = audio_processor.np_to_exotel_base64(chunk_np)
                    payload = {
                        "event": "media",
                        "stream_sid": session.stream_sid or session.ucid,
                        "media": {
                            "payload": payload_b64,
                        },
                    }
                    try:
                        await session.client_ws.send(json.dumps(payload))
                        session.last_audio_time = time.time()  # Update last audio time
                        # Removed verbose Exotel media sending logs
                    except Exception as e:
                        print(f"[{session.ucid}] ❌ Error sending Exotel media: {e}")
                        import traceback
                        traceback.print_exc()
                else:
                    # Waybeo: send samples array
                    payload = {
                        "event": "media",
                        "type": "media",
                        "ucid": session.ucid,
                        "data": {
                            "samples": chunk,
                            "bitsPerSample": 16,
                            "sampleRate": cfg.TELEPHONY_SR,
                            "channelCount": 1,
                            "numberOfFrames": len(chunk),
                            "type": "data",
                        },
                    }
                    try:
                        await session.client_ws.send(json.dumps(payload))
                        session.last_audio_time = time.time()  # Update last audio time
                    except Exception as e:
                        print(f"[{session.ucid}] ❌ Error sending Waybeo media: {e}")

                # Schedule next send at exactly one chunk_duration later
                if next_send_time is None:
                    next_send_time = time.monotonic() + chunk_duration
                else:
                    next_send_time += chunk_duration
                    # Prevent drift accumulation: if we fell too far behind, reset
                    if next_send_time < time.monotonic() - chunk_duration:
                        next_send_time = time.monotonic() + chunk_duration
            else:
                # Buffer empty — reset pacing and poll quickly
                next_send_time = None
                await asyncio.sleep(0.005)  # 5ms polling
    except Exception as e:
        print(f"[{session.ucid}] ❌ Audio sender error: {e}")
        import traceback
        traceback.print_exc()


async def _gemini_reader(
    session: TelephonySession, audio_processor: AudioProcessor, cfg: Config
) -> None:
    """
    Read messages from Gemini Live and buffer audio for the drip-feed sender.
    Does NOT send audio directly — _audio_sender handles paced delivery.
    
    Handles Gemini 2.5 Live function calls for call control:
    - transfer_call(): User said YES to speaking with agent
    - end_call(): User said NO or conversation complete
    
    All decisions made by Gemini 2.5 Live based on conversation.
    """
    try:
        async for msg in session.gemini.messages():
            if cfg.DEBUG:
                if msg.get("setupComplete"):
                    print(f"[{session.ucid}] 🏁 Gemini setupComplete")

            if _is_interrupted(msg):
                # Barge-in: clear the output buffer immediately.
                if cfg.LOG_TRANSCRIPTS:
                    print(f"[{session.ucid}] 🛑 Gemini interrupted → clearing output buffer")
                session.output_buffer.clear()

                # Also send clear event in case telephony provider supports it
                try:
                    clear_payload = {
                        "event": "clear",
                        "ucid": session.ucid,
                    }
                    await session.client_ws.send(json.dumps(clear_payload))
                except Exception:
                    pass
                continue

            # ─────────────────────────────────────────────────────────────────
            # Handle Gemini 2.5 Live function calls (transfer/hangup)
            #
            # DESIGN: Trust Gemini 2.5's intelligence for ALL call control.
            # Gemini understands the full conversation context — it knows
            # what questions were asked and what the user responded.
            # NO transcript matching, NO keyword checking — just trust Gemini.
            #
            # Flow: Gemini calls function → we acknowledge → Gemini says
            # goodbye → turnComplete → we send hangup/transfer to telephony
            # ─────────────────────────────────────────────────────────────────
            func_call = _extract_function_call(msg)
            if func_call and not session.hangup_sent and not session.call_ending:
                func_name = func_call.get("name")
                func_args = func_call.get("args", {})
                func_id = func_call.get("id", "")
                reason = func_args.get("reason", "User decision")
                call_duration = time.time() - session.call_start_time

                # ── Block function calls during language correction ──
                # When we inject a language hint, Gemini sometimes interprets
                # it as needing to call transfer_call().  Silently absorb the
                # call and tell Gemini to continue the conversation normally.
                if session.language_correction_pending:
                    print(
                        f"[{session.ucid}] ⚠️ Ignoring {func_name}() during language correction"
                    )
                    try:
                        await session.gemini.send_function_response(
                            call_id=func_id,
                            func_name=func_name,
                            response={
                                "status": "ignored",
                                "note": "Continue the conversation. Do not transfer or end the call. Re-ask your last question in the correct language.",
                            },
                        )
                    except Exception:
                        pass
                    continue

                # Minimal safeguard: reject only during initial WebSocket setup (<10s)
                # After that, trust Gemini completely — including on-demand transfer
                if call_duration < 10:
                    print(f"[{session.ucid}] ⚠️ REJECTED {func_name}() - too early ({call_duration:.0f}s, still setting up)")
                    try:
                        await session.gemini.send_function_response(
                            call_id=func_id,
                            func_name=func_name,
                            response={"error": "Call just started. Continue the conversation first."},
                        )
                    except Exception as e:
                        print(f"[{session.ucid}] ⚠️ Failed to send function rejection: {e}")
                    continue

                async def _reject_call(message: str, redirect: str = "") -> None:
                    """Reject a Gemini function call with explicit redirect instructions.
                    
                    The redirect message tells Gemini exactly what to do next,
                    preventing it from saying "I'll connect you to Sales Team"
                    after a rejected transfer_call().
                    """
                    print(f"[{session.ucid}] ⚠️ REJECTED {func_name}() - {message}")
                    # Build response with explicit redirect so Gemini doesn't go off-script
                    rejection_response: Dict[str, Any] = {"error": message}
                    if redirect:
                        rejection_response["instruction"] = redirect
                    try:
                        await session.gemini.send_function_response(
                            call_id=func_id,
                            func_name=func_name,
                            response=rejection_response,
                        )
                    except Exception as e:
                        print(f"[{session.ucid}] ⚠️ Failed to send function rejection: {e}")
                
                if func_name == "transfer_call":
                    allow_transfer = False

                    # Debug: log exact state for transfer validation
                    print(
                        f"[{session.ucid}] 🔍 Transfer validation: "
                        f"last_user='{session.last_user_text}', "
                        f"q_asked={session.transfer_question_asked_at is not None}, "
                        f"q_answered={session.transfer_question_answered}, "
                        f"answer_text='{session.last_transfer_answer_text}', "
                        f"turn_user='{(session.current_turn_user_text or '').strip()[:50]}'"
                    )

                    if _is_explicit_transfer_request(session.last_user_text):
                        allow_transfer = True
                    elif (
                        session.transfer_question_asked_at
                        and session.transfer_question_answered
                    ):
                        # Gemini already heard the audio and decided the user
                        # wants to transfer.  Trust Gemini's decision UNLESS
                        # the transcribed answer is explicitly negative.
                        if _is_negative(session.last_transfer_answer_text):
                            # User said "no" — reject the transfer
                            pass
                        else:
                            # User said yes / affirmative / unclear → trust Gemini
                            allow_transfer = True

                    if not allow_transfer:
                        await _reject_call(
                            "TRANSFER DENIED. You have NOT completed the required steps.",
                            redirect=(
                                "Do NOT transfer. Do NOT mention Sales Team. Do NOT say 'connect'. "
                                "Continue the NORMAL conversation flow: "
                                "1) Ask customer's NAME first, 2) Ask car MODEL, "
                                "3) Ask about TEST DRIVE, 4) Ask for EMAIL. "
                                "Respond to the customer's last message naturally."
                            ),
                        )
                        continue

                    print(f"[{session.ucid}] 📞 Gemini 2.5 → transfer_call(): {reason}")
                    session.user_wants_transfer = True
                    session.call_ending = True
                    # Send function response so Gemini can say goodbye
                    try:
                        await session.gemini.send_function_response(
                            call_id=func_id,
                            func_name=func_name,
                            response={"status": "ok", "action": "transferring to sales team"},
                        )
                    except Exception as e:
                        print(f"[{session.ucid}] ⚠️ Failed to send function response: {e}")
                    print(f"[{session.ucid}] ⏳ Waiting for goodbye message before transfer...")
                    
                elif func_name == "end_call":
                    # RxOne agents (GIVA, GSDM, ROVA, Artemis) don't need transfer questions
                    # They can end calls naturally when conversation is complete
                    rxone_agents = ["giva", "gsdm", "rova", "artemis", "artemis-demo"]
                    is_rxone_agent = session.agent and session.agent.lower() in rxone_agents
                    
                    # Trust Gemini's end_call decision:
                    # - For RxOne agents: Always allow (they don't need transfer questions)
                    # - For automotive agents: Only allow if transfer question was asked OR call > 60s
                    allow_end = True
                    if not is_rxone_agent:
                        # Automotive agents (Kia, etc.) need transfer question flow
                        if not session.transfer_question_asked_at and call_duration < 60:
                            allow_end = False
                    
                    if not allow_end:
                        await _reject_call(
                            "END CALL DENIED. Conversation is not complete yet.",
                            redirect=(
                                "Do NOT end the call. Do NOT say goodbye. "
                                "Continue collecting data from the customer. "
                                "You still need to ask the Sales Team transfer question. "
                                "Respond to the customer's last message naturally."
                            ),
                        )
                        continue

                    print(f"[{session.ucid}] 📞 Gemini 2.5 → end_call(): {reason}")
                    session.user_wants_transfer = False
                    session.call_ending = True
                    # Send function response so Gemini can say goodbye
                    try:
                        await session.gemini.send_function_response(
                            call_id=func_id,
                            func_name=func_name,
                            response={"status": "ok", "action": "ending call gracefully"},
                        )
                    except Exception as e:
                        print(f"[{session.ucid}] ⚠️ Failed to send function response: {e}")
                    print(f"[{session.ucid}] ⏳ Waiting for goodbye message before hangup...")

                elif func_name == "search_doctor":
                    # Artemis: search for doctors by name or department
                    doctor_name = func_args.get("doctor_name")
                    department = func_args.get("department")
                    
                    print(f"[{session.ucid}] 🔍 search_doctor: name={doctor_name}, department={department}")
                    
                    doctors_data = dr_utils.load_doctor_data()
                    found_doctors = []
                    
                    if doctor_name:
                        # Try searching by name first
                        result = dr_utils.search_doctor_by_name(doctors_data, doctor_name)
                        if result:
                            # result is (department_name, doctor_dict)
                            found_doctors.append({"department": result[0], "doctor": result[1]})
                        elif department:
                            # Fallback to department if name not found
                            doctors = dr_utils.search_doctors_by_department(doctors_data, department)
                            for doc in doctors:
                                found_doctors.append({"department": department, "doctor": doc})
                    elif department:
                        # Search by department only
                        doctors = dr_utils.search_doctors_by_department(doctors_data, department)
                        # The search_doctors_by_department function might match a partial name
                        # We need to find the actual department name used in the data
                        actual_dept = department
                        for dept_name in doctors_data.keys():
                            if department.lower() in dept_name.lower():
                                actual_dept = dept_name
                                break
                        for doc in doctors:
                            found_doctors.append({"department": actual_dept, "doctor": doc})
                    
                    if found_doctors:
                        # Format response for Gemini
                        response_text = ""
                        for item in found_doctors[:5]: # Cap at 5 doctors to avoid prompt bloat
                            response_text += dr_utils.format_doctor_info(item["doctor"], item["department"]) + "\n\n"
                        
                        response = {
                            "status": "success",
                            "count": len(found_doctors),
                            "doctors_info": response_text.strip()
                        }
                    else:
                        response = {
                            "status": "not_found",
                            "message": f"No doctors found for {doctor_name or department}."
                        }
                    
                    try:
                        await session.gemini.send_function_response(
                            call_id=func_id,
                            func_name=func_name,
                            response=response
                        )
                    except Exception as e:
                        print(f"[{session.ucid}] ⚠️ Failed to send search_doctor response: {e}")

                elif func_name == "capture_booking_details":
                    # Artemis/Artemis Demo: store caller_name, patient_name, age, gender, doctor, date, time
                    # Caller = person on phone (asked after greeting). Patient = person appointment is for (may be same or different).
                    session.captured_booking = dict(func_args)
                    print(
                        f"[{session.ucid}] 📋 capture_booking_details: caller={session.captured_booking.get('caller_name')}, "
                        f"patient={session.captured_booking.get('patient_name')}, doctor={session.captured_booking.get('doctor_name')}"
                    )
                    try:
                        await session.gemini.send_function_response(
                            call_id=func_id,
                            func_name=func_name,
                            response={"status": "ok", "message": "Booking details captured successfully."},
                        )
                    except Exception as e:
                        print(f"[{session.ucid}] ⚠️ Failed to send capture_booking_details response: {e}")
            
            # ─────────────────────────────────────────────────────────────────
            # Check for goodbye phrases when output transcription finishes
            # (GitHub repo approach: immediate detection, don't wait for turnComplete)
            # ─────────────────────────────────────────────────────────────────
            server_content = msg.get("serverContent", {})
            output_transcript = server_content.get("outputTranscription", {})
            if output_transcript:
                text = output_transcript.get("text", "")
                finished = output_transcript.get("finished", False)
                
                # Accumulate partial text (append, don't overwrite)
                if text:
                    if not hasattr(session, '_current_agent_transcript_buffer'):
                        session._current_agent_transcript_buffer = []
                    session._current_agent_transcript_buffer.append(text)
                
                # Check for goodbye phrases when transcription finishes
                if finished and hasattr(session, '_current_agent_transcript_buffer') and session._current_agent_transcript_buffer:
                    # Get the full bot message
                    bot_message = "".join(session._current_agent_transcript_buffer).strip()
                    
                    if bot_message and not session.hangup_sent and not session.closed:
                        # Check for goodbye phrases (from GitHub repo)
                        phrases_to_check = ["bye", "alvida", "shubh rahe", "din shubh", "shubh din", "goodbye", "good bye"]
                        if any(phrase in bot_message.lower() for phrase in phrases_to_check):
                            print(f"[{session.ucid}] ✅ GOODBYE DETECTED - Initiating call disconnect!")
                            print(f"[{session.ucid}] 📝 Bot message: {bot_message}")
                            
                            # Set flags to trigger hangup (matching GitHub repo approach)
                            session.call_ending = True
                            session.hangup_sent = True
                            
                            # IMMEDIATE DISCONNECT: Don't wait for more audio
                            # Flush current audio buffer first
                            if session.output_buffer:
                                # Send remaining audio before disconnect
                                chunk = session.output_buffer[:]
                                session.output_buffer = []
                                if chunk:
                                    if session.is_exotel:
                                        chunk_np = np.array(chunk, dtype=np.int16)
                                        payload_b64 = audio_processor.np_to_exotel_base64(chunk_np)
                                        payload = {
                                            "event": "media",
                                            "stream_sid": session.stream_sid or session.ucid,
                                            "media": {"payload": payload_b64},
                                        }
                                        try:
                                            await session.client_ws.send(json.dumps(payload))
                                        except Exception:
                                            pass
                                    else:
                                        payload = {
                                            "event": "media",
                                            "type": "media",
                                            "ucid": session.ucid,
                                            "data": {
                                                "samples": chunk,
                                                "bitsPerSample": 16,
                                                "sampleRate": cfg.TELEPHONY_SR,
                                                "channelCount": 1,
                                                "numberOfFrames": len(chunk),
                                                "type": "data",
                                            },
                                        }
                                        try:
                                            await session.client_ws.send(json.dumps(payload))
                                        except Exception:
                                            pass
                                print(f"[{session.ucid}] 📤 Flushed {len(chunk)} samples before disconnect")
                            
                            # Wait briefly for audio to play (goodbye message ~1-2 seconds)
                            print(f"[{session.ucid}] ⏳ Waiting 2 seconds for goodbye audio to play...")
                            await asyncio.sleep(2.0)
                            
                            # Disconnect the call NOW
                            print(f"[{session.ucid}] 📴 Disconnecting call after goodbye")
                            await send_hangup_event(session, cfg, "Goodbye detected - call complete")
                            session.closed = True
                            return  # Exit the gemini reader immediately
                    
                    # Clear buffer after processing finished transcription
                    session._current_agent_transcript_buffer = []
            
            # ─────────────────────────────────────────────────────────────────
            # Handle turnComplete - if call is ending, NOW trigger hangup
            # This ensures Gemini finishes saying goodbye before we hangup
            # ─────────────────────────────────────────────────────────────────
            if server_content.get("turnComplete") and not session.hangup_sent:
                # Flush any accumulated conversation text before processing turnComplete
                if cfg.LOG_TRANSCRIPTS and session._accumulated_text and session._last_logged_speaker:
                    ucid_short = session.ucid[-8:] if len(session.ucid) > 8 else session.ucid
                    print(f"[{ucid_short}] {session._last_logged_speaker.upper()}: {session._accumulated_text}")
                    session._accumulated_text = ""
                    session._last_logged_speaker = None
                # ── Language correction response handling — MUST be first ──
                # If this turnComplete is from Gemini's response to our
                # language injection, just reset flags and move on.
                # We MUST check this BEFORE transfer-question detection,
                # because the correction response may mention "Sales Team"
                # and we don't want that to falsely set transfer_question_asked_at.
                if session.language_correction_pending:
                    session.language_correction_pending = False
                    session.current_turn_agent_text = ""
                    session.current_turn_user_text = ""
                    continue

                # ── Check accumulated agent text for transfer question ──
                # Gemini sends transcription in small chunks (e.g. "Sales",
                # "Team", "se baat", "chahenge?"). Individual chunks never
                # contain the full phrase, so we accumulate per-turn and
                # check the full sentence at turnComplete.
                if session.current_turn_agent_text.strip():
                    full_turn_text = session.current_turn_agent_text.strip()
                    if _is_transfer_question(full_turn_text):
                        print(
                            f"[{session.ucid}] 📋 Transfer question detected in turn: "
                            f"'{full_turn_text[:60]}...'"
                        )
                        session.transfer_question_asked_at = time.time()
                        session.transfer_question_answered = False
                        session.last_transfer_answer_text = None

                # ── Language enforcement at turn boundary ──
                # Detect if agent's language matches expected state.
                # If user spoke English but agent replied in Hindi,
                # inject a corrective text context so Gemini adjusts.
                if (
                    session.current_turn_agent_text.strip()
                    and not session.call_ending
                    and not session.hangup_sent
                ):
                    agent_lang = _detect_agent_language(session.current_turn_agent_text)
                    user_text = session.current_turn_user_text.strip()
                    user_lang, user_cat = _detect_language(user_text) if user_text else ("unknown", "A")

                    # Update language state on Category B user utterance
                    if user_cat == "B" and user_lang in ("hindi", "english"):
                        if session.language_state != user_lang:
                            print(
                                f"[{session.ucid}] 🌐 Language state: "
                                f"{session.language_state} → {user_lang} "
                                f"(Category B: '{user_text[:50]}')"
                            )
                        session.language_state = user_lang

                    # Check for mismatch: agent spoke wrong language.
                    # Skip for GSDM/GIVA/ROVA/Artemis — injection causes Gemini to send
                    # "interrupted", we clear the buffer, and agent speech gets cut off
                    # (false positives when agent speaks Devanagari Hindi).
                    if session.agent and session.agent.lower() in CLEAR_SPEECH_AGENTS:
                        pass  # No language correction for these agents; avoid false interrupts
                    elif (
                        agent_lang != "unknown"
                        and session.language_state != agent_lang
                    ):
                        print(
                            f"[{session.ucid}] ⚠️ Language mismatch! "
                            f"Expected={session.language_state}, "
                            f"Agent spoke={agent_lang}. Injecting correction."
                        )
                        session.language_correction_pending = True
                        try:
                            await session.gemini.inject_language_context(
                                session.language_state
                            )
                        except Exception as e:
                            print(f"[{session.ucid}] ⚠️ Language injection failed: {e}")
                            session.language_correction_pending = False
                        session.current_turn_agent_text = ""
                        session.current_turn_user_text = ""
                        continue

                # Grab accumulated turn text before reset (needed for goodbye check)
                _turn_agent_text = session.current_turn_agent_text.strip()

                # Reset accumulated text for next turn
                session.current_turn_agent_text = ""
                session.current_turn_user_text = ""

                call_age = time.time() - session.call_start_time

                if session.call_ending:
                    # Normal path: Gemini called end_call/transfer_call, goodbye done
                    print(f"[{session.ucid}] ✅ Goodbye message complete - triggering call end")
                    # Set hangup_sent IMMEDIATELY to prevent duplicate tasks
                    # (audio drain wait inside _handle_call_end is async)
                    session.hangup_sent = True
                    asyncio.create_task(_handle_call_end(session, cfg))
                elif (
                    session.transfer_question_asked_at
                    and session.transfer_question_answered
                ):
                    # Safety net A: Transfer question was asked AND user responded,
                    # but Gemini said goodbye without calling end_call().
                    # This is state-based (not text matching) — the transfer
                    # question is always the final step, so if user answered and
                    # agent finished speaking, the call is done.
                    print(
                        f"[{session.ucid}] 🔄 Auto-hangup: transfer question answered "
                        f"but Gemini didn't call end_call() — triggering hangup"
                    )
                    session.user_wants_transfer = False
                    session.call_ending = True
                    # Set hangup_sent IMMEDIATELY to prevent duplicate tasks
                    session.hangup_sent = True
                    asyncio.create_task(_handle_call_end(session, cfg))
                elif call_age > 30 and _is_goodbye_message(_turn_agent_text):
                    # Safety net B: Goodbye detection.
                    # Agent said a clear goodbye phrase (e.g. "Have a great day!")
                    # but Gemini didn't call end_call() AND the transfer question
                    # was never detected. This can happen when:
                    #   - Language correction confused the flow
                    #   - Gemini skipped the transfer question
                    #   - Transfer question phrasing wasn't detected
                    # Only triggers after 30s to avoid false positives on greetings.
                    print(
                        f"[{session.ucid}] 🔄 Goodbye detected — triggering hangup "
                        f"(agent: '{_turn_agent_text[:60]}...', call_age={call_age:.0f}s)"
                    )
                    session.user_wants_transfer = False
                    session.call_ending = True
                    session.hangup_sent = True
                    asyncio.create_task(_handle_call_end(session, cfg))

            # Capture transcription if present
            transcription = _extract_transcription(msg, debug=cfg.DEBUG)
            if transcription:
                session.conversation.append(transcription)
                speaker = transcription["speaker"]
                text = transcription.get("text", "")

                if speaker == "customer":
                    session.last_user_text = text
                    session.last_user_at = time.time()
                    # Accumulate user text for language detection at turnComplete
                    session.current_turn_user_text += " " + text
                    if session.transfer_question_asked_at and not session.transfer_question_answered:
                        session.transfer_question_answered = True
                        session.last_transfer_answer_text = text
                elif speaker == "agent":
                    session.last_agent_text = text
                    # Accumulate agent text within the current turn.
                    # Transfer question detection happens at turnComplete
                    # using the full accumulated text (not individual chunks).
                    session.current_turn_agent_text += " " + text
                
                # Log conversation entries (accumulate words to avoid spam, log on punctuation or speaker change)
                if cfg.LOG_TRANSCRIPTS:
                    # Accumulate text from same speaker
                    if session._last_logged_speaker == speaker:
                        session._accumulated_text += " " + text if session._accumulated_text else text
                    else:
                        # Speaker changed - log accumulated text if any
                        if session._accumulated_text:
                            ucid_short = session.ucid[-8:] if len(session.ucid) > 8 else session.ucid
                            print(f"[{ucid_short}] {session._last_logged_speaker.upper()}: {session._accumulated_text}")
                        session._accumulated_text = text
                        session._last_logged_speaker = speaker
                    
                    # Log if we have punctuation (complete sentence) or text is getting long
                    if session._accumulated_text and (any(p in session._accumulated_text for p in ['.', '?', '!', '।']) or len(session._accumulated_text) > 50):
                        ucid_short = session.ucid[-8:] if len(session.ucid) > 8 else session.ucid
                        print(f"[{ucid_short}] {speaker.upper()}: {session._accumulated_text}")
                        session._accumulated_text = ""
                        session._last_logged_speaker = None

            audio_b64 = _extract_audio_b64_from_gemini_message(msg)
            if not audio_b64:
                # Removed verbose audio extraction debug logs
                continue

            # Skip audio if Gemini is acknowledging language correction
            # (e.g., "[Acknowledged. The customer is speaking Hindi...]")
            if session.language_correction_pending:
                agent_text_so_far = session.current_turn_agent_text.strip().lower()
                # Detect acknowledgment phrases
                ack_patterns = [
                    "[acknowledged",
                    "acknowledged.",
                    "the customer is speaking",
                    "i will respond in",
                ]
                if any(pattern in agent_text_so_far for pattern in ack_patterns):
                    # Skip this audio chunk - it's the acknowledgment, not the re-asked question
                    if cfg.DEBUG:
                        print(f"[{session.ucid}] 🔇 Skipping acknowledgment audio during language correction")
                    continue

            # Buffer audio — the _audio_sender task handles paced delivery
            samples_8k = audio_processor.process_output_gemini_b64_to_8k_samples(audio_b64)
            # Removed verbose audio reception logging

            # Crossfade at chunk boundary to prevent clicks/pops between
            # independently-resampled Gemini audio chunks
            XFADE = 8  # 8 samples = 1ms at 8kHz — imperceptible but smooths edges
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
            
            # Timeout-based flush: if we have audio in buffer but haven't sent in 300ms, flush it (reduces latency)
            if len(session.output_buffer) > 0:
                time_since_last = time.time() - session.last_audio_time
                if time_since_last > 0.3:  # 300ms threshold
                    # Send whatever we have directly to reduce latency
                    chunk = session.output_buffer[:]
                    session.output_buffer = []
                    if chunk:
                        if session.is_exotel:
                            # Exotel: send base64-encoded PCM audio
                            chunk_np = np.array(chunk, dtype=np.int16)
                            payload_b64 = audio_processor.np_to_exotel_base64(chunk_np)
                            payload = {
                                "event": "media",
                                "stream_sid": session.stream_sid or session.ucid,
                                "media": {"payload": payload_b64},
                            }
                            try:
                                await session.client_ws.send(json.dumps(payload))
                                if cfg.DEBUG:
                                    print(f"[{session.ucid}] 📤 Flushed {len(chunk)} samples (timeout: {time_since_last:.2f}s) - Exotel")
                            except Exception:
                                pass
                        else:
                            # Waybeo: send samples array
                            payload = {
                                "event": "media",
                                "type": "media",
                                "ucid": session.ucid,
                                "data": {
                                    "samples": chunk,
                                    "bitsPerSample": 16,
                                    "sampleRate": cfg.TELEPHONY_SR,
                                    "channelCount": 1,
                                    "numberOfFrames": len(chunk),
                                    "type": "data",
                                },
                            }
                            try:
                                await session.client_ws.send(json.dumps(payload))
                                if cfg.DEBUG:
                                    print(f"[{session.ucid}] 📤 Flushed {len(chunk)} samples (timeout: {time_since_last:.2f}s) - Waybeo")
                            except Exception:
                                pass
                        session.last_audio_time = time.time()
    except Exception as e:
        if cfg.DEBUG:
            print(f"[{session.ucid}] ❌ Gemini reader error: {e}")
    finally:
        # Flush any remaining accumulated conversation text
        if cfg.LOG_TRANSCRIPTS and session._accumulated_text and session._last_logged_speaker:
            ucid_short = session.ucid[-8:] if len(session.ucid) > 8 else session.ucid
            print(f"[{ucid_short}] {session._last_logged_speaker.upper()}: {session._accumulated_text}")
        
        ucid_short = session.ucid[-8:] if len(session.ucid) > 8 else session.ucid
        print(f"[{ucid_short}] ⚠️ Gemini reader exited (conversation entries: {len(session.conversation)})")


async def _handle_call_end(session: TelephonySession, cfg: Config) -> None:
    """
    Handle end of call - send transfer or hangup event to telephony provider.
    
    Called when agent says goodbye. Waits for audio to finish playing,
    then sends the appropriate event:
    - Transfer if user said YES to talking to sales team
    - Hangup if user said NO or didn't respond
    
    NOTE: session.hangup_sent is set BEFORE this task is created (at the call
    site) to prevent duplicate tasks from race conditions with turnComplete events.
    """
    try:
        # Wait for output buffer to drain so goodbye audio plays
        # Check every 100ms, timeout after 5 seconds
        wait_time = 0
        while len(session.output_buffer) > 0 and wait_time < 5.0:
            await asyncio.sleep(0.1)
            wait_time += 0.1
        
        # Extra 500ms to ensure audio is fully delivered to caller's phone
        await asyncio.sleep(0.5)
        
        event_timestamp = _now_ist().isoformat()
        
        if session.user_wants_transfer:
            # User wants to talk to a sales agent - send transfer event
            # Waybeo transfer_call uses only UCID; number is not required
            transfer_number = session.transfer_number or os.getenv("DEFAULT_TRANSFER_NUMBER", "")
            print(f"[{session.ucid}] 📞 User requested transfer → calling Waybeo transfer API")
            transfer_ok = await send_transfer_event(session, transfer_number or None, cfg)
            session.call_control_event = {
                "type": "transfer",
                "reason": "User requested to speak with sales agent",
                "timestamp": event_timestamp,
                "status": "sent" if transfer_ok else "failed",
                "transfer_number": transfer_number or None,
            }
        else:
            # User declined transfer or didn't respond - send hangup
            reason = "User declined agent transfer" if session.user_wants_transfer is False else "Call completed"
            print(f"[{_ist_str()}] [{session.ucid}] 📞 Calling Waybeo hangup API: {reason}")
            await send_hangup_event(session, cfg, reason)
            session.call_control_event = {
                "type": "hangup",
                "reason": reason,
                "timestamp": event_timestamp,
                "status": "sent",
            }
            
    except Exception as e:
        if cfg.DEBUG:
            print(f"[{session.ucid}] ❌ Error handling call end: {e}")


async def handle_client(connection):
    """Handle WebSocket connection. In websockets v16+, receives connection object."""
    cfg = Config()
    Config.validate(cfg)

    # Extract path from connection.request.path (websockets v16+ API)
    try:
        if hasattr(connection, 'request') and hasattr(connection.request, 'path'):
            path = connection.request.path
        else:
            # Fallback: try to get path from connection attributes
            path = getattr(connection, 'path', '/')
    except Exception as e:
        print(f"[telephony] ⚠️ Error extracting path: {e}, connection type: {type(connection)}")
        path = '/'
    
    print(f"[telephony] 📥 Incoming path: {path!r}")
    client_ws = connection

    # websockets passes the request path including querystring (e.g. \"/wsNew1?agent=spotlight\").
    # Waybeo/Ozonetel commonly append query params; accept those as long as the base path matches.
    parsed_url = urlparse(path or "")
    base_path = parsed_url.path
    query_params = parse_qs(parsed_url.query)

    # ── Path-based agent routing ──────────────────────────────────────────────
    # Support /exotel/<agent-name> (e.g. /exotel/giva, /exotel/artemis-demo).
    # This is the preferred method for both inbound and outbound calls because:
    #   • Exotel does NOT forward ?agent= query params to the WebSocket endpoint.
    #   • Outbound calls can originate from any number, so VMN mapping is unreliable.
    # The path segment unambiguously identifies the target agent.
    path_segments = [s for s in base_path.strip("/").split("/") if s]
    # path_segments examples:
    #   /exotel/giva        → ["exotel", "giva"]
    #   /exotel/artemis-demo → ["exotel", "artemis-demo"]
    #   /exotel              → ["exotel"]
    #   /wsNew1             → ["wsNew1"]

    is_exotel_path = path_segments and path_segments[0] == "exotel"
    path_agent = path_segments[1] if is_exotel_path and len(path_segments) >= 2 else None

    # Extract agent parameter
    # Priority: 1) URL path segment  2) ?agent= query param  3) VMN mapping (resolved later)
    if path_agent and path_agent.lower() in VALID_AGENTS:
        # e.g. /exotel/giva  or  /exotel/artemis-demo
        agent = path_agent.lower()
        print(f"[telephony] 🛤️  Agent resolved from URL path: '{agent}'")
    elif base_path == "/exotel" or is_exotel_path:
        # Bare /exotel or unknown sub-path → fall back to query param, then VMN (resolved later)
        agent = query_params.get("agent", ["giva"])[0]
    elif base_path == "/wsNew1":
        agent = query_params.get("agent", ["giva"])[0]  # Default to giva for RxOne/wsNew1
    else:
        agent = query_params.get("agent", ["spotlight"])[0]  # Default to spotlight for Kia

    # Accept configured base path (e.g. /ws or /wsNew1), /exotel, OR /exotel/<agent>
    # /wsNew1 is used by RxOne/Exotel with ?agent= query parameter
    valid_base_roots = [cfg.WS_PATH.strip("/"), "wsNew1", "exotel"]
    base_root = path_segments[0] if path_segments else ""
    if base_root not in valid_base_roots:
        if cfg.DEBUG:
            print(
                f"[telephony] ❌ Rejecting connection: path={path!r} base_path={base_path!r} valid roots={valid_base_roots}"
            )
        await client_ws.close(code=1008, reason="Invalid path")
        return

    # Validate agent for paths where it is already known
    # For bare /exotel (no agent sub-path), defer validation until VMN is resolved
    if base_root == "wsNew1":
        if agent.lower() not in VALID_AGENTS:
            print(f"[telephony] ❌ Rejecting unknown agent: {agent!r} (valid: {VALID_AGENTS})")
            await client_ws.close(code=1008, reason=f"Unknown agent: {agent}")
            return
    elif base_root == "exotel" and path_agent:
        # Agent was specified in the path — validate it now
        if agent.lower() not in VALID_AGENTS:
            print(f"[telephony] ❌ Rejecting unknown agent path: {agent!r} (valid: {VALID_AGENTS})")
            await client_ws.close(code=1008, reason=f"Unknown agent: {agent}")
            return
    elif base_root != "exotel":
        # For other paths (like /ws), validate agent now
        if agent.lower() not in VALID_AGENTS:
            print(f"[telephony] ❌ Rejecting unknown agent: {agent!r} (valid: {VALID_AGENTS})")
            await client_ws.close(code=1008, reason=f"Unknown agent: {agent}")
            return
    # For bare /exotel (no sub-path), agent will be resolved from VMN mappings after start event

    # Keep base_path consistent for downstream checks that reference it (e.g. if base_path == "/exotel")
    # Normalise so that /exotel/giva is treated identically to /exotel for VMN-override logic below.
    if is_exotel_path:
        base_path = "/exotel"

    if cfg.DEBUG:
        print(f"[telephony] 🎯 Agent: {agent}")

    rates = AudioRates(
        telephony_sr=cfg.TELEPHONY_SR,
        gemini_input_sr=cfg.GEMINI_INPUT_SR,
        gemini_output_sr=cfg.GEMINI_OUTPUT_SR,
    )
    audio_processor = AudioProcessor(rates)

    prompt = _read_prompt_text(agent)

    service_url = (
        "wss://us-central1-aiplatform.googleapis.com/ws/"
        "google.cloud.aiplatform.v1beta1.LlmBidiService/BidiGenerateContent"
    )
    gemini_cfg = GeminiSessionConfig(
        service_url=service_url,
        model_uri=cfg.model_uri,
        voice=cfg.GEMINI_VOICE,
        system_instructions=prompt,
        temperature=0.5,  # Low temperature for stricter rule-following (language, tone)
        enable_affective_dialog=False,  # Disabled: prevent excited/emotional voice variations
        enable_input_transcription=True,   # Enable for transcript capture
        enable_output_transcription=True,  # Enable for transcript capture
        vad_silence_ms=150,   # Short silence so single-word answers (gender, age, yes/no) finalize quickly; avoids pause at gender check
        vad_prefix_ms=400,    # Higher prefix padding to prevent cutting off speech early
        activity_handling="START_OF_ACTIVITY_INTERRUPTS",
    )

    # ─────────────────────────────────────────────────────────────────
    # Capture Waybeo WebSocket headers (sent when call is initiated)
    # These contain: call_id, customer_number, store_code, etc.
    # ─────────────────────────────────────────────────────────────────
    waybeo_headers: Dict[str, str] = {}
    try:
        # websockets v12+: request_headers is a Headers object
        raw_headers = getattr(client_ws, "request_headers", None)
        if raw_headers:
            waybeo_headers = {k: v for k, v in raw_headers.raw_items()}
        else:
            # Fallback: try request.headers (newer websockets API)
            request = getattr(client_ws, "request", None)
            if request and hasattr(request, "headers"):
                waybeo_headers = {k: v for k, v in request.headers.raw_items()}
    except Exception as e:
        if cfg.DEBUG:
            print(f"[telephony] ⚠️ Failed to capture WS headers: {e}")

    if waybeo_headers:
        print(f"[telephony] 📋 Waybeo headers received:")
        for hdr_key, hdr_val in waybeo_headers.items():
            # Mask auth tokens for security, show everything else
            if "auth" in hdr_key.lower() or "token" in hdr_key.lower():
                print(f"[telephony]   {hdr_key}: {hdr_val[:20]}...***")
            else:
                print(f"[telephony]   {hdr_key}: {hdr_val}")

    # Create session with temporary ucid until 'start' arrives
    ucid = "UNKNOWN"
    gemini = GeminiLiveSession(gemini_cfg)

    session = TelephonySession(
        ucid=ucid,
        agent=agent,
        client_ws=client_ws,
        gemini=gemini,
        input_buffer=[],
        output_buffer=[],
        conversation=[],
        start_time=datetime.now(timezone.utc),
        waybeo_headers=waybeo_headers if waybeo_headers else None,
    )
    session.is_exotel = base_path == "/exotel"

    try:
        # For /exotel path: Don't start Gemini early because we need VMN to resolve agent
        # For other paths: Start Gemini early to reduce latency
        gemini_connect_task = None
        if base_path != "/exotel":
            # Start Gemini connection EARLY (in parallel with waiting for start event)
            # This reduces initial latency by ~4 seconds as Gemini warms up in parallel
            if cfg.LOG_TRANSCRIPTS:
                print(f"[telephony] 🚀 Starting Gemini connection early...")
            gemini_connect_task = asyncio.create_task(session.gemini.connect())
        else:
            if cfg.LOG_TRANSCRIPTS:
                print(f"[telephony] ⏳ Waiting for start event to resolve agent from VMN before connecting Gemini...")

        # Wait for start event to get real UCID
        # Exotel sends "connected" event first, then "start" event
        # Waybeo sends "start" event directly
        print(f"[telephony] ⏳ Waiting for start event from client...")
        try:
            first = await asyncio.wait_for(client_ws.recv(), timeout=10.0)
            print(f"[telephony] 📨 Received message from client: {len(first)} bytes")
            first_msg = json.loads(first)
            print(f"[telephony] 📦 Parsed first message: event={first_msg.get('event')}")
            
            # Handle Exotel protocol: first sends "connected", then "start"
            if first_msg.get("event") == "connected":
                print(f"[telephony] ✅ Received 'connected' event (Exotel protocol), waiting for 'start' event...")
                # Wait for the actual start event
                second = await asyncio.wait_for(client_ws.recv(), timeout=10.0)
                print(f"[telephony] 📨 Received second message from client: {len(second)} bytes")
                start_msg = json.loads(second)
                print(f"[telephony] 📦 Parsed start message: event={start_msg.get('event')}")
                if start_msg.get("event") != "start":
                    print(f"[telephony] ⚠️ Expected 'start' event after 'connected' but got: {start_msg.get('event')}")
                    gemini_connect_task.cancel()
                    await client_ws.close(code=1008, reason="Expected start event after connected")
                    return
            elif first_msg.get("event") == "start":
                # Waybeo protocol: sends "start" directly
                start_msg = first_msg
            else:
                print(f"[telephony] ⚠️ Expected 'start' or 'connected' event but got: {first_msg.get('event')}")
                gemini_connect_task.cancel()
                await client_ws.close(code=1008, reason="Expected start or connected event")
                return
        except asyncio.TimeoutError:
            print(f"[telephony] ⏰ Timeout waiting for start event (10s)")
            gemini_connect_task.cancel()
            await client_ws.close(code=1008, reason="Timeout waiting for start event")
            return
        except ConnectionClosed as e:
            print(f"[telephony] 📞 Connection closed while waiting for start event: code={e.code}, reason={e.reason}")
            gemini_connect_task.cancel()
            return
        except Exception as e:
            print(f"[telephony] ❌ Error waiting for start event: {type(e).__name__}: {e}")
            gemini_connect_task.cancel()
            await client_ws.close(code=1011, reason=f"Error: {str(e)[:50]}")
            return

        # Log start event body for debugging (shows all data Exotel/Waybeo sends)
        if cfg.DEBUG:
            # Log keys and small values, skip large binary data
            safe_start = {k: (v if not isinstance(v, (list, bytes)) or len(str(v)) < 200 else f"<{type(v).__name__}:{len(v)}>") for k, v in start_msg.items()}
            print(f"[telephony] 📦 Start event payload: {json.dumps(safe_start, default=str)}")
        else:
            # Always log start event keys for UCID debugging (compact)
            print(f"[telephony] 📦 Start event keys: {list(start_msg.keys())}")
            # Log nested 'start' object keys and values if present (Exotel format)
            if start_msg.get("start"):
                start_obj = start_msg.get("start", {})
                print(f"[telephony] 📦 Nested 'start' object keys: {list(start_obj.keys())}")
                # Log actual values (truncate long values)
                safe_start_obj = {k: (str(v)[:100] if not isinstance(v, (dict, list)) else f"<{type(v).__name__}:{len(v)}>") for k, v in start_obj.items()}
                print(f"[telephony] 📦 Nested 'start' object content: {json.dumps(safe_start_obj, default=str)}")

        # Extract UCID / call_sid - Exotel sends inside nested "start" object
        # Exotel payload: { "event": "start", "start": { "call_sid": "CAxxx", "stream_sid": "CAxxx", "from": "+91...", "to": "+91..." } }
        # We must use Exotel's call_sid in the payload (sent as call_sid to RxOne)
        start_obj = start_msg.get("start") or {}
        session.ucid = (
            start_obj.get("call_sid")   # Exotel: call_sid from start object → sent as call_sid in payload
            or start_msg.get("ucid")
            or start_msg.get("call_sid")
            or start_msg.get("stream_sid")
            or start_obj.get("stream_sid")
            or start_msg.get("start", {}).get("ucid")
            or start_msg.get("data", {}).get("ucid")
            or start_msg.get("data", {}).get("call_sid")
            or waybeo_headers.get("x-waybeo-ucid", "")
            or waybeo_headers.get("X-Waybeo-Ucid", "")
            or waybeo_headers.get("ucid", "")
            or f"EXOTEL_{int(time.time() * 1000)}"
        )
        
        if session.ucid == "UNKNOWN" or session.ucid.startswith("EXOTEL_"):
            print(f"[telephony] ⚠️ UCID not found in start event, using generated: {session.ucid}")

        # Extract customer_number - Exotel sends "from" (caller) inside start object
        # Exotel: start.from = "+919876543210" (caller phone number)
        raw_customer_number = (
            start_obj.get("from")  # Exotel: caller number in start.from
            or start_obj.get("From")
            or start_msg.get("from")
            or start_msg.get("From")
            or start_msg.get("caller_id")
            or start_msg.get("caller_number")
            or start_msg.get("did")
            or start_msg.get("customer_number")
            or start_msg.get("customerId")
            or start_msg.get("customer_mobile")
            or start_msg.get("data", {}).get("from")
            or start_msg.get("data", {}).get("From")
            or start_msg.get("data", {}).get("caller_id")
            or start_msg.get("data", {}).get("caller_number")
            or start_msg.get("data", {}).get("did")
            or start_msg.get("data", {}).get("customer_number")
            or start_msg.get("start", {}).get("from")
            or start_msg.get("start", {}).get("From")
            or start_msg.get("start", {}).get("caller_id")
            or start_msg.get("start", {}).get("caller_number")
            or start_msg.get("start", {}).get("did")
            or waybeo_headers.get("x-waybeo-caller-number", "")
            or waybeo_headers.get("X-Waybeo-Caller-Number", "")
            or None
        )
        
        # Normalize phone number to 91 format (e.g., 919556091099)
        session.customer_number = _normalize_phone_to_91(raw_customer_number) if raw_customer_number else None

        # Extract VMN (Exophone/DID - the number the customer dialed)
        # Exotel: start.to = "+911234567890" (Exophone/DID number)
        session.vmn = (
            start_obj.get("to")  # Exotel: VMN in start.to
            or start_obj.get("To")
            or start_msg.get("vmn")
            or start_msg.get("data", {}).get("vmn")
            or start_msg.get("start", {}).get("vmn")
            or start_msg.get("to")
            or start_msg.get("data", {}).get("to")
            or start_msg.get("start", {}).get("to")
            or None
        )

        # Extract stream_sid for Exotel (needed in media event responses)
        if session.is_exotel:
            session.stream_sid = (
                start_obj.get("stream_sid")
                or start_msg.get("stream_sid")
                or start_msg.get("start", {}).get("stream_sid")
                or session.ucid  # Fallback to call_sid if stream_sid not found
            )

        # For /exotel path: Resolve agent from VMN mappings ONLY if agent was NOT set from URL path
        # If path_agent was set (e.g. /exotel/giva), skip VMN override — URL path takes priority
        if base_path == "/exotel" and session.vmn and not path_agent:
            resolved_agent = _resolve_agent_from_vmn(session.vmn)
            if resolved_agent:
                agent = resolved_agent
                session.agent = agent
                print(f"[telephony] 🎯 Agent resolved from VMN '{session.vmn}': {agent}")
                # Update Gemini session with correct agent/prompt BEFORE connecting
                prompt = _read_prompt_text(agent)
                service_url = (
                    "wss://us-central1-aiplatform.googleapis.com/ws/"
                    "google.cloud.aiplatform.v1beta1.LlmBidiService/BidiGenerateContent"
                )
                gemini_cfg = GeminiSessionConfig(
                    service_url=service_url,
                    model_uri=cfg.model_uri,
                    voice=cfg.GEMINI_VOICE,
                    system_instructions=prompt,
                    temperature=0.5,
                    enable_affective_dialog=False,
                    enable_input_transcription=True,
                    enable_output_transcription=True,
                    vad_silence_ms=150,   # Short silence for single-word answers (gender, age) so no pause at gender check
                    vad_prefix_ms=200,
                    activity_handling="START_OF_ACTIVITY_INTERRUPTS",
                )
                session.gemini = GeminiLiveSession(gemini_cfg)
            else:
                # Fallback: use default agent for Exotel if no VMN mapping found
                if agent == "spotlight":  # Default agent
                    agent = "giva"  # Default to giva for Exotel/RxOne
                    session.agent = agent
                    print(f"[telephony] 📞 No VMN mapping for '{session.vmn}', using default agent='{agent}'")
        
        # For /exotel: Start Gemini connection NOW (after agent resolved from VMN)
        # For other paths: Gemini connection already started earlier
        if base_path == "/exotel" and gemini_connect_task is None:
            if cfg.LOG_TRANSCRIPTS:
                print(f"[telephony] 🚀 Starting Gemini connection with agent '{agent}'...")
            gemini_connect_task = asyncio.create_task(session.gemini.connect())

        # Extract store_code: Priority order:
        # 1. VMN→StoreCode mapping from Admin UI (most reliable)
        # 2. Explicit store_code in start event
        # 3. Waybeo headers (legacy)
        vmn_store_code = _lookup_store_code_by_vmn(agent, session.vmn)
        session.store_code = (
            vmn_store_code
            or start_msg.get("store_code")
            or start_msg.get("data", {}).get("store_code")
            or waybeo_headers.get("x-waybeo-store-code", "")
            or waybeo_headers.get("X-Waybeo-Store-Code", "")
            or waybeo_headers.get("store_code", "")
            or "1001"  # Default store code when VMN not in mapping
        )

        # Update waybeo_headers to include start event data for Admin UI display
        # The start event body contains the actual call data (ucid, did, vmn)
        # while WS headers only have transport info (Upgrade, Connection, etc.)
        session.waybeo_headers = {
            "start_event": start_msg,  # Actual call data from Waybeo
            "ws_headers": waybeo_headers if waybeo_headers else {},  # WebSocket HTTP headers
        }

        # Log start event with key information (compact format)
        ucid_short = session.ucid[-8:] if len(session.ucid) > 8 else session.ucid
        connect_time_str = session.start_time.strftime("%H:%M:%S") if session.start_time else "N/A"
        print(f"[{ucid_short}] 🎬 START | Agent:{agent.upper()} | Time:{connect_time_str}", end="")
        if session.customer_number:
            print(f" | Caller:{session.customer_number}", end="")
        else:
            print(f" | Caller:NOT_FOUND", end="")
        if session.vmn:
            print(f" | VMN:{session.vmn}", end="")
        # Don't print Store code for RxOne agents (giva, gsdm, rova, artemis, artemis-demo)
        rxone_agents = ["giva", "gsdm", "rova", "artemis", "artemis-demo"]
        if session.store_code and agent.lower() not in rxone_agents:
            print(f" | Store:{session.store_code}", end="")
        print()  # Newline
        
        # Debug: Log all start event keys to help identify caller number field
        if not session.customer_number:
            print(f"[{ucid_short}] ⚠️ Caller number not found. Start event keys: {list(start_msg.keys())}")
            if start_msg.get("data"):
                print(f"[{ucid_short}] ⚠️ Start event 'data' keys: {list(start_msg.get('data', {}).keys())}")
            if start_msg.get("start"):
                print(f"[{ucid_short}] ⚠️ Start event 'start' object keys: {list(start_msg.get('start', {}).keys())}")
                # Log the actual start object content (truncated)
                start_obj = start_msg.get("start", {})
                safe_start_obj = {k: (str(v)[:50] if not isinstance(v, (dict, list)) else f"<{type(v).__name__}>") for k, v in start_obj.items()}
                print(f"[{ucid_short}] ⚠️ Start event 'start' object content: {safe_start_obj}")
        # Log full start event payload for debugging
        if cfg.DEBUG:
            safe_start = {k: (v if not isinstance(v, (list, bytes)) or len(str(v)) < 200 else f"<{type(v).__name__}:{len(v)}>") for k, v in start_msg.items()}
            print(f"[{_ist_str()}] [{session.ucid}]   Start Event Payload: {json.dumps(safe_start, default=str)}")

        # Wait for Gemini connection (started earlier for speed)
        await gemini_connect_task
        if cfg.LOG_TRANSCRIPTS:
            print(f"[{session.ucid}] ✅ Connected to Gemini Live")

        # Start audio sender (drip-feeds buffered audio at real-time rate)
        sender_task = asyncio.create_task(_audio_sender(session, cfg, audio_processor))

        # Start reader task so we catch the greeting audio
        gemini_task = asyncio.create_task(_gemini_reader(session, audio_processor, cfg))

        # Trigger greeting immediately - don't wait for user audio
        await session.gemini.trigger_greeting()
        if cfg.LOG_TRANSCRIPTS:
            print(f"[{session.ucid}] 🎙️ Greeting triggered")

        # Process remaining messages
        async for raw in client_ws:
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue

            event = msg.get("event")
            if event in {"stop", "end", "close"}:
                # Log end event with call summary (compact format)
                ucid_short = session.ucid[-8:] if len(session.ucid) > 8 else session.ucid
                end_time_str = datetime.now(timezone.utc).strftime("%H:%M:%S")
                duration_sec = (datetime.now(timezone.utc) - session.start_time).total_seconds() if session.start_time else 0
                print(f"[{ucid_short}] 🏁 END | Time:{end_time_str} | Duration:{duration_sec:.0f}s | Entries:{len(session.conversation)}", end="")
                if session.conversation:
                    last_speaker = session.conversation[-1].get('speaker', 'unknown').upper()
                    last_text = session.conversation[-1].get('text', '')[:50]
                    print(f" | Last:{last_speaker}:{last_text}", end="")
                print()  # Newline
                
                # If we haven't sent hangup yet, send it now as a fallback
                if not session.hangup_sent:
                    session.hangup_sent = True
                    reason = "Call ended by telephony provider"
                    if cfg.DEBUG:
                        print(f"[{session.ucid}] 📞 Fallback hangup (stop event)")
                    # Note: Don't await here to avoid blocking, and stop event means
                    # the call is already ending on the telephony side
                
                break

            if event == "media":
                # Exotel: media event has payload in media.payload (reference implementation)
                # Waybeo: media event has data.samples array
                if session.is_exotel:
                    # Exotel: audio is base64-encoded PCM in media.payload
                    payload_b64 = msg.get("media", {}).get("payload", "")
                    if not payload_b64:
                        print(f"[{session.ucid}] ⚠️ Exotel media event missing payload: keys={list(msg.keys())}")
                        continue
                    try:
                        raw = b64_mod.b64decode(payload_b64)
                        samples = np.frombuffer(raw, dtype=np.int16).tolist()
                        session.input_buffer.extend(samples)
                        # Removed verbose audio reception logging
                    except Exception as e:
                        print(f"[{session.ucid}] ⚠️ Exotel base64 decode error: {e}")
                        continue
                else:
                    # Waybeo: audio is samples array in data.samples
                    data = msg.get("data", {})
                    samples = data.get("samples", [])
                    if not samples:
                        continue
                    session.input_buffer.extend(samples)

                # Track audio chunks sent to Gemini
                chunks_sent = 0
                while len(session.input_buffer) >= cfg.AUDIO_BUFFER_SAMPLES_INPUT:
                    chunk = session.input_buffer[: cfg.AUDIO_BUFFER_SAMPLES_INPUT]
                    session.input_buffer = session.input_buffer[cfg.AUDIO_BUFFER_SAMPLES_INPUT :]

                    samples_np = audio_processor.waybeo_samples_to_np(chunk)
                    audio_b64 = audio_processor.process_input_8k_to_gemini_16k_b64(samples_np)
                    await session.gemini.send_audio_b64_pcm16(audio_b64)
                    chunks_sent += 1

                # Audio chunk logging is too verbose - removed to keep logs clean
                # Transcripts still show what Gemini hears/says

        # Flush any remaining accumulated conversation text
        if cfg.LOG_TRANSCRIPTS and session._accumulated_text and session._last_logged_speaker:
            ucid_short = session.ucid[-8:] if len(session.ucid) > 8 else session.ucid
            print(f"[{ucid_short}] {session._last_logged_speaker.upper()}: {session._accumulated_text}")
        
        ucid_short = session.ucid[-8:] if len(session.ucid) > 8 else session.ucid
        print(f"[{ucid_short}] 📞 Main WS loop ended (normal exit)")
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

        # Save call data on normal completion
        await _save_call_data(session, cfg)

    except asyncio.TimeoutError:
        await client_ws.close(code=1008, reason="Timeout waiting for start event")
    except ConnectionClosed as e:
        # Save data even on connection close
        print(f"[{session.ucid}] 📞 Waybeo WS closed: code={e.code}, reason={e.reason}")
        await _save_call_data(session, cfg)
    except Exception as e:
        if cfg.DEBUG:
            print(f"[{session.ucid}] ❌ Telephony handler error: {e}")
        # Save data even on error
        await _save_call_data(session, cfg)
    finally:
        session.closed = True  # Ensure _audio_sender exits in all paths
        try:
            await session.gemini.close()
        except Exception:
            pass


def _parse_iso_datetime(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", ""))
    except ValueError:
        return None


def _normalize_phone_to_91(phone: Optional[str]) -> Optional[str]:
    """
    Normalize phone number to 91 format (e.g., 919556091099).
    
    Handles formats like:
    - +919556091099 -> 919556091099
    - 919556091099 -> 919556091099 (already correct)
    - 9556091099 -> 919556091099 (adds 91 prefix)
    - 09556091099 -> 919556091099 (removes leading 0, adds 91)
    
    Args:
        phone: Raw phone number string
        
    Returns:
        Normalized phone number in 91XXXXXXXXXX format, or None if invalid
    """
    if not phone:
        return None
    
    # Convert to string and remove all non-digit characters
    phone_str = str(phone).strip()
    digits_only = re.sub(r'\D', '', phone_str)
    
    if not digits_only:
        return None
    
    # Remove leading 0 if present (e.g., 09556091099 -> 9556091099)
    if digits_only.startswith('0'):
        digits_only = digits_only[1:]
    
    # If already starts with 91, return as-is
    if digits_only.startswith('91') and len(digits_only) == 12:
        return digits_only
    
    # If starts with 91 but wrong length, try to fix
    if digits_only.startswith('91'):
        if len(digits_only) > 12:
            # Take last 12 digits
            digits_only = digits_only[-12:]
        elif len(digits_only) < 12:
            # Invalid format
            return None
    
    # If 10 digits (without country code), add 91 prefix
    if len(digits_only) == 10:
        return f"91{digits_only}"
    
    # If 11 digits and starts with 0, remove 0 and add 91
    if len(digits_only) == 11 and digits_only.startswith('0'):
        return f"91{digits_only[1:]}"
    
    # If already 12 digits but doesn't start with 91, assume it's missing 91
    if len(digits_only) == 12 and not digits_only.startswith('91'):
        # This might be a different country code, return as-is but log warning
        return digits_only
    
    # If none of the above, return as-is (might be invalid)
    return digits_only if len(digits_only) >= 10 else None


async def _save_call_data(session: TelephonySession, cfg: Config) -> None:
    """
    Save call data to files, push to Admin UI, and deliver to external webhooks.
    Called at end of call (normal, disconnect, or error).
    """
    if session.ucid == "UNKNOWN":
        return

    if not session.conversation:
        if cfg.DEBUG:
            print(f"[{session.ucid}] ⚠️ No conversation to save")
        return

    end_time_utc = datetime.now(timezone.utc)
    duration_sec = int((end_time_utc - session.start_time).total_seconds()) if session.start_time else 0
    # Convert to IST for all payload timestamps (payloads should always use IST)
    end_time = end_time_utc.astimezone(IST)
    start_time_ist = session.start_time.astimezone(IST) if session.start_time else end_time

    print(f"[{_ist_str()}] [{session.ucid}] 💾 Saving call data ({len(session.conversation)} entries, {duration_sec}s)")

    try:
        # Initialize storage and clients
        storage = AgentDataStorage(session.agent, cfg)
        admin_client = AdminClient(cfg)

        # Fetch agent config for webhook endpoints
        agent_config = admin_client.fetch_agent_config(session.agent)
        
        # Determine if this is a RxOne agent
        rxone_agents = ["giva", "gsdm", "rova", "artemis", "artemis-demo"]
        is_rxone_agent = session.agent.lower() in rxone_agents
        
        # Use appropriate payload builder
        if is_rxone_agent and agent_config:
            rxone_user_id = agent_config.get("rxoneUserId")
            rxone_agent_id = agent_config.get("rxoneAgentId")
            if rxone_user_id and rxone_agent_id:
                # Use RxOnePayloadBuilder for RxOne agents
                # Normalize phone number to 91 format before passing to payload builder
                normalized_phone = _normalize_phone_to_91(session.customer_number) if session.customer_number else ""
                # For artemis and artemis-demo, hos_id should be blank
                hos_id_value = "" if session.agent in ["artemis", "artemis-demo"] else (session.store_code or "")
                payload_builder = RxOnePayloadBuilder(
                    user_id=rxone_user_id,
                    agent_id=rxone_agent_id,
                    call_id=session.ucid,
                    phone=normalized_phone or "",
                    hos_id=hos_id_value,
                )
                ucid_short = session.ucid[-8:] if len(session.ucid) > 8 else session.ucid
                print(f"[{ucid_short}] 📋 RxOne Config | user_id: {rxone_user_id} | agent_id: {rxone_agent_id}")
            else:
                # Fallback to SI builder if RxOne config missing
                payload_builder = SIPayloadBuilder(
                    agent=session.agent,
                    call_id=session.ucid,
                    customer_number=session.customer_number,
                    store_code=session.store_code,
                )
        else:
            # Use SI builder for non-RxOne agents
            payload_builder = SIPayloadBuilder(
                agent=session.agent,
                call_id=session.ucid,
                customer_number=session.customer_number,
                store_code=session.store_code,
            )
        
        # Log RxOne agent configuration for debugging
        if agent_config:
            rxone_user_id = agent_config.get("rxoneUserId")
            rxone_agent_id = agent_config.get("rxoneAgentId")
            if (rxone_user_id or rxone_agent_id) and not is_rxone_agent:
                ucid_short = session.ucid[-8:] if len(session.ucid) > 8 else session.ucid
                print(f"[{ucid_short}] 📋 RxOne Config | user_id: {rxone_user_id} | agent_id: {rxone_agent_id}")

        # Save transcript first, then build payload from saved transcript
        transcript_path = storage.save_transcript(
            call_id=session.ucid,
            conversation=session.conversation,
            metadata={
                "agent": session.agent,
                "duration_sec": duration_sec,
                "start_time": start_time_ist.isoformat(),
                "end_time": end_time.isoformat(),
            },
        )
        if not transcript_path:
            print(f"[{session.ucid}] ⚠️ Transcript save failed (file storage), continuing with in-memory data")
            # Use in-memory conversation data instead of saved file
            transcript_conversation = session.conversation
            transcript_metadata = {
                "agent": session.agent,
                "duration_sec": duration_sec,
                "start_time": start_time_ist.isoformat(),
                "end_time": end_time.isoformat(),
            }
        else:
            transcript_data = storage.load_transcript(transcript_path)
            if not transcript_data:
                print(f"[{session.ucid}] ⚠️ Transcript load failed, using in-memory data")
                transcript_conversation = session.conversation
                transcript_metadata = {
                    "agent": session.agent,
                    "duration_sec": duration_sec,
                    "start_time": start_time_ist.isoformat(),
                    "end_time": end_time.isoformat(),
                }
            else:
                transcript_conversation = transcript_data.get("conversation") or []
                transcript_metadata = transcript_data.get("metadata") or {}
        transcript_start = _parse_iso_datetime(transcript_metadata.get("start_time"))
        transcript_end = _parse_iso_datetime(transcript_metadata.get("end_time"))
        transcript_duration = transcript_metadata.get("duration_sec") or duration_sec

        # Use Gemini 2.0 Flash for intelligent data extraction (no regex)
        cfg_instance = Config()
        if cfg_instance.GEMINI_API_KEY:
            print(f"[{session.ucid}] 🤖 Using Gemini 2.0 Flash for intelligent extraction...")
            extractor = GeminiExtractor(
                api_key=cfg_instance.GEMINI_API_KEY,
                model=cfg_instance.GEMINI_EXTRACT_MODEL,
            )
            gemini_extracted = await extractor.extract_data(
                conversation=transcript_conversation,
                agent_context=f"Agent: {session.agent}, Customer type: automotive",
            )
            response_data = build_response_data_from_extraction(
                gemini_extracted, transcript_conversation
            )
            extracted_data = build_extracted_map(response_data)
            print(f"[{session.ucid}] ✅ Gemini extraction complete: {gemini_extracted.get('extraction_notes', 'OK')}")
        else:
            # Fallback to regex extraction if no API key (not recommended)
            print(f"[{session.ucid}] ⚠️ No GEMINI_API_KEY, falling back to regex extraction")
            response_data = payload_builder.extract_response_data(transcript_conversation)
            extracted_data = payload_builder.build_extracted_map(response_data)

        completion_status = payload_builder.determine_completion_status(response_data)

        transcript_text = "\n".join(
            f"[{entry.get('timestamp')}] {entry.get('speaker', '').upper()}: {entry.get('text', '')}"
            for entry in transcript_conversation
        )
        user_messages = sum(
            1 for entry in transcript_conversation if entry.get("speaker") == "customer"
        )
        assistant_messages = sum(
            1 for entry in transcript_conversation if entry.get("speaker") == "agent"
        )
        analytics = {
            "total_exchanges": len(transcript_conversation),
            "user_messages": user_messages,
            "assistant_messages": assistant_messages,
        }

        # Build template context for rendering payloads
        customer_name = payload_builder.customer_name
        # COMMENTED OUT: Using RxOne payload and Exotel, not SI/Waybeo
        # si_template = None
        # waybeo_template = None
        si_template = None
        waybeo_template = None
        
        if agent_config:
            # COMMENTED OUT: Using RxOne payload and Exotel, not SI/Waybeo
            # si_template = agent_config.get("siPayloadTemplate")
            # waybeo_template = agent_config.get("waybeoPayloadTemplate")
            customer_name = agent_config.get("siCustomerName") or customer_name

        # Detect language from conversation (check if mostly Hindi or English)
        detected_language = "hindi"  # default
        english_count = 0
        hindi_markers = ["ji", "haan", "nahi", "aap", "hai", "mein", "kya", "naam"]
        for entry in transcript_conversation:
            text_lower = (entry.get("text") or "").lower()
            # Count entries with common English words and no Hindi markers
            if any(w in text_lower for w in ["yes", "no", "please", "thank", "want", "interested"]):
                if not any(w in text_lower for w in hindi_markers):
                    english_count += 1
        if english_count > len(transcript_conversation) * 0.3:
            detected_language = "english"

        # Build template context with all available data
        # Ensure all timestamps are in IST for payload consistency
        ctx_start = transcript_start or start_time_ist
        ctx_end = transcript_end or end_time
        # If parsed datetimes are naive (no tz info), assume IST; if UTC, convert
        if ctx_start and ctx_start.tzinfo is None:
            ctx_start = ctx_start.replace(tzinfo=IST)
        elif ctx_start and ctx_start.tzinfo == timezone.utc:
            ctx_start = ctx_start.astimezone(IST)
        if ctx_end and ctx_end.tzinfo is None:
            ctx_end = ctx_end.replace(tzinfo=IST)
        elif ctx_end and ctx_end.tzinfo == timezone.utc:
            ctx_end = ctx_end.astimezone(IST)

        # Build extracted data with attempts/attempts_details/remarks for template rendering
        # Extract from response_data for each field
        def get_field_data(key_value: str):
            """Extract attempts, attempts_details, remarks for a given key_value from response_data."""
            item = next((r for r in response_data if r.get("key_value") == key_value), None)
            if item:
                return {
                    f"{key_value}_attempts": item.get("attempts", 0),
                    f"{key_value}_attempts_details": item.get("attempts_details", []),
                    f"{key_value}_remarks": item.get("remarks", "not_captured"),
                }
            return {
                f"{key_value}_attempts": 0,
                f"{key_value}_attempts_details": [],
                f"{key_value}_remarks": "not_captured",
            }
        
        # Merge all extracted field data
        extracted_with_metadata = {**extracted_data}
        for key in ["name", "model", "email", "test_drive"]:
            extracted_with_metadata.update(get_field_data(key))
        
        template_context = {
            "call_id": session.ucid,
            "agent_slug": session.agent,
            "agent_name": agent_config.get("name") if agent_config else session.agent,
            "customer_name": customer_name,
            "store_code": session.store_code or "",
            "customer_number": session.customer_number or "",
            "vmn": session.vmn or "",  # Virtual Mobile Number (Kia number dialed)
            "start_time": ctx_start.strftime("%Y-%m-%d %H:%M:%S") if ctx_start else "",
            "end_time": ctx_end.strftime("%Y-%m-%d %H:%M:%S") if ctx_end else "",
            "duration_sec": transcript_duration,
            "completion_status": completion_status,
            "detected_language": detected_language,
            "transfer_status": session.user_wants_transfer if session.user_wants_transfer is not None else False,
            "transfer_reason": "User decided" if not session.user_wants_transfer else "User requested",
            "response_data": response_data,
            "transcript": transcript_conversation,
            "transcript_text": transcript_text,
            "extracted": extracted_with_metadata,  # Now includes attempts/attempts_details/remarks
            "analytics": analytics,
        }

        # Build payload - use RxOnePayloadBuilder for RxOne agents, SI builder for others
        if is_rxone_agent and isinstance(payload_builder, RxOnePayloadBuilder):
            # Build RxOne payload format
            transcript_segments = [
                {"text": entry.get("text", ""), "speaker": entry.get("speaker", "")}
                for entry in transcript_conversation
            ]
            rxone_payload = payload_builder.build_payload(
                transcript_segments=transcript_segments,
                summary="",
                call_start_time=ctx_start,
                call_end_time=ctx_end,
                captured_booking=session.captured_booking,
                language="hi-IN" if detected_language == "hindi" else "en-IN",
                raw_data={"start_event": session.waybeo_headers.get("start_event") if session.waybeo_headers else None} if session.waybeo_headers else None,
            )
            si_webhook_payload = rxone_payload
            # Save RxOne payload to local file
            storage.save_si_payload(session.ucid, si_webhook_payload)
        else:
            # COMMENTED OUT: Using RxOne payload and Exotel, not SI/Waybeo
            # Build SI payload - use template if available, otherwise use hardcoded builder
            # if si_template:
            #     rendered_si = render_payload_template(si_template, template_context)
            #     if rendered_si.missing_placeholders:
            #         print(
            #             f"[{session.ucid}] ⚠️ SI template missing values for: "
            #             f"{', '.join(rendered_si.missing_placeholders)}"
            #         )
            #     si_payload = rendered_si.payload
            # else:
            #     # Fallback to hardcoded payload builder (always IST)
            #     si_payload = payload_builder.build_payload(
            #         conversation=transcript_conversation,
            #         start_time=ctx_start,
            #         end_time=ctx_end,
            #         duration_sec=transcript_duration,
            #     )
            #
            # # The CLEAN SI payload (exactly as rendered from template) - this is what gets sent to SI webhook
            # # Do NOT inject extra fields like agent_slug here - that would alter the user's template
            # si_webhook_payload = dict(si_payload) if isinstance(si_payload, dict) else si_payload
            #
            # # Save clean SI payload to local file
            # storage.save_si_payload(session.ucid, si_webhook_payload)
            
            # Fallback: Use basic payload structure for non-RxOne agents (if needed)
            si_webhook_payload = {}

        # Deliver to external webhooks if configured (before Admin UI push to capture responses)
        ucid_short = session.ucid[-8:] if len(session.ucid) > 8 else session.ucid
        agent_name = session.agent.upper()
        
        if agent_config:
            # RxOne webhook: Use single endpoint/auth for all RxOne agents (giva, gsdm, rova, artemis, artemis-demo)
            # Only agent_id and user_id change per agent
            rxone_agents = ["giva", "gsdm", "rova", "artemis", "artemis-demo"]
            is_rxone_agent = session.agent.lower() in rxone_agents
            
            if is_rxone_agent:
                # For RxOne agents: Use endpoint/auth from any RxOne agent config (they're all the same)
                # Try current agent first, then fallback to any configured RxOne agent
                rxone_endpoint = agent_config.get("siEndpointUrl")
                rxone_auth = agent_config.get("siAuthHeader")
                
                # If not configured for this agent, try fetching from another RxOne agent
                if not rxone_endpoint:
                    for fallback_agent in rxone_agents:
                        if fallback_agent != session.agent.lower():
                            fallback_config = admin_client.fetch_agent_config(fallback_agent)
                            if fallback_config:
                                rxone_endpoint = fallback_config.get("siEndpointUrl")
                                rxone_auth = fallback_config.get("siAuthHeader")
                                if rxone_endpoint:
                                    break
                
                if rxone_endpoint:
                    rxone_user_id = agent_config.get("rxoneUserId")
                    rxone_agent_id = agent_config.get("rxoneAgentId")
                    
                    # For RxOne agents, payload is already built with RxOnePayloadBuilder
                    # For non-RxOne agents, use SI payload as-is (shouldn't happen but safe fallback)
                    rxone_payload = si_webhook_payload
                    
                    print(f"[{ucid_short}] 📤 Delivering to RxOne webhook: {rxone_endpoint[:50]}...")
                    print(f"[{ucid_short}] 📦 RxOne Payload Structure:")
                    print(f"[{ucid_short}]    user_id: {rxone_payload.get('user_id')}")
                    print(f"[{ucid_short}]    agent_id: {rxone_payload.get('agent_id')}")
                    print(f"[{ucid_short}]    call_sid: {rxone_payload.get('call_sid')}")
                    print(f"[{ucid_short}]    caller_name: {rxone_payload.get('caller_name')}")
                    phone_in_payload = rxone_payload.get('phone', '')
                    print(f"[{ucid_short}]    phone: {phone_in_payload} {'✅' if phone_in_payload and phone_in_payload.startswith('91') else '⚠️ (not in 91 format)' if phone_in_payload else '❌ (missing)'}")
                    
                    si_result = await admin_client.push_to_si_webhook(
                        payload=rxone_payload,
                        endpoint_url=rxone_endpoint,
                        auth_header=rxone_auth,
                        call_id=session.ucid,
                        webhook_name="RxOne",
                    )
                    session.si_webhook_response = si_result
                    
                    # Log RxOne payload success/failure with agent name
                    if si_result.get("success"):
                        print(f"[{ucid_short}] ✅ RxOne payload sent successfully for {agent_name}")
                    else:
                        status_code = si_result.get("status_code", 0)
                        print(f"[{ucid_short}] ❌ RxOne payload failed for {agent_name} (HTTP {status_code})")
                else:
                    print(f"[{ucid_short}] ⚠️ RxOne webhook NOT configured (endpoint missing) - payload saved to file only")
            else:
                # COMMENTED OUT: Using RxOne payload and Exotel, not SI/Waybeo
                # Non-RxOne agents: Use agent-specific SI webhook config
                # si_endpoint = agent_config.get("siEndpointUrl")
                # si_auth = agent_config.get("siAuthHeader")
                # if si_endpoint:
                #     print(f"[{ucid_short}] 📤 Delivering to SI webhook: {si_endpoint[:50]}...")
                #     si_result = await admin_client.push_to_si_webhook(
                #         payload=si_webhook_payload,
                #         endpoint_url=si_endpoint,
                #         auth_header=si_auth,
                #         call_id=session.ucid,
                #     )
                #     session.si_webhook_response = si_result
                # else:
                #     print(f"[{ucid_short}] ⚠️ SI webhook endpoint not configured - payload saved to file only")
                pass

            # COMMENTED OUT: Using RxOne payload and Exotel, not SI/Waybeo
            # Waybeo webhook
            # waybeo_endpoint = agent_config.get("waybeoEndpointUrl")
            # waybeo_auth = agent_config.get("waybeoAuthHeader")
            # if waybeo_endpoint:
            #     if waybeo_template:
            #         rendered_waybeo = render_payload_template(
            #             waybeo_template, template_context
            #         )
            #         if rendered_waybeo.missing_placeholders:
            #             print(
            #                 f"[{session.ucid}] ⚠️ Waybeo template missing values for: "
            #                 f"{', '.join(rendered_waybeo.missing_placeholders)}"
            #             )
            #         waybeo_payload = rendered_waybeo.payload
            #     else:
            #         # Build Waybeo payload (simpler format)
            #         waybeo_payload = {
            #             "ucid": session.ucid,
            #             "call_status": si_payload.get("completion_status", "incomplete"),
            #             "call_start_time": si_payload.get("start_time", ""),
            #             "call_end_time": si_payload.get("end_time", ""),
            #             "call_duration": duration_sec,
            #             "caller_number": session.customer_number or "",
            #             "agent_id": session.agent,
            #             "store_code": session.store_code or "",
            #         }
            #     
            #     # Store waybeo_payload in session for Admin UI (v0.6+)
            #     session.waybeo_payload = waybeo_payload
            #     
            #     print(f"[{session.ucid}] 📤 Delivering to Waybeo webhook: {waybeo_endpoint[:50]}...")
            #     waybeo_result = await admin_client.push_to_waybeo_webhook(
            #         payload=waybeo_payload,
            #         endpoint_url=waybeo_endpoint,
            #         auth_header=waybeo_auth,
            #         call_id=session.ucid,
            #     )
            #     session.waybeo_webhook_response = waybeo_result
            session.waybeo_payload = None  # Set to None since we're not using Waybeo

        # Generate summary and sentiment using Gemini 2.0 Flash
        summary_data = {"summary": None, "sentiment": None, "sentimentScore": None}
        if cfg_instance.GEMINI_API_KEY and transcript_conversation:
            try:
                print(f"[{session.ucid}] 📝 Generating call summary & sentiment...")
                summary_data = await extractor.generate_summary_and_sentiment(
                    conversation=transcript_conversation,
                )
                if summary_data.get("summary"):
                    print(f"[{session.ucid}] ✅ Summary generated - sentiment: {summary_data.get('sentiment')}")
                else:
                    print(f"[{session.ucid}] ⚠️ Summary generation returned empty")
            except Exception as e:
                print(f"[{session.ucid}] ⚠️ Summary generation error: {e}")

        # Build Admin UI payload with extra tracking fields
        admin_payload = dict(si_webhook_payload) if isinstance(si_webhook_payload, dict) else {}
        # IMPORTANT: Inject agent_slug for Admin UI VoiceAgent lookup
        # This is ONLY for internal tracking - not included in RxOne webhook payload
        admin_payload["agent_slug"] = session.agent
        # COMMENTED OUT: Using RxOne payload and Exotel, not SI/Waybeo
        # admin_payload["waybeo_payload"] = session.waybeo_payload
        admin_payload["waybeo_payload"] = None  # Set to None since we're not using Waybeo
        admin_payload["call_control_event"] = session.call_control_event
        # Store webhook responses for Admin UI display
        admin_payload["si_webhook_response"] = session.si_webhook_response
        admin_payload["waybeo_webhook_response"] = session.waybeo_webhook_response
        # Include Waybeo headers received at call start (for Admin UI display)
        admin_payload["waybeo_headers"] = session.waybeo_headers
        # Include transcript for Admin UI storage and display
        admin_payload["transcript"] = transcript_conversation
        # Include pre-generated summary and sentiment (avoids needing API key in admin-ui)
        admin_payload["summary"] = summary_data.get("summary")
        admin_payload["sentiment"] = summary_data.get("sentiment")
        admin_payload["sentimentScore"] = summary_data.get("sentimentScore")

        # Push to Admin UI database
        push_success = await admin_client.push_call_data(admin_payload, session.ucid)
        if push_success:
            ucid_short = session.ucid[-8:] if len(session.ucid) > 8 else session.ucid
            print(f"[{ucid_short}] ✅ CALL PUSHED TO ADMIN UI SUCCESSFULLY")
        else:
            ucid_short = session.ucid[-8:] if len(session.ucid) > 8 else session.ucid
            print(f"[{ucid_short}] ❌ CALL NOT PUSHED TO ADMIN UI - Check logs above for error")

    except Exception as e:
        print(f"[{session.ucid}] ❌ Error saving call data: {e}")


def _create_admin_app() -> aiohttp.web.Application:
    """Create aiohttp app for admin endpoints (cache clear/status)."""

    async def cache_clear(request: aiohttp.web.Request) -> aiohttp.web.Response:
        try:
            body = await request.json() if request.body_exists else {}
            agent = body.get("agent")
            if agent is not None and not isinstance(agent, str):
                agent = None
            result = clear_agent_cache(agent)
            return aiohttp.web.json_response(result)
        except Exception as e:
            return aiohttp.web.json_response(
                {"status": "error", "error": str(e)}, status=500
            )

    async def cache_status(_request: aiohttp.web.Request) -> aiohttp.web.Response:
        cached = list(_agent_config_cache.keys())
        return aiohttp.web.json_response(
            {"cached_agents": cached, "count": len(cached)}
        )

    app = aiohttp.web.Application()
    app.router.add_post("/cache/clear", cache_clear)
    app.router.add_get("/cache/status", cache_status)
    return app


async def main() -> None:
    cfg = Config()
    Config.validate(cfg)
    cfg.print_config()

    # Start admin HTTP server for cache clear/status (Admin UI calls this after save)
    admin_app = _create_admin_app()
    runner = aiohttp.web.AppRunner(admin_app)
    await runner.setup()
    admin_site = aiohttp.web.TCPSite(runner, cfg.HOST, cfg.ADMIN_PORT)
    await admin_site.start()
    print(f"✅ Telephony admin HTTP on http://{cfg.HOST}:{cfg.ADMIN_PORT} (cache/clear, cache/status)")

    # websockets.serve passes (websocket, path) for the legacy API; handler accepts both.
    async with websockets.serve(handle_client, cfg.HOST, cfg.PORT):
        print(f"✅ Telephony WS listening on ws://{cfg.HOST}:{cfg.PORT}{cfg.WS_PATH}")
        await asyncio.Future()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Telephony service stopped")


