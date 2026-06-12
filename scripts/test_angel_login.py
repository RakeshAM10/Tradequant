# ============================================================
# TRADEQUANT — ANGEL ONE LOGIN TEST SCRIPT
# Verification script for Angel One credentials
# ============================================================
import os
import sys

# Ensure project root is in path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import (
    ANGEL_ONE_API_KEY, ANGEL_ONE_CLIENT_CODE,
    ANGEL_ONE_PASSWORD, ANGEL_ONE_TOTP_KEY
)
from SmartApi import SmartConnect
import pyotp

def test_login():
    print("="*60)
    print("TRADEQUANT — TESTING ANGEL ONE LOGIN")
    print("="*60)
    print(f"API Key:     {ANGEL_ONE_API_KEY}")
    print(f"Client Code: {ANGEL_ONE_CLIENT_CODE}")
    print(f"Password:    {ANGEL_ONE_PASSWORD}")
    print(f"TOTP Key:    {ANGEL_ONE_TOTP_KEY}")
    print("-"*60)
    
    if ANGEL_ONE_API_KEY in ("your_angel_api_key", "", None):
        print("❌ ANGEL_ONE_API_KEY is not set correctly in .env!")
        return

    try:
        print("Initializing SmartConnect...")
        smart_api = SmartConnect(api_key=ANGEL_ONE_API_KEY)
        
        print("Generating TOTP code...")
        totp = pyotp.TOTP(ANGEL_ONE_TOTP_KEY).now()
        print(f"Current TOTP: {totp}")
        
        print("Sending generateSession request...")
        data = smart_api.generateSession(
            ANGEL_ONE_CLIENT_CODE,
            ANGEL_ONE_PASSWORD,
            totp,
        )
        
        print(f"Response Status: {data.get('status')}")
        print(f"Response Message: {data.get('message')}")
        
        if data.get("status") is True:
            print("[SUCCESS] Angel One login SUCCESSFUL!")
            jwt_token = data["data"]["jwtToken"]
            profile = smart_api.getProfile(jwt_token)
            print(f"Profile Info: {profile}")
        else:
            print("[FAILED] Angel One login FAILED!")
            print(f"Details: {data}")
    except Exception as e:
        print(f"[ERROR] Exception during login test: {e}")
    print("="*60)

if __name__ == "__main__":
    test_login()
