"""Run Aider's RepoMap outside Aider.

Aider's RepoMap expects an `io` object and a `main_model` from the Aider app.
This module supplies small stand-ins for both and subclasses RepoMap for the
few things a standalone, committed map needs differently. Keep such changes
here, not in _upstream/, so upstream syncs stay mechanical.
"""

from __future__ import annotations

import contextlib
import os
import sys
from dataclasses import dataclass

from functools import partial

from tqdm import tqdm

from ._upstream import repomap as _repomap
from ._upstream.repomap import CACHE_VERSION, RepoMap
from .config import CACHE_DIR

# Upstream shows a progress bar on big first scans. disable=None turns it off
# when stderr isn't a terminal (CI, agents capturing output).
_repomap.tqdm = partial(tqdm, disable=None)


class StderrIO:
    """The slice of Aider's InputOutput that RepoMap uses."""

    def __init__(self, verbose: bool = False):
        self.verbose = verbose

    def read_text(self, fname):
        try:
            with open(fname, encoding="utf-8") as f:
                return f.read()
        except (OSError, UnicodeError):
            return None

    def tool_output(self, msg="", **_):
        if self.verbose:
            print(msg, file=sys.stderr)

    def tool_warning(self, msg="", **_):
        if self.verbose:
            print(f"warning: {msg}", file=sys.stderr)

    def tool_error(self, msg="", **_):
        print(f"error: {msg}", file=sys.stderr)


class CharTokenModel:
    """Stands in for Aider's model: estimates tokens as characters / 4.

    A real tokenizer would vary by model and need a download; an estimate keeps
    the output identical on every machine, which a committed file needs.
    """

    chars_per_token = 4

    def token_count(self, text: str) -> float:
        return len(text) / self.chars_per_token


class StandaloneRepoMap(RepoMap):
    # Our own cache folder, so we never share or clobber Aider's.
    TAGS_CACHE_DIR = f"{CACHE_DIR}/v{CACHE_VERSION}"

    def get_rel_fname(self, fname):
        # Forward slashes on every OS, so the map is the same on Windows and in CI.
        return super().get_rel_fname(fname).replace(os.sep, "/")


@dataclass
class MapResult:
    text: str
    files_scanned: int


def build_map(
    root: str,
    files: list[str],
    tokens: int,
    focus: list[str] | None = None,
    idents: list[str] | None = None,
    have: list[str] | None = None,
    line_numbers: bool = False,
    verbose: bool = False,
) -> MapResult:
    """Rank `files` (paths relative to root, forward slashes) and render a map.

    focus:  paths to rank higher (Aider's "mentioned files").
    idents: identifiers to rank higher (Aider's "mentioned identifiers").
    have:   files the reader already has open (Aider's "chat files"): what they
            use and what uses them rank much higher, and they're left out of the
            output, so the map adds only what the reader hasn't seen.
    line_numbers: prefix kept lines with their line numbers, so a reader can open
            just that range. Off for the committed map, where numbers would change
            on every edit.
    """
    root = os.path.abspath(root)
    have_set = set(have or [])
    rm = StandaloneRepoMap(
        map_tokens=tokens,
        root=root,
        main_model=CharTokenModel(),
        io=StderrIO(verbose),
        verbose=verbose,
        refresh="always",
    )
    chat = [os.path.join(root, f) for f in files if f in have_set]
    other = [os.path.join(root, f) for f in files if f not in have_set]
    # Upstream prints a few messages with print(); keep stdout for the map only.
    with contextlib.redirect_stdout(sys.stderr), _tree_context(line_numbers):
        text = rm.get_ranked_tags_map_uncached(
            chat_fnames=chat,
            other_fnames=other,
            max_map_tokens=tokens,
            mentioned_fnames=set(focus or []),
            mentioned_idents=set(idents or []),
        )
    return MapResult(text=text or "", files_scanned=len(files))


@contextlib.contextmanager
def _tree_context(line_numbers: bool):
    """Upstream's render_tree hard-codes line_number=False; swap in a wrapper
    that turns it on, without copying render_tree out of the vendored code."""
    if not line_numbers:
        yield
        return
    original = _repomap.TreeContext

    def numbered(*args, **kwargs):
        kwargs["line_number"] = True
        return original(*args, **kwargs)

    _repomap.TreeContext = numbered
    try:
        yield
    finally:
        _repomap.TreeContext = original
