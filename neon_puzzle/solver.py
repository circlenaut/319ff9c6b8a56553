"""Main solver -- WebSocket loop that handles NEON's authentication sequence."""

import asyncio
import json
import time

import structlog
import websockets

from neon_puzzle.classify import classify
from neon_puzzle.handlers import compute, handshake, resume, verify, wikipedia
from neon_puzzle.history import History
from neon_puzzle.logging import get_file_logger
from neon_puzzle.reconstruct import reconstruct

# Maximum elapsed time (seconds) since a challenge was received before we
# give up on retrying after a validation error.  NEON's server-side timeout
# is ~3.5s; we leave a 0.5s margin.
_RETRY_WINDOW_S = 3.0


async def solve(ws_url: str, file_handle, timeout: int = 30):
    """Connect to NEON and solve the authentication sequence."""
    log = structlog.get_logger()
    flog = get_file_logger(file_handle)
    history = History()

    log.info("solver.start", ws_url=ws_url)
    flog.info("solver.start", ws_url=ws_url)

    async with websockets.connect(ws_url) as ws:
        log.info("ws.connected")
        flog.info("ws.connected")

        checkpoint = 0
        # Context from the most recent challenge, used for error recovery.
        # (t_start, checkpoint_type, text, response)
        last_challenge_ctx: tuple[float, str, str, dict] | None = None

        while True:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=timeout)
            except asyncio.TimeoutError:
                log.warning("ws.timeout", after_seconds=timeout)
                flog.warning("ws.timeout", after_seconds=timeout)
                break
            except websockets.ConnectionClosed as e:
                log.info("ws.closed", code=e.code, reason=e.reason)
                flog.info("ws.closed", code=e.code, reason=e.reason)
                break

            parsed = json.loads(raw)
            msg_type = parsed.get("type")

            log.info("ws.recv", type=msg_type, data=parsed)
            flog.info("ws.recv", type=msg_type, data=parsed)

            # Success -- we're done
            if msg_type == "success":
                log.info("solver.success", checkpoints_passed=checkpoint)
                flog.info("solver.success", checkpoints_passed=checkpoint)
                break

            # Error -- try to recover; never break (let NEON close if it wants)
            if msg_type == "error":
                error_msg = parsed.get("message", "")
                fixed = _try_recover(error_msg, last_challenge_ctx, log, flog)

                if fixed is not None:
                    # Update history with corrected response and resend
                    history.update_last_response(fixed)
                    try:
                        await ws.send(json.dumps(fixed))
                    except websockets.ConnectionClosed:
                        log.warning("solver.retry_conn_closed", checkpoint=checkpoint)
                        flog.warning("solver.retry_conn_closed", checkpoint=checkpoint)
                        break
                    lc_elapsed = round(time.monotonic() - last_challenge_ctx[0], 2)
                    log.info(
                        "challenge.retry_sent",
                        checkpoint=checkpoint,
                        elapsed_s=lc_elapsed,
                        response=fixed,
                    )
                    flog.info(
                        "challenge.retry_sent",
                        checkpoint=checkpoint,
                        elapsed_s=lc_elapsed,
                        response=fixed,
                    )
                    last_challenge_ctx = None  # Don't retry twice
                else:
                    # Log but don't break -- wait for NEON to close or send next msg
                    log.error(
                        "solver.error_unrecoverable",
                        message=error_msg,
                        checkpoints_passed=checkpoint,
                    )
                    flog.error(
                        "solver.error_unrecoverable",
                        message=error_msg,
                        checkpoints_passed=checkpoint,
                    )
                continue

            # Challenge -- reconstruct, classify, handle, respond
            if msg_type == "challenge":
                checkpoint += 1
                t_start = time.monotonic()

                text = reconstruct(parsed["message"])

                log.info("challenge.reconstructed", checkpoint=checkpoint, text=text)
                flog.info("challenge.reconstructed", checkpoint=checkpoint, text=text)

                checkpoint_type = classify(text)
                log.info(
                    "challenge.classified",
                    checkpoint=checkpoint,
                    type=checkpoint_type,
                )
                flog.info(
                    "challenge.classified",
                    checkpoint=checkpoint,
                    type=checkpoint_type,
                )

                try:
                    response = _dispatch(checkpoint_type, text, history)
                except Exception:
                    elapsed = round(time.monotonic() - t_start, 2)
                    log.exception(
                        "challenge.handler_error",
                        checkpoint=checkpoint,
                        type=checkpoint_type,
                        elapsed_s=elapsed,
                    )
                    flog.exception(
                        "challenge.handler_error",
                        checkpoint=checkpoint,
                        type=checkpoint_type,
                        elapsed_s=elapsed,
                    )
                    # Don't break -- let NEON time out or close on its side
                    continue

                elapsed = round(time.monotonic() - t_start, 2)
                log.info(
                    "challenge.response",
                    checkpoint=checkpoint,
                    type=checkpoint_type,
                    elapsed_s=elapsed,
                    response=response,
                )
                flog.info(
                    "challenge.response",
                    checkpoint=checkpoint,
                    type=checkpoint_type,
                    elapsed_s=elapsed,
                    response=response,
                )

                # Record in history before sending
                history.record(checkpoint_type, text, response)

                # Save context for potential error recovery
                last_challenge_ctx = (t_start, checkpoint_type, text, response)

                await ws.send(json.dumps(response))
                log.info("ws.sent", checkpoint=checkpoint)
                flog.info("ws.sent", checkpoint=checkpoint)

            else:
                log.warning("ws.unknown_type", type=msg_type, data=parsed)
                flog.warning("ws.unknown_type", type=msg_type, data=parsed)


def _try_recover(
    error_msg: str,
    ctx: tuple[float, str, str, dict] | None,
    log,
    flog,
) -> dict | None:
    """Attempt to fix a response based on NEON's validation error.

    Returns a corrected response dict, or None if recovery isn't possible.
    """
    if ctx is None:
        return None

    t_start, checkpoint_type, challenge_text, last_response = ctx
    elapsed = time.monotonic() - t_start

    if elapsed >= _RETRY_WINDOW_S:
        log.warning("solver.retry_too_late", elapsed_s=round(elapsed, 2))
        flog.warning("solver.retry_too_late", elapsed_s=round(elapsed, 2))
        return None

    # Parse NEON's Zod-style validation errors (JSON array in a string)
    errors = _parse_validation_errors(error_msg)
    if not errors:
        return None

    fixed = dict(last_response)

    for err in errors:
        code = err.get("code")
        path = err.get("path", [])

        # Fix text field constraints
        if path == ["text"] and "text" in fixed:
            if code == "too_big":
                max_len = err.get("maximum")
                if max_len is not None and len(fixed["text"]) > max_len:
                    fixed["text"] = _truncate_to(fixed["text"], max_len)
                    log.info(
                        "solver.retry_truncated",
                        max_len=max_len,
                        new_len=len(fixed["text"]),
                    )
                    flog.info(
                        "solver.retry_truncated",
                        max_len=max_len,
                        new_len=len(fixed["text"]),
                    )
            elif code == "too_small":
                min_len = err.get("minimum")
                if min_len is not None and len(fixed["text"]) < min_len:
                    log.warning(
                        "solver.retry_too_short",
                        min_len=min_len,
                        cur_len=len(fixed["text"]),
                    )
                    flog.warning(
                        "solver.retry_too_short",
                        min_len=min_len,
                        cur_len=len(fixed["text"]),
                    )
                    # Can't intelligently pad -- bail
                    return None

        # Fix digits field constraints
        if path == ["digits"] and "digits" in fixed:
            if code == "too_big":
                max_len = err.get("maximum")
                if max_len is not None and len(fixed["digits"]) > max_len:
                    fixed["digits"] = fixed["digits"][:max_len]
                    log.info("solver.retry_digits_truncated", max_len=max_len)
                    flog.info("solver.retry_digits_truncated", max_len=max_len)

    # Only return if we actually changed something
    if fixed != last_response:
        return fixed

    return None


def _parse_validation_errors(error_msg: str) -> list[dict]:
    """Parse NEON's error message into a list of Zod validation error dicts."""
    try:
        parsed = json.loads(error_msg)
        if isinstance(parsed, list):
            return parsed
        return []
    except (json.JSONDecodeError, TypeError):
        return []


def _truncate_to(text: str, max_len: int) -> str:
    """Truncate text to at most max_len characters at a word boundary."""
    if len(text) <= max_len:
        return text
    truncated = text[:max_len]
    last_space = truncated.rfind(" ")
    if last_space > max_len * 0.5:
        truncated = truncated[:last_space]
    truncated = truncated.rstrip(" ,;:-")
    if not truncated.endswith("."):
        truncated += "."
    # Final safety: hard truncate if still over (edge case with added period)
    if len(truncated) > max_len:
        truncated = truncated[:max_len]
    return truncated


def _dispatch(checkpoint_type: str, text: str, history: History) -> dict:
    """Route to the appropriate handler."""
    match checkpoint_type:
        case "handshake":
            return handshake.handle(text)
        case "compute":
            return compute.handle(text)
        case "wikipedia":
            return wikipedia.handle(text)
        case "resume":
            return resume.handle(text)
        case "verify":
            return verify.handle(text, history)
        case _:
            raise ValueError(f"Unknown checkpoint type: {checkpoint_type}")
