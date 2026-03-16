"""Track all responses sent during a session for verification checkpoint."""


class History:
    def __init__(self):
        self._responses: list[dict] = []

    def record(self, checkpoint_type: str, prompt: str, response: dict):
        """Record a response we sent."""
        self._responses.append({
            "checkpoint_type": checkpoint_type,
            "prompt": prompt,
            "response": response,
        })

    @property
    def responses(self) -> list[dict]:
        return list(self._responses)

    def get_speak_text_responses(self) -> list[str]:
        """Return all speak_text response values in order."""
        return [
            r["response"]["text"]
            for r in self._responses
            if r["response"].get("type") == "speak_text"
        ]

    def update_last_response(self, response: dict):
        """Replace the most recent response (used when retrying after a validation error)."""
        if self._responses:
            self._responses[-1]["response"] = response

    def get_response_by_index(self, index: int) -> dict | None:
        """Get a response by its position (0-indexed)."""
        if 0 <= index < len(self._responses):
            return self._responses[index]
        return None

    def find_speak_response_by_topic(self, topic_keywords: list[str]) -> str | None:
        """Find a speak_text response whose prompt contains ALL the given keywords."""
        for r in self._responses:
            if r["response"].get("type") != "speak_text":
                continue
            prompt_lower = r["prompt"].lower()
            if all(kw in prompt_lower for kw in topic_keywords):
                return r["response"]["text"]
        return None
