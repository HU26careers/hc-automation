#!/usr/bin/env python3
"""
Test runner: reads the real Google Doc (with date filtering) OR uses built-in
demo text, then calls Claude and prints the reflection. No Google Doc is created.

Usage:
    python3 run_test.py                 # real doc + real filter  (needs token.json)
    python3 run_test.py --demo          # demo text, simulates filtering from 05.20
    python3 run_test.py --demo --no-filter  # demo text, no filtering (all entries)
"""

import os
import sys
import datetime
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

MODEL = "claude-sonnet-4-6"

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

# Demo text with date headers matching the real doc format (MM.DD)
# Simulates three entries: 05.19, 05.21, 05.23
DEMO_TEXT = """\
05.19

This week felt like a turning point. I had a client session where she broke down crying because
she finally admitted she'd been saying yes to a job she hated for three years just to feel stable.
And I sat with her and I said: "What if the thing you're most afraid to want is actually the most
reasonable thing to want?" And something clicked. She laughed, and then cried again.

I've been living in Japan for years now and sometimes I think about how moving here was the bravest
thing I ever did. And yet most people told me I was crazy. So maybe crazy is just a word people use
when they can't imagine doing what you're doing.

05.21

I've been thinking about New Era a lot. I want it to feel like a container where women give
themselves permission in a group — like the magic of not being alone in the wanting. I keep
coming back to this idea: what if ambition wasn't shameful? What if we treated desire like data?

For the podcast, I want to do an episode called "Is it crazy to want MORE when you already have enough?"
I feel like there's so much shame around not being grateful. But gratitude and desire can coexist.

05.23

I also had an idea about a post: what if I shared the story of the client (anonymized) — like,
the moment someone realizes they've been shrinking themselves for approval? That moment when
they realize the cage door was open the whole time?

Women Founders Club — I want to design a session around pricing yourself right. So many of the
women I talk to underprice because they're scared of being "too much." What if we practiced
literally saying the number out loud until it stopped feeling weird?
"""

# In the demo the "last reflection" was on 05.20, so only 05.21 and 05.23 should be processed
DEMO_CUTOFF = datetime.date(datetime.date.today().year, 5, 20)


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
    no_filter = "--no-filter" in sys.argv

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY not set. Add it to .env or export it.")
        sys.exit(1)

    if demo_mode:
        from entry_filter import filter_entries_since

        if no_filter:
            print("Demo mode — no filtering (all entries will be sent to Claude) …\n")
            doc_text = DEMO_TEXT.strip()
            cutoff = None
        else:
            print(
                f"Demo mode — simulating last reflection on {DEMO_CUTOFF} "
                f"(entries after {DEMO_CUTOFF} will be sent to Claude) …\n"
            )
            doc_text = filter_entries_since(DEMO_TEXT, DEMO_CUTOFF)

        if not doc_text:
            print("No new entries found after the demo cutoff date.")
            sys.exit(0)

        print("Entries being sent to Claude:")
        print("─" * 40)
        print(doc_text)
        print("─" * 40 + "\n")

    else:
        try:
            from reflection_job import (
                get_credentials,
                read_source_doc,
                find_last_reflection_date,
            )
            from entry_filter import filter_entries_since
            from googleapiclient.discovery import build

            creds = get_credentials()
            docs_service = build("docs", "v1", credentials=creds)
            drive_service = build("drive", "v3", credentials=creds)

            full_text = read_source_doc(docs_service)

            if no_filter:
                print("--no-filter: skipping date filtering, sending full doc …\n")
                doc_text = full_text
                cutoff = None
            else:
                cutoff = find_last_reflection_date(drive_service)
                doc_text = filter_entries_since(full_text, cutoff)

            if not doc_text:
                print(f"No new entries since {cutoff} — nothing to reflect on.")
                sys.exit(0)

            print(
                f"Sending {len(doc_text)} characters to Claude "
                f"(cutoff: {cutoff or 'none — first run'}) …\n"
            )

        except FileNotFoundError as e:
            print(f"Google auth not set up yet ({e})")
            print("Re-running in demo mode instead …\n")
            from entry_filter import filter_entries_since

            doc_text = filter_entries_since(DEMO_TEXT, DEMO_CUTOFF)
            print(
                f"Demo mode — simulating last reflection on {DEMO_CUTOFF}\n"
                "Entries being sent to Claude:"
            )
            print("─" * 40)
            print(doc_text)
            print("─" * 40 + "\n")

    print("Calling Claude for reflection …\n")
    reflection = generate_reflection(doc_text, api_key)

    today = datetime.date.today().strftime("%B %d, %Y")
    print("=" * 62)
    print(f"TEST REFLECTION OUTPUT  (would be saved as 'Reflection — {today}')")
    print("=" * 62)
    print(reflection)
    print("=" * 62)
    print("\nTest complete. No Google Doc was created.")
    print(
        "Run `python3 reflection_job.py` for the full pipeline (creates the Doc).\n"
    )


if __name__ == "__main__":
    main()
