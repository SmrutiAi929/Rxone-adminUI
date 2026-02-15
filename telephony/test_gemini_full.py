
import asyncio
import json
import os
import ssl
import certifi
import google.auth
from google.auth.transport.requests import Request
import websockets
from dotenv import load_dotenv

load_dotenv()

async def test_gemini_connection():
    print("🚀 Starting Gemini Connection Test...")
    
    # 1. Auth
    try:
        creds, project = google.auth.default(
            scopes=[
                "https://www.googleapis.com/auth/cloud-platform",
                "https://www.googleapis.com/auth/generative-language",
            ]
        )
        if not creds.valid:
            creds.refresh(Request())
        token = creds.token
        print(f"✅ Auth successful for project: {project}")
    except Exception as e:
        print(f"❌ Auth failed: {e}")
        return

    # 2. Config
    GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID", project)
    LOCATION = os.getenv("GEMINI_LOCATION", "us-central1")
    MODEL = os.getenv("GEMINI_MODEL", "gemini-live-2.5-flash-native-audio")
    
    model_uri = f"projects/{GCP_PROJECT_ID}/locations/{LOCATION}/publishers/google/models/{MODEL}"
    service_url = f"wss://{LOCATION}-aiplatform.googleapis.com/ws/google.cloud.aiplatform.v1beta1.LlmBidiService/BidiGenerateContent"
    
    print(f"🔗 Connecting to: {service_url}")
    print(f"🤖 Model URI: {model_uri}")

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
    }
    ssl_context = ssl.create_default_context(cafile=certifi.where())

    try:
        async with websockets.connect(service_url, additional_headers=headers, ssl=ssl_context) as ws:
            print("✅ WebSocket connected!")
            
            # Send setup
            setup_msg = {
                "setup": {
                    "model": model_uri,
                    "generation_config": {
                        "response_modalities": ["AUDIO"],
                    }
                }
            }
            await ws.send(json.dumps(setup_msg))
            print("📤 Setup message sent, waiting for response...")
            
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=10.0)
                resp = json.loads(raw)
                if resp.get("setupComplete"):
                    print("🏁 SUCCESS: Gemini setupComplete received!")
                else:
                    print(f"⚠️ Unexpected response: {resp}")
            except asyncio.TimeoutError:
                print("❌ ERROR: Timed out waiting for setupComplete")
            except Exception as e:
                print(f"❌ ERROR receiving response: {e}")
                
    except Exception as e:
        print(f"❌ WebSocket connection failed: {e}")

if __name__ == "__main__":
    asyncio.run(test_gemini_connection())
