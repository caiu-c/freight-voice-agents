"""arq worker — background jobs.

Used for work that should not block the webhook handler's 200 response:

* Long-running post-call summarization
* Async OpenCall action execution with retries
* Periodic re-indexing
"""

from __future__ import annotations

import logging
import os
from typing import Any

from arq.connections import RedisSettings


log = logging.getLogger(__name__)


async def send_opencall_action(ctx: dict[str, Any], call_id: str, action: dict[str, Any]) -> dict:
    """Execute one OpenCall action with retries (delegated to OpenCallClient)."""
    from integrations.opencall.client import OpenCallClient  # noqa: PLC0415
    from integrations.opencall.schemas import (  # noqa: PLC0415
        HangupAction,
        SMSAction,
        SpeakAction,
        TransferAction,
    )

    kind = action.get("kind")
    payload = action.get("payload", {})
    if kind == "speak":
        obj = SpeakAction(**payload)
    elif kind == "transfer":
        obj = TransferAction(**payload)
    elif kind == "sms":
        obj = SMSAction(**payload)
    elif kind == "hangup":
        obj = HangupAction()
    else:
        log.warning("unknown action kind %s", kind)
        return {"ok": False, "reason": "unknown_kind"}

    client = OpenCallClient()
    try:
        result = await client.execute(call_id, obj)
    finally:
        await client.aclose()
    return {"ok": True, "result": result}


async def summarize_call(ctx: dict[str, Any], call_id: str) -> None:
    """Post-call summary, written back to CRM ticket."""
    log.info("would summarize call %s", call_id)


class WorkerSettings:
    functions = [send_opencall_action, summarize_call]
    redis_settings = RedisSettings.from_dsn(os.getenv("REDIS_URL", "redis://redis:6379/0"))
    max_jobs = 10
