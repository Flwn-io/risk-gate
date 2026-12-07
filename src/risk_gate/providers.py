"""The ready-made client for Azure Microsoft-Decision-1.1."""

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

