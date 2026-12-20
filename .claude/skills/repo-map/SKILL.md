---
name: repo-map
description: Locate code in this repo cheaply with its repo map (REPO_MAP.md, `sethrakmap show` and `sethrakmap refs`), and refresh the map after structural changes. Use when you need code whose location you don't know, need a function's callers, or when finishing a change that added, removed, renamed or re-signed files, classes or functions.
---

# Repo map

The map saves you exploring. Spend tokens on it only when it's the cheapest way to find code.

## Finding code: use the first step that works

1. **You know the file** (named by the user, in a stack trace, obvious from the task): open it. Skip the map.
2. **You have a distinctive name or string**: search for it. That's cheaper than any map.
3. **You need the callers of a function, method or class**: `sethrakmap refs <name>` prints each call with its line number inside the enclosing function. It matches by name only (every `save` counts) and mostly sees calls, not imports or type hints. Before renaming or deleting something, also do a text search, or use your language server's find-references if you have one.
4. **You need to know what connects to the files you're working on**:
   `sethrakmap show --have <file> [--have <file>] --lines`
   This ranks the code those files use and are used by, leaves out the files you already have, and prints line numbers.
5. **You don't know where anything is**: read the Notes section at the top of `REPO_MAP.md`. Read the Map section below it only if Notes doesn't point you to the right files.

Add `--ident <name>` or `--focus <path>` to `show` to steer it. The default budget is 1024 tokens; `--tokens 512` is often enough.

## Reading map output

- `path:` is followed by that file's definitions; `⋮` marks code left out; a bare path has no parsed definitions.
- With `--lines`, open just the range you need, starting at that line, not the whole file.
- It shows signatures only and may lag the code. Confirm in the source before relying on a detail.
- Don't fetch what you already have: after reading `REPO_MAP.md`, call `show` only with `--have` or `--focus`.

## After changing code (once, at the end; not after each edit)

- **Structural change** (added, removed, renamed or moved a file; added, removed, renamed or re-signed a class, function or method): run `sethrakmap build` and commit `REPO_MAP.md` with the change. Edits inside function bodies need nothing.
- **Notes**: only if a newcomer's picture changed (new subsystem, entry point, convention or trap). Write a line or two, delete anything now untrue, and keep the section under ~40 lines.
- Never edit the Map section by hand. Leave `sethrakmap check` to CI.
- If `sethrakmap` isn't installed (try `python -m sethrakmap` too), skip the rebuild and tell the user the map needs one.

Settings, all options and troubleshooting: `reference.md` next to this file. Read it only when you need it.
