---
name: repo-map
description: Use this repository's repo map (REPO_MAP.md) to find your way around the code, and keep it up to date. Read it at the start of any task that needs you to understand or change code here; get a focused map with `sethrakmap show`; rebuild it and update its Notes after changes that add, remove, rename or re-sign files, classes or functions, or that change how the project fits together.
---

# Repo map

`REPO_MAP.md` at the repo root is a compact map of this codebase: the files that the
rest of the code depends on most, each with its key classes, functions and
signatures and with bodies left out. It's made by `sethrakmap`, which uses
[Aider](https://aider.chat)'s repo map: tree-sitter finds definitions and
references, and PageRank over the reference graph decides what's important enough
to fit in the token budget.

## Reading it

The file has two sections:

- **Notes**: hand-written: what the project is for, how the parts fit together,
  entry points, conventions, gotchas. Read this first.
- **Map**: generated. Each `path:` line is followed by that file's important
  definitions; `⋮` marks code that was left out and `│` marks lines kept for
  context. A bare path (no colon) is a file with nothing parsed. Files nearer the
  top of the ranking matter more, but the map is printed in path order.

Use it to decide **which files to open**, not as a substitute for reading code you
are about to change. It shows signatures, not behaviour, and it can be behind the
working tree.

## Getting a focused map

The committed map is a general overview. For the task in hand, ask for one ranked
around what you're working on; it prints to the terminal and changes no files:

```sh
sethrakmap show --focus src/auth/session.py --ident SessionManager --ident revoke
sethrakmap show --focus src/api/ --tokens 4096
```

`--focus` takes files or folders (relative to the repo root) and `--ident` takes
names of classes, functions or variables; both may repeat. Matching files and the
files they're connected to rank higher. If `sethrakmap` isn't on your PATH, try
`python -m sethrakmap`; if neither works, tell the user it isn't installed and
carry on with ordinary search.

## Keeping it up to date

The map is only useful while it matches the code. As part of finishing a change
(the same step where you'd update tests or docs), do the following.

**1. Rebuild the map section** when your change did any of these:

- added, deleted, moved or renamed a source file
- added, removed or renamed a class, function, method or exported constant
- changed a signature (parameters, return type) of something other code uses

```sh
sethrakmap build
```

Edits inside function bodies don't need a rebuild, but one never hurts; if
`sethrakmap check` passes, the map is current. Never hand-edit the Map section:
your edits would be overwritten and `sethrakmap check` would fail in CI.

**2. Update the Notes section by hand** when the change affects how someone new
would understand the project: a new subsystem or feature area, a new entry point
or command, a changed data flow, a new convention, or a bug whose cause is a trap
others could fall into. Edit only between the `sethrakmap:notes` markers, keep it
brief (it competes for the reader's attention with the map), and remove anything
your change made untrue. Most bug fixes need no Notes change.

**3. Commit `REPO_MAP.md` with the change** it describes, in the same commit.

## Changing what the map covers

Settings live in `.sethrakmap.toml` (or `[tool.sethrakmap]` in `pyproject.toml`):

| Setting | Use it to |
|---|---|
| `tokens` | make the map bigger or smaller (default 2048) |
| `exclude` | leave out paths: generated code, vendored libraries, fixtures (`["vendor/**", "**/*.pb.go"]`) |
| `focus` / `idents` | always rank some paths or names higher in the committed map |
| `max_file_kb` | skip large files (default 500) |

Files ignored by git are never mapped. After changing settings, run
`sethrakmap build` and commit both files.

## Commands

| Command | What it does |
|---|---|
| `sethrakmap build` | rebuild the Map section of `REPO_MAP.md` (Notes are kept) |
| `sethrakmap check` | exit 1 if the Map section is out of date (used in CI) |
| `sethrakmap show [--focus P] [--ident N] [--tokens T]` | print a focused map; writes nothing |
| `sethrakmap languages` | list languages it can parse |

## If something looks wrong

- **A file you expected is missing**: it may be below the budget cut, excluded, ignored
  by git, or in a language without definitions support (`sethrakmap languages`).
  Try `sethrakmap show --focus <file>`.
- **The map lists scratch files**: files that git doesn't ignore are mapped even
  before they're committed. Delete them, or add them to `.gitignore` or `exclude`.
- **Merge conflict in `REPO_MAP.md`**: resolve the Notes section by hand if both sides
  changed it, take either side for the Map section, then run `sethrakmap build`.
- **`check` fails in CI but passes locally**: someone committed code without
  rebuilding. Run `sethrakmap build` and commit.
