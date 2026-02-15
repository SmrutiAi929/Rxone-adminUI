import asyncio
import json
import os
import sys
from unittest.mock import MagicMock

# Add current directory to path so we can import from local files
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from gemini_live import GeminiLiveSession, GeminiSessionConfig
from config import Config

async def test_connection():
    # Load configuration
    cfg = Config()
    
    # Simple setup instructions for a test
    system_instructions = "You are a test assistant. Say 'Connection verified' if you receive this."
    
    gemini_cfg = GeminiSessionConfig(
        service_url=(
            "wss://us-central1-aiplatform.googleapis.com/ws/"
            "google.cloud.aiplatform.v1beta1.LlmBidiService/BidiGenerateContent"
        ),
        model_uri=cfg.model_uri,
        voice=cfg.GEMINI_VOICE,
        system_instructions=system_instructions,
        temperature=0.5,
    )

    print(f"--- Configuration ---")
    print(f"Project ID: {cfg.GCP_PROJECT_ID}")
    print(f"Model URI: {cfg.model_uri}")
    print(f"Service URL: {gemini_cfg.service_url}")
    print("----------------------")

    session = GeminiLiveSession(gemini_cfg)
    
    print("\nAttempting to connect to Gemini Live...")
    try:
        # We need to monkey-patch print if we want to capture the setupComplete message
        # but GeminiLiveSession already prints it.
        await session.connect()
        
        # If it reached here without exception, it means the handshake was attempted.
        # But we need to check if the connection is actually open and didn't fail with 1008.
        
        if session._ws and not session._ws.closed:
            print("\n✅ WebSocket connection remains OPEN.")
            print("This indicates that the authentication scopes were ACCEPTED by Google.")
        else:
            print("\n❌ WebSocket connection is CLOSED.")
            
        await session.close()
        
    except Exception as e:
        print(f"\n❌ Connection failed with error: {e}")

if __name__ == "__main__":
    asyncio.run(test_connection())
