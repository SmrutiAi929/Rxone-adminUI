"""
Agent-aware data storage for VoiceAgent telephony.

Saves transcripts and payloads to agent-specific directories:
- /data/<agent>/transcripts/  - conversation transcripts
- /data/<agent>/rxone/        - RxOne (SI) webhook payloads
- /data/<agent>/exotel/       - Exotel callback payloads
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import Config, get_agent_dir
from log_util import log_call, log_conversation, log_telephony


def consolidate_transcript(conversation: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Consolidate word-by-word transcription into complete turns.
    
    Gemini Live sends transcriptions word-by-word. This function combines
    consecutive entries from the same speaker into single turn entries.
    
    Example:
        Input:  [{speaker: "agent", text: "Hello"}, {speaker: "agent", text: " there"}]
        Output: [{speaker: "agent", text: "Hello there", ...}]
    """
    if not conversation:
        return []
    
    consolidated = []
    current_turn = None
    
    for entry in conversation:
        speaker = entry.get("speaker", "")
        text = entry.get("text", "")
        timestamp = entry.get("timestamp", "")
        
        if not text.strip():
            continue
        
        if current_turn is None:
            # Start new turn
            current_turn = {
                "speaker": speaker,
                "text": text,
                "timestamp": timestamp,
                "end_timestamp": timestamp,
            }
        elif current_turn["speaker"] == speaker:
            # Same speaker - append to current turn
            current_turn["text"] += text
            current_turn["end_timestamp"] = timestamp
        else:
            # Speaker changed - save current turn and start new one
            # Clean up the text
            current_turn["text"] = current_turn["text"].strip()
            if current_turn["text"]:
                consolidated.append(current_turn)
            
            current_turn = {
                "speaker": speaker,
                "text": text,
                "timestamp": timestamp,
                "end_timestamp": timestamp,
            }
    
    # Don't forget the last turn
    if current_turn and current_turn["text"].strip():
        current_turn["text"] = current_turn["text"].strip()
        consolidated.append(current_turn)
    
    return consolidated


class AgentDataStorage:
    """Handles file-based data storage for a specific agent."""

    def __init__(self, agent: str, cfg: Optional[Config] = None):
        self.agent = agent.lower()
        self.cfg = cfg or Config()
        self.agent_dir = get_agent_dir(self.agent)
        self.base_path = Path(self.cfg.DATA_BASE_DIR) / self.agent_dir

        # Subdirectories
        self.transcripts_dir = self.base_path / "transcripts"
        self.rxone_dir = self.base_path / "rxone"
        self.exotel_dir = self.base_path / "exotel"

    def ensure_directories(self) -> None:
        """Create all required directories if they don't exist."""
        for dir_path in [self.transcripts_dir, self.rxone_dir, self.exotel_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)

    def _generate_filename(self, call_id: str, suffix: str) -> str:
        """Generate a timestamped filename."""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        return f"call_{call_id}_{timestamp}_{suffix}.json"

    def save_transcript(
        self,
        call_id: str,
        conversation: List[Dict[str, Any]],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """
        Save conversation transcript to agent's transcripts directory.
        
        Automatically consolidates word-by-word transcriptions into
        complete turns before saving.

        Args:
            call_id: Unique call identifier (UCID)
            conversation: List of {timestamp, speaker, text} entries
            metadata: Optional additional metadata

        Returns:
            Saved filepath or None on error
        """
        if not self.cfg.ENABLE_DATA_STORAGE:
            return None

        try:
            self.ensure_directories()
            filename = self._generate_filename(call_id, "transcript")
            filepath = self.transcripts_dir / filename

            # Consolidate word-by-word entries into complete turns
            consolidated = consolidate_transcript(conversation)

            transcript_data = {
                "call_id": call_id,
                "agent": self.agent,
                "saved_at": datetime.utcnow().isoformat() + "Z",
                "conversation": consolidated,
                "conversation_count": len(consolidated),
                "raw_entry_count": len(conversation),
                "metadata": metadata or {},
            }

            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(transcript_data, f, indent=2, ensure_ascii=False)

            log_call(call_id, f"📄 Transcript saved: {filepath} ({len(consolidated)} turns from {len(conversation)} entries)")

            # Print conversation to log when LOG_TRANSCRIPTS is enabled (default: true)
            if os.getenv("LOG_TRANSCRIPTS", "true").strip().lower() in ("1", "true", "yes"):
                log_call(call_id, "--- CONVERSATION ---")
                log_conversation(call_id, consolidated, consolidated=True)

            return str(filepath)

        except Exception as e:
            log_call(call_id, f"❌ Failed to save transcript: {e}")
            return None

    def load_transcript(self, filepath: str) -> Optional[Dict[str, Any]]:
        """Load a saved transcript JSON file."""
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            log_telephony(f"❌ Failed to load transcript: {e}")
            return None

    def save_si_payload(
        self,
        call_id: str,
        payload: Dict[str, Any],
    ) -> Optional[str]:
        """
        Save SI (RxOne) webhook payload to rxone/ directory.

        Args:
            call_id: Unique call identifier
            payload: SI webhook format payload

        Returns:
            Saved filename or None on error
        """
        if not self.cfg.ENABLE_DATA_STORAGE:
            return None

        try:
            self.ensure_directories()
            filename = self._generate_filename(call_id, "rxone")
            filepath = self.rxone_dir / filename

            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)

            log_call(call_id, f"📤 RxOne payload saved: {filepath}")
            return filename

        except Exception as e:
            log_call(call_id, f"❌ Failed to save RxOne payload: {e}")
            return None

    def save_waybeo_payload(
        self,
        call_id: str,
        payload: Dict[str, Any],
    ) -> Optional[str]:
        """
        Save Exotel callback payload to exotel/ directory (for debugging).

        Args:
            call_id: Unique call identifier
            payload: Exotel/Waybeo callback data

        Returns:
            Saved filename or None on error
        """
        if not self.cfg.ENABLE_DATA_STORAGE:
            return None

        try:
            self.ensure_directories()
            filename = self._generate_filename(call_id, "exotel")
            filepath = self.exotel_dir / filename

            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)

            log_call(call_id, f"📞 Exotel payload saved: {filepath}")
            return filename

        except Exception as e:
            log_call(call_id, f"❌ Failed to save Exotel payload: {e}")
            return None
