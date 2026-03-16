"""Reconstruct scrambled NEON transmissions."""


def reconstruct(fragments: list[dict]) -> str:
    """Sort fragments by timestamp (ascending) and join words with spaces."""
    sorted_fragments = sorted(fragments, key=lambda f: f["timestamp"])
    return " ".join(f["word"] for f in sorted_fragments)
