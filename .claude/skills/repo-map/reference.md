# Repo map reference

## How the map is made

`sethrakmap` uses [Aider](https://aider.chat)'s repo map. tree-sitter finds where
names are defined and referenced, and PageRank over that reference graph scores
each definition. The highest-scoring definitions that fit the token budget are
printed with their bodies left out. Files nearer the top of the ranking matter
more, but output is printed in path order.

`REPO_MAP.md` has two sections:

- **Notes**: hand-written, kept on rebuild.
- **Map**: generated. The committed map has no line numbers, because they would
  change on every edit.

## Commands

| Command | What it does |
|---|---|
| `sethrakmap show [options]` | print a map; writes nothing |
| `sethrakmap refs NAME [--tokens N]` | print where a name is referenced, inside the enclosing functions; writes nothing |
| `sethrakmap build [--tokens N]` | rebuild the Map section (Notes are kept); prints "up to date" if nothing changed |
| `sethrakmap check` | exit 1 if the Map section is stale (for CI) |
| `sethrakmap languages` | languages whose definitions can be mapped |

`show` options:

| Option | Effect |
|---|---|
| `--have PATH` | files or folders you already have open: what they use and what uses them rank much higher, and they're left out of the output |
| `--focus PATH` | files or folders to rank higher, and keep in the output |
| `--ident NAME` | class, function or variable names to rank higher |
| `--lines` | prefix kept lines with line numbers |
| `--tokens N` | budget (default 1024) |

All options repeat. Paths may be relative to the repo root, or absolute.

`refs` is not a call graph:

- It matches the bare name, so same-named methods of different classes are mixed
  together. "Defined:" lists every definition, which shows when a name is ambiguous.
- What counts as a reference depends on the language. Many record only calls, so
  imports, type hints and functions passed as values can be missing.
- In languages that record none (C and C++, for example), it lists every use of the
  name as an identifier, leaving out comments and strings.
- Files that don't fit the budget (default 1024) are listed with counts at the end.

## Settings

Settings live in `.sethrakmap.toml`, or under `[tool.sethrakmap]` in `pyproject.toml`.
After changing them, run `sethrakmap build` and commit both files.

| Setting | Use it to |
|---|---|
| `tokens` | change the committed map's size (default 2048) |
| `exclude` | leave out paths, gitignore-style: `["vendor/**", "**/*_pb2.py"]` |
| `focus` / `idents` | always rank some paths or names higher in the committed map |
| `max_file_kb` | skip files larger than this (default 500) |

Files ignored by git are never mapped. Untracked files that aren't ignored are.

## Upgrading sethrakmap

Do this when the user asks for it, not as part of other work.

1. Find every copy of this skill in the repo: look for `repo-map/SKILL.md`,
   including in hidden folders such as `.claude/` and `.opencode/`.
2. `pip install --upgrade git+https://github.com/calvinmaps/sethrakmap.git`, then
   `sethrakmap --version`. If pip keeps the old version, add
   `--force-reinstall --no-deps`.
3. Run `sethrakmap init` with one `--skill-dir <folder>` for each copy found, for
   example `--skill-dir .claude/skills/repo-map --skill-dir .opencode/skills/repo-map`.
   A copy you don't name stays on the old version. Add `--ci` if
   `.github/workflows/repo-map.yml` exists; it rewrites that file, so restore any
   local changes to it.
4. Review the diff. `init` refreshes the skill files, the repo map section of
   `AGENTS.md` and the Map section of `REPO_MAP.md`. It keeps Notes and settings.
5. Commit the changed files together, and tell the user that agents need a new
   session to see the new instructions.

## Speed

The first run in a fresh clone parses every file, at roughly 250 files a second.
After that, a tag cache in `.sethrakmap-cache/` makes runs take about a second.
In a large repo with a cold cache, prefer the committed `REPO_MAP.md` over `show`
for a first look.

## Troubleshooting

- **A file you expected is missing**: it may fall below the budget, be excluded or
  ignored, or be in a language without definition support. Try
  `sethrakmap show --focus <file>`.
- **The map lists scratch files**: delete them, or add them to `.gitignore` or
  `exclude`.
- **Merge conflict in `REPO_MAP.md`**: if both sides changed Notes, merge them by
  hand. For the Map section, take either side. Then run `sethrakmap build`.
- **`check` fails in CI**: someone committed code without rebuilding. Run
  `sethrakmap build` and commit. If it passes locally, CI probably installed a
  newer sethrakmap: upgrade as above.
