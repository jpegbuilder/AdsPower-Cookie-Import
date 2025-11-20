import requests
import time
from datetime import datetime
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

# Thread-safe counter for progress
lock = threading.Lock()
progress = {"success": 0, "failed": 0, "processed": 0}

def update_airtable_status(record_id, current_statuses):
    """Add 'Logged In ⭐️' to the Status field and update Login Date in Airtable"""

    if not isinstance(current_statuses, list):
        current_statuses = []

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
        return response.status_code == 200
    except Exception:
        return False

def inject_cookies_to_profile(profile_data, total):
    """Open profile, inject cookies, verify login, update Airtable status"""

    profile_id = profile_data['profile_id']
    auth_token = profile_data['auth_token']
    ct0_token = profile_data['ct0_token']
    record_id = profile_data['record_id']
    current_statuses = profile_data['current_statuses']

    with lock:
        progress["processed"] += 1
        current = progress["processed"]

    print(f"[{current}/{total}] {profile_id} - Starting...")

    # Small delay to avoid rate limiting
    time.sleep(0.5)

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

        # Navigate and inject cookies
        driver.get("https://x.com")
        time.sleep(2)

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

        driver.refresh()
        time.sleep(3)

        current_url = driver.current_url
        driver.quit()

        # Check if logged in - success if NOT on login page and on x.com domain
        is_logged_in = (
            "x.com" in current_url and
            "/i/flow/login" not in current_url and
            current_url != "https://x.com/"
        )

        if is_logged_in:
            # Update Airtable status
            if update_airtable_status(record_id, current_statuses):
                print(f"[{current}/{total}] {profile_id} - ✅ Logged in + Status updated")
            else:
                print(f"[{current}/{total}] {profile_id} - ✅ Logged in (Status update failed)")

            with lock:
                progress["success"] += 1
            return True
        else:
            print(f"[{current}/{total}] {profile_id} - ❌ Login failed (URL: {current_url})")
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
    print("Parallel Cookie Injection (5 at a time)")
    print("="*60)

    # Fetch profiles from Airtable view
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

    if len(profiles_to_process) == 0:
        print("No profiles to process!")
        return

    # Confirm
    print(f"\nThis will process {len(profiles_to_process)} profiles in parallel (5 at a time)")
    print(f"Each will:")
    print(f"  1. Open AdsPower profile")
    print(f"  2. Inject X.com cookies")
    print(f"  3. Verify login")
    print(f"  4. Add 'Logged In ⭐️' to Airtable Status")

    confirm = input(f"\nContinue? (y/n): ").lower()

    if confirm != 'y':
        print("Cancelled.")
        return

    # Process profiles in parallel
    print(f"\n{'='*60}")
    print(f"Starting parallel processing...")
    print(f"{'='*60}\n")

    start_time = time.time()

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {
            executor.submit(inject_cookies_to_profile, profile, len(profiles_to_process)): profile
            for profile in profiles_to_process
        }

        for future in as_completed(futures):
            try:
                future.result()
            except Exception as e:
                print(f"Task failed with exception: {e}")

    elapsed_time = time.time() - start_time

    # Summary
    print(f"\n{'='*60}")
    print(f"SUMMARY")
    print(f"{'='*60}")
    print(f"✅ Successfully logged in: {progress['success']}")
    print(f"❌ Failed: {progress['failed']}")
    print(f"⏱️  Time taken: {elapsed_time:.1f} seconds")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
