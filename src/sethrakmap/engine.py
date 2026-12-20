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

from pygments.lexers import guess_lexer_for_filename
from pygments.token import Token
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


def _repo_map(root: str, tokens: int, verbose: bool) -> StandaloneRepoMap:
    return StandaloneRepoMap(
        map_tokens=tokens,
        root=root,
        main_model=CharTokenModel(),
        io=StderrIO(verbose),
        verbose=verbose,
        refresh="always",
    )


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
    rm = _repo_map(root, tokens, verbose)
    chat = [os.path.join(root, f) for f in files if f in have_set]
    other = [os.path.join(root, f) for f in files if f not in have_set]
    # Upstream prints a few messages with print(); keep stdout for the map only.
    options = {"line_number": True} if line_numbers else {}
    with contextlib.redirect_stdout(sys.stderr), _tree_context(**options):
        text = rm.get_ranked_tags_map_uncached(
            chat_fnames=chat,
            other_fnames=other,
            max_map_tokens=tokens,
            mentioned_fnames=set(focus or []),
            mentioned_idents=set(idents or []),
        )
    return MapResult(text=text or "", files_scanned=len(files))


@contextlib.contextmanager
def _tree_context(**options):
    """Upstream's render_tree hard-codes its TreeContext options; swap in a wrapper
    that overrides some, without copying render_tree out of the vendored code."""
    original = _repomap.TreeContext

    def wrapped(*args, **kwargs):
        return original(*args, **{**kwargs, **options})

    _repomap.TreeContext = wrapped
    try:
        yield
    finally:
        _repomap.TreeContext = original


@dataclass
class RefsResult:
    text: str  # rendered references, cut to the token budget
    definitions: list[tuple[str, int]]  # (path, 1-based line)
    references: dict[str, int]  # path -> number of lines that refer to the name
    omitted: dict[str, int]  # path -> lines left out of text to fit the budget


def find_refs(
    root: str, files: list[str], name: str, tokens: int, verbose: bool = False
) -> RefsResult:
    """Find where `name` is referenced and show each place inside its enclosing scopes.

    Reads the same cached tags as build_map. Matching is by name only, and what
    counts as a reference is up to each language's tag query (often just calls).
    """
    root = os.path.abspath(root)
    rm = _repo_map(root, tokens, verbose)
    definitions: list[tuple[str, int]] = []
    ref_lines: dict[str, list[int]] = {}
    blocks: list[str] = []
    omitted: dict[str, int] = {}
    used = 0.0

    # header_max=1: name each enclosing scope by its first line, without docstrings.
    with contextlib.redirect_stdout(sys.stderr), _tree_context(line_number=True, header_max=1):
        for rel in files:
            path = os.path.join(root, rel)
            tags = [t for t in rm.get_tags(path, rel) if t.name == name]
            defs = {t.line for t in tags if t.kind == "def"}
            definitions += [(rel, line + 1) for line in sorted(defs)]
            refs = {t.line for t in tags if t.kind == "ref"}
            if -1 in refs:
                # Upstream's fallback for languages without reference queries
                # records names but not where they are.
                refs = _name_lines(rm.io.read_text(path) or "", path, name)
            lines = sorted(refs - defs)
            if lines:
                ref_lines[rel] = lines

        for rel, lines in ref_lines.items():
            # Halve a file's references until it fits; report the rest as omitted.
            keep = len(lines)
            while keep:
                body = rm.render_tree(os.path.join(root, rel), rel, lines[:keep])
                body = "\n".join(line[:120] for line in body.splitlines())
                block = f"\n{rel}:\n{body}\n"
                cost = rm.main_model.token_count(block)
                if used + cost <= tokens:
                    blocks.append(block)
                    used += cost
                    break
                keep //= 2
            if keep < len(lines):
                omitted[rel] = len(lines) - keep

    return RefsResult(
        text="".join(blocks),
        definitions=definitions,
        references={rel: len(lines) for rel, lines in ref_lines.items()},
        omitted=omitted,
    )


def _name_lines(code: str, path: str, name: str) -> set[int]:
    """0-based lines where `name` is an identifier, skipping comments and strings."""
    try:
        lexer = guess_lexer_for_filename(path, code)
    except Exception:  # same fallback upstream uses for its own lexing
        return set()
    return {
        code.count("\n", 0, pos)
        for pos, kind, value in lexer.get_tokens_unprocessed(code)
        if kind in Token.Name and value == name
    }
