"""(e) Transmission Verification handler."""

import re

import structlog

from neon_puzzle.history import History

log = structlog.get_logger()

# Map topic phrases in verify prompts to keywords that match the original prompts
_TOPIC_KEYWORDS = [
    (["work experience"], ["work", "experience"]),
    (["skills"], ["skills"]),
    (["best project"], ["best", "project"]),
    (["education"], ["education"]),
    (["reason", "access"], ["reason", "access"]),
    (["reason", "granted"], ["reason", "granted"]),
    (["background"], ["background"]),
    (["deployment"], ["deployment"]),
]


def handle(text: str, history: History) -> dict:
    """Recall a specific word from an earlier response.

    NEON asks something like "Earlier you transmitted your crew member's work experience.
    Speak the 4th word of that transmission."
    """
    lower = text.lower()

    # Parse which word position
    word_position = _parse_word_position(lower)
    if word_position is None:
        raise ValueError(f"Could not determine word position from: {text}")

    # Try topic-based matching first (e.g. "your crew member's work experience")
    response_text = _find_by_topic(lower, history)

    if response_text is None:
        # Fall back to ordinal/positional matching
        response_index = _parse_response_index(lower)
        speak_responses = history.get_speak_text_responses()

        if response_index is not None and 0 <= response_index < len(speak_responses):
            response_text = speak_responses[response_index]
        elif response_index == -1 and speak_responses:
            response_text = speak_responses[-1]
        elif speak_responses:
            response_text = speak_responses[-1]
        else:
            raise ValueError("No speak_text responses in history to recall from")

    log.info(
        "verify.matched",
        response_preview=response_text[:60],
        word_position=word_position,
    )

    words = response_text.split()

    # word_position is 1-indexed
    index = word_position - 1
    if index < 0 or index >= len(words):
        raise ValueError(
            f"Word position {word_position} out of range "
            f"(response has {len(words)} words)"
        )

    word = words[index]
    return {"type": "speak_text", "text": word}


def _find_by_topic(text: str, history: History) -> str | None:
    """Try to match the verify prompt to a specific earlier response by topic."""
    for phrases, keywords in _TOPIC_KEYWORDS:
        if all(p in text for p in phrases):
            result = history.find_speak_response_by_topic(keywords)
            if result is not None:
                log.info("verify.topic_match", phrases=phrases)
                return result
    return None


def _parse_response_index(text: str) -> int | None:
    """Parse which response is being referenced (0-indexed).

    "your 2nd crew manifest transmission" → 1
    "your earlier response" → tries to get the last one
    """
    # Ordinal match: "1st", "2nd", "3rd", "4th", etc.
    ordinal_match = re.search(
        r"(\d+)(?:st|nd|rd|th)\s+(?:crew\s+manifest\s+)?(?:transmission|response|answer|reply)",
        text,
        re.IGNORECASE,
    )
    if ordinal_match:
        return int(ordinal_match.group(1)) - 1  # Convert to 0-indexed

    # "last" / "previous" / "earlier"
    if any(kw in text for kw in ["last", "previous", "earlier", "most recent"]):
        return -1  # Will be handled as last item

    return None


def _parse_word_position(text: str) -> int | None:
    """Parse the word position (1-indexed).

    "the 3rd word" → 3
    """
    match = re.search(r"(\d+)(?:st|nd|rd|th)\s+word", text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    return None
