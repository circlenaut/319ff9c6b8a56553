"""Load configuration from environment."""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root
_env_path = Path(__file__).parent.parent / ".env"
load_dotenv(_env_path)


def get_neon_code() -> str:
    code = os.environ.get("NEON_CODE")
    if not code:
        raise RuntimeError("NEON_CODE not set in .env")
    return code


def get_ws_url() -> str:
    return os.environ.get(
        "NEON_WS_URL", "wss://neonhealth.software/agent-puzzle/challenge"
    )


def get_anthropic_api_key() -> str | None:
    """Return the Anthropic API key, or None if not configured."""
    return os.environ.get("ANTHROPIC_API_KEY") or None
