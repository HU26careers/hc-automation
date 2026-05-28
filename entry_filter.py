"""
Date-based filtering for the ideas doc.
No external dependencies — safe to import anywhere.
"""

import re
import datetime
import logging
from typing import Optional

log = logging.getLogger(__name__)

# Matches lines like "05.21" used as date headers in the ideas doc
_ENTRY_DATE_RE = re.compile(r"^\d{2}\.\d{2}$")


def parse_mmdd(mmdd: str) -> Optional[datetime.date]:
    """
    Convert 'MM.DD' to a date. Uses current year; steps back one year if
    the resulting date would be in the future (handles year-end entries).
    """
    try:
        month, day = int(mmdd[:2]), int(mmdd[3:5])
        today = datetime.date.today()
        candidate = datetime.date(today.year, month, day)
        if candidate > today:
            candidate = datetime.date(today.year - 1, month, day)
        return candidate
    except (ValueError, IndexError):
        return None


def filter_entries_since(
    full_text: str, cutoff: Optional[datetime.date]
) -> str:
    """
    Split the ideas doc by date headers (lines matching MM.DD) and return
    only the entries whose date is strictly after *cutoff*.
    If cutoff is None, return the full text unchanged.
    """
    if cutoff is None:
        return full_text

    lines = full_text.splitlines(keepends=True)

    sections: list = []  # list of (date | None, [str])
    current_date: Optional[datetime.date] = None
    current_lines: list = []

    for line in lines:
        stripped = line.strip()
        if _ENTRY_DATE_RE.match(stripped):
            sections.append((current_date, current_lines))
            current_date = parse_mmdd(stripped)
            current_lines = [line]
        else:
            current_lines.append(line)

    sections.append((current_date, current_lines))

    new_entries = []
    skipped = 0
    kept = 0
    for entry_date, entry_lines in sections:
        if entry_date is None:
            continue  # undated preamble
        if entry_date > cutoff:
            new_entries.extend(entry_lines)
            kept += 1
        else:
            skipped += 1

    log.info("Entry filter: %d new (after %s), %d skipped.", kept, cutoff, skipped)
    return "".join(new_entries).strip()
