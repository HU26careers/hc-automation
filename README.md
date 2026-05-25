# HC Automation — Weekly Reflection Generator

Reads Eleonora's notes from a Google Doc, generates a coached reflection via Claude,
and saves the result as a new Google Doc in her Drive folder.

**Schedule:** every Tuesday & Friday at 07:00 JST (= Monday & Thursday 22:00 UTC)

---

## How it works

Each run:
1. Checks the target Drive folder for the most recent **"Reflection — …"** doc
2. Reads only the entries in the source Ideas doc that are **newer than that date**
   (entry headers use the format `MM.DD` or `M.DD`)
3. If no previous reflection exists, reads **all entries**
4. Sends those entries to Claude (claude-sonnet-4-20250514) with a coaching system prompt
5. Saves the result as **"Reflection — [date]"** back in the Drive folder

---

## One-time setup

### 1. Install Python dependencies
```bash
pip3 install -r requirements.txt
```

### 2. Add your Anthropic API key
```bash
cp .env.example .env
# Edit .env and fill in your key:
#   ANTHROPIC_API_KEY=sk-ant-...
```
Get your key at https://console.anthropic.com

### 3. Set up Google OAuth credentials

You need a Google Cloud project with the Docs and Drive APIs enabled:

1. Go to https://console.cloud.google.com/apis/credentials
2. Create (or select) a project
3. Enable **Google Docs API** and **Google Drive API**
4. Click **Create Credentials → OAuth 2.0 Client ID**
   - Application type: **Desktop app**
5. Download the JSON → save it as `credentials.json` in this directory

Then run the one-time auth flow:
```bash
python3 setup_oauth.py
```
This opens a browser (or shows a URL for headless servers). After you approve,
`token.json` is saved and used automatically on all future runs.

---

## Running a test

### Without Google credentials (demo mode)
Uses built-in sample text and simulates a 05.19 cutoff so the entry filter is exercised:
```bash
python3 run_test.py --demo
```

All entries (no cutoff):
```bash
python3 run_test.py --demo-all
```

### With live Google credentials
Reads the actual Ideas doc, finds the real cutoff from the Drive folder,
and calls Claude — but prints the result instead of saving a new doc:
```bash
python3 run_test.py
```

---

## Running the full pipeline

Creates the reflection doc in Drive:
```bash
python3 reflection_job.py
```

Dry-run (prints the reflection, skips creating the Drive doc):
```bash
python3 reflection_job.py --dry-run
```

---

## Activating the cron schedule

```bash
bash cron_setup.sh
```

This installs a cron job that fires every **Monday & Thursday at 22:00 UTC**
(= Tuesday & Friday 07:00 JST).

To remove it:
```bash
bash cron_setup.sh --remove
```

> **Note:** The machine running cron must stay online. For reliable long-term
> execution, deploy to a persistent VPS or use a cloud scheduler
> (AWS Lambda + EventBridge, Google Cloud Scheduler, GitHub Actions `schedule`, etc.).

---

## File reference

| File | Purpose |
|------|---------|
| `reflection_job.py` | Main job — full pipeline with date-based filtering |
| `run_test.py` | Test runner — calls Claude, prints result, no doc created |
| `setup_oauth.py` | One-time Google OAuth setup |
| `cron_setup.sh` | Installs / removes the cron job |
| `requirements.txt` | Python dependencies |
| `.env` | Your secrets (not committed) |
| `token.json` | Google OAuth token (not committed) |
| `credentials.json` | Google OAuth client config (not committed) |
| `reflection.log` | Cron job output log |
