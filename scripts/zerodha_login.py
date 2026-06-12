# ============================================================
# TRADEQUANT — ZERODHA LOGIN SCRIPT
# Run every morning before market opens
# ============================================================
import os, sys, webbrowser
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import *

def login():
    if ZERODHA_API_KEY == "your_api_key_here":
        print("❌ API key not set in config/settings.py")
        return
    try:
        from kiteconnect import KiteConnect
        kite = KiteConnect(api_key=ZERODHA_API_KEY)
        login_url = kite.login_url()
        print(f"\n🔗 Opening Zerodha login: {login_url}\n")
        webbrowser.open(login_url)
        print("After login, copy the 'request_token' from the URL and paste below.")
        request_token = input("Request token: ").strip()
        data = kite.generate_session(request_token, api_secret=ZERODHA_API_SECRET)
        access_token = data['access_token']
        token_file = os.path.join(BASE_DIR, ".access_token")
        with open(token_file, 'w') as f:
            f.write(access_token)
        print(f"\n✅ Logged in! Token saved.")
        profile = kite.profile()
        print(f"Welcome, {profile['user_name']} ({profile['user_id']})")
    except Exception as e:
        print(f"❌ Login failed: {e}")

if __name__ == "__main__":
    login()
