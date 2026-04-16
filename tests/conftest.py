"""Shared pytest plumbing.

Makes the monorepo source roots importable without installing each sub-package.
"""

from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent

for sub in [
    "apps/api/src",
    "apps/orchestrator/src",
    "apps/worker/src",
]:
    p = str(ROOT / sub)
    if p not in sys.path:
        sys.path.insert(0, p)

# Project root — for `from agents...`, `from rag...`, `from integrations...`
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
