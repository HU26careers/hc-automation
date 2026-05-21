#!/usr/bin/env python3
"""
One-time Google OAuth setup.
Run this once on any machine with a browser, or follow the console URL flow
if running on a headless server. The resulting token.json is stored locally
and used by reflection_job.py for all future runs.
"""

import sys
from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive",
]

BASE_DIR = Path(__file__).parent
TOKEN_PATH = BASE_DIR / "token.json"
CREDENTIALS_PATH = BASE_DIR / "credentials.json"


def main():
    if not CREDENTIALS_PATH.exists():
        print(
            "ERROR: credentials.json not found.\n"
            "\n"
            "To create it:\n"
            "  1. Go to https://console.cloud.google.com/apis/credentials\n"
            "  2. Create a project (or use an existing one)\n"
            "  3. Enable the Google Docs API and Google Drive API\n"
            "  4. Create an OAuth 2.0 Client ID → Application type: Desktop app\n"
            "  5. Download the JSON and save it as credentials.json in this directory\n"
        )
        sys.exit(1)

    print("Starting Google OAuth flow …\n")

    flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_PATH), SCOPES)

    # Try local browser first; fall back to console (copy-paste) mode for servers
    try:
        creds = flow.run_local_server(port=0, open_browser=True)
    except Exception:
        print("Local browser not available — switching to console (copy-paste) mode.\n")
        creds = flow.run_console()

    TOKEN_PATH.write_text(creds.to_json())
    print(f"\n✅  Authentication successful!  Token saved to {TOKEN_PATH}")
    print("You can now run:  python reflection_job.py\n")


if __name__ == "__main__":
    main()
