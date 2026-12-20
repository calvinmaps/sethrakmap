# Taking updates from Aider

sethrakmap's ranking and rendering are Aider's own code, copied into
`src/sethrakmap/_upstream/`. This guide is for maintainers bringing in Aider's
later changes. Expect to do it rarely: as of the vendored commit, Aider's
ranking logic last changed in March 2025, and most later changes add tree-sitter
queries for more languages.

## How the code is split

| Where | What | Who edits it |
|---|---|---|
| `src/sethrakmap/_upstream/` | Aider's `repomap.py`, `special.py`, `queries/`, license | Only `tools/sync_upstream.py` (plus the shims `dump.py`, `waiting.py`, `__init__.py`) |
| `patches/` | Fixes to Aider's code, reapplied on every sync | You, via `make-patch` |
| `src/sethrakmap/engine.py` | Adapters (`io`, token counter), a `RepoMap` subclass for paths and cache location | You |
| everything else | CLI, config, file discovery, REPO_MAP.md format, templates | You |

`_upstream/UPSTREAM.json` records the Aider commit, the date, the patches applied
and the files copied.

## Routine check

```sh
python tools/sync_upstream.py status
```

Exit code 0 means nothing relevant changed upstream; 2 means there are commits to
look at, which it lists. The `upstream-watch` workflow runs this monthly and
fails when there's something new, so GitHub will email you.

## Taking an update

```sh
python tools/sync_upstream.py diff             # read what changed upstream
python tools/sync_upstream.py sync             # or: sync --ref <commit or tag>
pytest
git diff src/sethrakmap/_upstream              # review the result
sethrakmap build                               # refresh this repo's own map
```

Then commit with a message naming the Aider commit, for example
`Sync Aider repo map to 1a2b3c4`.

### What can go wrong

- **A patch no longer applies.** `sync` says which. Check whether Aider fixed the
  same problem (then delete the patch file and its row in `patches/README.md`). If
  not, make the edit again by hand in `_upstream/` and run
  `python tools/sync_upstream.py make-patch <same-name>` to regenerate it.
- **"upstream now imports modules we don't provide".** Aider's `repomap.py`
  started using another `aider.X` module. Either add it to `TRACKED` in
  `tools/sync_upstream.py` (if it's small and self-contained, like `special.py`)
  or write a shim `_upstream/X.py` and add its name to `SHIMS`.
- **`RepoMap`'s interface changed.** If `engine.py` breaks (a constructor
  argument renamed, a method that `StandaloneRepoMap` overrides moved), adapt
  `engine.py`, not the vendored file. `engine.py` also swaps two module-level
  names in `_upstream/repomap.py`: `tqdm` (to silence the progress bar) and
  `TreeContext` (for `show --lines`). If upstream stops importing either by that
  name, the tests for quiet output and line numbers will catch it. `find_refs`
  also reads Aider's `Tag` records (`name`, `kind`, `line`, with line -1 meaning
  "position unknown"); the `test_refs_*` tests cover that.
- **Dependency changes.** Compare Aider's `requirements.txt` pins for
  `grep-ast`, `tree-sitter`, `tree-sitter-language-pack` and `networkx` with
  `pyproject.toml`, and move ours to match after the tests pass.

## Changing Aider's code yourself

1. Edit the file in `src/sethrakmap/_upstream/`.
2. `python tools/sync_upstream.py make-patch 0002-short-name`
3. Add a row to `patches/README.md` saying why.
4. Run `python tools/sync_upstream.py sync` to confirm the patch reapplies cleanly.

An edit made without step 2 is lost at the next sync.

## Map output changes

A sync can change the ranking or rendering, so every repo using sethrakmap will
see `sethrakmap check` fail until it rebuilds. Mention ranking changes in the
release notes, so that users expect a one-time rebuild after upgrading.
