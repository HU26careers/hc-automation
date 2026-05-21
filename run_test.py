#!/usr/bin/env python3
"""
Quick test runner for the reflection pipeline.

Usage:
    python3 run_test.py          # reads the real Google Doc, applies date filtering, calls Claude
    python3 run_test.py --demo   # uses built-in sample text (no Google credentials needed)

In both cases no Google Doc is created — output is printed to the terminal only.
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

# Sample entries with MM.DD headers matching the source doc format
DEMO_TEXT = """05.19
This week felt like a turning point. I had a client session where she broke down crying because
she finally admitted she'd been saying yes to a job she hated for three years just to feel stable.
I said: "What if the thing you're most afraid to want is actually the most reasonable thing to want?"
Something clicked. She laughed, and then cried again.

I've been thinking about New Era a lot. I want it to feel like a container where women give
themselves permission in a group — like the magic of not being alone in the wanting. What if
ambition wasn't shameful? What if we treated desire like data?

05.21
For the podcast, I want to do an episode called "Is it crazy to want MORE when you already have enough?"
There's so much shame around not being grateful. But gratitude and desire can coexist.

I had an idea for a post: the moment a client realizes they've been shrinking themselves for
approval. That moment when they realize the cage door was open the whole time.

I've been in Japan for years and moving here was the bravest thing I ever did. Most people told
me I was crazy. So maybe crazy is just a word people use when they can't imagine doing what you're doing.

Women Founders Club — I want to design a session around pricing yourself right. So many women
I talk to underprice because they're scared of being "too much." What if we practiced literally
saying the number out loud until it stopped feeling weird?
"""


def _generate_direct(doc_text: str, api_key: str) -> str:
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

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY not set. Add it to .env or export it.")
        sys.exit(1)

    if demo_mode:
        print("─" * 62)
        print("DEMO MODE — built-in sample text, no Google credentials needed.")
        print("─" * 62 + "\n")
        print("Calling Claude for reflection …\n")
        reflection = _generate_direct(DEMO_TEXT.strip(), api_key)
        print("=" * 62)
        print("DEMO REFLECTION OUTPUT")
        print("=" * 62)
        print(reflection)
        print("=" * 62)
        print("\nTest complete. No Google Doc was created.")
    else:
        # Full dry run: reads real doc, applies date filtering, calls Claude — no Doc created
        print("Running full pipeline dry run (reads real Google Doc, no Doc created) …\n")
        try:
            from reflection_job import run
        except ImportError as e:
            print(f"ERROR: Could not import reflection_job: {e}")
            sys.exit(1)
        run(dry_run=True)

    print("\nTo run the full pipeline and create the Google Doc:")
    print("    python3 reflection_job.py")


if __name__ == "__main__":
    main()
