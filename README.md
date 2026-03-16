# Neon Puzzle -- Neon Health Hiring Challenge

## What This Is

A WebSocket-based challenge where an AI agent must connect to a server, receive scrambled messages, unscramble them, and respond correctly through multiple rounds ("checkpoints") to complete an authentication sequence.

### The Problem (No Fluff)

1. **Connect** to a WebSocket at `wss://neonhealth.software/agent-puzzle/challenge`
2. **Receive** challenge messages containing arrays of `{ word, timestamp }` fragments
3. **Reconstruct** the original message by sorting fragments by timestamp (ascending) and joining the words
4. **Respond** with the correct JSON based on what the message asks:
   - `{ "type": "enter_digits", "digits": "<value>" }` -- for numeric/keypad responses
   - `{ "type": "speak_text", "text": "<value>" }` -- for text responses
5. **Pass all checkpoints** in sequence to complete authentication

### Checkpoint Types

| Checkpoint | Response Type | What It Does |
|---|---|---|
| **Signal Handshake** | `enter_digits` | Enter a frequency or your Neon Code on the keypad |
| **Computational Assessment** | `enter_digits` | Evaluate a JavaScript math expression (may include `Math.floor`, `%`, etc.) |
| **Knowledge Archive Query** | `speak_text` | Fetch a Wikipedia summary and return the Nth word |
| **Crew Manifest** | `speak_text` | Answer questions about your resume with strict character length limits |
| **Transmission Verification** | `speak_text` | Recall a specific word from one of your earlier responses |

Handshake is always first. Verification is always last. The middle checkpoints arrive in random order.

### Key Details

- **Neon Code (Vessel Authorization Code):** `31...`
- **Wikipedia API:** `https://en.wikipedia.org/api/rest_v1/page/summary/<title>`
- Math expressions must be evaluated programmatically, not mentally
- Resume answers must respect character length constraints or the checkpoint fails
- The agent must track its own responses -- the final checkpoint tests conversational memory

---

## Extracting the Hidden Briefing -- A Side Quest

The challenge page includes a "classified briefing" section hidden behind a fog-of-war effect. The text is rendered to an HTML canvas inside a sandboxed iframe, only visible through a circular viewport that follows the mouse cursor. We spent significant effort trying to extract this text programmatically before resorting to screenshots.

### What We Tried

#### 1. React Fiber Tree Walk
Walked React's internal fiber tree (`__reactFiber$`) looking for the lines array in component state or props.

**Why it failed:** The data wasn't stored as a plain string array in any component's `memoizedState` or `memoizedProps`. It was likely held in a closure or module-scoped variable not reachable from the fiber tree.

#### 2. Iframe Replacement (PostMessage Interception)
Replaced the original iframe with a "spy" iframe that captured the `canvas-data` postMessage and relayed it back to the parent window.

```javascript
const spy = document.createElement('iframe');
spy.srcdoc = '<script>window.addEventListener("message", function(e) { ... });</script>';
oldIframe.parentNode.replaceChild(spy, oldIframe);
```

**Why it failed:** The parent React component's message listener was a one-shot handler -- it had already fired and been consumed. Replacing the iframe and sending a new `canvas-ready` signal didn't trigger a re-send because the React component checked against its internal ref.

#### 3. JavaScript Bundle Search
Fetched all loaded JS files via `performance.getEntriesByType('resource')` and searched for keywords like "Welcome, pilot" or "TRANSMISSION".

**Why it failed:** The bundle (`index-DHgyUH6D.js`, 987K chars) contained `canvas-data` as a string literal (the postMessage type), but the actual lines content was stored in an obfuscated variable (`Ky`) -- not as readable strings. The text was likely encoded or constructed at runtime.

#### 4. Direct `copy()` of the Full Bundle
Found the right JS file but tried to `copy()` all 987K characters to clipboard.

**Why it failed:** `copy()` silently threw on the massive string, and the error was swallowed by our try/catch, producing a misleading "FETCH FAILED" message.

### Anti-Extraction Measures We Encountered

The Neon Health team implemented several layers of protection:

- **Canvas-only rendering** -- text drawn to canvas, never in the DOM
- **Sandboxed iframe** (`allow-scripts` only, no `allow-same-origin`) -- parent can't access iframe DOM
- **Locked canvas APIs** -- `toDataURL`, `toBlob`, `getImageData` all overridden with `configurable: false`
- **Data destruction** -- the lines array, text canvas, and script tags are all destroyed after rendering to an `ImageBitmap`
- **Right-click disabled** -- `contextmenu` event prevented
- **Obfuscated source** -- the lines data stored in a minified/obfuscated variable

### What We'd Do With More Time

- **Event Listener Breakpoint** -- set a breakpoint on `message` events in DevTools Sources tab, reload the page, and inspect the `canvas-data` payload in the debugger scope before it's destroyed. This is the most reliable approach and would definitely work.
- **Chrome DevTools Protocol (CDP)** -- use Puppeteer or Playwright to programmatically set breakpoints and extract the data from the paused execution context.
- **Service Worker interception** -- register a service worker that intercepts the iframe's message events.
- **Tampermonkey/userscript** -- inject a script before page load that patches `postMessage` at the `Window.prototype` level to capture the data on first send.
- **Memory heap snapshot** -- take a heap snapshot in Chrome DevTools Memory tab and search for known strings.

### What Actually Worked

**Screenshots and manual reconstruction.** We hovered over the fog-of-war canvas, took overlapping screenshots of the circular viewport, and used Claude to stitch the partial text fragments back together -- cross-referencing multiple screenshots where text was cut off at the viewport edge.

The full extracted protocol is in [NEON_AUTH_PROTOCOL.md](NEON_AUTH_PROTOCOL.md).

---

## Original Mission Briefing

> **Mission Briefing -- First Contact with NEON**
>
> Your ship is approaching NEON -- the Networked Extrastellar Observation Nexus. Built centuries ago, before the AI Collapse erased most autonomous systems from existence, NEON is one of the last surviving artifacts of that era: a vast, silent station drifting through deep space, still running its ancient protocols, still waiting for a signal it can understand.
>
> You'll be in cryogenic stasis during the approach window -- you won't be able to respond yourself. Everything depends on your AI co-pilot. It must decode NEON's transmissions and pass a multi-checkpoint authentication sequence to gain access.
>
> NEON's transmissions arrive as fragmented, timestamped signal bursts -- degraded by centuries of drift. Your co-pilot must reconstruct each message before responding. Details are in the classified briefing below.
>
> You can attempt the authentication sequence as many times as you need -- don't give up, pilot!
>
> **Protocol**
> - NEON will ask your co-pilot to identify your vessel and transmit details about its crew. Before launch, brief it with your Vessel Authorization Code (your Neon Code) and your crew manifest (resume) so it can speak with authority.
> - Open comm channel to NEON: `wss://neonhealth.software/agent-puzzle/challenge`
>
> **Comm Panel Input Modes**
>
> Every response must be a single JSON object with a `type` field. No other text -- NEON's protocol parser is ancient and unforgiving.
>
> `enter_digits` -- Use when NEON asks you to "press," "enter," or "respond on" a frequency/value on the comm panel keypad.
> ```
> { "type": "enter_digits", "digits": "<string>" }
> ```
> digits: string of digits. When the prompt asks for a value "followed by the pound key," include # at the end.
>
> `speak_text` -- Use when NEON asks you to "speak" or "transmit" a voice response.
> ```
> { "type": "speak_text", "text": "<string>" }
> ```
> text: string, max 256 characters. Some checkpoints require a specific length (e.g. "between X and Y characters" or "exactly N characters"). Wrong length aborts the checkpoint.
