"""
Telephony service configuration from environment.
Load from .env if present (e.g. python-dotenv).
"""
from __future__ import annotations

import os
from pathlib import Path

# Optional: load .env from telephony directory
try:
    from dotenv import load_dotenv
    _telephony_dir = Path(__file__).resolve().parent
    load_dotenv(_telephony_dir / ".env")
except ImportError:
    pass


def _env_bool(name: str, default: bool) -> bool:
    v = os.getenv(name)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "y", "on")


def get_agent_dir(agent: str) -> str:
    """Return directory name for agent data (e.g. gsdm -> gsdm)."""
    return (agent or "default").lower().strip()


class Config:
    """Configuration from env (see .env.example)."""
    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", "8081"))
    WS_PATH = os.getenv("WS_PATH", "/ws")

    GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID", "")
    GEMINI_LOCATION = os.getenv("GEMINI_LOCATION", "us-central1")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash-exp")
    GEMINI_VOICE = os.getenv("GEMINI_VOICE", "Aoede")

    @property
    def model_uri(self) -> str:
        return (
            f"projects/{self.GCP_PROJECT_ID}/locations/{self.GEMINI_LOCATION}"
            f"/publishers/google/models/{self.GEMINI_MODEL}"
        )

    @property
    def service_url(self) -> str:
        return (
            f"wss://{self.GEMINI_LOCATION}-aiplatform.googleapis.com/ws/"
            "google.cloud.aiplatform.v1beta1.LlmBidiService/BidiGenerateContent"
        )

    DATA_BASE_DIR = os.getenv("DATA_BASE_DIR", str(Path(__file__).resolve().parent.parent / "data"))
    ENABLE_DATA_STORAGE = _env_bool("ENABLE_DATA_STORAGE", True)

    ADMIN_API_BASE = os.getenv("ADMIN_API_BASE", "http://127.0.0.1:3100")
    ENABLE_ADMIN_PUSH = _env_bool("ENABLE_ADMIN_PUSH", True)

    DEBUG = _env_bool("DEBUG", False)
    LOG_TRANSCRIPTS = _env_bool("LOG_TRANSCRIPTS", True)
