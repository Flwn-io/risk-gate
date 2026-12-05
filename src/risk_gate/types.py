"""What the gate sees (a tool call) and what it returns (a decision)."""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
from typing import Any

# Ordered from least to most dangerous. A tool declares the riskiest thing it can do.
LEVELS = ("read", "draft", "write", "destructive")

ALLOW, PARK, DENY = "allow", "park", "deny"


def level_index(level: str) -> int:
    try:
        return LEVELS.index(level)
    except ValueError:
        raise ValueError(f"level must be one of {LEVELS}, got {level!r}") from None


def level_from_hints(hints: list[str] | tuple[str, ...]) -> str:
    """Map tool action hints to a level, the riskiest hint wins. No known hint fails closed to 'destructive'."""
    table = {"readOnlyHint": "read", "createHint": "draft", "updateHint": "write", "destructiveHint": "destructive"}
    levels = [table[h] for h in hints if h in table]
    return max(levels, key=level_index) if levels else "destructive"


@dataclass(frozen=True)
class ToolCall:
    tool: str
    arguments: dict[str, Any] = field(default_factory=dict)
    level: str = "destructive"  # fail closed: an undeclared tool is treated as the most dangerous
    assets: dict[str, Any] | None = None  # images for a judge that reads them, e.g. {"shot.png": {...}}

    @property
    def fingerprint(self) -> str:
        """Identifies exactly this tool and these arguments, so an approval cannot be reused for a different call."""
        body = json.dumps({"tool": self.tool, "arguments": self.arguments}, sort_keys=True, default=str)
        return hashlib.sha256(body.encode()).hexdigest()


@dataclass(frozen=True)
class Decision:
    action: str
    reason: str = ""
    fingerprint: str = ""  # on a park: store this with the approval request, pass it back as `approval`
    safe: float | None = None  # the judge's safe probability, when a judge ran


class Denied(PermissionError):
    pass
