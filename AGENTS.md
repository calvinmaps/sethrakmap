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
- **Raise `__version__` in `src/sethrakmap/__init__.py`** in any change that users
  or their agents would notice (commands, output, templates, dependencies).
  Otherwise `pip install --upgrade` keeps the old copy. If upgrading needs a new
  step, update "Upgrading" in both `README.md` and `templates/reference.md`.
- Tests: `pytest` (use the `.venv` if present). Run them after any change.

<!-- sethrakmap:agents:start -->
## Repo map

`REPO_MAP.md` maps this codebase: short Notes, then key files with their signatures. Use it only to find code you can't locate directly; search first if you have a name. Read its Notes before its Map. To see what connects to files you're working on, run `sethrakmap show --have <file> --lines`. After changes that add, remove, rename or re-sign files, classes or functions, run `sethrakmap build` once at the end and commit `REPO_MAP.md`. Edit only its Notes by hand. Details: `.claude/skills/repo-map/SKILL.md`.
<!-- sethrakmap:agents:end -->
