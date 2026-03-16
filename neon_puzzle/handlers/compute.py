"""(b) Computational Assessments handler."""

import math
import re

import structlog

from neon_puzzle.llm import parse_math_expression

log = structlog.get_logger()


def _val(x):
    """Extract raw value from _JSNum or pass through."""
    return x._v if isinstance(x, _JSNum) else x


class _JSNum:
    """Numeric wrapper that fully emulates JavaScript's Number type.

    - All values stored as float (64-bit IEEE 754 double), just like JS.
    - % uses math.fmod (truncation toward zero), matching JS semantics.
    - Large integers beyond 2^53 lose precision, same as JS.
    """

    __slots__ = ("_v",)

    def __init__(self, v):
        self._v = float(_val(v))

    def __add__(self, o):
        return _JSNum(self._v + _val(o))

    def __radd__(self, o):
        return _JSNum(_val(o) + self._v)

    def __sub__(self, o):
        return _JSNum(self._v - _val(o))

    def __rsub__(self, o):
        return _JSNum(_val(o) - self._v)

    def __mul__(self, o):
        return _JSNum(self._v * _val(o))

    def __rmul__(self, o):
        return _JSNum(_val(o) * self._v)

    def __truediv__(self, o):
        return _JSNum(self._v / _val(o))

    def __rtruediv__(self, o):
        return _JSNum(_val(o) / self._v)

    def __neg__(self):
        return _JSNum(-self._v)

    def __pos__(self):
        return _JSNum(+self._v)

    # JavaScript's % : result has same sign as dividend (math.fmod)
    def __mod__(self, o):
        return _JSNum(math.fmod(self._v, _val(o)))

    def __rmod__(self, o):
        return _JSNum(math.fmod(_val(o), self._v))

    def __int__(self):
        return int(self._v)

    def __float__(self):
        return float(self._v)


class _MathShim:
    """Mimic JavaScript's Math object for eval."""

    @staticmethod
    def floor(x):
        return _JSNum(math.floor(_val(x)))


def handle(text: str) -> dict:
    """Evaluate a JavaScript-style math expression and return the result.

    Expressions use numbers, +, -, *, /, %, parentheses, and Math.floor.
    """
    lower = text.lower()
    pound = "#" if "pound" in lower else ""

    # 1. LLM extraction (handles any prompt format)
    expr = parse_math_expression(text)

    if expr is None:
        # 2. Regex fallback
        log.info("compute.fallback_to_regex")
        expr = _extract_expression(text)

    # Wrap integer literals in _JSNum so % uses JavaScript semantics
    js_expr = re.sub(r"\b(\d+)\b", r"_N(\1)", expr)

    result = eval(js_expr, {"__builtins__": {}, "Math": _MathShim(), "_N": _JSNum})
    result = int(result)

    return {"type": "enter_digits", "digits": str(result) + pound}


def _extract_expression(text: str) -> str:
    """Regex fallback: extract the math expression from the prompt text."""
    # After a colon delimiter
    colon_match = re.search(r":\s*(.+)$", text)
    if colon_match:
        expr = colon_match.group(1).strip().rstrip(".")
        if re.search(r"[\d(]", expr):
            return expr

    # Standalone Math.floor expression
    math_match = re.search(r"(Math\.floor\s*\(.+)", text)
    if math_match:
        return math_match.group(1).strip().rstrip(".")

    # Anything that looks like a math expression
    fallback = re.search(r"([\d(][\d\s+\-*/%().]+)", text)
    if fallback:
        return fallback.group(1).strip()

    raise ValueError(f"Could not extract math expression from: {text}")
