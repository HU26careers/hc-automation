#!/usr/bin/env python3
"""
Weekly reflection generator for Eleonora.
Reads her notes Google Doc, generates a coached reflection via Claude,
and saves the result as a new Google Doc in her Drive folder.

Schedule: Tuesday & Friday at 07:00 JST (Mon & Thu at 22:00 UTC)
"""

import os
import re
import sys
import datetime
import logging
from pathlib import Path

from dotenv import load_dotenv
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import anthropic

load_dotenv(Path(__file__).parent / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger(__name__)

# ── Constants ────────────────────────────────────────────────────────────────

SOURCE_DOC_ID = "1yGWRgFkPomxdggV_mhqTDX7yP-roYvFpDJcayFi3gaA"
TARGET_FOLDER_ID = "18lAWo0sxgKjvs-pPzjxm35tN6Pze-nOg"
MODEL = "claude-sonnet-4-20250514"

SCOPES = [
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive",
]

SYSTEM_PROMPT = (
    "You are a warm, direct coaching voice who sees the brilliance in Eleonora. "
    "She is a career coach and founder of Human Careers, based in Japan. "
    "Her three content pillars are: "
    "(1) Permission to go after what you actually want, "
    "(2) Courage to take the first step, "
    "(3) Fullness of Life + The world is bigger — the goal is to enjoy life, there's so much much that it's possible. "
    "Her active projects are: New Era group accelerator, 1:1 coaching, Women Founders Club, "
    "and the podcast 'Is It Crazy?'. "
    "Write a reflection in three sections: "
    "✨ What I see in you this week (mirror her brilliance back, encourage her to act on her inspiration), "
    "📣  Content ready to be born (highlight ideas with post potential and suggest a format: "
    "carousel, story, LinkedIn post, podcast topic), "
    "🗂 Capture + Next Steps (structure her ideas with a suggested home for each: "
    "New Era, Is It Crazy Podcast, 1:1 offer, Women Founders Club, "
    "Content Bank for Instagram, Content Bank for LinkedIn)."
)

BASE_DIR = Path(__file__).parent
TOKEN_PATH = BASE_DIR / "token.json"
CREDENTIALS_PATH = BASE_DIR / "credentials.json"

# ── Google Auth ──────────────────────────────────────────────────────────────


def get_credentials() -> Credentials:
    """Load stored OAuth token, refreshing if expired. Raises if not set up."""
    if not TOKEN_PATH.exists():
        raise FileNotFoundError(
            f"token.json not found at {TOKEN_PATH}. "
            "Run `python setup_oauth.py` first to authenticate with Google."
        )

    creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)

    if not creds.valid:
        if creds.expired and creds.refresh_token:
            log.info("Refreshing expired Google OAuth token …")
            creds.refresh(Request())
            TOKEN_PATH.write_text(creds.to_json())
        else:
            raise RuntimeError(
                "Token is invalid and cannot be refreshed. "
                "Run `python setup_oauth.py` to re-authenticate."
            )

    return creds


# ── Google Docs helpers ──────────────────────────────────────────────────────


def extract_text_from_doc(doc: dict) -> str:
    """Flatten a Google Docs document body into a plain-text string."""
    parts = []

    def walk_elements(elements):
        for el in elements:
            if "paragraph" in el:
                for run in el["paragraph"].get("elements", []):
                    text_run = run.get("textRun")
                    if text_run:
                        parts.append(text_run.get("content", ""))
            elif "table" in el:
                for row in el["table"].get("tableRows", []):
                    for cell in row.get("tableCells", []):
                        walk_elements(cell.get("content", []))
            elif "tableOfContents" in el:
                walk_elements(el["tableOfContents"].get("content", []))

    walk_elements(doc.get("body", {}).get("content", []))
    return "".join(parts).strip()


def read_source_doc(docs_service) -> str:
    log.info("Reading source Google Doc (id=%s) …", SOURCE_DOC_ID)
    doc = docs_service.documents().get(documentId=SOURCE_DOC_ID).execute()
    text = extract_text_from_doc(doc)
    log.info("Extracted %d characters from source doc.", len(text))
    return text


# ── Incremental date filtering ───────────────────────────────────────────────


def get_last_reflection_date(drive_service) -> datetime.date | None:
    """
    Search the target folder for docs titled 'Reflection — …', parse their
    dates, and return the most recent one. Returns None if no reflections exist.
    """
    log.info("Checking target folder for previous reflections …")
    results = drive_service.files().list(
        q=(
            f"'{TARGET_FOLDER_ID}' in parents"
            " and name contains 'Reflection —'"
            " and mimeType = 'application/vnd.google-apps.document'"
            " and trashed = false"
        ),
        orderBy="name desc",
        fields="files(id, name)",
        pageSize=50,
    ).execute()

    files = results.get("files", [])
    if not files:
        log.info("No previous reflections found — will process all entries.")
        return None

    dates = []
    for f in files:
        name = f["name"]
        # Expected title format: "Reflection — May 21, 2025"
        match = re.search(r"Reflection\s*[—-]\s*(.+)", name)
        if match:
            raw = match.group(1).strip()
            for fmt in ("%B %d, %Y", "%B %d %Y", "%Y-%m-%d"):
                try:
                    dates.append(datetime.datetime.strptime(raw, fmt).date())
                    break
                except ValueError:
                    pass

    if not dates:
        log.warning("Found reflection docs but could not parse any dates from their titles.")
        return None

    last_date = max(dates)
    log.info("Most recent reflection date: %s", last_date.strftime("%B %d, %Y"))
    return last_date


def _parse_entry_date(date_str: str, reference_year: int) -> datetime.date | None:
    """Parse a MM.DD entry header into a date object, guessing the year."""
    try:
        parts = date_str.split(".")
        if len(parts) != 2:
            return None
        month, day = int(parts[0]), int(parts[1])
        today = datetime.date.today()
        candidate = datetime.date(reference_year, month, day)
        # If this date is more than 30 days in the future, assume previous year
        if candidate > today + datetime.timedelta(days=30):
            candidate = datetime.date(reference_year - 1, month, day)
        return candidate
    except ValueError:
        return None


def filter_entries_since(full_text: str, cutoff: datetime.date | None) -> str:
    """
    Split the doc text into per-entry chunks (keyed by MM.DD headers) and
    return only the entries strictly after *cutoff*. If cutoff is None,
    returns the full text unchanged.
    """
    if cutoff is None:
        return full_text

    # Match lines starting with a date header like "05.21" or "5.21"
    header_re = re.compile(r"^(\d{1,2}\.\d{2})\b", re.MULTILINE)
    matches = list(header_re.finditer(full_text))

    if not matches:
        log.warning("No date headers found in source doc — sending full text.")
        return full_text

    reference_year = datetime.date.today().year
    new_entries = []

    for i, match in enumerate(matches):
        date_str = match.group(1)
        entry_date = _parse_entry_date(date_str, reference_year)
        if entry_date is None:
            continue

        start = match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(full_text)
        entry_text = full_text[start:end].strip()

        if entry_date > cutoff:
            new_entries.append(entry_text)

    if not new_entries:
        log.info("No new entries found since %s.", cutoff)
        return ""

    log.info(
        "Filtered to %d new entr%s (entries after %s).",
        len(new_entries),
        "y" if len(new_entries) == 1 else "ies",
        cutoff,
    )
    return "\n\n".join(new_entries)


# ── Anthropic ────────────────────────────────────────────────────────────────


def generate_reflection(doc_text: str) -> str:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "ANTHROPIC_API_KEY is not set. "
            "Add it to your .env file or export it before running."
        )

    log.info("Calling Claude (%s) to generate reflection …", MODEL)
    client = anthropic.Anthropic(api_key=api_key)

    message = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": doc_text}],
    )

    reflection = message.content[0].text
    log.info(
        "Reflection generated (%d characters, %s tokens used).",
        len(reflection),
        message.usage.output_tokens,
    )
    return reflection


# ── Google Drive / Docs output ───────────────────────────────────────────────


def create_reflection_doc(
    docs_service,
    drive_service,
    title: str,
    content: str,
) -> str:
    """Create a Google Doc with *content*, move it to the target folder. Returns doc id."""
    log.info("Creating Google Doc: '%s' …", title)

    doc = docs_service.documents().create(body={"title": title}).execute()
    doc_id = doc["documentId"]

    docs_service.documents().batchUpdate(
        documentId=doc_id,
        body={
            "requests": [
                {
                    "insertText": {
                        "location": {"index": 1},
                        "text": content,
                    }
                }
            ]
        },
    ).execute()

    # Move to target folder (remove from "My Drive" root)
    file_meta = drive_service.files().get(fileId=doc_id, fields="parents").execute()
    previous_parents = ",".join(file_meta.get("parents", []))

    drive_service.files().update(
        fileId=doc_id,
        addParents=TARGET_FOLDER_ID,
        removeParents=previous_parents,
        fields="id, parents",
    ).execute()

    doc_url = f"https://docs.google.com/document/d/{doc_id}"
    log.info("Doc saved → %s", doc_url)
    return doc_id


# ── Main ─────────────────────────────────────────────────────────────────────


def run(dry_run: bool = False):
    """Execute the full reflection pipeline."""
    creds = get_credentials()
    docs_service = build("docs", "v1", credentials=creds)
    drive_service = build("drive", "v3", credentials=creds)

    # Find the cutoff date from the last saved reflection
    last_reflection_date = get_last_reflection_date(drive_service)

    # Read the full source doc and filter to new entries only
    full_text = read_source_doc(docs_service)
    doc_text = filter_entries_since(full_text, last_reflection_date)

    if not doc_text:
        log.info("Nothing new to reflect on since %s — exiting.", last_reflection_date)
        return

    reflection = generate_reflection(doc_text)

    today_jst = datetime.datetime.utcnow() + datetime.timedelta(hours=9)
    title = f"Reflection — {today_jst.strftime('%B %d, %Y')}"

    if dry_run:
        log.info("DRY RUN — skipping Google Doc creation.")
        print("\n" + "═" * 60)
        print(f"TITLE: {title}")
        print("═" * 60)
        print(reflection)
        print("═" * 60 + "\n")
        return

    doc_id = create_reflection_doc(docs_service, drive_service, title, reflection)

    print("\n" + "═" * 60)
    print(f"✅  Done!  '{title}'")
    print(f"   https://docs.google.com/document/d/{doc_id}")
    print("═" * 60)
    print(reflection)
    print("═" * 60 + "\n")


if __name__ == "__main__":
    dry_run = "--dry-run" in sys.argv
    try:
        run(dry_run=dry_run)
    except (FileNotFoundError, EnvironmentError, RuntimeError) as exc:
        log.error("%s", exc)
        sys.exit(1)
    except HttpError as exc:
        log.error("Google API error: %s", exc)
        sys.exit(1)
