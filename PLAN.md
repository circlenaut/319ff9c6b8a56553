# Solver Plan

## Overview

Build a Python WebSocket client that connects to NEON, reconstructs scrambled messages, classifies each checkpoint type, and responds with the correct JSON. The agent must handle 5 checkpoint types and track its own responses for a final verification round.

## Architecture

```
┌─────────────┐     WebSocket      ┌──────────────────┐
│  NEON Server │ ◄───────────────► │   solver.py      │
│  (wss://...) │    JSON messages   │                  │
└─────────────┘                    │  ┌────────────┐  │
                                   │  │ reconstruct│  │ sort fragments by timestamp
                                   │  └─────┬──────┘  │
                                   │        ▼         │
                                   │  ┌────────────┐  │
                                   │  │ classify   │  │ detect checkpoint type
                                   │  └─────┬──────┘  │
                                   │        ▼         │
                                   │  ┌────────────┐  │
                                   │  │ handlers   │  │ a-e checkpoint handlers
                                   │  └─────┬──────┘  │
                                   │        ▼         │
                                   │  ┌────────────┐  │
                                   │  │ history    │  │ track all responses
                                   │  └────────────┘  │
                                   └──────────────────┘
```

## Data Flow

1. **Receive** `{ "type": "challenge", "message": [{ "word": str, "timestamp": int }, ...] }`
2. **Reconstruct** -- sort by timestamp ascending, join words with spaces
3. **Classify** -- pattern-match the reconstructed text to determine checkpoint type
4. **Handle** -- dispatch to the appropriate handler
5. **Respond** -- send `{ "type": "enter_digits"|"speak_text", ... }` back over WebSocket
6. **Record** -- store the response in history for checkpoint (e)

## Module Structure

```
neon_puzzle/
├── __init__.py
├── solver.py          # Main entry point -- WebSocket loop
├── reconstruct.py     # Sort fragments, join words
├── classify.py        # Detect checkpoint type from reconstructed text
├── handlers/
│   ├── __init__.py
│   ├── handshake.py   # (a) Signal handshake & vessel ID
│   ├── compute.py     # (b) Evaluate JS math expressions
│   ├── wikipedia.py   # (c) Fetch Wikipedia summary, extract Nth word
│   ├── resume.py      # (d) Answer resume questions with length constraints
│   └── verify.py      # (e) Recall a word from a previous response
├── history.py         # Response history tracker
└── resume_data.py     # Parsed resume content (loaded from PDF at startup)
```

## Checkpoint Handlers -- Detail

### (a) Signal Handshake & Vessel Identification → `enter_digits`

**Trigger phrases:** "respond on frequency", "enter your vessel authorization code", "transmit your neon code", etc.

**Logic:**
- If asked for the vessel authorization code / neon code → `"31..."`
- If asked to respond on a specific frequency → extract the number from the prompt
- Append `#` if the prompt says "followed by the pound key"

### (b) Computational Assessments → `enter_digits`

**Trigger phrases:** "calculate", "compute", "Math.floor", arithmetic expressions

**Logic:**
- Extract the math expression from the prompt
- Evaluate it using Python's `eval()` with a safe namespace (`{"Math": math_shim}` where `math_shim.floor = math.floor`)
- Convert to `int` (result of `Math.floor` or integer division)
- Append `#` if prompted

**Safety:** The expressions only use numbers, `+`, `-`, `*`, `/`, `%`, parentheses, and `Math.floor` -- no need for arbitrary code execution. We'll restrict the eval namespace.

### (c) Knowledge Archive Query → `speak_text`

**Trigger phrases:** "knowledge archive entry for", "Nth word in the"

**Logic:**
- Parse the title and word position (N) from the prompt
- Fetch `https://en.wikipedia.org/api/rest_v1/page/summary/{title}`
- Split the summary `extract` field into words
- Return the Nth word (1-indexed, so `words[N-1]`)

**Edge cases:**
- Title may need URL encoding
- "8th word" → index 7

### (d) Crew Manifest Transmissions → `speak_text`

**Trigger phrases:** "transmit crew member", "crew manifest", "background", "experience", "education", "skills", "projects"

**Logic:**
- Parse what's being asked (education? work experience? skills? recent deployment?)
- Look up the answer from the pre-loaded resume data
- Check for length constraints ("between X and Y characters")
- Trim or adjust the response to meet the constraints
- Return via `speak_text`

**Resume data source:** Parse `data/FelipeStrefling_Resume.pdf` at startup, store structured sections (summary, experience entries, skills, education) for lookup.

**This is the trickiest handler** -- the prompts are open-ended and may require generating natural-language summaries of resume content that fit within character limits. Options:
1. **Pre-generate** a bank of resume summaries at various lengths for common topics (education, skills, recent work, etc.)
2. **Dynamic trimming** -- construct an answer and truncate/pad to fit constraints
3. **LLM fallback** -- if we can't pattern-match, use an LLM API call to generate the answer (adds latency and a dependency)

**Recommended approach:** Pre-generate a bank of answers. The resume is static and the question categories are predictable. This is fastest and most reliable.

### (e) Transmission Verification → `speak_text`

**Trigger phrases:** "recall", "what was the Nth word", "your earlier response", "your previous transmission"

**Logic:**
- Parse which response and which word position is being asked about
- Look up in the response history
- Return the word via `speak_text`

## Classification Strategy

Pattern-match the reconstructed text using keywords, in priority order:

```python
def classify(text: str) -> str:
    lower = text.lower()

    # (e) Verification -- check first since it references earlier responses
    if "recall" in lower or "earlier" in lower and "word" in lower:
        return "verify"

    # (b) Math -- distinctive keywords
    if "math.floor" in lower or "calculate" in lower or "compute" in lower:
        return "compute"

    # (c) Wikipedia -- distinctive phrase
    if "knowledge archive" in lower:
        return "wikipedia"

    # (d) Resume -- crew manifest keywords
    if "crew" in lower or "manifest" in lower or "resume" in lower:
        return "resume"

    # (a) Handshake -- default for identification prompts
    if "frequency" in lower or "authorization" in lower or "neon code" in lower or "vessel" in lower:
        return "handshake"

    return "unknown"
```

This is a rough starting point. We'll refine based on actual prompts received from the server.

## Resume Data -- Pre-Generated Answer Bank

Store structured resume data and pre-generate answers at various lengths:

| Topic | Short (< 50 chars) | Medium (50-120 chars) | Long (120-200 chars) |
|---|---|---|---|
| Recent role | "Senior Software Engineer at Lux 18" | "Senior Software Engineer / Platform Lead at Lux 18, a luxury and streetwear retail company" | "Senior Software Engineer / Platform Lead at Lux 18 since Aug 2024, designing unstructured data pipelines and inventory automation for luxury retail" |
| Education | "B.S. Biotechnology, WPI" | "Bachelor of Science in Biotechnology from Worcester Polytechnic Institute, graduated with Distinction" | ... |
| Skills | "Python, TypeScript, FastAPI, React" | "Python, TypeScript, FastAPI, React, PostgreSQL, Docker, AWS, computer vision, ML" | ... |
| etc. | ... | ... | ... |

We'll build this out more completely during implementation and refine based on what NEON actually asks.

## Key Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Resume prompts are unpredictable | Pre-generate a broad answer bank; fall back to keyword matching |
| Character length constraints are strict | Validate length before sending; trim or reconstruct if needed |
| Wikipedia word indexing is off-by-one | Confirm 1-indexed vs 0-indexed from protocol examples ("8th word" → "Sun") |
| Math expressions have edge cases | Use restricted `eval()` with only math operations allowed |
| Timing -- response window is limited | Keep all handlers fast; Wikipedia fetch is the bottleneck (~200-500ms) |
| Connection drops / errors | Implement reconnect logic with retry |

## Implementation Order

1. `reconstruct.py` -- simplest, foundational
2. `history.py` -- simple dict/list tracker
3. `handlers/handshake.py` -- easiest handler
4. `handlers/compute.py` -- straightforward eval
5. `handlers/wikipedia.py` -- HTTP fetch + word extraction
6. `resume_data.py` -- parse PDF, structure data
7. `handlers/resume.py` -- answer generation with length constraints
8. `handlers/verify.py` -- history lookup
9. `classify.py` -- route prompts to handlers
10. `solver.py` -- WebSocket loop tying it all together
11. Test against the live server, iterate

## Dependencies

- `websockets` -- WebSocket client
- `httpx` -- async HTTP client for Wikipedia API
- Python stdlib `math` -- for `Math.floor` shim
- Python stdlib `re` -- for pattern matching / extraction
- Python stdlib `json` -- message serialization

No PDF parsing library needed -- we'll embed the resume content directly as structured Python data (parsed once by us, not at runtime).
