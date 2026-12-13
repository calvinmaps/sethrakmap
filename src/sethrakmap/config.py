"""Settings for a repo, from .sethrakmap.toml or [tool.sethrakmap] in pyproject.toml."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path

CONFIG_FILE = ".sethrakmap.toml"
CACHE_DIR = ".sethrakmap-cache"


@dataclass
class Config:
    output: str = "REPO_MAP.md"
    # Budget for the generated map, in estimated tokens (characters / 4).
    tokens: int = 2048
    # Glob patterns (relative to the repo root, forward slashes) to leave out.
    exclude: list[str] = field(default_factory=list)
    # Paths and identifiers to rank higher in the committed map.
    focus: list[str] = field(default_factory=list)
    idents: list[str] = field(default_factory=list)
    # Files bigger than this are skipped (minified or generated code).
    max_file_kb: int = 500
    source: str | None = None  # where the settings came from, for messages


def load(root: Path) -> Config:
    data: dict = {}
    source = None
    own = root / CONFIG_FILE
    pyproject = root / "pyproject.toml"
    if own.exists():
        data = tomllib.loads(own.read_text(encoding="utf-8"))
        source = CONFIG_FILE
    elif pyproject.exists():
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        data = data.get("tool", {}).get("sethrakmap", {})
        source = "pyproject.toml [tool.sethrakmap]" if data else None

    known = {f.name for f in fields(Config)} - {"source"}
    unknown = set(data) - known
    if unknown:
        raise SystemExit(f"{source}: unknown setting(s): {', '.join(sorted(unknown))}")
    return Config(**data, source=source)
