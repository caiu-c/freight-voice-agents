"""Git-tracked prompt registry.

Loads Jinja2 templates from `agents/prompts/templates/` with versioning by file
name suffix (e.g., `intent_zero_shot.v2.j2`). The registry returns the highest
version unless an explicit version is asked for.

Rationale: keeping prompts in the repo (vs a managed prompt store) means every
prompt change has a PR and diff — auditable and reviewable.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

TEMPLATES_DIR = Path(__file__).parent / "templates"
_VERSION_RE = re.compile(r"\.v(\d+)\.j2$")


@lru_cache(maxsize=1)
def _env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(default=False),
        keep_trailing_newline=True,
    )


def _discover(name: str) -> str:
    candidates = sorted(
        (p for p in TEMPLATES_DIR.glob(f"{name}.v*.j2")),
        key=lambda p: int(_VERSION_RE.search(p.name).group(1)),  # type: ignore[union-attr]
        reverse=True,
    )
    if not candidates:
        raise FileNotFoundError(f"No template '{name}' found in {TEMPLATES_DIR}")
    return candidates[0].name


def render(name: str, version: int | None = None, /, **ctx) -> str:
    """Render a versioned prompt. `name` is the stem, e.g. 'intent_zero_shot'."""
    tpl_name = f"{name}.v{version}.j2" if version else _discover(name)
    return _env().get_template(tpl_name).render(**ctx)
