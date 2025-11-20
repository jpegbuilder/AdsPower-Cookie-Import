import requests
import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
from config import (
    ADSPOWER_API_KEY,
    ADSPOWER_API_URL,
    AIRTABLE_API_KEY,
    AIRTABLE_BASE_ID,
    AIRTABLE_TABLE_ID,
    AIRTABLE_VIEW_ID
)

lock = threading.Lock()
progress = {"extracted": 0, "updated": 0, "failed": 0, "processed": 0}

def update_airtable_tokens(record_id, auth_token, ct0_token):
    """Update Auth Token and CT0 Token in Airtable"""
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

    try:
        response = requests.patch(url, headers=headers, json=payload)
        return response.status_code == 200
    except Exception:
        return False

def extract_tokens_from_profile(profile_data, total):
    """Open profile, extract cookies from X.com, update Airtable"""

    profile_id = profile_data['profile_id']
    record_id = profile_data['record_id']

    with lock:
        progress["processed"] += 1
        current = progress["processed"]

    print(f"[{current}/{total}] {profile_id} - Opening...")

    time.sleep(0.5)  # Rate limiting

    # Open the profile
    open_url = f"{ADSPOWER_API_URL}/api/v1/browser/start"
    open_params = {
        "user_id": profile_id,
        "api_key": ADSPOWER_API_KEY
    }

    try:
        response = requests.get(open_url, params=open_params)
        data = response.json()

        if data.get("code") != 0:
            print(f"[{current}/{total}] {profile_id} - ✗ Failed to open: {data.get('msg')}")
            with lock:
                progress["failed"] += 1
            return False

        selenium_address = data["data"]["ws"]["selenium"]
        chrome_driver = data["data"]["webdriver"]

        # Connect via Selenium
        chrome_options = Options()
        chrome_options.add_experimental_option("debuggerAddress", selenium_address)
        service = Service(executable_path=chrome_driver)
        driver = webdriver.Chrome(service=service, options=chrome_options)

        # Navigate to X.com
        driver.get("https://x.com")
        time.sleep(3)

        # Extract cookies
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
            print(f"[{current}/{total}] {profile_id} - ✓ Extracted cookies")

            # Update Airtable
            if update_airtable_tokens(record_id, auth_token, ct0_token):
                print(f"[{current}/{total}] {profile_id} - ✅ Updated Airtable")
                with lock:
                    progress["extracted"] += 1
                    progress["updated"] += 1
                return True
            else:
                print(f"[{current}/{total}] {profile_id} - ⚠️  Extracted but Airtable update failed")
                with lock:
                    progress["extracted"] += 1
                return False
        else:
            print(f"[{current}/{total}] {profile_id} - ❌ No cookies found (not logged in?)")
            with lock:
                progress["failed"] += 1
            return False

    except Exception as e:
        print(f"[{current}/{total}] {profile_id} - ✗ Error: {str(e)[:60]}")
        with lock:
            progress["failed"] += 1
        return False

    finally:
        # Close profile
        try:
            close_url = f"{ADSPOWER_API_URL}/api/v1/browser/stop"
            close_params = {
                "user_id": profile_id,
                "api_key": ADSPOWER_API_KEY
            }
            requests.get(close_url, params=close_params, timeout=5)
        except:
            pass

def main():
    print("="*60)
    print("Extract Fresh Cookies from Logged-In Profiles")
    print("="*60)

    # Fetch profiles from Airtable view
    print(f"\nFetching profiles from view...")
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

    # Get all profiles
    profiles_to_process = []
    for record in records:
        record_id = record.get("id")
        fields = record.get("fields", {})
        profile_id = fields.get("AdsPower ID")

        if profile_id:
            profiles_to_process.append({
                "record_id": record_id,
                "profile_id": profile_id
            })

    print(f"✓ Found {len(profiles_to_process)} profiles")

    if len(profiles_to_process) == 0:
        print("No profiles to process!")
        return

    # Confirm
    print(f"\nThis will:")
    print(f"  1. Open each AdsPower profile (2 at a time)")
    print(f"  2. Navigate to x.com")
    print(f"  3. Extract auth_token and ct0 cookies")
    print(f"  4. Update Airtable with fresh tokens")

    confirm = input(f"\nProcess {len(profiles_to_process)} profiles? (y/n): ").lower()

    if confirm != 'y':
        print("Cancelled.")
        return

    # Process profiles in parallel
    print(f"\n{'='*60}")
    print(f"Extracting cookies...")
    print(f"{'='*60}\n")

    start_time = time.time()

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = {
            executor.submit(extract_tokens_from_profile, profile, len(profiles_to_process)): profile
            for profile in profiles_to_process
        }

        for future in as_completed(futures):
            try:
                future.result()
            except Exception as e:
                print(f"Task failed: {e}")

    elapsed_time = time.time() - start_time

    # Summary
    print(f"\n{'='*60}")
    print(f"SUMMARY")
    print(f"{'='*60}")
    print(f"✅ Extracted & updated: {progress['updated']}")
    print(f"❌ Failed: {progress['failed']}")
    print(f"⏱️  Time: {elapsed_time:.1f} seconds")
    print(f"{'='*60}")
    print(f"\nNow you can run the injection script with fresh tokens!")

if __name__ == "__main__":
    main()
