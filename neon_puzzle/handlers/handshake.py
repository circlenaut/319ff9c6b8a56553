"""(a) Signal Handshake & Vessel Identification handler."""

import re

from neon_puzzle.config import get_neon_code


def handle(text: str) -> dict:
    """Handle handshake/identification prompts.

    NEON asks to respond on a frequency or enter the vessel authorization code.
    """
    lower = text.lower()
    pound = "#" if "pound" in lower else ""

    # If asked for vessel authorization code / neon code
    if any(kw in lower for kw in ["authorization code", "neon code", "vessel code"]):
        return {"type": "enter_digits", "digits": get_neon_code() + pound}

    # If asked to respond on a specific frequency, extract the number
    freq_match = re.search(r"frequency\s+(\d+)", text, re.IGNORECASE)
    if freq_match:
        return {"type": "enter_digits", "digits": freq_match.group(1) + pound}

    # If asked to enter/press a specific number
    enter_match = re.search(r"(?:enter|press|transmit|respond\s+(?:on|with))\s+(\d+)", text, re.IGNORECASE)
    if enter_match:
        return {"type": "enter_digits", "digits": enter_match.group(1) + pound}

    # Fallback: send the neon code
    return {"type": "enter_digits", "digits": get_neon_code() + pound}
