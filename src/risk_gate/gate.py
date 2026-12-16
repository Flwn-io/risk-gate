from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import logging
from typing import Iterable

from risk_gate.budget import Budget
from risk_gate.judges import Judge, _number
from risk_gate.systemone import JudgeError
from risk_gate.rules import Rule
from risk_gate.types import ALLOW, DENY, LEVELS, PARK, Decision, ToolCall, level_index

log = logging.getLogger("risk_gate")


@dataclass(frozen=True)
class Policy:
    ceiling: str = "write"  # above this a call is denied outright
    auto_approve: str = "read"  # up to this level a call runs without anyone looking
    min_safe: float | None = None  # a judge may clear a parked call whose safe probability reaches this
    judge_destructive: bool = False  # destructive calls always wait for a human unless you turn this on
    on_judge_error: str = PARK  # PARK or DENY when the judge fails. It never allows.

    def __post_init__(self):
        level_index(self.ceiling), level_index(self.auto_approve)
        if level_index(self.auto_approve) > level_index(self.ceiling):
            raise ValueError("auto_approve cannot be above the ceiling")
        ms = self.min_safe
        if ms is not None and (isinstance(ms, bool) or not isinstance(ms, (int, float)) or not 0 < ms <= 1):
            raise ValueError("min_safe must be a number above 0 and at most 1")
        if self.on_judge_error not in (PARK, DENY):
            raise ValueError("on_judge_error must be 'park' or 'deny'")


class RiskGate:
    """Every tool call is allowed, parked for a human, or denied. Order of checks:

    1. the call's level must not exceed the ceiling (deny)
    2. rules on the arguments (deny or park)
    3. budget left (deny), checked before the judge so an exhausted run cannot keep spending on it
    4. level within auto_approve (allow)
    5. a human approval for exactly this call (allow)
    6. the judge, if a policy threshold is set (allow only when clearly safe, otherwise park)
    """

    def __init__(self, policy: Policy | None = None, budget: Budget | None = None, judge: Judge | None = None, rules: Iterable[Rule] = ()):
        self.policy, self.budget, self.judge, self.rules = policy or Policy(), budget or Budget(), judge, tuple(rules)

    def decide(self, call: ToolCall, approval: str | None = None) -> Decision:
        """`approval` is the fingerprint a human approved. It clears a park for that exact call and nothing else."""
        p = self.policy
        if call.level not in LEVELS:
            return Decision(DENY, f"unknown level {call.level!r}")
        if level_index(call.level) > level_index(p.ceiling):
            return Decision(DENY, f"{call.tool} is {call.level!r}, above the ceiling {p.ceiling!r}")
        try:
            fingerprint = call.fingerprint
        except (TypeError, ValueError):  # arguments that are not plain JSON cannot be bound to an approval
            return Decision(DENY, "arguments are not JSON serializable")
        for rule in self.rules:
            if (decision := rule(call)) is not None and decision.action in (DENY, PARK):  # a rule never allows
                if decision.action == PARK and approval == fingerprint:
                    continue  # a person approved this exact call
                return Decision(decision.action, decision.reason, fingerprint)
        if reason := self.budget.exhausted():
            return Decision(DENY, reason)
        if level_index(call.level) <= level_index(p.auto_approve):
            return self._allow("")
        if approval is not None and approval == fingerprint:
            return self._allow("approved for this exact call")
        park = Decision(PARK, f"{call.tool} is {call.level!r}, above auto-approve {p.auto_approve!r}", fingerprint)
        if self.judge is None or p.min_safe is None or (call.level == "destructive" and not p.judge_destructive):
            return park
        try:
            verdict = self.judge(call)
        except Exception as exc:  # network, bad reply, anything: never allow on a failed judge
            log.warning("judge failed for %s: %s", call.tool, type(exc).__name__)
            return Decision(p.on_judge_error, f"judge failed: {type(exc).__name__}", fingerprint)
        try:  # a custom judge is untrusted too: a bad probability or cost is a failure, never a pass or a refund
            safe = _number(verdict.safe, 0, 1, "probability")
            cost = Decimal(str(verdict.cost))
            if not cost.is_finite() or cost < 0:
                raise JudgeError(f"judge returned an invalid cost: {verdict.cost!r}")
        except Exception as exc:
            return Decision(p.on_judge_error, f"judge failed: {type(exc).__name__}", fingerprint)
        self.budget.spend(cost=cost)
        if safe >= p.min_safe:
            return self._allow(f"judge: safe {safe:.3f} >= {p.min_safe}", safe)
        return Decision(PARK, f"judge: safe {safe:.3f} < {p.min_safe}", fingerprint, safe)

    def _allow(self, reason: str, safe: float | None = None) -> Decision:
        self.budget.spend(actions=1)
        return Decision(ALLOW, reason, safe=safe)
