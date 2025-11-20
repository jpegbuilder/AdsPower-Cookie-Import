import requests
import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from config import (
    ADSPOWER_API_KEY,
    ADSPOWER_API_URL,
    AIRTABLE_API_KEY,
    AIRTABLE_BASE_ID,
    AIRTABLE_TABLE_ID
)

def get_cookies_from_profile(profile_id):
    """Open profile, extract auth_token and ct0, then close"""

    print(f"\nProcessing {profile_id}...", end=" ")

    # Open the profile
    open_url = f"{ADSPOWER_API_URL}/api/v1/browser/start"
    open_params = {
        "user_id": profile_id,
        "api_key": ADSPOWER_API_KEY
    }

    response = requests.get(open_url, params=open_params)
    data = response.json()

    if data.get("code") != 0:
        print(f"✗ Failed to open: {data.get('msg')}")
        return None

    selenium_address = data["data"]["ws"]["selenium"]
    chrome_driver = data["data"]["webdriver"]

    try:
        # Connect via Selenium
        chrome_options = Options()
        chrome_options.add_experimental_option("debuggerAddress", selenium_address)
        service = Service(executable_path=chrome_driver)
        driver = webdriver.Chrome(service=service, options=chrome_options)

        # Navigate to X.com
        driver.get("https://x.com")
        time.sleep(3)

        # Get cookies
        cookies = driver.get_cookies()

        auth_token = None
        ct0_token = None

        for cookie in cookies:
            if cookie['name'] == 'auth_token':
                auth_token = cookie['value']
            if cookie['name'] == 'ct0':
                ct0_token = cookie['value']

        driver.quit()

        if auth_token and ct0_token:
            print(f"✓ Extracted cookies")
            return {
                "auth_token": auth_token,
                "ct0": ct0_token
            }
        else:
            print(f"⚠️  Not logged in (no cookies found)")
            return None

    except Exception as e:
        print(f"✗ Error: {str(e)[:50]}")
        return None

    finally:
        # Close profile
        close_url = f"{ADSPOWER_API_URL}/api/v1/browser/stop"
        close_params = {
            "user_id": profile_id,
            "api_key": ADSPOWER_API_KEY
        }
        requests.get(close_url, params=close_params)

def update_airtable_record(record_id, auth_token, ct0_token):
    """Update Airtable record with new tokens"""

    url = f"https://api.airtable.com/v0/{AIRTABLE_BASE_ID}/{AIRTABLE_TABLE_ID}/{record_id}"
    headers = {
        "Authorization": f"Bearer {AIRTABLE_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "fields": {
            "Auth Token": auth_token,
            "CT0 Token": ct0_token
        }
    }

    response = requests.patch(url, headers=headers, json=payload)
    return response.status_code == 200

def main():
    print("="*60)
    print("Extract Cookies from Logged-In AdsPower Profiles")
    print("="*60)

    # Fetch all profiles from Airtable
    url = f"https://api.airtable.com/v0/{AIRTABLE_BASE_ID}/{AIRTABLE_TABLE_ID}"
    headers = {
        "Authorization": f"Bearer {AIRTABLE_API_KEY}",
        "Content-Type": "application/json"
    }

    response = requests.get(url, headers=headers)
    records = response.json().get("records", [])

    print(f"\nFound {len(records)} profiles in Airtable")
    print("\nThis script will:")
    print("  1. Open each AdsPower profile")
    print("  2. Extract auth_token and ct0 cookies from X.com")
    print("  3. Update Airtable with fresh tokens")
    print("  4. Close the profile")

    input("\nPress Enter to start (or Ctrl+C to cancel)...")

    extracted_count = 0
    updated_count = 0
    skipped_count = 0

    for i, record in enumerate(records, 1):
        record_id = record.get("id")
        fields = record.get("fields", {})
        profile_id = fields.get("AdsPower ID")

        if not profile_id:
            continue

        print(f"\n[{i}/{len(records)}] {profile_id}")

        # Extract cookies
        cookies = get_cookies_from_profile(profile_id)

        if cookies:
            extracted_count += 1

            # Update Airtable
            print(f"  Updating Airtable...", end=" ")
            if update_airtable_record(record_id, cookies["auth_token"], cookies["ct0"]):
                updated_count += 1
                print(f"✓ Updated")
            else:
                print(f"✗ Failed to update")
        else:
            skipped_count += 1

        # Small delay between profiles
        time.sleep(2)

    print(f"\n{'='*60}")
    print(f"SUMMARY")
    print(f"{'='*60}")
    print(f"✓ Extracted cookies: {extracted_count}")
    print(f"✓ Updated in Airtable: {updated_count}")
    print(f"⊘ Skipped (not logged in): {skipped_count}")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
