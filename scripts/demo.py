"""End-to-end demo: replay a quote call fixture through the live API.

Expects stack to be up (`make bootstrap` or `make up` + seed). Prints:

  → webhook request we'd receive from OpenCall
  ← orchestrator response with intent, confidence, reply, and queued actions
  (Langfuse trace URL if LANGFUSE_HOST is configured)
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from integrations.opencall.replay_tool import replay


async def main() -> int:
    fixture = Path("integrations/opencall/fixtures/quote_call.json")
    api_url = os.getenv("API_URL", "http://localhost:8000")
    print(f"▶ Replaying {fixture} against {api_url}\n")
    code = await replay(fixture, api_url, delay=0.3)
    if code == 0 and os.getenv("LANGFUSE_HOST"):
        print(f"\n  Langfuse traces: {os.getenv('LANGFUSE_HOST')}")
    return code


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
