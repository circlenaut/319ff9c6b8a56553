"""CLI entry point using Fire."""

import asyncio
import json

import fire
import structlog
import websockets

from neon_puzzle.config import get_neon_code, get_ws_url
from neon_puzzle.handlers.wikipedia import _fetch_summary
from neon_puzzle.logging import get_file_logger, setup_logging
from neon_puzzle.reconstruct import reconstruct
from neon_puzzle.solver import solve


class NeonCLI:
    """Neon Puzzle solver CLI."""

    def probe(self, timeout: int = 30):
        """Connect to NEON and log everything it sends without responding.

        Just listen and observe -- don't send anything back.

        Args:
            timeout: How many seconds to wait for messages before disconnecting.
        """
        asyncio.run(self._probe(timeout))

    async def _probe(self, timeout: int):
        session_file, file_handle = setup_logging()
        log = structlog.get_logger()
        flog = get_file_logger(file_handle)

        ws_url = get_ws_url()
        neon_code = get_neon_code()

        log.info("probe.start", ws_url=ws_url, neon_code=neon_code, timeout=timeout)
        flog.info("probe.start", ws_url=ws_url, neon_code=neon_code, timeout=timeout)

        log.info("session.log_file", path=str(session_file))

        try:
            async with websockets.connect(ws_url) as ws:
                log.info("ws.connected", url=ws_url)
                flog.info("ws.connected", url=ws_url)

                message_count = 0
                while True:
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=timeout)
                        message_count += 1

                        # Log the raw message
                        log.info("ws.recv.raw", seq=message_count, data=raw)
                        flog.info("ws.recv.raw", seq=message_count, data=raw)

                        # Try to parse as JSON
                        try:
                            parsed = json.loads(raw)
                            msg_type = parsed.get("type", "unknown")

                            log.info(
                                "ws.recv.parsed",
                                seq=message_count,
                                type=msg_type,
                                keys=list(parsed.keys()),
                            )
                            flog.info(
                                "ws.recv.parsed",
                                seq=message_count,
                                type=msg_type,
                                data=parsed,
                            )

                            # If it's a challenge, reconstruct and display
                            if msg_type == "challenge" and "message" in parsed:
                                text = reconstruct(parsed["message"])
                                log.info(
                                    "ws.recv.reconstructed",
                                    seq=message_count,
                                    text=text,
                                )
                                flog.info(
                                    "ws.recv.reconstructed",
                                    seq=message_count,
                                    text=text,
                                )

                        except json.JSONDecodeError:
                            log.warning(
                                "ws.recv.not_json", seq=message_count, data=raw
                            )
                            flog.warning(
                                "ws.recv.not_json", seq=message_count, data=raw
                            )

                    except asyncio.TimeoutError:
                        log.info(
                            "ws.timeout",
                            after_seconds=timeout,
                            messages_received=message_count,
                        )
                        flog.info(
                            "ws.timeout",
                            after_seconds=timeout,
                            messages_received=message_count,
                        )
                        break

                    except websockets.ConnectionClosed as e:
                        log.info(
                            "ws.closed",
                            code=e.code,
                            reason=e.reason,
                            messages_received=message_count,
                        )
                        flog.info(
                            "ws.closed",
                            code=e.code,
                            reason=e.reason,
                            messages_received=message_count,
                        )
                        break

        except Exception:
            log.exception("ws.error")
            flog.exception("ws.error")
        finally:
            file_handle.close()
            log.info("session.ended", log_file=str(session_file))

    def wiki(self, title: str, word: int = 1):
        """Test Wikipedia API access by fetching a summary and extracting a word.

        Args:
            title: Wikipedia article title (e.g. "Titan_(moon)", "Saturn").
            word: Which word to extract (1-indexed, default 1).
        """
        print(f"Fetching summary for: {title}")
        try:
            summary = _fetch_summary(title)
            words = summary.split()
            print(f"Summary ({len(words)} words): {summary[:200]}...")
            if 1 <= word <= len(words):
                print(f"Word {word}: {words[word - 1]}")
            else:
                print(f"Word {word} out of range (summary has {len(words)} words)")
        except Exception as e:
            print(f"Error: {e}")

    def run(self, timeout: int = 30):
        """Connect to NEON and attempt the full authentication sequence.

        Args:
            timeout: Seconds to wait for each message before giving up.
        """
        asyncio.run(self._run(timeout))

    async def _run(self, timeout: int):
        session_file, file_handle = setup_logging()
        log = structlog.get_logger()

        ws_url = get_ws_url()
        neon_code = get_neon_code()

        log.info("solve.start", ws_url=ws_url, neon_code=neon_code)
        log.info("session.log_file", path=str(session_file))

        try:
            await solve(ws_url, file_handle, timeout=timeout)
        except Exception:
            log.exception("solve.error")
        finally:
            file_handle.close()
            log.info("session.ended", log_file=str(session_file))


def main():
    fire.Fire(NeonCLI)


if __name__ == "__main__":
    main()
