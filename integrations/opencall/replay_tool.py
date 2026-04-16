"""Replay a fixture of OpenCall events against a running local API.

Usage:
    uv run python -m integrations.opencall.replay_tool \\
        --fixture integrations/opencall/fixtures/quote_call.json \\
        [--api-url http://localhost:8000] [--delay 0.5]

Each fixture is a JSON array of events (our internal schema). The tool POSTs
them sequentially to `/webhook/opencall` with a valid HMAC signature computed
from `OPENCALL_WEBHOOK_SECRET` (defaults to `dev-secret` if unset).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

import httpx

from integrations.opencall.client import compute_signature


async def replay(fixture_path: Path, api_url: str, delay: float) -> int:
    secret = os.getenv("OPENCALL_WEBHOOK_SECRET", "dev-secret")
    events = json.loads(fixture_path.read_text(encoding="utf-8"))
    if not isinstance(events, list):
        print("Fixture must be a JSON array of events.", file=sys.stderr)
        return 2

    async with httpx.AsyncClient(timeout=30.0) as client:
        for i, ev in enumerate(events, 1):
            body = json.dumps(ev, ensure_ascii=False).encode("utf-8")
            sig = compute_signature(body, secret)
            print(f"→ [{i}/{len(events)}] {ev.get('event')}  call={ev.get('call_id')}  turn={ev.get('turn', 0)}")
            r = await client.post(
                f"{api_url.rstrip('/')}/webhook/opencall",
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "X-OpenCall-Signature": sig,
                },
            )
            r.raise_for_status()
            out = r.json() if r.content else {}
            if out.get("response"):
                print(f"  ← agent: {out['response']}")
            if out.get("actions"):
                for a in out["actions"]:
                    print(f"    · action: {a.get('kind')}  {a.get('payload', {})}")
            if i < len(events):
                await asyncio.sleep(delay)

    print("✓ Replay complete.")
    return 0


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fixture", type=Path, required=True, help="Path to events JSON.")
    p.add_argument("--api-url", default="http://localhost:8000")
    p.add_argument("--delay", type=float, default=0.5, help="Seconds between events.")
    args = p.parse_args()

    if not args.fixture.is_file():
        print(f"Fixture not found: {args.fixture}", file=sys.stderr)
        sys.exit(1)
    sys.exit(asyncio.run(replay(args.fixture, args.api_url, args.delay)))


if __name__ == "__main__":
    main()
