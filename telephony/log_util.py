"""
Log print format aligned with va2withUI telephony.

- IST timestamp for key events (optional prefix)
- [ucid] / [call_id] / [telephony] prefix for scope
- Emoji indicators: 📄 📤 📞 ✅ ❌ ⚠️ 🔄 🧠 💡 🏪
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta

# IST (UTC+5:30) for log timestamps
IST = timezone(timedelta(hours=5, minutes=30))


def ist_str() -> str:
    """Get IST timestamp string for logs (e.g. '2026-02-14 10:30:00 IST')."""
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def log_telephony(msg: str, use_ist: bool = False) -> None:
    """Print telephony-scoped message. Optionally prefix with IST timestamp."""
    prefix = f"{ist_str()} " if use_ist else ""
    print(f"{prefix}[telephony] {msg}")


def log_call(call_id: str, msg: str, use_ist: bool = False) -> None:
    """Print call-scoped message. Optionally prefix with IST timestamp."""
    prefix = f"{ist_str()} " if use_ist else ""
    print(f"{prefix}[{call_id}] {msg}")


def log_conversation(
    call_id: str,
    conversation: list,
    *,
    consolidated: bool = True,
    use_ist: bool = False,
) -> None:
    """
    Print conversation to log (turns with speaker and text).
    conversation: list of dicts with 'speaker' and 'text' (and optionally 'timestamp').
    Use from main.py e.g. when Gemini reader exits, before save, or when "no conversation":
      log_conversation(session.ucid, session.conversation, consolidated=False)
    """
    if not conversation:
        log_call(call_id, "  (no conversation)", use_ist=use_ist)
        return
    prefix = f"{ist_str()} " if use_ist else ""
    for i, turn in enumerate(conversation, 1):
        speaker = (turn.get("speaker") or "").upper()
        text = (turn.get("text") or "").strip()
        if text:
            print(f"{prefix}[{call_id}]   [{i}] {speaker}: {text}")
