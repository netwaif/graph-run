#!/usr/bin/env python3
"""Assign vendor by work type; pick the cheaper capable (model, effort) pair.

Published $/1M rates are pinned. Effort does not change the token price; it
changes how many reasoning tokens are billed as output. The thinking
multipliers are a planning estimate, not a provider invoice.
"""
from __future__ import annotations

from datetime import date

FRONTIER = {"opus", "claude-opus-5", "gpt-5.6-sol", "grok-4.6"}
ECONOMY = {"haiku", "claude-haiku-4.5", "gpt-5.6-luna", "gemini-2.5-flash"}

# Short-context list prices, USD per 1M tokens. Sol promo through 2026-11-21.
# Sonnet 5 intro $2/$10 through 2026-08-31, then $3/$15.
RATES = {
    "gpt-5.6-sol": (4.00, 20.00),
    "gpt-5.6-terra": (2.00, 12.00),
    "gpt-5.6-luna": (0.20, 1.20),
    "claude-fable-5": (10.00, 50.00),
    "claude-opus-5": (5.00, 25.00),
    "claude-sonnet-5": (2.00, 10.00),
    "claude-sonnet-5-std": (3.00, 15.00),
    "claude-haiku-4.5": (1.00, 5.00),
    "grok-4.6": (2.00, 6.00),
    "gemini-2.5-pro": (1.25, 10.00),
    "gemini-2.5-flash": (0.30, 2.50),
}
ALIASES = {
    "opus": "claude-opus-5",
    "sonnet": "claude-sonnet-5",
    "fable": "claude-fable-5",
    "haiku": "claude-haiku-4.5",
}
THINK_X = {"none": 0, "low": 1, "medium": 2, "high": 4, "max": 8, "ultra": 12, "xhigh": 12}
INPUT_TOKENS = 20_000
VISIBLE_OUT = 2_000
THINK_AT_LOW = 2_000
SONNET_INTRO_ENDS = date(2026, 8, 31)


def _parse_as_of(as_of: str | date | None) -> date:
    if as_of is None:
        return date.today()
    if isinstance(as_of, date):
        return as_of
    return date.fromisoformat(str(as_of))


def _rate(model: str, as_of: str | date | None = None) -> tuple[float, float]:
    key = ALIASES.get(model, model)
    when = _parse_as_of(as_of)
    if key == "claude-sonnet-5" and when > SONNET_INTRO_ENDS:
        key = "claude-sonnet-5-std"
    if key not in RATES:
        raise KeyError(f"no pinned rate for {model}")
    return RATES[key]


def estimate_usd(
    model: str,
    effort: str,
    *,
    as_of: str | date | None = None,
    input_tokens: int = INPUT_TOKENS,
    visible_out: int = VISIBLE_OUT,
    think_at_low: int = THINK_AT_LOW,
) -> dict:
    pin, pout = _rate(model, as_of)
    think = think_at_low * THINK_X[effort]
    out = visible_out + think
    usd = (input_tokens / 1e6) * pin + (out / 1e6) * pout
    return {
        "model": ALIASES.get(model, model),
        "effort": effort,
        "usd": usd,
        "out_tokens": out,
        "input_per_m": pin,
        "output_per_m": pout,
    }


def cheapest_of(pairs: list[tuple[str, str]], *, as_of: str | date | None = None) -> dict:
    scored = [estimate_usd(model, effort, as_of=as_of) for model, effort in pairs]
    return min(scored, key=lambda row: (row["usd"], row["model"], row["effort"]))


def _tier(model: str) -> str:
    if model in FRONTIER:
        return "frontier"
    if model in ECONOMY:
        return "economy"
    return "mid"


def thinking_effort(model: str, failcost: str, depth: str, volume: str) -> str:
    bulk = volume in {"mid", "high"} and failcost == "low" and depth == "shallow"
    if bulk:
        return "low"
    tier = _tier(model)
    if tier == "frontier":
        if failcost == "high" and depth == "deep" and volume == "low":
            return "ultra"
        if failcost == "high" and depth == "deep":
            return "max"
        if failcost == "high" or depth == "deep":
            return "high"
        return "medium"
    if tier == "economy":
        return "medium"
    if failcost == "high" or depth == "deep":
        return "high"
    return "medium"


WIRE = {
    "claude-opus-5": "opus",
    "claude-sonnet-5": "sonnet",
    "claude-fable-5": "fable",
    "claude-haiku-4.5": "haiku",
}


def _vendor_of(model: str) -> tuple[str, str]:
    if model.startswith("gpt-5.6") or model.startswith("codex"):
        return "codex", "codex"
    if "gemini" in model:
        return "gemini", "gemini"
    if model.startswith("grok"):
        return "grok", "grok"
    return "claude", "claude"


def _same_model(left: str | None, right: str) -> bool:
    if not left:
        return False
    a = ALIASES.get(left, left)
    b = ALIASES.get(right, right)
    return a == b or WIRE.get(a, a) == WIRE.get(b, b) or left == WIRE.get(right, right)


def evaluator_pairs(node: dict, producer_model: str | None = None) -> list[tuple[str, str]]:
    axes = node.get("axes") or {}
    failcost = str(axes.get("failcost") or "")
    depth = str(axes.get("depth") or "")
    volume = str(axes.get("volume") or "")
    if failcost == "high":
        raw = [
            ("grok-4.6", thinking_effort("grok-4.6", failcost, depth, volume)),
            ("gemini-2.5-pro", thinking_effort("gemini-2.5-pro", failcost, depth, volume)),
            ("claude-sonnet-5", "high" if depth in {"mid", "deep"} else "medium"),
            ("gpt-5.6-terra", thinking_effort("gpt-5.6-terra", failcost, depth, volume)),
            ("claude-opus-5", thinking_effort("opus", failcost, depth, volume)),
        ]
    else:
        raw = [
            ("gemini-2.5-flash", "high"),
            ("claude-haiku-4.5", "medium"),
            ("grok-4.6", thinking_effort("grok-4.6", failcost, depth, volume)),
            ("claude-sonnet-5", "medium"),
        ]
    pairs = [(model, effort) for model, effort in raw if not _same_model(producer_model, model)]
    return pairs or [("grok-4.6", "medium")]


def capable_pairs(node: dict, producer_model: str | None = None) -> list[tuple[str, str]]:
    role = str(node.get("role") or "")
    axes = node.get("axes") or {}
    ext = node.get("axes_ext") or {}
    family = str(ext.get("task_family") or "")
    failcost = str(axes.get("failcost") or "")
    depth = str(axes.get("depth") or "")
    volume = str(axes.get("volume") or "")

    if family in {"imagegen", "mcp"}:
        return [("gpt-5.6-luna", "medium")]

    if role == "EVALUATOR":
        return evaluator_pairs(node, producer_model)

    if role == "ARCHITECT" or family == "architecture":
        if failcost == "high" and depth == "deep":
            effort = thinking_effort("opus", failcost, depth, volume)
            return [("claude-opus-5", effort), ("claude-fable-5", effort)]
        effort = "high" if failcost == "high" or depth == "deep" else "medium"
        cheaper_opus = "low" if effort == "medium" else "medium"
        return [
            ("claude-sonnet-5", effort),
            ("claude-opus-5", cheaper_opus),
            ("claude-fable-5", effort),
        ]

    if family == "extraction":
        if volume in {"mid", "high"}:
            return [("gemini-2.5-flash", "low")]
        if failcost == "low" and depth == "shallow":
            return [("claude-haiku-4.5", "medium"), ("claude-sonnet-5", "low")]
        return [("claude-sonnet-5", "medium"), ("claude-opus-5", "low")]

    if family == "implementation" or role in {"IMPLEMENTER", "INTEGRATOR"}:
        if failcost == "high" and depth == "deep":
            return [("gpt-5.6-sol", thinking_effort("gpt-5.6-sol", failcost, depth, volume))]
        if depth == "shallow":
            return [("gpt-5.6-luna", "medium"), ("gpt-5.6-terra", "low")]
        return [("gpt-5.6-terra", "medium"), ("gpt-5.6-sol", "low")]

    if failcost == "high" and depth == "deep":
        return [("claude-opus-5", thinking_effort("opus", failcost, depth, volume))]
    if failcost == "low" or depth == "shallow":
        return [("claude-haiku-4.5", "medium")]
    return [("claude-sonnet-5", "medium"), ("claude-opus-5", "low")]


def assign(node: dict, producer_model: str | None = None) -> dict:
    family = str((node.get("axes_ext") or {}).get("task_family") or "")
    pairs = capable_pairs(node, producer_model)
    picked = cheapest_of(pairs)
    model = WIRE.get(picked["model"], picked["model"])
    vendor, backend = _vendor_of(picked["model"])
    out = {
        "vendor": vendor,
        "backend": backend,
        "model": model,
        "effort": picked["effort"],
        "usd": picked["usd"],
        "reason": (
            f"cheapest capable of {len(pairs)}: {model}/{picked['effort']} "
            f"${picked['usd']:.4f}"
        ),
    }
    if family in {"imagegen", "mcp"}:
        out["tool"] = "imagegen"
    return out
