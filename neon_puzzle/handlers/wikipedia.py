"""(c) Knowledge Archive Query handler."""

import re
from urllib.parse import quote

import httpx
import structlog

from neon_puzzle.llm import parse_wikipedia_query

log = structlog.get_logger()


def handle(text: str) -> dict:
    """Fetch a Wikipedia summary and return the Nth word."""
    parsed = parse_wikipedia_query(text)
    if parsed is not None:
        title, position = parsed
        log.info("wikipedia.llm_parsed", title=title, position=position)
    else:
        log.info("wikipedia.fallback_to_regex")
        title, position = _parse_query(text)

    # Strip surrounding quotes/whitespace that LLM or regex might leave
    title = title.strip("'\"` ")
    summary = _fetch_summary(title)
    words = summary.split()

    # Position is 1-indexed ("8th word" = index 7)
    index = position - 1
    if index < 0 or index >= len(words):
        raise ValueError(
            f"Word position {position} out of range (summary has {len(words)} words)"
        )

    word = words[index]
    return {"type": "speak_text", "text": word}


def _parse_query(text: str) -> tuple[str, int]:
    """Extract the Wikipedia title and word position from the prompt.

    Example: "Speak the 8th word in the knowledge archive entry for Saturn."
    Returns: ("Saturn", 8)
    """
    # Extract word position (Nth)
    pos_match = re.search(r"(\d+)(?:st|nd|rd|th)\s+word", text, re.IGNORECASE)
    if not pos_match:
        raise ValueError(f"Could not find word position in: {text}")
    position = int(pos_match.group(1))

    # Extract title -- try quoted title first (e.g. 'Titan_(moon)')
    title_match = re.search(r"['\"]([^'\"]+)['\"]", text)
    if not title_match:
        # After "entry for" / "summary for"
        title_match = re.search(
            r"(?:entry|summary|archive)\s+(?:for|about)\s+(.+?)(?:[,.\s]|$)",
            text,
            re.IGNORECASE,
        )
    if not title_match:
        title_match = re.search(r"for\s+(.+?)[\.\"\s]*$", text, re.IGNORECASE)

    if not title_match:
        raise ValueError(f"Could not find title in: {text}")

    title = title_match.group(1).strip().rstrip(".")
    return title, position


def _fetch_summary(title: str) -> str:
    """Fetch the summary extract from Wikipedia REST API."""
    encoded_title = quote(title, safe="")
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{encoded_title}"

    headers = {
        "User-Agent": "NeonPuzzleSolver/1.0 (https://github.com/circlenaut; contact@circlenaut.com)",
    }
    response = httpx.get(url, headers=headers, follow_redirects=True, timeout=2.5)
    response.raise_for_status()

    data = response.json()
    return data.get("extract", "")
