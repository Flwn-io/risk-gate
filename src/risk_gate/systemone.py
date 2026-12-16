"""A small client for the System One decision API of Azure Microsoft-Decision-1.1:
POST {state, questions, model?, assets?} -> {answers, usage}. Standard library only; swap `post` to use your own HTTP stack."""

from __future__ import annotations

from dataclasses import dataclass
import json
import urllib.error
import urllib.request
from typing import Any, Callable, Mapping

Post = Callable[[str, Mapping[str, str], dict[str, Any], float], dict[str, Any]]


class JudgeError(RuntimeError):
    """The decision service could not give a usable answer. The gate treats this as 'not safe'."""


def noul(instructions: str, true: str | None = None, false: str | None = None) -> dict:
    question: dict[str, Any] = {"type": "noul", "instructions": instructions}
    if true or false:
        question["criteria"] = {"true": true or "", "false": false or ""}
    return question


def choice(instructions: str, options: Mapping[str, str]) -> dict:
    return {"type": "choice", "instructions": instructions, "criteria": dict(options)}


def score(instructions: str, levels: list[str]) -> dict:
    return {"type": "score", "instructions": instructions, "criteria": list(levels)}


@dataclass(frozen=True)
class Reply:
    answers: dict[str, Any]
    usage: dict[str, Any]

    @property
    def tokens(self) -> int:
        try:
            counts = [int(self.usage.get(key, 0)) for key in ("input_tokens", "output_tokens")]
        except (AttributeError, TypeError, ValueError):
            counts = [-1]
        if min(counts) < 0:  # a negative count would refund the budget
            raise JudgeError("decision service returned unusable usage")
        return sum(counts)


def _urllib_post(url: str, headers: Mapping[str, str], body: dict[str, Any], timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(
        url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers}, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        raise JudgeError(f"decision service returned HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise JudgeError(f"decision service failed: {type(exc).__name__}") from exc


class SystemOneClient:
    def __init__(
        self,
        url: str,
        headers: Callable[[], Mapping[str, str]] | Mapping[str, str],
        model: str | None = None,
        timeout: float = 15,
        post: Post | None = None,
    ):
        self.url, self.model, self.timeout = url, model, timeout
        self._headers = headers if callable(headers) else (lambda: headers)
        self._post = post or _urllib_post

    def ask(self, state: Any, questions: Mapping[str, dict], assets: Mapping[str, Any] | None = None) -> Reply:
        """Ask several typed questions about one state (text or JSON), optionally with images in `assets`."""
        body: dict[str, Any] = {"state": state, "questions": dict(questions)}
        if self.model:
            body["model"] = self.model
        if assets:
            body["assets"] = dict(assets)
        data = self._post(self.url, self._headers(), body, self.timeout)
        answers = data.get("answers") if isinstance(data, dict) else None
        if not isinstance(answers, dict) or set(questions) - set(answers):
            raise JudgeError("decision service returned no usable answers")
        for name, question in questions.items():
            if not isinstance(answers[name], dict) or answers[name].get("type") != question["type"]:
                raise JudgeError(f"unexpected answer type for {name!r}")
        return Reply(answers, data.get("usage") or {})
