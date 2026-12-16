"""Rules look at a call's arguments, which levels alone cannot. A rule returns a Decision to stop the gate, or None to let it continue."""

from __future__ import annotations

from typing import Any, Callable, Iterable

from risk_gate.types import DENY, PARK, Decision, ToolCall

Rule = Callable[[ToolCall], Decision | None]


def allow_values(argument: str, allowed: Iterable[Any], tools: Iterable[str] | None = None, otherwise: str = DENY) -> Rule:
    """The argument must be one of the allowed values (for example repo or host). Limit it to some tools with `tools`."""
    if otherwise not in (DENY, PARK):
        raise ValueError("otherwise must be 'deny' or 'park'")
    allowed_set, only = set(allowed), set(tools) if tools is not None else None

    def rule(call: ToolCall) -> Decision | None:
        if only is not None and call.tool not in only:
            return None
        try:
            if call.arguments.get(argument) in allowed_set:
                return None
        except TypeError:  # an unhashable value (list, dict) is never an allowed one
            pass
        return Decision(otherwise, f"{argument}={call.arguments.get(argument)!r} is not an allowed value")

    return rule


def deny_tools(tools: Iterable[str]) -> Rule:
    blocked = set(tools)
    return lambda call: Decision(DENY, f"{call.tool} is blocked") if call.tool in blocked else None


def park_tools(tools: Iterable[str]) -> Rule:
    """Always needs a human, whatever the level and the judge say."""
    held = set(tools)
    return lambda call: Decision(PARK, f"{call.tool} always needs approval", call.fingerprint) if call.tool in held else None
