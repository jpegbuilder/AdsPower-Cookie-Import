# Configuration Example
# Copy this file to config.py and fill in your actual values

# Airtable Configuration
AIRTABLE_API_KEY = "patXXXXXXXXXXXXXX"  # Get from https://airtable.com/create/tokens
AIRTABLE_BASE_ID = "appXXXXXXXXXXXXXX"  # Found in your Airtable URL
AIRTABLE_TABLE_NAME = "Twitter Accounts"  # Your table name

# AdsPower Configuration
ADSPOWER_API_URL = "http://local.adspower.net:50325"  # Default AdsPower API URL

# Airtable Table Structure (Expected columns):
# - Auth Token: X.com authentication token
# - CT0 token: X.com CSRF token
# - AdsPower ID: AdsPower profile ID to inject cookies into
