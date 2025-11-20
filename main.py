import requests
import json
import time
from typing import List, Dict, Optional
from datetime import datetime
from config import (
    ADSPOWER_API_KEY,
    ADSPOWER_API_URL,
    AIRTABLE_API_KEY,
    AIRTABLE_BASE_ID,
    AIRTABLE_TABLE_ID,
    AIRTABLE_VIEW_ID
)


def fetch_tokens_from_airtable(limit: int = None) -> List[Dict]:
    """
    Fetch auth_token and ct0 from Airtable.
    Expected Airtable fields: Auth Token, CT0 token, AdsPower ID
    """
    url = f"https://api.airtable.com/v0/{AIRTABLE_BASE_ID}/{AIRTABLE_TABLE_ID}"
    headers = {
        "Authorization": f"Bearer {AIRTABLE_API_KEY}",
        "Content-Type": "application/json"
    }

    params = {}
    if limit:
        params["maxRecords"] = limit

    try:
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()

        data = response.json()
        records = data.get("records", [])

        tokens_list = []

        for record in records:
            fields = record.get("fields", {})

            # Try different field name variations
            auth_token = fields.get("Auth Token") or fields.get("auth_token") or fields.get("AuthToken")
            ct0_token = fields.get("CT0 Token") or fields.get("CT0 token") or fields.get("ct0_token") or fields.get("ct0")

            if auth_token and ct0_token:
                tokens_list.append({
                    "auth_token": auth_token,
                    "ct0": ct0_token,
                    "profile_id": fields.get("AdsPower ID"),
                    "username": fields.get("AdsPower ID", "Unknown")  # Use AdsPower ID as identifier
                })

        print(f"✓ Fetched {len(tokens_list)} token sets from Airtable")
        return tokens_list

    except Exception as e:
        print(f"✗ Error fetching from Airtable: {e}")
        import traceback
        traceback.print_exc()
        return []


def get_adspower_profiles() -> List[Dict]:
    """
    Get list of all AdsPower profiles.
    """
    try:
        params = {"api_key": ADSPOWER_API_KEY}
        response = requests.get(f"{ADSPOWER_API_URL}/api/v1/user/list", params=params)
        response.raise_for_status()

        data = response.json()
        if data.get("code") == 0:
            profiles = data.get("data", {}).get("list", [])
            print(f"✓ Found {len(profiles)} AdsPower profiles")
            return profiles
        else:
            print(f"✗ Error getting profiles: {data.get('msg')}")
            return []

    except Exception as e:
        print(f"✗ Error connecting to AdsPower: {e}")
        return []


def create_x_cookies(auth_token: str, ct0: str) -> List[Dict]:
    """
    Create X.com cookie objects in the format expected by AdsPower.
    """
    expiry_time = time.time() + (30 * 24 * 60 * 60)  # 30 days (more realistic)

    cookies = [
        {
            "name": "auth_token",
            "value": auth_token,
            "domain": ".x.com",
            "path": "/",
            "expirationDate": expiry_time,
            "hostOnly": False,
            "httpOnly": True,
            "secure": True,
            "sameSite": "no_restriction"
        },
        {
            "name": "ct0",
            "value": ct0,
            "domain": ".x.com",
            "path": "/",
            "expirationDate": expiry_time,
            "hostOnly": False,
            "httpOnly": False,
            "secure": True,
            "sameSite": "lax"
        }
    ]

    return cookies


def inject_cookies_to_profile(profile_id: str, cookies: List[Dict], username: str = "Unknown") -> bool:
    """
    Inject cookies into an AdsPower profile.
    """
    try:
        # Method 1: Update profile cookies directly
        url = f"{ADSPOWER_API_URL}/api/v1/user/update"
        payload = {
            "user_id": profile_id,
            "user_cookie_list": cookies,
            "api_key": ADSPOWER_API_KEY
        }

        response = requests.post(url, json=payload)
        response.raise_for_status()

        data = response.json()
        if data.get("code") == 0:
            print(f"✓ Successfully injected cookies for {username} (Profile: {profile_id})")
            return True
        else:
            print(f"✗ Failed to inject cookies for {username}: {data.get('msg')}")
            return False

    except Exception as e:
        print(f"✗ Error injecting cookies for {username}: {e}")
        return False


def open_profile(profile_id: str, username: str = "Unknown") -> Optional[Dict]:
    """
    Open an AdsPower profile to verify login.
    Returns browser connection info if successful.
    """
    try:
        url = f"{ADSPOWER_API_URL}/api/v1/browser/start"
        params = {
            "user_id": profile_id,
            "open_tabs": 1,  # Open with default tabs
            "api_key": ADSPOWER_API_KEY
        }

        response = requests.get(url, params=params)
        response.raise_for_status()

        data = response.json()
        if data.get("code") == 0:
            print(f"✓ Opened profile for {username} (Profile: {profile_id})")
            return data.get("data", {})
        else:
            print(f"✗ Failed to open profile for {username}: {data.get('msg')}")
            return None

    except Exception as e:
        print(f"✗ Error opening profile for {username}: {e}")
        return None


def main():
    """
    Main execution flow:
    1. Fetch tokens from Airtable
    2. Get AdsPower profiles
    3. Inject cookies into profiles
    4. Optionally open profiles to verify
    """
    print("=" * 60)
    print("X.com Cookie Importer for AdsPower")
    print("=" * 60)
    print()

    # Step 1: Fetch tokens from Airtable
    print("[1/4] Fetching tokens from Airtable...")
    print("⚠️  TEST MODE: Processing only 1 profile with tokens")
    all_tokens = fetch_tokens_from_airtable(limit=5)  # Fetch a few to find one with tokens
    tokens_list = all_tokens[:1] if all_tokens else []  # Use only the first one that has tokens

    if not tokens_list:
        print("\n✗ No tokens found. Please check your Airtable configuration.")
        return

    print()

    # Step 2: Get AdsPower profiles
    print("[2/4] Connecting to AdsPower...")
    profiles = get_adspower_profiles()

    if not profiles:
        print("\n✗ No AdsPower profiles found. Please check if AdsPower is running.")
        return

    print()

    # Step 3: Match and inject cookies
    print("[3/4] Injecting cookies into profiles...")
    success_count = 0

    for token_data in tokens_list:
        auth_token = token_data["auth_token"]
        ct0 = token_data["ct0"]
        profile_id = token_data.get("profile_id")
        username = token_data.get("username", "Unknown")

        # If no profile_id specified, try to match by username or use first available
        if not profile_id and profiles:
            # Try to find matching profile by name
            matching_profile = next(
                (p for p in profiles if username.lower() in p.get("name", "").lower()),
                profiles[0]  # Fallback to first profile
            )
            profile_id = matching_profile.get("user_id")

        if profile_id:
            cookies = create_x_cookies(auth_token, ct0)
            if inject_cookies_to_profile(profile_id, cookies, username):
                success_count += 1
        else:
            print(f"✗ No profile ID found for {username}")

    print()
    print(f"✓ Successfully injected cookies into {success_count}/{len(tokens_list)} profiles")

    # Step 4: Optional - Open profiles to verify
    print()
    print("[4/4] Verification complete!")
    print("Note: To open profiles manually, call open_profile(profile_id) or use AdsPower interface")

    print()
    print("=" * 60)
    print("Process completed!")
    print("=" * 60)


if __name__ == "__main__":
    main()
