"""Choose which files go into the map."""

from __future__ import annotations

import os
import re
import subprocess
from functools import lru_cache
from pathlib import Path

from .config import CACHE_DIR

# Used only when the folder isn't a git repo; in a repo, .gitignore decides.
SKIP_DIRS = {"node_modules", "__pycache__", "venv", "dist", "build", "target"}


@lru_cache(maxsize=None)
def _glob_re(pattern: str) -> re.Pattern:
    """gitignore-flavoured glob: ** spans folders, * and ? stay within one."""
    pattern = pattern.strip()
    # As in .gitignore, a slash at the start or in the middle anchors the pattern
    # to the root; otherwise it matches at any depth. A trailing slash doesn't count.
    anchored = "/" in pattern.rstrip("/")
    pattern = pattern.lstrip("/")
    if pattern.endswith("/"):
        pattern += "**"
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif pattern.startswith("**", i):
            out += ".*"
            i += 2
        elif pattern[i] == "*":
            out += "[^/]*"
            i += 1
        elif pattern[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(pattern[i])
            i += 1
    if not anchored:
        out = "(?:.*/)?" + out
    return re.compile(out + "(?:/.*)?")


def matches(path: str, patterns: list[str]) -> bool:
    return any(_glob_re(p).fullmatch(path) for p in patterns)


def _git_files(root: Path) -> list[str] | None:
    try:
        res = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=root, capture_output=True, check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return [p for p in res.stdout.decode("utf-8", "replace").split("\0") if p]


def _walk_files(root: Path) -> list[str]:
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS]
        for name in filenames:
            rel = os.path.relpath(os.path.join(dirpath, name), root)
            out.append(rel.replace(os.sep, "/"))
    return out


def discover(root: Path, output: str, exclude: list[str], max_file_kb: int) -> list[str]:
    """Files to map, relative to root with forward slashes, sorted."""
    candidates = _git_files(root)
    if candidates is None:
        candidates = _walk_files(root)
    skip = [output, f"{CACHE_DIR}/", *exclude]
    limit = max_file_kb * 1024
    keep = []
    for rel in candidates:
        if matches(rel, skip):
            continue
        p = root / rel
        try:
            # Tracked files deleted from disk, folders (submodules), huge files.
            if not p.is_file() or p.stat().st_size > limit:
                continue
        except OSError:
            continue
        keep.append(rel)
    return sorted(set(keep))
