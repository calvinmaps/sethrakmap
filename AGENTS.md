# sethrakmap: agent notes

- **Don't hand-edit `src/sethrakmap/_upstream/`** except the shims (`__init__.py`,
  `dump.py`, `waiting.py`). It's Aider's code, managed by `tools/sync_upstream.py`.
  To fix something there, edit it and run `python tools/sync_upstream.py make-patch
  <name>`, then add a row to `patches/README.md`. Behaviour changes that aren't
  fixes to Aider go in `src/sethrakmap/engine.py`. See `docs/UPDATING_UPSTREAM.md`.
- **Output must stay deterministic.** `sethrakmap check` compares maps byte for byte,
  across OSes. Don't add timestamps, absolute paths, OS path separators or anything
  that depends on set order to the map.
- **Templates in `src/sethrakmap/templates/` are what other repos receive** from
  `sethrakmap init`. Agents in those repos follow `SKILL.md` literally; keep it
  accurate when commands or settings change.
- Tests: `pytest` (use the `.venv` if present). Run them after any change.

<!-- sethrakmap:agents:start -->
## Repo map

`REPO_MAP.md` is a map of this codebase: hand-written Notes on how it fits together,
then a generated list of the most-depended-on files with their key definitions.

- **Start here.** Read `REPO_MAP.md` before exploring, and use it to pick which files
  to open. It shows signatures, not behaviour: read the code you change.
- **Focus it.** `sethrakmap show --focus <path> --ident <name>` prints a map ranked
  around your task without changing any files.
- **Keep it current.** When a change adds, removes, renames or re-signs files,
  classes or functions, run `sethrakmap build`. When it changes how the project
  fits together, update the Notes section (between the `sethrakmap:notes`
  markers). Never hand-edit the Map section. Commit `REPO_MAP.md` with the change.
- **Check it.** `sethrakmap check` fails if the map is stale.
- **Full guide:** `.claude/skills/repo-map/SKILL.md`.
<!-- sethrakmap:agents:end -->
