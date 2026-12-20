"""sethrakmap command line."""

from __future__ import annotations

import argparse
import difflib
import json
import os
import subprocess
import sys
from importlib import resources
from pathlib import Path

from . import __version__, config, mapfile

AGENTS_START = "<!-- sethrakmap:agents:start -->"
AGENTS_END = "<!-- sethrakmap:agents:end -->"
DEFAULT_SKILL_DIR = ".claude/skills/repo-map"
SKILL_FILES = ("SKILL.md", "reference.md")
# `show` answers a question about part of the code, so it gets Aider's default
# budget for a map alongside open files, not the larger whole-repo budget.
SHOW_TOKENS = 1024
NOTES_TOKEN_LIMIT = 500
# Not on PyPI, so CI installs from the repo.
INSTALL_SPEC = "git+https://github.com/calvinmaps/sethrakmap.git"


def upstream_info() -> dict:
    p = resources.files("sethrakmap._upstream").joinpath("UPSTREAM.json")
    return json.loads(p.read_text(encoding="utf-8"))


def upstream_label() -> str:
    info = upstream_info()
    return f"aider {info['commit'][:7]}, {info['commit_date']}"


def template(name: str, **values: str) -> str:
    text = resources.files("sethrakmap.templates").joinpath(name).read_text(encoding="utf-8")
    for key, val in values.items():
        text = text.replace("{{" + key + "}}", val)
    return text


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


# ------------------------------------------------------------------ helpers


def find_root(start: str | None) -> Path:
    """`start` if given, else the git top level of the current folder, else the folder."""
    if start:
        return Path(start).resolve()
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, check=True).stdout.strip()
        return Path(out).resolve()
    except (OSError, subprocess.CalledProcessError):
        return Path.cwd()


def mapped_files(root: Path, cfg: config.Config) -> list[str]:
    from .files import discover

    files = discover(root, cfg.output, cfg.exclude, cfg.max_file_kb)
    if not files:
        raise SystemExit(f"no files to map under {root} (all excluded, or ignored by git?)")
    return files


def generate(root: Path, cfg: config.Config, tokens: int | None = None,
             focus: list[str] | None = None, idents: list[str] | None = None,
             have: list[str] | None = None, line_numbers: bool = False,
             verbose: bool = False):
    from .engine import build_map  # heavy imports: tree-sitter, networkx

    files = mapped_files(root, cfg)
    return build_map(
        str(root), files, tokens or cfg.tokens,
        focus=expand_paths(root, focus if focus is not None else cfg.focus, files, "--focus"),
        idents=idents if idents is not None else cfg.idents,
        have=expand_paths(root, have or [], files, "--have"),
        line_numbers=line_numbers,
        verbose=verbose,
    )


def expand_paths(root: Path, paths: list[str], files: list[str], flag: str) -> list[str]:
    """Turn files or folders (relative to root, or absolute under it) into the
    mapped files they cover."""
    out = []
    for raw in paths:
        p = Path(raw)
        if p.is_absolute():
            try:
                p = p.resolve().relative_to(root)
            except ValueError:
                print(f"warning: {flag} {raw} is outside {root}", file=sys.stderr)
                continue
        rel = p.as_posix().strip("/")
        if rel.startswith("./"):
            rel = rel[2:]
        rel = "" if rel == "." else rel
        hits = [f for f in files if not rel or f == rel or f.startswith(rel + "/")]
        if not hits:
            print(f"warning: {flag} {raw} matches no mapped file", file=sys.stderr)
        out.extend(hits)
    return out


def map_section(root: Path, cfg: config.Config, verbose=False) -> str:
    result = generate(root, cfg, verbose=verbose)
    return mapfile.map_block(result.text, cfg.tokens, result.files_scanned, upstream_label())


# ------------------------------------------------------------------ commands


def cmd_build(args) -> int:
    root = find_root(args.root)
    cfg = config.load(root)
    if args.tokens:
        cfg.tokens = args.tokens
    out = root / cfg.output
    existing = out.read_text(encoding="utf-8") if out.exists() else ""
    notes = mapfile.read_notes(existing)
    if existing and notes is None:
        print(f"warning: no Notes markers in {cfg.output}; starting a fresh Notes section",
              file=sys.stderr)
    if notes and len(notes) / 4 > NOTES_TOKEN_LIMIT:
        print(f"warning: the Notes section is about {len(notes) // 4} tokens; agents read it "
              f"often, so keep it under {NOTES_TOKEN_LIMIT}", file=sys.stderr)
    new = mapfile.compose(map_section(root, cfg, args.verbose), notes)
    if new == existing:
        print(f"{cfg.output} is up to date")
        return 0
    write_text(out, new)
    print(f"wrote {cfg.output}")
    return 0


def cmd_check(args) -> int:
    root = find_root(args.root)
    cfg = config.load(root)
    out = root / cfg.output
    if not out.exists():
        print(f"{cfg.output} does not exist; run: sethrakmap build", file=sys.stderr)
        return 1
    current = mapfile.read_map(out.read_text(encoding="utf-8"))
    if current is None:
        print(f"{cfg.output} has no map section; run: sethrakmap build", file=sys.stderr)
        return 1
    fresh = map_section(root, cfg, args.verbose)
    if current.strip() == fresh.strip():
        print(f"{cfg.output} is up to date")
        return 0
    print(f"{cfg.output} is out of date; run: sethrakmap build\n", file=sys.stderr)
    diff = list(difflib.unified_diff(current.splitlines(), fresh.splitlines(),
                                     "committed", "current code", lineterm="", n=1))
    for line in diff[:60]:
        print(line, file=sys.stderr)
    if len(diff) > 60:
        print(f"... {len(diff) - 60} more diff lines", file=sys.stderr)
    return 1


def cmd_show(args) -> int:
    root = find_root(args.root)
    cfg = config.load(root)
    result = generate(root, cfg, tokens=args.tokens or SHOW_TOKENS,
                      focus=args.focus or None, idents=args.ident or None,
                      have=args.have, line_numbers=args.lines,
                      verbose=args.verbose)
    if not result.text.strip():
        print("(nothing new to show: everything related is already in --have)")
    sys.stdout.write(result.text)
    return 0


def some(items: list[str], limit: int) -> str:
    more = f", and {len(items) - limit} more" if len(items) > limit else ""
    return ", ".join(items[:limit]) + more


def cmd_refs(args) -> int:
    from .engine import find_refs

    root = find_root(args.root)
    cfg = config.load(root)
    res = find_refs(str(root), mapped_files(root, cfg), args.name,
                    args.tokens or SHOW_TOKENS, verbose=args.verbose)
    defined = some([f"{path}:{line}" for path, line in res.definitions], 5) or "not in the map"
    if not res.references:
        print(f"{args.name}: no references recorded. Defined: {defined}\n"
              "Many languages record only calls; use a text search for other uses.")
        return 0
    count, nfiles = sum(res.references.values()), len(res.references)
    print(f"{args.name}: referenced on {count} line{'s' * (count != 1)} in {nfiles} "
          f"file{'s' * (nfiles != 1)} (matched by name). Defined: {defined}")
    sys.stdout.write(res.text)
    if res.omitted:
        left = some([f"{path} ({n})" for path, n in res.omitted.items()], 20)
        print(f"\nleft out to fit --tokens: {left}")
    return 0


def cmd_languages(args) -> int:
    from grep_ast.parsers import PARSERS

    from ._upstream.repomap import get_scm_fname

    langs: dict[str, list[str]] = {}
    for ext, lang in PARSERS.items():
        fn = get_scm_fname(lang)
        if fn and Path(fn).exists():
            langs.setdefault(lang, []).append(ext)
    for lang in sorted(langs):
        print(f"{lang:20} {' '.join(sorted(langs[lang]))}")
    return 0


def upsert_block(text: str, block: str, start: str, end: str) -> str:
    """Replace the start..end block in text, or append it after a blank line."""
    block = block.strip("\n")
    if start in text and end in text:
        head, rest = text.split(start, 1)
        _, tail = rest.split(end, 1)
        return head + block + tail
    if not text:
        return block + "\n"
    sep = "" if text.endswith("\n\n") else ("\n" if text.endswith("\n") else "\n\n")
    return text + sep + block + "\n"


def append_line_once(path: Path, line: str) -> bool:
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if line in text.splitlines():
        return False
    if text and not text.endswith("\n"):
        text += "\n"
    write_text(path, text + line + "\n")
    return True


def cmd_init(args) -> int:
    root = find_root(args.root)
    cfg = config.load(root)
    output = cfg.output
    did: list[str] = []

    if cfg.source is None:
        write_text(root / config.CONFIG_FILE, template("sethrakmap.toml", output=output))
        did.append(f"created {config.CONFIG_FILE}")

    if append_line_once(root / ".gitignore", f"{config.CACHE_DIR}/"):
        did.append(f"added {config.CACHE_DIR}/ to .gitignore")
    if append_line_once(root / ".gitattributes", f"{output} text eol=lf"):
        did.append("set LF line endings for the map in .gitattributes")

    skill_dirs = [] if args.no_skill else (args.skill_dir or [DEFAULT_SKILL_DIR])
    for d in skill_dirs:
        for name in SKILL_FILES:
            write_text(root / d / name, template(name, output=output))
        did.append(f"wrote {d}/ ({', '.join(SKILL_FILES)})")

    if not args.no_agents_md:
        guide = (f"Details: `{skill_dirs[0]}/SKILL.md`." if skill_dirs else "")
        block = template("agents_section.md", output=output, guide_line=guide)
        block = block.replace(" \n" + AGENTS_END, "\n" + AGENTS_END)  # no guide sentence
        agents = root / "AGENTS.md"
        old = agents.read_text(encoding="utf-8") if agents.exists() else ""
        new = upsert_block(old, block, AGENTS_START, AGENTS_END)
        if new != old:
            write_text(agents, new)
            did.append(("updated" if old else "created") + " the repo map section in AGENTS.md")

        # Claude Code reads CLAUDE.md; point it at AGENTS.md.
        claude = root / "CLAUDE.md"
        ctext = claude.read_text(encoding="utf-8") if claude.exists() else ""
        if "AGENTS.md" not in ctext and not args.no_claude_md:
            append_line_once(claude, "@AGENTS.md")
            did.append(("updated" if ctext else "created") + " CLAUDE.md to import AGENTS.md")

    if args.ci:
        wf = root / ".github" / "workflows" / "repo-map.yml"
        write_text(wf, template("github-workflow.yml", install_spec=args.install_spec))
        did.append("wrote .github/workflows/repo-map.yml")

    for line in did:
        print(f"- {line}")
    args.tokens = None
    cmd_build(args)
    return 0


# ------------------------------------------------------------------ entry


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="sethrakmap",
        description="Build and maintain a repo map (Aider's repo map, standalone) "
                    "that any coding agent can read.",
    )
    ap.add_argument("--version", action="version",
                    version=f"sethrakmap {__version__} ({upstream_label()})")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help):
        p = sub.add_parser(name, help=help, description=help)
        p.add_argument("--root", help="repo root (default: the git top level)")
        p.add_argument("-v", "--verbose", action="store_true")
        p.set_defaults(fn=fn)
        return p

    p = add("build", cmd_build, "Rebuild the map section of the map file, keeping its Notes.")
    p.add_argument("--tokens", type=int, help="override the token budget")

    add("check", cmd_check, "Exit 1 if the committed map is out of date.")

    p = add("show", cmd_show, "Print a map ranked around some files or names; writes nothing.")
    p.add_argument("--have", action="append", metavar="PATH",
                   help="file or folder you already have open: rank what it connects to "
                        "and leave it out of the output (repeatable)")
    p.add_argument("--lines", action="store_true",
                   help="prefix lines with line numbers, to open just that range")
    p.add_argument("--focus", action="append", metavar="PATH",
                   help="file or folder to rank higher (repeatable)")
    p.add_argument("--ident", action="append", metavar="NAME",
                   help="identifier to rank higher (repeatable)")
    p.add_argument("--tokens", type=int, help=f"token budget (default {SHOW_TOKENS})")

    p = add("refs", cmd_refs, "Print where a name is referenced (mostly calls), inside the "
                              "enclosing functions; writes nothing.")
    p.add_argument("name", help="bare function, method or class name, such as save")
    p.add_argument("--tokens", type=int, help=f"token budget (default {SHOW_TOKENS})")

    add("languages", cmd_languages, "List the languages whose definitions can be mapped.")

    p = add("init", cmd_init, "Set up a repo: config, agent instructions, skill, then build.")
    p.add_argument("--skill-dir", action="append", metavar="DIR",
                   help=f"where to write SKILL.md (repeatable; default {DEFAULT_SKILL_DIR})")
    p.add_argument("--no-skill", action="store_true", help="don't write a SKILL.md")
    p.add_argument("--no-agents-md", action="store_true", help="don't touch AGENTS.md")
    p.add_argument("--no-claude-md", action="store_true", help="don't touch CLAUDE.md")
    p.add_argument("--ci", action="store_true", help="add a GitHub Actions staleness check")
    p.add_argument("--install-spec", default=INSTALL_SPEC,
                   help=f"what the CI workflow pip-installs (default: {INSTALL_SPEC})")
    return ap


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    # Parts of the ranking iterate over sets of strings, whose order depends on
    # Python's per-process hash seed. Pin it so the same code gives the same map.
    if os.environ.get("PYTHONHASHSEED") != "0":
        env = dict(os.environ, PYTHONHASHSEED="0")
        return subprocess.run([sys.executable, "-m", "sethrakmap", *argv], env=env).returncode
    # The map uses characters like ⋮ and │, which Windows consoles' default code
    # pages can't encode.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = parser().parse_args(argv)
    return args.fn(args)
