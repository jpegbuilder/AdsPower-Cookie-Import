# X.com Cookie Importer for AdsPower

Import X.com (Twitter) authentication tokens from Airtable into AdsPower browser profiles.

## Features

- Fetch auth tokens and ct0 values from Airtable
- Automatically inject cookies into AdsPower profiles
- Smart profile matching by username or ID
- Bulk import support
- Optional profile opening for verification

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Airtable

1. Get your Airtable API key from https://airtable.com/create/tokens
2. Find your Base ID (in the Airtable URL: `https://airtable.com/appXXXXXXX/...`)
3. Note your table name

### 3. Airtable Table Structure

Your Airtable table should have these columns:

| Column Name | Type | Required | Description |
|-------------|------|----------|-------------|
| `Auth Token` | Text | Yes | X.com authentication token |
| `CT0 token` | Text | Yes | X.com CSRF token |
| `AdsPower ID` | Text | Yes | AdsPower profile ID |

### 4. Update Configuration

Edit `main.py` (lines 8-11) with your values:

```python
AIRTABLE_API_KEY = "your_airtable_api_key"
AIRTABLE_BASE_ID = "your_base_id"
AIRTABLE_TABLE_NAME = "your_table_name"
ADSPOWER_API_URL = "http://local.adspower.net:50325"
```

### 5. Ensure AdsPower is Running

Make sure AdsPower application is running before executing the script.

## Usage

Run the script:

```bash
python main.py
```

The script will:
1. Fetch tokens from Airtable
2. Connect to AdsPower
3. Inject cookies into profiles
4. Ask if you want to open profiles to verify

## How It Works

### Cookie Injection

The script creates two cookies for X.com authentication:

- **auth_token**: Authentication cookie (HttpOnly, Secure)
- **ct0**: CSRF token (Secure)

Both are set with `.x.com` domain and 1-year expiry.

### Profile Matching

The script uses the `AdsPower ID` field from Airtable to match and inject cookies into the corresponding AdsPower profile.

## AdsPower API Endpoints Used

- `GET /api/v1/user/list` - List all profiles
- `POST /api/v1/user/update` - Update profile cookies
- `GET /api/v1/browser/start` - Open profile

## Getting X.com Tokens

To get your auth_token and ct0:

1. Log into X.com in your browser
2. Open DevTools (F12)
3. Go to Application/Storage > Cookies > https://x.com
4. Find `auth_token` and `ct0` values
5. Copy them to your Airtable

## Troubleshooting

**"No AdsPower profiles found"**
- Ensure AdsPower is running
- Check API URL is correct (default: http://local.adspower.net:50325)

**"Error fetching from Airtable"**
- Verify API key is correct
- Check Base ID and Table Name
- Ensure table has required columns

**"Failed to inject cookies"**
- Verify AdsPower ID exists in AdsPower
- Check token format is correct
- Ensure tokens are not expired

## Notes

- Tokens are stored in Airtable - keep your base secure
- Each profile injection takes ~1-2 seconds
- Script includes error handling for failed injections
- Profile opening is optional and for verification only
