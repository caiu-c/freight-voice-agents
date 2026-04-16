"""OpenCall API client — posts actions back to a live call.

Deliberately small surface. All we need for the demo is: speak, transfer, sms,
hangup. Retries with Tenacity; circuit breaker is left as an extension hook.
"""

from __future__ import annotations

import hmac
import os
from hashlib import sha256
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential_jitter

from integrations.opencall.schemas import (
    HangupAction,
    OpenCallAction,
    SMSAction,
    SpeakAction,
    TransferAction,
)


class OpenCallClient:
    def __init__(self, base_url: str | None = None, api_key: str | None = None) -> None:
        self.base_url = (base_url or os.getenv("OPENCALL_BASE_URL", "https://api.opencall.ai")).rstrip("/")
        self.api_key = api_key or os.getenv("OPENCALL_API_KEY", "")
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(10.0, read=15.0),
            headers={"Authorization": f"Bearer {self.api_key}"},
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential_jitter(initial=0.5, max=4.0))
    async def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        r = await self._client.post(f"{self.base_url}{path}", json=payload)
        r.raise_for_status()
        return r.json() if r.content else {}

    async def execute(self, call_id: str, action: OpenCallAction) -> dict[str, Any]:
        """Translate our internal action to OpenCall's real endpoint + payload."""
        if isinstance(action, SpeakAction):
            return await self._post(
                f"/v1/calls/{call_id}/speak",
                {"text": action.text, "voice": action.voice},
            )
        if isinstance(action, TransferAction):
            return await self._post(
                f"/v1/calls/{call_id}/transfer",
                {"target": action.target, "reason": action.reason},
            )
        if isinstance(action, SMSAction):
            return await self._post(
                f"/v1/calls/{call_id}/sms",
                {"to": action.to, "text": action.text},
            )
        if isinstance(action, HangupAction):
            return await self._post(f"/v1/calls/{call_id}/hangup", {})
        raise ValueError(f"Unknown action: {action!r}")


# ─── Webhook signature helpers ────────────────────────────────────────────

def compute_signature(raw_body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), raw_body, sha256).hexdigest()


def verify_signature(raw_body: bytes, header_value: str, secret: str) -> bool:
    if not header_value:
        return False
    expected = compute_signature(raw_body, secret)
    return hmac.compare_digest(expected, header_value)
