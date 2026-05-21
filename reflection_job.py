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
    "📣 Content ready to be born (highlight ideas with post potential and suggest a format: "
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


# ── Date filtering ───────────────────────────────────────────────────────────


def _parse_entry_date(mm_dd: str, today: datetime.date) -> datetime.date | None:
    """Convert 'MM.DD' to a date. Tries current year first, then prior year."""
    m = re.match(r"^(\d{1,2})\.(\d{1,2})$", mm_dd.strip())
    if not m:
        return None
    month, day = int(m.group(1)), int(m.group(2))
    for year in [today.year, today.year - 1]:
        try:
            candidate = datetime.date(year, month, day)
            if candidate <= today:
                return candidate
        except ValueError:
            pass
    return None


def filter_entries_since(doc_text: str, cutoff_date: datetime.date | None) -> str:
    """Return only entries whose MM.DD date header is strictly after cutoff_date.

    If cutoff_date is None, all entries are returned (first-ever run).
    Entries without a recognized date header are attached to the preceding entry.
    """
    if cutoff_date is None:
        log.info("No cutoff date — returning full document text.")
        return doc_text

    today = datetime.date.today()
    lines = doc_text.splitlines(keepends=True)

    # Each element: (date, [lines])
    entries: list[tuple[datetime.date, list[str]]] = []
    preamble: list[str] = []  # text before the first date header
    current_date: datetime.date | None = None
    current_lines: list[str] = []

    header_re = re.compile(r"^\s*(\d{1,2}\.\d{1,2})\s*$")

    for line in lines:
        stripped = line.strip()
        m = header_re.match(stripped)
        if m:
            entry_date = _parse_entry_date(m.group(1), today)
            if entry_date is not None:
                # Save previous block
                if current_date is not None:
                    entries.append((current_date, current_lines))
                elif current_lines:
                    preamble = current_lines
                current_date = entry_date
                current_lines = [line]
                continue
        current_lines.append(line)

    # Flush last block
    if current_date is not None:
        entries.append((current_date, current_lines))

    new_entries = [
        "".join(block_lines)
        for entry_date, block_lines in entries
        if entry_date > cutoff_date
    ]

    if not new_entries:
        log.info(
            "No entries found after %s — nothing new to reflect on.", cutoff_date
        )
        return ""

    log.info(
        "Filtered to %d new entr%s (cutoff: %s).",
        len(new_entries),
        "y" if len(new_entries) == 1 else "ies",
        cutoff_date,
    )
    return "".join(new_entries).strip()


# ── Find latest reflection ───────────────────────────────────────────────────


def get_latest_reflection_date(drive_service) -> datetime.date | None:
    """Return the date of the most recent 'Reflection —' doc in the target folder."""
    # em-dash (—) is U+2014; use it in the search query
    query = (
        f"'{TARGET_FOLDER_ID}' in parents "
        "and name contains 'Reflection' "
        "and mimeType = 'application/vnd.google-apps.document' "
        "and trashed = false"
    )
    result = (
        drive_service.files()
        .list(
            q=query,
            fields="files(id, name, createdTime)",
            orderBy="createdTime desc",
            pageSize=20,
        )
        .execute()
    )

    files = result.get("files", [])
    if not files:
        log.info("No previous reflections found in folder — will process all entries.")
        return None

    log.info("Found %d reflection doc(s) in target folder.", len(files))

    # Try parsing the date out of the title first (most reliable)
    title_re = re.compile(r"Reflection\s*[—\-–]\s*(.+)", re.IGNORECASE)
    for f in files:
        name = f.get("name", "")
        m = title_re.search(name)
        if m:
            date_str = m.group(1).strip()
            for fmt in ("%B %d, %Y", "%b %d, %Y", "%Y-%m-%d", "%d %B %Y"):
                try:
                    parsed = datetime.datetime.strptime(date_str, fmt).date()
                    log.info("Latest reflection dated %s (from title '%s').", parsed, name)
                    return parsed
                except ValueError:
                    pass

    # Fallback: use the Drive createdTime of the most recent file
    created_str = files[0].get("createdTime", "")
    if created_str:
        try:
            parsed = datetime.datetime.fromisoformat(
                created_str.replace("Z", "+00:00")
            ).date()
            log.info(
                "Latest reflection date inferred from createdTime: %s (file: '%s').",
                parsed,
                files[0].get("name", "?"),
            )
            return parsed
        except ValueError:
            pass

    log.warning("Could not parse date from any reflection file — treating as first run.")
    return None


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

    # Determine which entries to include
    cutoff_date = get_latest_reflection_date(drive_service)
    full_doc_text = read_source_doc(docs_service)

    if not full_doc_text:
        log.warning("Source doc appears to be empty — aborting.")
        return

    doc_text = filter_entries_since(full_doc_text, cutoff_date)

    if not doc_text:
        log.info("No new entries since last reflection (%s) — nothing to do.", cutoff_date)
        return

    reflection = generate_reflection(doc_text)

    today = datetime.date.today().strftime("%B %d, %Y")
    title = f"Reflection — {today}"

    if dry_run:
        log.info("DRY RUN — skipping Google Doc creation.")
        print("\n" + "═" * 60)
        print(f"TITLE: {title}")
        if cutoff_date:
            print(f"ENTRIES SINCE: {cutoff_date}")
        else:
            print("ENTRIES: all (first run)")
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
