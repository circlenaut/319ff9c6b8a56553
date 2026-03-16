"""Claude Haiku integration for LLM-assisted handlers."""

import os
import time

import structlog

log = structlog.get_logger()

MODEL = "claude-haiku-4-5-20251001"
MAX_TOKENS_CLASSIFY = 64
MAX_TOKENS_COMPUTE = 100
MAX_TOKENS_RESUME = 300
MAX_TOKENS_WIKIPEDIA = 100

# ── Tool-use classification ──────────────────────────────────────────────────
# Each tool corresponds to a handler. Haiku picks which tool matches the prompt.
CLASSIFY_TOOLS = [
    {
        "name": "handshake",
        "description": (
            "Signal handshake and vessel identification. Use when the prompt asks to "
            "respond on a frequency, enter an authorization code, identify the vessel, "
            "or transmit a code followed by the pound key."
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "compute",
        "description": (
            "Mathematical computation. Use when the prompt asks to calculate, compute, "
            "or evaluate an arithmetic expression (may include Math.floor, +, -, *, /, %)."
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "wikipedia",
        "description": (
            "Knowledge archive / encyclopedia lookup. Use when the prompt asks for a "
            "specific word from a knowledge archive entry, encyclopedia article, or "
            "Wikipedia-style summary about a topic."
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "resume",
        "description": (
            "Crew manifest / resume questions. Use when the prompt asks about a crew "
            "member's work experience, education, skills, background, deployment history, "
            "or any information from their resume."
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "verify",
        "description": (
            "Transmission verification / recall. Use when the prompt asks to recall, "
            "repeat, or verify a specific word from an earlier response or previous "
            "transmission that was already sent."
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
]

CLASSIFY_SYSTEM = (
    "You are a message classifier for a spaceship authentication protocol. "
    "The user will give you a challenge prompt. Pick the single tool that best "
    "matches what the prompt is asking for."
)

_client = None
_initialized = False


def _get_client():
    """Return the Anthropic client, or None if unavailable."""
    global _client, _initialized
    if _initialized:
        return _client
    _initialized = True

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        log.warning("llm.no_api_key")
        return None

    try:
        import anthropic

        _client = anthropic.Anthropic(
            api_key=api_key, timeout=3.0, max_retries=0
        )
        log.info("llm.client_initialized", model=MODEL)
    except Exception:
        log.exception("llm.client_init_failed")

    return _client


RESUME_SYSTEM_PROMPT = """\
You are an AI co-pilot answering questions about a crew member during a \
spaceship authentication protocol. You will be given the crew member's full \
resume and a question from the ship's AI (NEON).

Rules:
- Answer ONLY from the resume content provided. Do not invent facts.
- Be concise and direct. No preamble, no "Based on the resume..." openings.
- If the question specifies a character length constraint (e.g. "between X \
and Y characters"), your answer MUST be between X and Y characters inclusive. \
Count carefully. This is critical -- wrong length fails the checkpoint.
- Return ONLY the answer text. No quotes, no JSON, no markdown.
- Write in third person about the crew member (e.g. "Felipe designed..." not \
"I designed...").
"""

WIKIPEDIA_SYSTEM_PROMPT = """\
You are a query parser. Given a prompt about a "knowledge archive entry", \
extract exactly two things:
1. The article title (the subject to look up)
2. The word position (the Nth word requested)

Return your answer as exactly two lines, nothing else:
TITLE: <article title>
POSITION: <integer>

Examples:
- Input: "Speak the 8th word in the knowledge archive entry for Saturn."
  Output:
  TITLE: Saturn
  POSITION: 8

- Input: "What is the 3rd word in the knowledge archive entry for United States?"
  Output:
  TITLE: United States
  POSITION: 3

Do not include quotes or periods in the title. Return exactly the two lines.
"""


def ask_resume(resume_text: str, neon_prompt: str, constraint_hint: str | None = None) -> str | None:
    """Ask Claude to answer a resume question. Returns answer text or None."""
    client = _get_client()
    if client is None:
        return None

    user_content = f"=== CREW MEMBER RESUME ===\n{resume_text}\n\n=== NEON'S QUESTION ===\n{neon_prompt}"
    if constraint_hint:
        user_content += f"\n\n=== CONSTRAINT ===\n{constraint_hint}"

    t0 = time.monotonic()
    try:
        message = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS_RESUME,
            system=RESUME_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}],
        )
        elapsed = time.monotonic() - t0
        answer = message.content[0].text.strip()
        log.info(
            "llm.resume_answer",
            elapsed_s=round(elapsed, 2),
            length=len(answer),
            answer=answer[:120],
        )
        return answer
    except Exception as exc:
        elapsed = time.monotonic() - t0
        log.error(
            "llm.resume_failed",
            elapsed_s=round(elapsed, 2),
            error=str(exc)[:200],
        )
        return None


def classify_challenge(text: str) -> str | None:
    """Use Haiku tool-use to classify a challenge prompt.

    Returns one of: "handshake", "compute", "wikipedia", "resume", "verify"
    or None if classification fails.
    """
    client = _get_client()
    if client is None:
        return None

    t0 = time.monotonic()
    try:
        message = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS_CLASSIFY,
            system=CLASSIFY_SYSTEM,
            messages=[{"role": "user", "content": text}],
            tools=CLASSIFY_TOOLS,
            tool_choice={"type": "any"},
        )
        elapsed = time.monotonic() - t0

        # tool_choice="any" guarantees a tool_use block
        for block in message.content:
            if block.type == "tool_use":
                tool_name = block.name
                log.info(
                    "llm.classify",
                    elapsed_s=round(elapsed, 2),
                    tool=tool_name,
                )
                return tool_name

        log.warning("llm.classify_no_tool", elapsed_s=round(elapsed, 2))
        return None
    except Exception as exc:
        elapsed = time.monotonic() - t0
        log.error(
            "llm.classify_failed",
            elapsed_s=round(elapsed, 2),
            error=str(exc)[:200],
        )
        return None


COMPUTE_SYSTEM_PROMPT = """\
You are an expression extractor. Given a prompt that contains a math expression, \
extract ONLY the mathematical expression. Return nothing else -- no explanation, \
no words, just the raw expression exactly as written.

Examples:
- Input: "Compute the fuel consumption rate and transmit the result: (Math.floor((120293 * 871426) / (7871 + 8946)) + (69655 % 836)) % 1219"
  Output: (Math.floor((120293 * 871426) / (7871 + 8946)) + (69655 % 836)) % 1219

- Input: "Calculate 42 + 7 * 3 and transmit the result."
  Output: 42 + 7 * 3

Return ONLY the expression. No quotes, no backticks, no explanation.\
"""


def parse_math_expression(neon_prompt: str) -> str | None:
    """Ask Claude to extract a math expression from a prompt. Returns expression string or None."""
    client = _get_client()
    if client is None:
        return None

    t0 = time.monotonic()
    try:
        message = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS_COMPUTE,
            system=COMPUTE_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": neon_prompt}],
        )
        elapsed = time.monotonic() - t0
        expr = message.content[0].text.strip()
        log.info("llm.compute_parsed", elapsed_s=round(elapsed, 2), expr=expr[:120])
        return expr
    except Exception as exc:
        elapsed = time.monotonic() - t0
        log.error(
            "llm.compute_parse_failed",
            elapsed_s=round(elapsed, 2),
            error=str(exc)[:200],
        )
        return None


def parse_wikipedia_query(neon_prompt: str) -> tuple[str, int] | None:
    """Ask Claude to extract article title + word position. Returns (title, position) or None."""
    client = _get_client()
    if client is None:
        return None

    t0 = time.monotonic()
    try:
        message = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS_WIKIPEDIA,
            system=WIKIPEDIA_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": neon_prompt}],
        )
        elapsed = time.monotonic() - t0
        raw = message.content[0].text.strip()
        log.info("llm.wikipedia_parse_raw", elapsed_s=round(elapsed, 2), raw=raw)

        title = None
        position = None
        for line in raw.splitlines():
            line = line.strip()
            if line.upper().startswith("TITLE:"):
                title = line.split(":", 1)[1].strip().rstrip(".")
            elif line.upper().startswith("POSITION:"):
                position = int(line.split(":", 1)[1].strip())

        if title and position is not None:
            log.info("llm.wikipedia_parsed", title=title, position=position)
            return title, position

        log.warning("llm.wikipedia_parse_incomplete", raw=raw)
        return None
    except Exception as exc:
        elapsed = time.monotonic() - t0
        log.error(
            "llm.wikipedia_parse_failed",
            elapsed_s=round(elapsed, 2),
            error=str(exc)[:200],
        )
        return None
