# NEON Health Hiring Challenge — Solver Summary

**Candidate:** Felipe Strefling
**Neon Code:** `31...`
**Date Solved:** 2026-03-16

---

## The Challenge

NEON Health's "Nerdsnipe" hiring challenge presents a WebSocket-based authentication
sequence at `wss://neonhealth.software/agent-puzzle/challenge`. The server sends
scrambled challenge prompts — arrays of `{word, timestamp}` objects — and expects
correct responses within a ~3.5-second window. Twelve checkpoints must be cleared
in a single unbroken session across five challenge types:

| Type | Description | Response Format |
|------|-------------|-----------------|
| **Handshake** | Respond on a frequency or transmit an auth code | `enter_digits` |
| **Compute** | Evaluate a JavaScript math expression | `enter_digits` |
| **Wikipedia** | Look up the Nth word of a Wikipedia article summary | `speak_text` |
| **Resume** | Answer questions about the candidate's resume | `speak_text` |
| **Verify** | Recall the Nth word from a previous response | `speak_text` |

---

## Architecture

```
WebSocket ──► reconstruct (sort by timestamp) ──► classify ──► handler ──► respond
                                                                  │
                                                          ┌───────┴────────┐
                                                     keyword match    Haiku fallback
                                                     (instant)       (tool-use)
```

### Core Modules

| Module | Role |
|--------|------|
| `solver.py` | WebSocket loop, error recovery, retry logic |
| `reconstruct.py` | Sort `{word, timestamp}` fragments, join into text |
| `classify.py` | Keywords-first classifier with Haiku tool-use fallback |
| `llm.py` | Claude Haiku client for classification, expression extraction, resume Q&A, Wikipedia parsing |
| `history.py` | Track all challenge/response pairs for verify lookups |
| `handlers/` | One module per checkpoint type |
| `resume_data.py` | Felipe's resume as structured Python data |

### Key Design Decisions

- **Keywords-first classification** — Pattern matching handles known prompts instantly
  (0ms). Haiku tool-use only fires for genuinely unknown patterns. This was a reversal
  from an earlier LLM-first approach that misclassified handshake as resume (Run 4).

- **Three-tier resume responses** — Exact cache (0ms, proven answers) → Haiku with
  constraint injection → deterministic fallback. Each layer has its own length
  validation.

- **JavaScript math emulation** — A `_JSNum` wrapper class stores all numbers as
  64-bit doubles and overrides `%` with `math.fmod()` to match JavaScript's
  truncation-toward-zero semantics. Python's native `%` uses floor division, which
  gives different signs for negative dividends.

- **Never voluntarily close** — The solver never breaks the WebSocket connection on
  errors. Handler exceptions are caught and logged. Validation errors trigger a retry
  within a 3.0s window. Only `success`, `ConnectionClosed`, or recv timeout cause exit.

- **Topic-based verify matching** — NEON references earlier responses by topic
  ("your crew member's work experience"), not by ordinal position. The verify handler
  searches history by matching keywords against the original challenge prompts.

---

## Run-by-Run Progression

### Run 1 — Probe Only
**Session:** `session_20260316T042215Z.jsonl`
**Result:** 0 checkpoints — no solver logic, just a WebSocket probe to observe the protocol.

The first connection confirmed: messages arrive as `{type: "challenge", message: [{word, timestamp}...]}`,
the server times out after ~3.5 seconds of silence, and the close code is 1005 (no status).

### Run 2 — First Solve Attempt
**Session:** `session_20260316T043554Z.jsonl`
**Result:** 3 checkpoints passed, failed on checkpoint 3

Handshake checkpoints passed instantly. Resume checkpoint 3 failed because the
initial Anthropic client was configured with `max_retries=2` (default), which
caused the SDK to retry on transient errors, pushing total LLM latency to **~10 seconds** —
far beyond the 3.5s window.

**Fix:** Set `max_retries=0` on the Anthropic client.

### Run 3 — Character Limit Exceeded
**Session:** `session_20260316T044559Z.jsonl`
**Result:** 3 checkpoints passed, failed on checkpoint 3

The resume LLM responded in 1.49s (much better), but the response was 269 characters
— 13 over NEON's 256-character maximum. The Zod validation error:
```json
{"code": "too_big", "maximum": 256, "path": ["text"]}
```

**Fix:** Added `_parse_length_constraints()` regex to extract `between X and Y characters`
from the prompt, and `_fit_to_length()` to truncate at word boundaries. Also added
constraint injection into Haiku's prompt: `"CRITICAL: Your answer MUST be between 64
and 256 characters."` Also began building an exact-match cache of known prompts with
pre-crafted answers.

### Run 4 — Haiku Misclassifies Handshake
**Session:** `session_20260316T050724Z.jsonl`
**Result:** 1 checkpoint passed, failed on checkpoint 1

This run tested an LLM-first classifier using Haiku tool-use. The handshake prompt
mentioned "AI co-pilot built by an excellent software engineer" — Haiku saw
"software engineer" and picked the `resume` tool. The solver sent `speak_text`
instead of `enter_digits`. NEON rejected it immediately.

**Fix:** Reversed the classification order — keyword matching runs first (instant,
proven correct for known patterns), Haiku tool-use only fires when keywords return
`"unknown"`. This was the critical insight: **don't use an LLM for what a regex
handles perfectly.**

### Run 5 — "Less Than" Constraint Missed + Retry Crash
**Session:** `session_20260316T050933Z.jsonl`
**Result:** 4 checkpoints passed, failed on checkpoint 4

Checkpoint 3 passed (best project — Haiku answered in 1.58s). Checkpoint 4 asked
about "reason for access" with constraint **"in less than 256 total characters"**.
The regex only matched `at most`, `no more than`, `under`, and `fewer than` — not
`less than`. No constraint was injected into Haiku, no `_fit_to_length` ran. Haiku
returned 300 characters.

The retry logic correctly parsed the Zod error and truncated to 247 characters, but
`ws.send(fixed)` threw `ConnectionClosedOK` — NEON had already closed the connection.

**Fixes:**
1. Added `"less than"` to the constraint regex with strict N-1 semantics
   (`less than 256` → max 255)
2. Wrapped retry `ws.send()` in try/except for `ConnectionClosed`
3. Added 4 pre-crafted answers to the exact cache for known resume questions

### Run 6 — Compute Regex Captures English
**Session:** `session_20260316T051345Z.jsonl`
**Result:** 4 checkpoints passed, failed on checkpoint 4

Checkpoint 3 passed (skills summary — exact cache hit, 0ms!). Checkpoint 4 was a
compute challenge: *"Compute the fuel consumption rate and transmit the result,
followed by the pound key: (Math.floor(...))"*

The regex-based expression extractor matched `"Compute"` as the start and captured
`"the fuel consumption rate"` as the expression. `eval("the fuel consumption rate")`
raised `SyntaxError`. NEON timed out 3.5s later.

**Fix:** Added `parse_math_expression()` to `llm.py` — Haiku extracts the math
expression with a dedicated system prompt. The regex remains as a fallback, improved
to try the colon-delimited portion first.

### Run 7 — Python % vs JavaScript %
**Session:** `session_20260316T051917Z.jsonl`
**Result:** 4 checkpoints passed, failed on checkpoint 4

Haiku correctly extracted the expression (0.93s). The expression:
```
Math.floor(((2441849 * 8123973) + (4206318 * 3004800) - (7890160 * 6198274)) / 1775560) % 8256
```

The `Math.floor(...)` result is **negative** (~-9,254,621). This exposed the critical
difference between Python and JavaScript modulo:

| | Python (`%`) | JavaScript (`%`) |
|---|---|---|
| Semantics | Floor division | Truncation toward zero |
| `(-9254621) % 8256` | **355** | **-7901** |

Our answer: `2281#`. NEON expected a different result.

**Fix:** Created the `_JSNum` class — a numeric wrapper that:
- Stores all values as `float` (64-bit IEEE 754 double, matching JS `Number`)
- Overrides `__mod__` with `math.fmod()` (truncation toward zero)
- Wraps all arithmetic operators to maintain JS semantics
- Integer literals in expressions are wrapped via `re.sub(r"\b(\d+)\b", r"_N(\1)", expr)`

The `float` storage also handles a secondary concern: Python uses arbitrary-precision
integers while JavaScript uses 64-bit doubles for everything, so large integers
beyond 2^53 would produce different results.

### Run 8 — Wikipedia 403 Forbidden
**Session:** `session_20260316T053057Z.jsonl`
**Result:** 8 checkpoints passed, failed on checkpoint 8

Compute is now working perfectly — three compute checkpoints passed (0.49s–0.93s each).
First Wikipedia challenge: *"speak the 4th word in the entry summary for 'Titan_(moon)'"*

Haiku correctly parsed the title and position. But `httpx.get()` to the Wikipedia REST
API returned **403 Forbidden**. Wikipedia requires a `User-Agent` header identifying
the application; without one, requests are blocked per their API policy.

**Fixes:**
1. Added `User-Agent` header to Wikipedia API requests
2. Reduced httpx timeout from 10s to 2.5s (fits within the 3.5s NEON window)
3. Added quote-stripping for titles (`title.strip("'\"` ")`)
4. Improved regex fallback to handle quoted titles mid-sentence

### Run 9 — Verify Grabs Wrong Response
**Session:** `session_20260316T053741Z.jsonl`
**Result:** 12 checkpoints reached, failed on checkpoint 12

Everything worked up to the final verify checkpoint: *"Earlier you transmitted your
crew member's work experience. Speak the 4th word of that transmission."*

The handler saw "earlier" and grabbed the **last** speak_text response (the "reason
for access" response from checkpoint 11). Its 4th word is "years". But NEON wanted
the 4th word from the **work experience** response (checkpoint 4), which is "with".

NEON doesn't reference responses by ordinal position — it references them by **topic**.

**Fix:** Rewrote the verify handler with topic-based matching:
1. Extract topic keywords from the verify prompt (e.g., "work experience")
2. Search history for the response whose original challenge prompt contains those keywords
3. Fall back to ordinal/positional matching if topic matching fails

Added `find_speak_response_by_topic()` to the History class, which searches stored
`{checkpoint_type, prompt, response}` records by keyword matching against the prompt.

### Run 10 — Success
**Session:** `session_20260316T054110Z.jsonl`
**Result:** All 12 checkpoints passed

| # | Type | Time | Detail |
|---|------|------|--------|
| 1 | handshake | 0.0s | Frequency 4 |
| 2 | handshake | 0.0s | Auth code `319ff9c6b8a56553#` |
| 3 | wikipedia | 0.97s | Black_hole, 8th word → "so" |
| 4 | compute | 0.72s | Nav correction → 485# |
| 5 | compute | 0.81s | O2 recycling → 279# |
| 6 | resume | 0.0s | Education (cache hit) |
| 7 | resume | 0.0s | Work experience (cache hit) |
| 8 | resume | 0.0s | Reason for access (cache hit) |
| 9 | resume | 0.0s | Skills (cache hit) |
| 10 | resume | 0.0s | Best project (cache hit) |
| 11 | compute | 0.52s | Fusion reactor → 6392# |
| 12 | verify | 0.0s | 4th word of "best project" → "Felipe" |

Total wall time from connect to success: **~4.4 seconds** across 12 challenges.

---

## Bugs Fixed — Chronological Reference

| # | Bug | Root Cause | Fix | First Seen |
|---|-----|-----------|-----|------------|
| 1 | Resume LLM timeout (~10s) | Anthropic SDK default `max_retries=2` | Set `max_retries=0` | Run 2 |
| 2 | Resume 269 chars > 256 max | No constraint parsing or length validation | Regex constraint parser + `_fit_to_length()` + Haiku constraint injection | Run 3 |
| 3 | Handshake classified as resume | LLM-first classifier confused by "software engineer" | Keywords-first, Haiku only for unknowns | Run 4 |
| 4 | "less than 256" constraint missed | Regex didn't match "less than" | Added `"less than"` with strict N-1 semantics | Run 5 |
| 5 | Retry crashes on closed connection | `ws.send()` after NEON already disconnected | Wrapped retry send in try/except ConnectionClosed | Run 5 |
| 6 | Compute eval gets English text | Regex captured "the fuel consumption rate" | Haiku-based expression extraction with regex fallback | Run 6 |
| 7 | Python `%` ≠ JavaScript `%` | Floor division vs truncation toward zero | `_JSNum` class with `math.fmod()` | Run 7 |
| 8 | JavaScript 64-bit double precision | Python uses arbitrary-precision integers | Store all `_JSNum` values as `float()` | Run 7 |
| 9 | Wikipedia API returns 403 | Missing `User-Agent` header | Added `User-Agent` to httpx requests | Run 8 |
| 10 | Wikipedia timeout too generous | 10s httpx timeout exceeds 3.5s NEON window | Reduced to 2.5s | Run 8 |
| 11 | Verify grabs wrong response | Matched by "earlier" (last response) not by topic | Topic-based keyword matching against stored prompts | Run 9 |

---

## Dependencies

```toml
websockets = ">=16.0,<17.0"    # WebSocket client
httpx = ">=0.28.1,<0.29.0"     # Wikipedia REST API
fire = ">=0.7.1,<0.8.0"        # CLI
structlog = ">=25.5.0,<26.0.0" # Structured logging
python-dotenv = ">=1.2.2,<2.0" # .env loading
anthropic = ">=0.52.0,<1.0.0"  # Claude Haiku API
```

---

## Timing Budget (Observed)

| Operation | Typical | Worst Case |
|-----------|---------|------------|
| WebSocket connect | ~160ms | ~270ms |
| Reconstruct + classify (keywords) | <1ms | <1ms |
| Classify (Haiku fallback) | ~400ms | ~900ms |
| Haiku expression extraction | ~500ms | ~800ms |
| Haiku resume answer | ~600ms | ~1600ms |
| Haiku Wikipedia parse | ~400ms | ~700ms |
| Wikipedia API fetch | ~60ms | ~200ms |
| Resume exact cache | <1ms | <1ms |
| Verify topic match | <1ms | <1ms |
| **Worst-case single checkpoint** | | **~2.0s** |

All well within the ~3.5s server-side timeout.

---

## File Structure

```
neon_puzzle/
├── pyproject.toml
├── .env                         # NEON_CODE, NEON_WS_URL, ANTHROPIC_API_KEY
├── logs/                        # Session JSONL logs
│   ├── session_20260316T042215Z.jsonl  (Run 1 — probe)
│   ├── session_20260316T043554Z.jsonl  (Run 2 — timeout)
│   ├── session_20260316T044559Z.jsonl  (Run 3 — too long)
│   ├── session_20260316T050724Z.jsonl  (Run 4 — misclassified)
│   ├── session_20260316T050933Z.jsonl  (Run 5 — less than)
│   ├── session_20260316T051345Z.jsonl  (Run 6 — bad regex)
│   ├── session_20260316T051917Z.jsonl  (Run 7 — wrong %)
│   ├── session_20260316T053057Z.jsonl  (Run 8 — 403)
│   ├── session_20260316T053741Z.jsonl  (Run 9 — wrong word)
│   └── session_20260316T054110Z.jsonl  (Run 10 — SUCCESS)
└── neon_puzzle/
    ├── __init__.py
    ├── cli.py                   # Fire CLI (probe, wiki, run)
    ├── config.py                # .env loader
    ├── logging.py               # structlog setup + JSONL file logger
    ├── reconstruct.py           # Sort fragments by timestamp
    ├── classify.py              # Keywords-first + Haiku tool-use
    ├── solver.py                # WebSocket loop + error recovery
    ├── history.py               # Response tracking + topic search
    ├── llm.py                   # Haiku client (classify, compute, resume, wikipedia)
    ├── resume_data.py           # Structured resume content
    └── handlers/
        ├── __init__.py
        ├── handshake.py         # Frequency + auth code
        ├── compute.py           # _JSNum eval with JS semantics
        ├── wikipedia.py         # REST API fetch + word extraction
        ├── resume.py            # Cache + Haiku + deterministic fallback
        └── verify.py            # Topic-based history lookup
```
