# HC Automation — Weekly Reflection Generator

Reads Eleonora's notes from a Google Doc, generates a coached reflection via Claude (claude-sonnet-4-6),
and saves the result as a new Google Doc in her Drive folder.

**Schedule:** every Tuesday & Friday at 07:00 JST

---

## How it works

Each run:
1. Reads the ideas Google Doc (`1yGWRgFkPomxdggV_mhqTDX7yP-roYvFpDJcayFi3gaA`)
2. Scans the reflections folder for the most recent `Reflection — …` doc and notes its date
3. Filters the ideas doc to **only entries added after that date** (entries start with a `MM.DD` header line, e.g. `05.21`)
4. If no previous reflection exists, all entries are processed
5. Calls Claude to generate a structured coaching reflection
6. Saves the output as `Reflection — [Month Day, Year]` in the Drive folder

---

## Setup (one time)

### 1. Install dependencies
```bash
pip3 install -r requirements.txt
```

### 2. Set your Anthropic API key
```bash
cp .env.example .env
# Edit .env and paste your key:
#   ANTHROPIC_API_KEY=sk-ant-...
```

### 3. Set up Google OAuth credentials

1. Go to [Google Cloud Console → Credentials](https://console.cloud.google.com/apis/credentials)
2. Create a project (or select an existing one)
3. Enable the **Google Docs API** and **Google Drive API**
4. Create an **OAuth 2.0 Client ID** → Application type: **Desktop app**
5. Download the JSON → save as `credentials.json` in this directory

Then run the one-time auth flow:
```bash
python3 setup_oauth.py
```

This opens a browser window (or shows a URL to visit on headless servers).
After you approve access, `token.json` is saved and all future runs use it automatically.

### 4. Run the test

**Demo mode** (no Google credentials needed — uses built-in sample text):
```bash
python3 run_test.py --demo
```

This simulates a cutoff of 05.20, so only the 05.21 and 05.23 demo entries are sent to Claude.
Add `--no-filter` to send all entries regardless of date.

**Real mode** (reads your actual Google Doc + applies live date filter):
```bash
python3 run_test.py
```

No Google Doc is created in either case — test output is printed to stdout.

### 5. Install the cron job
```bash
bash cron_setup.sh
```

To remove it later:
```bash
bash cron_setup.sh --remove
```

---

## Files

| File | Purpose |
|------|---------|
| `reflection_job.py` | Main job — runs the full pipeline |
| `entry_filter.py` | Date-based entry filtering (no Google dependency) |
| `setup_oauth.py` | One-time Google OAuth setup |
| `cron_setup.sh` | Installs / removes the cron job |
| `run_test.py` | Test runner — prints reflection without creating a doc |
| `requirements.txt` | Python dependencies |
| `.env` | Your secrets (not committed) |
| `token.json` | Google OAuth token (not committed) |
| `credentials.json` | Google OAuth client config (not committed) |
| `reflection.log` | Cron job output log |

---

## Scheduling notes

The cron job runs at **22:00 UTC Monday & Thursday**, which is **07:00 JST Tuesday & Friday**.

The server running the cron must stay online continuously. If you're using an ephemeral
container (like a cloud IDE), consider deploying `reflection_job.py` to a persistent
machine, a VPS, or a cloud scheduler (AWS Lambda + EventBridge, GitHub Actions
`schedule`, etc.) for reliable long-term execution.
