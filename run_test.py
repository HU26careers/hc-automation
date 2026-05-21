#!/usr/bin/env python3
"""
Quick test runner: reads the source doc via Google Drive MCP credentials
OR accepts piped/pasted content, then calls Claude and prints the reflection.
Usage:
    python3 run_test.py                    # needs token.json + ANTHROPIC_API_KEY
    python3 run_test.py --demo             # uses built-in sample text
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
This week felt like a turning point. I had a client session where she broke down crying because
she finally admitted she'd been saying yes to a job she hated for three years just to feel stable.
And I sat with her and I said: "What if the thing you're most afraid to want is actually the most
reasonable thing to want?" And something clicked. She laughed, and then cried again.

I've been thinking about New Era a lot. I want it to feel like a container where women give
themselves permission in a group — like the magic of not being alone in the wanting. I keep
coming back to this idea: what if ambition wasn't shameful? What if we treated desire like data?

For the podcast, I want to do an episode called "Is it crazy to want MORE when you already have enough?"
I feel like there's so much shame around not being grateful. But gratitude and desire can coexist.

I also had an idea about a post: what if I shared the story of the client (anonymized) — like,
the moment someone realizes they've been shrinking themselves for approval? That moment when
they realize the cage door was open the whole time?

I've been living in Japan for years now and sometimes I think about how moving here was the bravest
thing I ever did. And yet most people told me I was crazy. So maybe crazy is just a word people use
when they can't imagine doing what you're doing.

Women Founders Club — I want to design a session around pricing yourself right. So many of the
women I talk to underprice because they're scared of being "too much." What if we practiced
literally saying the number out loud until it stopped feeling weird?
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

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY not set. Add it to .env or export it.")
        sys.exit(1)

    if demo_mode:
        print("Using demo text (--demo mode) …\n")
        doc_text = DEMO_TEXT.strip()
    else:
        # Try loading via full pipeline
        try:
            from reflection_job import get_credentials, read_source_doc
            from googleapiclient.discovery import build

            creds = get_credentials()
            docs_service = build("docs", "v1", credentials=creds)
            doc_text = read_source_doc(docs_service)
        except FileNotFoundError as e:
            print(f"Google auth not set up yet ({e})")
            print("Re-running in demo mode instead ...\n")
            doc_text = DEMO_TEXT.strip()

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
