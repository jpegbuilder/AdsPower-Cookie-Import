import requests
import time
from datetime import datetime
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

def update_airtable_status(record_id, current_statuses):
    """Add 'Logged In ⭐️' to the Status field and update Login Date in Airtable"""

    # Ensure current_statuses is a list
    if not isinstance(current_statuses, list):
        current_statuses = []

    # Add "Logged In ⭐️" if not already present
    if "Logged In ⭐️" not in current_statuses:
        current_statuses.append("Logged In ⭐️")

    # Get today's date in ISO format (YYYY-MM-DD) for Airtable API
    today_date = datetime.now().strftime("%Y-%m-%d")

    url = f"https://api.airtable.com/v0/{AIRTABLE_BASE_ID}/{AIRTABLE_TABLE_ID}/{record_id}"
    headers = {
        "Authorization": f"Bearer {AIRTABLE_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "fields": {
            "Status": current_statuses,
            "Login Date": today_date
        }
    }

    try:
        response = requests.patch(url, headers=headers, json=payload)
        if response.status_code == 200:
            return True
        else:
            print(f"      ⚠️  Failed to update Airtable: {response.text[:100]}")
            return False
    except Exception as e:
        print(f"      ⚠️  Error updating Airtable: {e}")
        return False

def inject_cookies_to_profile(profile_id, auth_token, ct0_token, record_id, current_statuses):
    """Open profile, inject cookies, verify login, update Airtable status"""

    print(f"  Opening profile...")

    # Open the profile
    open_url = f"{ADSPOWER_API_URL}/api/v1/browser/start"
    open_params = {
        "user_id": profile_id,
        "api_key": ADSPOWER_API_KEY
    }

    response = requests.get(open_url, params=open_params)
    data = response.json()

    if data.get("code") != 0:
        print(f"  ✗ Failed to open: {data.get('msg')}")
        return False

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
        time.sleep(2)

        # Inject cookies
        expiry_date = int(time.time()) + (30 * 24 * 60 * 60)

        driver.delete_all_cookies()

        driver.add_cookie({
            "name": "auth_token",
            "value": auth_token,
            "domain": ".x.com",
            "path": "/",
            "secure": True,
            "httpOnly": True,
            "expiry": expiry_date
        })

        driver.add_cookie({
            "name": "ct0",
            "value": ct0_token,
            "domain": ".x.com",
            "path": "/",
            "secure": True,
            "httpOnly": False,
            "expiry": expiry_date
        })

        # Refresh to apply cookies
        driver.refresh()
        time.sleep(3)

        # Check if logged in
        current_url = driver.current_url

        driver.quit()

        if "home" in current_url.lower():
            print(f"  ✅ Successfully logged in!")

            # Update Airtable status
            print(f"  📝 Updating Airtable status...")
            if update_airtable_status(record_id, current_statuses):
                print(f"  ✅ Added 'Logged In ⭐️' to Status")

            return True
        else:
            print(f"  ❌ Login failed (URL: {current_url})")
            return False

    except Exception as e:
        print(f"  ✗ Error: {str(e)[:80]}")
        return False

    finally:
        # Close profile
        close_url = f"{ADSPOWER_API_URL}/api/v1/browser/stop"
        close_params = {
            "user_id": profile_id,
            "api_key": ADSPOWER_API_KEY
        }
        requests.get(close_url, params=close_params)

def main():
    print("="*60)
    print("Automated Cookie Injection for Profiles in View")
    print("="*60)

    # Fetch profiles from specific Airtable view
    AIRTABLE_VIEW_ID = "viw0Z5w9Sl7dTlOJj"

    print(f"\nFetching profiles from Airtable view...")
    url = f"https://api.airtable.com/v0/{AIRTABLE_BASE_ID}/{AIRTABLE_TABLE_ID}"
    headers = {
        "Authorization": f"Bearer {AIRTABLE_API_KEY}",
        "Content-Type": "application/json"
    }

    params = {
        "view": AIRTABLE_VIEW_ID
    }

    response = requests.get(url, headers=headers, params=params)
    records = response.json().get("records", [])

    # Filter profiles with tokens
    profiles_to_process = []
    for record in records:
        record_id = record.get("id")
        fields = record.get("fields", {})
        profile_id = fields.get("AdsPower ID")
        auth_token = fields.get("Auth Token")
        ct0_token = fields.get("CT0 Token")
        current_statuses = fields.get("Status", [])

        if profile_id and auth_token and ct0_token:
            profiles_to_process.append({
                "record_id": record_id,
                "profile_id": profile_id,
                "auth_token": auth_token,
                "ct0_token": ct0_token,
                "current_statuses": current_statuses
            })

    print(f"✓ Found {len(profiles_to_process)} profiles with tokens")

    # Ask for confirmation
    print(f"\nThis will:")
    print(f"  1. Open each AdsPower profile")
    print(f"  2. Inject X.com cookies")
    print(f"  3. Verify login")
    print(f"  4. Add 'Logged In ⭐️' to Airtable Status field")
    print(f"  5. Close the profile")

    confirm = input(f"\nProcess all {len(profiles_to_process)} profiles? (y/n): ").lower()

    if confirm != 'y':
        print("Cancelled.")
        return

    # Process each profile
    print(f"\n{'='*60}")
    print(f"Starting injection process...")
    print(f"{'='*60}\n")

    success_count = 0
    failed_count = 0

    for i, profile_data in enumerate(profiles_to_process, 1):
        print(f"[{i}/{len(profiles_to_process)}] {profile_data['profile_id']}")

        if inject_cookies_to_profile(
            profile_data['profile_id'],
            profile_data['auth_token'],
            profile_data['ct0_token'],
            profile_data['record_id'],
            profile_data['current_statuses']
        ):
            success_count += 1
        else:
            failed_count += 1

        print()  # Blank line between profiles

        # Small delay between profiles
        time.sleep(1)

    # Summary
    print(f"{'='*60}")
    print(f"SUMMARY")
    print(f"{'='*60}")
    print(f"✅ Successfully logged in: {success_count}")
    print(f"❌ Failed: {failed_count}")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
