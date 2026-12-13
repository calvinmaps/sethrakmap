# `_upstream/`: vendored Aider repo map

Everything here except the files marked **shim** is copied from
[Aider](https://github.com/Aider-AI/aider) (Apache 2.0, see `LICENSE.txt`) by
`tools/sync_upstream.py`. The commit it came from is in `UPSTREAM.json`.

| File | Source |
|---|---|
| `repomap.py` | `aider/repomap.py` |
| `special.py` | `aider/special.py` |
| `queries/` | `aider/queries/` (tree-sitter tag queries; see the READMEs inside for their own origins) |
| `LICENSE.txt` | Aider's license |
| `__init__.py`, `dump.py`, `waiting.py` | **shim**: our stand-ins for Aider modules we don't copy |

The copied files differ from upstream in two ways only, both reapplied on every sync:

1. `from aider.X import ...` is rewritten to `from .X import ...`.
2. The patches in `/patches` are applied (each is described in `patches/README.md`).

**Don't hand-edit the copied files without making a patch**, or the next sync
will silently drop the change. Edit, then run
`python tools/sync_upstream.py make-patch <short-name>`.

Behaviour that isn't a fix to Aider's code (paths, cache location, output
format) belongs in `src/sethrakmap/engine.py`, which subclasses `RepoMap`.
