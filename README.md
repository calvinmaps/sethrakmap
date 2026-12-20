# sethrakmap

[Aider](https://aider.chat)'s repo map as a standalone tool and agent skill. It
writes a ranked, compact map of your codebase to `REPO_MAP.md`: the files the
rest of the code depends on most, with their classes, functions and signatures
but no bodies. It also sets your repo up so that **any** coding agent (Claude
Code, Codex, Cursor, Copilot, Aider, ...) reads the map, asks for focused
versions of it, and keeps it current as the code changes.

```text
app/services/billing.py:
⋮
│class BillingService:
│    def __init__(self, tax_rate: float = 0.2):
⋮
│    def create_invoice(self, customer: Customer, amount_cents: int) -> Invoice:
⋮
│    def refund_invoice(self, invoice: Invoice) -> Invoice:
⋮
```

## How it works

The ranking and rendering are Aider's own code, vendored unchanged apart from a
mechanical import rewrite and a short list of patches:

1. **tree-sitter** parses every file and its tag queries find where each name is
   defined and where it's referenced (40 languages; `sethrakmap languages`).
2. A **graph** links each file that references a name to the files that define it,
   weighted to favour specific names (`create_invoice`) over generic ones (`get`).
3. **PageRank** over that graph scores every definition; `--focus` and `--ident`
   personalise it toward the files and names you care about.
4. A **binary search** picks as many top definitions as fit the token budget, and
   `grep-ast` renders them with just enough surrounding structure to read.

## Install

Python 3.11 or newer.

```sh
pip install git+https://github.com/calvinmaps/sethrakmap.git
# or, from a checkout:
pip install -e .
```

## Set up a repo

```sh
cd your-repo
sethrakmap init          # add --ci for a GitHub Actions staleness check
```

`init` creates or updates these files, each of which you can turn off with a flag:

| File | What it gets |
|---|---|
| `REPO_MAP.md` | the map: a hand-written **Notes** section, then the generated **Map** section |
| `.sethrakmap.toml` | settings (budget, excludes, focus) |
| `AGENTS.md` | a short "Repo map" section between markers, read by most agents |
| `CLAUDE.md` | `@AGENTS.md`, so Claude Code reads the same instructions |
| `.claude/skills/repo-map/` | the agent guide as an [Agent Skill](https://agentskills.io): a short `SKILL.md` and a `reference.md` read only when needed; `--skill-dir` writes it elsewhere too |
| `.gitignore`, `.gitattributes` | ignore the tag cache; LF endings for the map |
| `.github/workflows/repo-map.yml` | with `--ci`: fail PRs whose map is stale |

Running `init` again is safe: it updates its own sections and leaves the rest of each file alone.

## Upgrading

```sh
pip install --upgrade git+https://github.com/calvinmaps/sethrakmap.git
sethrakmap --version
```

Then, in each repo that uses it, run `init` again with **the same options as the
first time**, and commit the changed files:

```sh
sethrakmap init
# for example, if opencode has its own copy of the skill:
sethrakmap init --skill-dir .claude/skills/repo-map --skill-dir .opencode/skills/repo-map
```

This refreshes the agent instructions and rebuilds the map; Notes and settings are
kept. A skill folder you don't name keeps its old version. Agents can do all of
this themselves: the steps are also in each repo's `reference.md`.

If pip keeps the old version (the version number didn't change between two
commits), add `--force-reinstall --no-deps`.

## Use it

| Command | What it does |
|---|---|
| `sethrakmap build` | rebuild the Map section of `REPO_MAP.md`, keeping Notes |
| `sethrakmap check` | exit 1 with a diff if the Map section is stale |
| `sethrakmap show [--have PATH] [--focus PATH] [--ident NAME] [--lines] [--tokens N]` | print a map ranked around a task (default ~1k tokens); writes nothing |
| `sethrakmap refs NAME [--tokens N]` | print where a name is referenced (mostly calls), each inside its enclosing function; matched by name, not a true call graph; writes nothing |
| `sethrakmap languages` | list languages whose definitions it can map |

The first build parses every file (about 250 files a second); after that a tag
cache in `.sethrakmap-cache/` makes rebuilds take about a second.

### How agents are told to use it

Aider gives its model the map automatically. It ranks the map around the files
already in the chat and leaves those files out. A general agent has to choose to
read the map, so the instructions are written to keep that cheap:

- **Use the map only when it's the cheapest lookup.** Agents skip it when they
  already know the file, and search directly when they have a name. They read the
  short Notes before the Map.
- **Get focused maps the way Aider does.** `show --have <file>` ranks code around
  the files the agent already has, leaves those files out, and stays within about
  1k tokens. `--lines` adds line numbers, so the agent opens a range instead of a
  whole file.
- **Load as little as possible.** The `AGENTS.md` section is one paragraph
  (~150 tokens) and the skill body is ~700 tokens. Settings and troubleshooting
  live in `reference.md`, which agents open only when needed. `build` warns if
  Notes grow past ~500 tokens.
- **Maintain it cheaply.** Agents rebuild once at the end of a structural change,
  not after each edit, and leave `check` to CI.

### Keeping it current

Agents follow the skill: rebuild after changes that add, remove, rename or
re-sign files, classes or functions; update Notes when the shape of the project
changes; commit the map with the change. To enforce it, use one of these:

- **CI**: `sethrakmap init --ci`, or run `sethrakmap check` in your own pipeline.
- **pre-commit**: hooks `sethrakmap` (rebuild) and `sethrakmap-check`, see `.pre-commit-hooks.yaml`.

The map is the same on every OS and every run for the same code (forward-slash
paths, character-based token estimate, fixed hash seed), so `check` only fails
when the code really changed.

### Settings

`.sethrakmap.toml`, or `[tool.sethrakmap]` in `pyproject.toml`:

```toml
output = "REPO_MAP.md"
tokens = 2048             # estimated as characters / 4
exclude = ["vendor/**", "**/*_pb2.py"]   # gitignore-style; git-ignored files are always skipped
focus = []                # paths to always rank higher
idents = []               # names to always rank higher
max_file_kb = 500
```

## Following Aider upstream

Aider's code lives in `src/sethrakmap/_upstream/`, managed by
`tools/sync_upstream.py`. Run `status` to see upstream commits since the vendored
one, `diff` to read them, and `sync` to take them. Your fixes to Aider's code live
as patches in `patches/` and are reapplied on each sync. A scheduled workflow
runs `status` monthly. See [docs/UPDATING_UPSTREAM.md](docs/UPDATING_UPSTREAM.md).

## License

Apache 2.0. Includes code from Aider (Apache 2.0); see [NOTICE](NOTICE).
