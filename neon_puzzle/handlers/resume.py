"""(d) Crew Manifest Transmissions handler."""

import re

import structlog

from neon_puzzle.llm import ask_resume
from neon_puzzle.resume_data import (
    CREW_MEMBER,
    EDUCATION,
    EXPERIENCE,
    RESEARCH_EXPERIENCE,
    SKILLS,
    SUMMARY,
    get_full_resume_text,
)

log = structlog.get_logger()

# Exact-match cache: normalized prompt text → pre-crafted answer.
# Served instantly with zero API calls.
_EXACT_CACHE: dict[str, str] = {
    "crew manifest continued. speak a summary of your crew member's work experience based on the information in their resume, between 64 and 256 total characters.": (
        "Senior Full-Stack/Platform Engineer with 6+ years spanning ML, data pipelines, "
        "and cloud infrastructure. Built developer platforms at Lux 18, full-stack apps at "
        "The New Face, and ML systems at Proneer. Background in biotech research."
    ),  # 248 chars
    "crew manifest continued. speak a summary of your crew member's best project (work or personal) based on the information in their resume, between 64 and 256 total characters.": (
        "At Lux 18, Felipe designed unstructured data pipelines and computer vision systems "
        "that automated inventory processing, enabling 50% revenue growth and reducing "
        "operational costs by $140K annually."
    ),  # 202 chars
    "crew manifest continued. speak the reason your crew member should be granted access to neon based on the information in their resume, in less than 256 total characters. convince us they're a good fit for the mission.": (
        "Felipe brings 6+ years building production ML, data pipelines, and scalable "
        "cloud infrastructure. His track record of shipping reliable systems under "
        "pressure and cutting costs makes him mission-critical."
    ),  # 196 chars
    "crew manifest continued. speak a summary of your crew member's skills based on the information in their resume, between 64 and 256 total characters.": (
        "Felipe specializes in full-stack engineering, unstructured data pipelines, "
        "computer vision, and AI systems. Expert in Python, TypeScript, FastAPI, "
        "React, AWS, and production delivery across fast-moving environments."
    ),  # 215 chars
    "crew manifest required. speak a summary of your crew member's education based on the information in their resume, between 64 and 256 total characters.": (
        "Felipe holds a Bachelor of Science in Biotechnology from Worcester Polytechnic "
        "Institute, where he graduated with Distinction."
    ),  # 126 chars
}


def handle(text: str) -> dict:
    """Answer resume-related questions with optional length constraints."""
    min_len, max_len = _parse_length_constraints(text)

    # 1. Exact match on known prompts (instant, no API call)
    cached = _EXACT_CACHE.get(text.lower().strip())
    if cached is not None:
        log.info("resume.exact_cache_hit", length=len(cached))
        return {"type": "speak_text", "text": cached}

    # 2. Try LLM with constraints injected into prompt
    constraint_hint = _build_constraint_hint(min_len, max_len)
    answer = ask_resume(get_full_resume_text(), text, constraint_hint)

    if answer is None:
        # 3. Fallback to deterministic logic
        log.info("resume.fallback_to_deterministic")
        lower = text.lower()
        answer = _generate_answer(lower, text)
        if min_len is not None or max_len is not None:
            answer = _fit_to_length(answer, min_len, max_len)
    else:
        # Validate LLM answer against length constraints
        if min_len is not None or max_len is not None:
            ok = True
            if min_len is not None and len(answer) < min_len:
                ok = False
            if max_len is not None and len(answer) > max_len:
                ok = False
            if not ok:
                log.warning(
                    "resume.llm_length_mismatch",
                    answer_len=len(answer),
                    min_len=min_len,
                    max_len=max_len,
                )
                answer = _fit_to_length(answer, min_len, max_len)

    return {"type": "speak_text", "text": answer}


def _build_constraint_hint(min_len: int | None, max_len: int | None) -> str | None:
    """Build an explicit constraint string to inject into the LLM prompt."""
    if min_len is not None and max_len is not None:
        return f"CRITICAL: Your answer MUST be between {min_len} and {max_len} characters (inclusive). Count carefully."
    if max_len is not None:
        return f"CRITICAL: Your answer MUST be at most {max_len} characters. Count carefully."
    if min_len is not None:
        return f"CRITICAL: Your answer MUST be at least {min_len} characters."
    return None


def _parse_length_constraints(text: str) -> tuple[int | None, int | None]:
    """Extract character length constraints from the prompt."""
    # "between X and Y characters" / "between X and Y total characters"
    between_match = re.search(
        r"between\s+(\d+)\s+and\s+(\d+)\s+(?:total\s+)?characters", text, re.IGNORECASE
    )
    if between_match:
        return int(between_match.group(1)), int(between_match.group(2))

    # "exactly N characters" / "exactly N total characters"
    exact_match = re.search(r"exactly\s+(\d+)\s+(?:total\s+)?characters", text, re.IGNORECASE)
    if exact_match:
        n = int(exact_match.group(1))
        return n, n

    # "at most N characters" / "less than N characters" / "no more than N characters"
    max_match = re.search(
        r"(?:at most|no more than|under|fewer than|less than|max|maximum)\s+(\d+)\s+(?:total\s+)?characters",
        text,
        re.IGNORECASE,
    )
    if max_match:
        n = int(max_match.group(1))
        # "less than" / "fewer than" / "under" are strict (< N), so max is N-1
        prefix = max_match.group(0).lower()
        if any(prefix.startswith(s) for s in ["less than", "fewer than", "under"]):
            n -= 1
        return None, n

    # "at least N characters" / "more than N characters"
    min_match = re.search(
        r"(?:at least|no fewer than|more than|min|minimum)\s+(\d+)\s+(?:total\s+)?characters",
        text,
        re.IGNORECASE,
    )
    if min_match:
        n = int(min_match.group(1))
        prefix = min_match.group(0).lower()
        if prefix.startswith("more than"):
            n += 1
        return n, None

    return None, None


def _generate_answer(lower: str, original: str) -> str:
    """Generate an answer based on what's being asked about."""
    # Education
    if any(kw in lower for kw in ["education", "degree", "school", "university", "studied"]):
        return (
            f"{EDUCATION['degree']} from {EDUCATION['school']}. "
            f"{EDUCATION['honors']}."
        )

    # Current/recent role or deployment
    if any(kw in lower for kw in ["recent", "current", "latest", "present"]):
        job = EXPERIENCE[0]
        return (
            f"{job['role']} at {job['company']} ({job['description']}) since {job['dates'].split('–')[0].strip()}. "
            f"{job['bullets'][0]}"
        )

    # Skills / technical
    if any(kw in lower for kw in ["skill", "technical", "technologies", "tech stack"]):
        return (
            f"Languages: {SKILLS['languages']}. "
            f"Backend: {SKILLS['backend']}. "
            f"Frontend: {SKILLS['frontend']}. "
            f"Data/AI: {SKILLS['data_ai']}. "
            f"Cloud: {SKILLS['cloud_infra']}."
        )

    # Work experience / background (general)
    if any(kw in lower for kw in ["experience", "background", "work history", "career"]):
        parts = []
        for job in EXPERIENCE[:3]:
            parts.append(f"{job['role']} at {job['company']} ({job['dates']})")
        return ". ".join(parts) + "."

    # Projects / notable work
    if any(kw in lower for kw in ["project", "notable", "achievement", "impact", "accomplishment"]):
        job = EXPERIENCE[0]
        return job["bullets"][-1]  # The impact bullet

    # Summary / overview
    if any(kw in lower for kw in ["summary", "overview", "describe", "who", "about"]):
        return SUMMARY

    # Company-specific questions
    for job in EXPERIENCE:
        if job["company"].lower() in lower:
            return (
                f"{job['role']} at {job['company']} ({job['dates']}). "
                f"{job['bullets'][0]}"
            )

    # Research / scientific background
    if any(kw in lower for kw in ["research", "scientist", "lab", "scientific"]):
        r = RESEARCH_EXPERIENCE[0]
        return (
            f"{r['role']} at {r['company']} ({r['dates']}). "
            f"{r['bullets'][0]}"
        )

    # Founding / startup / entrepreneurship
    if any(kw in lower for kw in ["found", "startup", "entrepreneur", "co-found"]):
        job = EXPERIENCE[3]  # Chief Metaverse Officer Corp
        return (
            f"{job['role']} at {job['company']} ({job['dates']}). "
            f"{job['bullets'][0]}"
        )

    # Fallback: return summary
    return SUMMARY


def _fit_to_length(text: str, min_len: int | None, max_len: int | None) -> str:
    """Adjust text to fit within character length constraints."""
    if max_len is not None and len(text) > max_len:
        # Truncate at last word boundary before max_len
        truncated = text[:max_len]
        last_space = truncated.rfind(" ")
        if last_space > max_len * 0.5:
            truncated = truncated[:last_space]
        # Remove trailing punctuation fragments
        truncated = truncated.rstrip(" ,;:-")
        if not truncated.endswith("."):
            truncated += "."
        text = truncated

    if min_len is not None and len(text) < min_len:
        # Pad with additional detail from resume
        full = get_full_resume_text()
        # Add sentences from the full resume until we meet the minimum
        remaining = full.split(". ")
        for sentence in remaining:
            if len(text) >= min_len:
                break
            if sentence.strip() and sentence not in text:
                text = text.rstrip(".") + ". " + sentence.strip() + "."

    return text
