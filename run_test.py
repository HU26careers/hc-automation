#!/usr/bin/env python3
"""
Test runner for the reflection pipeline.

Modes
-----
  --demo            Use built-in sample text (no Google credentials needed).
                    Simulates a previous reflection dated 05.19 so the filter
                    is exercised — only entries after 05.19 are sent to Claude.
  --demo-all        Use built-in sample text but treat all entries as new
                    (no previous reflection cutoff).
  (no flag)         Read the live Google Doc and check the folder for the
                    last reflection date, just like the real job.

In all modes the Anthropic API is called for real and the reflection is
printed to stdout. No Google Doc is created.

Usage
-----
  python3 run_test.py --demo
  python3 run_test.py --demo-all
  python3 run_test.py          # needs token.json + ANTHROPIC_API_KEY
"""

import os
import sys
import datetime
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
    "📣  Content ready to be born (highlight ideas with post potential and suggest a format: "
    "carousel, story, LinkedIn post, podcast topic), "
    "🗂 Capture + Next Steps (structure her ideas with a suggested home for each: "
    "New Era, Is It Crazy Podcast, 1:1 offer, Women Founders Club, "
    "Content Bank for Instagram, Content Bank for LinkedIn)."
)

# Sample ideas doc with multiple dated entries.
# In demo mode the cutoff is 05.19, so only 05.20 and 05.22 entries are sent.
DEMO_TEXT = """05.15
Had a call with a potential New Era participant. She kept saying "I don't know if I'm ready." I told her readiness is a myth — action creates readiness. She signed up at the end of the call. That felt important to capture.

05.19
Thinking about the Women Founders Club pricing session. So many women I know still feel like asking for real money is aggressive. What if we practiced saying the price out loud, ten times, until it felt boring? Could be a whole workshop format.

05.20
Client had a breakthrough today — she'd been trying to get her manager's approval for a project for six months. We reframed it: what if she just started? She left the call with a 30-day plan. The cage door was open the whole time.

I want to write a LinkedIn post about this. Something like: "The permission you're waiting for is not coming. Here's what to do instead." Short, punchy. Carousel maybe?

05.22
Podcast episode idea: "Is it crazy to want MORE when you already have enough?" There's so much shame around ambition when life looks fine on paper. But gratitude and desire aren't opposites — they can live together. I want to explore that.

Also: the move to Japan keeps coming up in client conversations as a reference point. Maybe an episode or a post about how the bravest thing I ever did was the thing everyone called crazy. Full circle with the podcast name.
"""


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
    demo_all = "--demo-all" in sys.argv

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY not set. Add it to .env or export it.")
        sys.exit(1)

    if demo_mode or demo_all:
        from reflection_job import filter_entries_since

        cutoff = datetime.date(datetime.date.today().year, 5, 19) if demo_mode else None

        if cutoff:
            print(f"Demo mode — simulating last reflection date: {cutoff.strftime('%B %d, %Y')}")
            print(f"Only entries after {cutoff} will be processed.\n")
        else:
            print("Demo-all mode — no cutoff, processing all entries.\n")

        doc_text = filter_entries_since(DEMO_TEXT.strip(), cutoff)

        if not doc_text:
            print("No new entries found after the cutoff. Nothing to reflect on.")
            sys.exit(0)

    else:
        # Live mode: read from Google and check the folder for the last reflection
        try:
            from reflection_job import (
                get_credentials,
                read_source_doc,
                get_last_reflection_date,
                filter_entries_since,
            )
            from googleapiclient.discovery import build

            creds = get_credentials()
            docs_service = build("docs", "v1", credentials=creds)
            drive_service = build("drive", "v3", credentials=creds)

            last_date = get_last_reflection_date(drive_service)
            full_text = read_source_doc(docs_service)
            doc_text = filter_entries_since(full_text, last_date)

            if not doc_text:
                print(f"No new entries since {last_date} — nothing to reflect on.")
                sys.exit(0)

        except FileNotFoundError as e:
            print(f"Google auth not set up ({e})")
            print("Tip: run `python3 setup_oauth.py` to authenticate.")
            print("     Or use --demo to test without Google credentials.\n")
            sys.exit(1)

    print("Calling Claude for reflection …\n")
    reflection = generate_reflection(doc_text, api_key)

    print("=" * 62)
    print("TEST REFLECTION OUTPUT")
    print("=" * 62)
    print(reflection)
    print("=" * 62)
    print("\nTest complete. No Google Doc was created.")
    print("Run `python3 reflection_job.py` for the full pipeline (creates the Doc).")


if __name__ == "__main__":
    main()
