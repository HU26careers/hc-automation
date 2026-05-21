# HC Automation — Weekly Reflection Generator

Reads Eleonora's notes from a Google Doc, generates a coached reflection via Claude,
and saves the result as a new Google Doc in her Drive folder.

**Schedule:** every Tuesday & Friday at 07:00 JST

---

## Setup (one time)

### 1. Install dependencies
```bash
pip3 install -r requirements.txt
```

### 2. Set your Anthropic API key
```bash
cp .env.example .env
# Edit .env and add your key:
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

### 4. Run a test

**Quick test (no Google credentials needed — uses built-in sample text):**
```bash
python3 run_test.py --demo
```

**Full dry run (reads real Google Doc, applies date filtering, calls Claude — no Doc created):**
```bash
python3 run_test.py
```

**Full pipeline (creates the Google Doc in Drive):**
```bash
python3 reflection_job.py
```

Add `--dry-run` to preview without saving:
```bash
python3 reflection_job.py --dry-run
```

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
| `reflection_job.py` | Main job — reads doc, filters entries, generates & saves reflection |
| `run_test.py` | Test runner — dry run with `--demo` flag or real pipeline |
| `setup_oauth.py` | One-time Google OAuth setup |
| `cron_setup.sh` | Installs / removes the cron job |
| `requirements.txt` | Python dependencies |
| `.env` | Your secrets (not committed) |
| `token.json` | Google OAuth token (not committed) |
| `credentials.json` | Google OAuth client config (not committed) |
| `reflection.log` | Cron job output log |

---

## Notes on scheduling

The cron job runs at **22:00 UTC Monday & Thursday**, which is **07:00 JST Tuesday & Friday**.

The server running the cron must stay online continuously. If you're using an ephemeral
container (like a cloud IDE), consider deploying `reflection_job.py` to a persistent
machine, a VPS, or a cloud scheduler (AWS Lambda + EventBridge, GitHub Actions
`schedule`, etc.) for reliable long-term execution.
