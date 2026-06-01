#!/usr/bin/env python3
"""
Quick test runner: reads the source doc & checks last reflection via Google APIs,
then calls Claude and prints the reflection. No Google Doc is created.

Usage:
    python3 run_test.py                    # full pipeline (needs token.json + ANTHROPIC_API_KEY)
    python3 run_test.py --demo             # uses built-in sample text (no credentials needed)
    python3 run_test.py --show-filter      # shows which entries would be processed, then exits
"""

import os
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

DEMO_TEXT = """
06.01

Today, Monday, was about the Women Founders Club and the monthly email that's on track.
Tomorrow it's Tuesday. The focus of the day is content review on LinkedIn and also content
planning for the next month. The energy I'm approaching content from: "I'm already successful"
means there's nothing I have to do. These automations are getting better and better — Google
Calendar creates the inputs for me. Like a VA already. I want to celebrate that.

05.29

LinkedIn header idea: "Helping ambitious professionals transition to the next level of their career and life."
Newsletter idea: nervous system regulation. My story — I hit a month of zero revenues when I
had family depending on me financially. What I learned: how to feel safe even when results
aren't coming. The external strategy is not the only thing. Success is 80% an inner game.

05.27

ROADMAP TO 6 FIGURES REFLECTION. I updated my six-figure entrepreneur standards. I want to make
this my focus for the next month. Hook idea: "Two speakers. Same expertise. Same experience.
One charges $7K. Another easily charges $22K." Museum of IT WON'T WORK OF YOUR LIFE.
Things I said couldn't happen… watch me until it became true.

05.22

DEFY NOTES. Overcompensating is different than clarity. IG ideas: my husband didn't agree to me
investing in coaching for 3 years. Roberto's call — vision is the power that makes you overcome
difficulties. I realized I am so lucky because I had exactly that thought before starting my business.
The conversation with Adele about energy leaks. The sneakiest thought I still have: "I have to work."
That single thought is the lingering cause of stress. Wanted to speak about this for entrepreneurs.

05.21

Reading Victorio's post made me want to speak more about the value of staying when things are
uncomfortable. Personal reflection: I don't speak enough about my relationship with Alberto.
Client reflection: Roberto is not only thinking about but after yesterday is convinced this is
something he has to try. He is a completely different person — the same option he's reacting
to in a completely different way, feeling lighter and empowered. Gratitude for my dad and how
he instilled belief in me from a very young age.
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
    show_filter = "--show-filter" in sys.argv

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key and not show_filter:
        print("ERROR: ANTHROPIC_API_KEY not set. Add it to .env or export it.")
        sys.exit(1)

    last_date = None
    doc_text = None

    if not demo_mode:
        try:
            from reflection_job import (
                get_credentials,
                read_source_doc,
                find_last_reflection_date,
                filter_entries_since,
            )
            from googleapiclient.discovery import build

            creds = get_credentials()
            docs_service = build("docs", "v1", credentials=creds)
            drive_service = build("drive", "v3", credentials=creds)

            last_date = find_last_reflection_date(drive_service)
            raw_text = read_source_doc(docs_service)
            doc_text = filter_entries_since(raw_text, last_date)

        except FileNotFoundError as e:
            print(f"Google auth not set up yet ({e})")
            print("Falling back to demo mode …\n")
            demo_mode = True

    if demo_mode:
        from reflection_job import filter_entries_since
        doc_text = filter_entries_since(DEMO_TEXT.strip(), last_date)
        print("Using demo text …\n")

    if show_filter:
        print("=" * 62)
        print("ENTRIES THAT WOULD BE PROCESSED")
        if last_date:
            print(f"(entries newer than {last_date})")
        else:
            print("(no previous reflection — all entries included)")
        print("=" * 62)
        print(doc_text or "(none)")
        print("=" * 62)
        print("\nRun without --show-filter to generate the reflection.")
        return

    print("Calling Claude for reflection …\n")
    reflection = generate_reflection(doc_text, api_key)

    print("=" * 62)
    print("TEST REFLECTION OUTPUT")
    if last_date:
        print(f"(entries since {last_date})")
    else:
        print("(all entries — first run)")
    print("=" * 62)
    print(reflection)
    print("=" * 62)
    print("\nTest complete. No Google Doc was created.")
    print("Run `python3 reflection_job.py` for the full pipeline (creates the Doc).")


if __name__ == "__main__":
    main()
