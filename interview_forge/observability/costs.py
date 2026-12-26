"""Optional model pricing configuration with safe, nullable estimates."""
from __future__ import annotations

import json
import math
import os
from typing import Any


def load_pricing() -> dict[str, dict[str, float]]:
    raw = os.environ.get("AI_MODEL_PRICING_JSON", "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError, json.JSONDecodeError):
        return {}
    if not isinstance(parsed, dict):
        return {}
    result: dict[str, dict[str, float]] = {}
    for model, value in parsed.items():
        if not isinstance(model, str) or not isinstance(value, dict):
            continue
        try:
            input_price = float(value.get("input_per_1m"))
            output_price = float(value.get("output_per_1m"))
        except (TypeError, ValueError, OverflowError):
            continue
        if (not all(math.isfinite(p) and p >= 0 for p in (input_price, output_price))
                or any(isinstance(value[k], bool) for k in ("input_per_1m", "output_per_1m"))):
            continue
        result[model[:128]] = {"input_per_1m": input_price, "output_per_1m": output_price}
    return result


def token_count(value: Any) -> int | None:
    """Retain reported whole counts (including zero), never infer missing usage."""
    if type(value) is float and value.is_integer():
        value = int(value)
    return value if type(value) is int and 0 <= value < 2**63 else None


def estimate_cost(model: str | None, input_tokens: int | None, output_tokens: int | None) -> float | None:
    pricing = load_pricing().get(str(model or ""))
    incoming, outgoing = token_count(input_tokens), token_count(output_tokens)
    if pricing is None or incoming is None or outgoing is None:
        return None
    cost = (incoming * pricing["input_per_1m"] + outgoing * pricing["output_per_1m"]) / 1_000_000
    return round(cost, 8) if math.isfinite(cost) else None


__all__ = ["estimate_cost", "load_pricing", "token_count"]
