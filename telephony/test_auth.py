
import asyncio
import os
import google.auth
from google.auth.transport.requests import Request
from dotenv import load_dotenv

load_dotenv()

def test_auth():
    print("Testing GCP Authentication...")
    try:
        creds, project = google.auth.default(
            scopes=[
                "https://www.googleapis.com/auth/cloud-platform",
                "https://www.googleapis.com/auth/generative-language",
            ]
        )
        print(f"Project: {project}")
        print(f"Service Account: {creds.service_account_email if hasattr(creds, 'service_account_email') else 'Unknown'}")
        
        if not creds.valid:
            print("Refreshing credentials...")
            creds.refresh(Request())
        
        print(f"Token (First 10 chars): {creds.token[:10]}...")
        print("✅ Authentication successful!")
        return creds.token
    except Exception as e:
        print(f"❌ Authentication failed: {e}")
        return None

if __name__ == "__main__":
    test_auth()
