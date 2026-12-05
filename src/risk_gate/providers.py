"""Ready-made clients. Both services take the same questions, so a judge works with either."""

from __future__ import annotations

from typing import Callable

from risk_gate.systemone import Post, SystemOneClient


def azure_decision(
    endpoint: str,
    deployment: str,
    api_key: str | None = None,
    token: Callable[[], str] | None = None,
    timeout: float = 15,
    post: Post | None = None,
) -> SystemOneClient:
    """Azure Microsoft-Decision-1.1 in Microsoft Foundry. `deployment` is your deployment name, not the model name.
    Authenticate with an API key, or pass `token` (a callable returning a Microsoft Entra access token for
    https://cognitiveservices.azure.com/.default), which is recommended."""
    if bool(api_key) == bool(token):
        raise ValueError("give exactly one of api_key or token")
    headers = (lambda: {"api-key": api_key}) if api_key else (lambda: {"Authorization": f"Bearer {token()}"})
    return SystemOneClient(
        f"{endpoint.rstrip('/')}/providers/microsoft/v1/systemone", headers, model=deployment, timeout=timeout, post=post
    )


def typesafe(
    api_key: str,
    model: str = "jev-latest",
    base_url: str = "https://api.typesafe.ai/v1/systemone",
    images: bool = False,
    timeout: float = 15,
    post: Post | None = None,
) -> SystemOneClient:
    """TypeSafe Jev. Image input is marked experimental by TypeSafe and needs images=True."""
    headers = {"Authorization": f"Bearer {api_key}"}
    if images:
        headers["TypeSafe-Danger-Zone-Images"] = "true"
    return SystemOneClient(base_url, headers, model=model, timeout=timeout, post=post)
