# risk-gate

A fail-closed gate for AI agent tool calls. Every call is **allowed**, **parked** for a human, or **denied**.
Standard library only. Judges for **Azure Microsoft-Decision-1.1** and **TypeSafe Jev** are built in; any callable works.

```python
from risk_gate import RiskGate, Policy, Budget, ToolCall, NoulJudge, azure_decision, allow_values

gate = RiskGate(
    Policy(ceiling="write", auto_approve="read", min_safe=0.95),   # reads run, writes need a human or a confident judge
    Budget(cost="0.50", actions=20),                                # per run
    judge=NoulJudge(azure_decision("https://<resource>.cognitiveservices.azure.com", "<deployment>", token=get_token)),
    rules=[allow_values("repo", {"my-org/my-repo"})],               # look at arguments, not just levels
)

decision = gate.decide(ToolCall("github.create_issue", {"repo": "my-org/my-repo"}, level="draft"))
if decision.action == "allow":
    run_tool()
elif decision.action == "park":
    ask_a_human(decision.fingerprint)          # store it with the request
    # later, once approved:  gate.decide(same_call, approval=decision.fingerprint)
```

## How a call is decided

1. Level above `ceiling` -> **deny**. Levels are `read < draft < write < destructive`. A tool you did not label is `destructive`.
2. **Rules** on the arguments (`allow_values`, `deny_tools`, `park_tools`, or your own) -> deny or park.
3. Budget gone -> **deny**. This is checked *before* the judge, so an exhausted run cannot keep paying for it.
4. Level within `auto_approve` -> **allow**.
5. A human approval for *exactly this call* (same tool, same arguments) -> **allow**.
6. If `min_safe` is set and a judge is given, the judge may clear it. Anything unclear, failing or below the threshold -> **park**.
   Destructive calls are never judged unless you set `judge_destructive=True`.

A failing judge never allows: it parks (or denies, with `on_judge_error="deny"`). Judge spend is charged to the budget.

## Judges

Azure Microsoft-Decision-1.1 and TypeSafe Jev speak the same *System One* API, so one client serves both.

```python
from risk_gate import typesafe, azure_decision, NoulJudge, ScoreJudge

NoulJudge(typesafe(api_key))                      # is this call safe? (yes/no probability)
ScoreJudge(azure_decision(endpoint, name, api_key=key), price_per_1m=0.5)   # ordered risk scale
```

- **Azure**: `azure_decision(endpoint, deployment, api_key=... | token=callable)`. Prefer a Microsoft Entra token.
- **TypeSafe**: `typesafe(api_key, model="jev-latest")`. Images need `images=True` (TypeSafe marks image input experimental).
- **Images**: put them in `ToolCall(assets={...})`; they go to the service as `assets`.
- **Other questions**: `SystemOneClient.ask(state, {"q": choice(...)})` for routing, `score(...)` for grading. `noul`, `choice` and `score` build the questions.
- **Your own judge**: any `judge(call) -> Verdict(safe, tokens, cost)`.

## Prompt injection

A model judge reads the call's arguments, and free text in them (an issue body, a web page, a file) can try to talk it into
saying "safe". The judge's instructions tell it to treat the call as untrusted data, but that lowers the risk and does not remove it.
Treat the judge as **advisory**:

- Pair it with argument **rules** (`allow_values`, your own) so the judge only ever sees calls that already target allowed places.
- Set a high `min_safe`, and leave destructive calls to humans (the default).
- Do not rely on the judge for calls whose arguments carry large amounts of untrusted free text. Park those with `park_tools`.

## What it does not do

- It judges the tool's *declared level* and arguments. It never inspects what a tool really does, so label tools honestly.
- Decision models return probabilities with no explanation and can be wrong, and wording changes scores. Validate your
  threshold on labeled examples. For decisions about people, keep a human in the loop.
- It does not store approvals or audit logs. You own that, using `Decision.fingerprint`.
- The budget is in memory and not thread-safe: one budget per run.

## Development

```bash
uv venv && uv pip install -e '.[dev]' && uv run pytest
```

## Legal

Apache-2.0 (see `LICENSE`). This package contains no Microsoft or TypeSafe code: it only sends HTTP requests to services you
have your own account for. Using those services is governed by *their* terms, which you must accept and follow
(Microsoft Foundry Models terms for Microsoft-Decision-1.1, and TypeSafe's terms for Jev). This project is not affiliated
with, endorsed by or sponsored by Microsoft or TypeSafe. "Microsoft", "Azure", "Foundry" and "TypeSafe" belong to their owners
and are used here only to say which services the adapters talk to.
