"""Classify reconstructed prompts into checkpoint types."""

import structlog

from neon_puzzle.llm import classify_challenge

log = structlog.get_logger()


def classify(text: str) -> str:
    """Determine checkpoint type from the reconstructed prompt text.

    Keywords first (instant, reliable for known patterns), then Haiku
    tool-use for anything the keywords can't handle.
    Returns one of: "handshake", "compute", "wikipedia", "resume", "verify", "unknown"
    """
    # 1. Keyword classification (free, instant, proven correct)
    result = _keyword_classify(text)
    if result != "unknown":
        return result

    # 2. Haiku tool-use for novel prompts keywords can't handle
    log.info("classify.escalating_to_llm")
    llm_result = classify_challenge(text)
    if llm_result is not None:
        return llm_result

    return "unknown"


def _keyword_classify(text: str) -> str:
    """Keyword-based classification."""
    lower = text.lower()

    # (e) Verification -- references earlier responses
    if ("recall" in lower or "earlier" in lower or "previous" in lower) and "word" in lower:
        return "verify"

    # (b) Math -- distinctive keywords
    if "math.floor" in lower or "calculate" in lower or "compute" in lower:
        return "compute"

    # (c) Wikipedia -- distinctive phrase
    if "knowledge archive" in lower:
        return "wikipedia"

    # (d) Resume -- crew manifest keywords
    if any(kw in lower for kw in [
        "crew member", "crew manifest", "transmit crew",
        "background", "deployment", "education", "skill",
    ]):
        return "resume"

    # (a) Handshake -- identification prompts
    if any(kw in lower for kw in [
        "frequency", "authorization", "neon code",
        "vessel", "identify", "respond on",
    ]):
        return "handshake"

    return "unknown"
