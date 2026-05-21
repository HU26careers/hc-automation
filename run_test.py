#!/usr/bin/env python3
"""
Quick test runner: reads the real source doc (needs token.json + ANTHROPIC_API_KEY)
or uses built-in demo text. Shows the reflection without creating a Google Doc.

Usage:
    python3 run_test.py                         # real doc, all entries
    python3 run_test.py --cutoff 2025-05-14     # real doc, only entries after date
    python3 run_test.py --demo                  # built-in sample text
    python3 run_test.py --demo --cutoff 05.19   # demo text, only entries after 05.19
"""

import datetime
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

MODEL = "claude-sonnet-4-20250514"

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

# Demo text with multiple dated entries so date-filtering can be demonstrated
DEMO_TEXT = """05.14
This week felt like a turning point. I had a client session where she broke down crying because
she finally admitted she'd been saying yes to a job she hated for three years just to feel stable.
And I sat with her and I said: "What if the thing you're most afraid to want is actually the most
reasonable thing to want?" And something clicked. She laughed, and then cried again.

05.16
I've been thinking about New Era a lot. I want it to feel like a container where women give
themselves permission in a group — like the magic of not being alone in the wanting. I keep
coming back to this idea: what if ambition wasn't shameful? What if we treated desire like data?

05.19
For the podcast, I want to do an episode called "Is it crazy to want MORE when you already have enough?"
I feel like there's so much shame around not being grateful. But gratitude and desire can coexist.

I also had an idea about a post: what if I shared the story of the client (anonymized) — like,
the moment someone realizes they've been shrinking themselves for approval? That moment when
they realize the cage door was open the whole time?

05.21
I've been living in Japan for years now and sometimes I think about how moving here was the bravest
thing I ever did. And yet most people told me I was crazy. So maybe crazy is just a word people use
when they can't imagine doing what you're doing.

Women Founders Club — I want to design a session around pricing yourself right. So many of the
women I talk to underprice because they're scared of being "too much." What if we practiced
literally saying the number out loud until it stopped feeling weird?
"""


def parse_cutoff_arg(raw: str) -> datetime.date | None:
    """Parse --cutoff value: accepts YYYY-MM-DD, MM.DD, or MM/DD."""
    raw = raw.strip()
    today = datetime.date.today()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.datetime.strptime(raw, fmt).date()
        except ValueError:
            pass
    # MM.DD or MM/DD — assume current year, fall back to previous
    m = re.match(r"^(\d{1,2})[./](\d{2})$", raw)
    if m:
        month, day = int(m.group(1)), int(m.group(2))
        for year in [today.year, today.year - 1]:
            try:
                candidate = datetime.date(year, month, day)
                if candidate <= today:
                    return candidate
            except ValueError:
                pass
    return None


def generate_reflection(doc_text: str, api_key: str) -> str:
    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
    message = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": doc_text}],
    )
    return message.content[0].text


def main():
    demo_mode = "--demo" in sys.argv

    # Parse optional --cutoff YYYY-MM-DD / MM.DD
    cutoff_date: datetime.date | None = None
    if "--cutoff" in sys.argv:
        idx = sys.argv.index("--cutoff")
        if idx + 1 < len(sys.argv):
            cutoff_date = parse_cutoff_arg(sys.argv[idx + 1])
            if cutoff_date is None:
                print(f"ERROR: Could not parse --cutoff '{sys.argv[idx + 1]}'")
                sys.exit(1)

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY not set. Add it to .env or export it.")
        sys.exit(1)

    if demo_mode:
        print("Using demo text (--demo mode) …\n")
        doc_text = DEMO_TEXT.strip()
    else:
        try:
            from reflection_job import get_credentials, read_source_doc
            from googleapiclient.discovery import build

            creds = get_credentials()
            docs_service = build("docs", "v1", credentials=creds)
            doc_text = read_source_doc(docs_service)
        except FileNotFoundError as e:
            print(f"Google auth not set up yet ({e})")
            print("Falling back to demo mode …\n")
            demo_mode = True
            doc_text = DEMO_TEXT.strip()

    # Apply date filter
    from reflection_job import filter_entries_since

    if cutoff_date:
        print(f"Filtering entries after: {cutoff_date}\n")
        doc_text = filter_entries_since(doc_text, cutoff_date)
    else:
        # When running without --cutoff in demo mode, show all entries
        # In real mode, check the folder for the last reflection date
        if not demo_mode:
            try:
                from reflection_job import get_credentials, get_latest_reflection_date
                from googleapiclient.discovery import build

                creds = get_credentials()
                drive_service = build("drive", "v3", credentials=creds)
                cutoff_date = get_latest_reflection_date(drive_service)
                if cutoff_date:
                    print(f"Last reflection found: {cutoff_date}. Filtering entries after that date.\n")
                    doc_text = filter_entries_since(doc_text, cutoff_date)
                else:
                    print("No previous reflections found — using all entries.\n")
            except Exception as e:
                print(f"Could not check for previous reflections ({e}) — using all entries.\n")

    if not doc_text:
        print("No new entries found since last reflection. Nothing to reflect on.")
        print("Use --cutoff MM.DD to test with a specific cutoff, or --demo for sample data.")
        sys.exit(0)

    print("Calling Claude for reflection …\n")
    reflection = generate_reflection(doc_text, api_key)

    print("=" * 62)
    print("TEST REFLECTION OUTPUT")
    if cutoff_date:
        print(f"(entries after {cutoff_date})")
    print("=" * 62)
    print(reflection)
    print("=" * 62)
    print("\nTest complete. No Google Doc was created.")
    print(
        "Run `python3 reflection_job.py` for the full pipeline (creates the Doc).\n"
        "Run `python3 reflection_job.py --dry-run` to preview without saving."
    )


if __name__ == "__main__":
    main()
