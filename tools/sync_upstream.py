#!/usr/bin/env python3
"""Keep the vendored copy of Aider's repo map in step with upstream.

The vendored files live in src/sethrakmap/_upstream/. They are upstream files
with exactly two kinds of change, both applied by this script so they can be
redone on any upstream commit:

1. A mechanical import rewrite: ``from aider.X import Y`` -> ``from .X import Y``.
2. The patches in patches/*.patch, applied in name order.

Nothing else in _upstream/ is edited by hand, except the shim modules listed in
SHIMS, which this script never touches.

Commands
    status              Upstream commits since the vendored one that touch the
                        files we copy.
    diff [--ref REF]    The upstream diff for those files, vendored..REF.
    sync [--ref REF]    Re-vendor at REF (default: upstream default branch),
                        rewrite imports, apply patches, record the commit.
    make-patch NAME     Turn your current hand edits in _upstream/ into
                        patches/NAME.patch so the next sync keeps them.

Run from anywhere; paths are resolved relative to this file.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "src" / "sethrakmap" / "_upstream"
PATCHES = ROOT / "patches"
STATE = VENDOR / "UPSTREAM.json"
CACHE = ROOT / ".upstream-cache" / "aider"

UPSTREAM_REPO = "https://github.com/Aider-AI/aider.git"

# upstream path -> path inside VENDOR. A directory entry copies the whole tree.
TRACKED = {
    "aider/repomap.py": "repomap.py",
    "aider/special.py": "special.py",
    "aider/queries": "queries",
    "LICENSE.txt": "LICENSE.txt",
}

# Our own modules inside VENDOR that stand in for parts of Aider we don't copy.
SHIMS = {"__init__.py", "dump.py", "waiting.py"}
KEEP = SHIMS | {"UPSTREAM.json", "README.md"}

IMPORT_RE = re.compile(r"^(\s*)from aider\.(\w+) import ", re.MULTILINE)


def run(*args: str, cwd: Path | None = None, check: bool = True) -> str:
    res = subprocess.run(
        args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if check and res.returncode != 0:
        sys.exit(f"command failed: {' '.join(args)}\n{res.stderr.strip()}")
    return res.stdout


def load_state() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {}


def ensure_clone() -> None:
    """A blobless clone of upstream, fetched fresh each run."""
    if not (CACHE / ".git").exists():
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        print(f"cloning {UPSTREAM_REPO} (history only) ...", file=sys.stderr)
        run("git", "clone", "--quiet", "--filter=blob:none", "--no-checkout",
            UPSTREAM_REPO, str(CACHE))
    else:
        run("git", "fetch", "--quiet", "origin", cwd=CACHE)


def resolve(ref: str | None) -> str:
    ref = ref or "origin/HEAD"
    return run("git", "rev-parse", f"{ref}^{{commit}}", cwd=CACHE).strip()


def transform(text: str) -> str:
    return IMPORT_RE.sub(r"\1from .\2 import ", text)


def export_tree(commit: str, dest: Path) -> list[str]:
    """Write the tracked upstream files at `commit` into dest, transformed.

    Returns the vendored relative paths written, sorted.
    """
    written = []
    listing = run("git", "ls-tree", "-r", "--name-only", commit, "--",
                  *TRACKED.keys(), cwd=CACHE).splitlines()
    for up_path in listing:
        for src, dst in TRACKED.items():
            if up_path == src or up_path.startswith(src + "/"):
                rel = dst + up_path[len(src):]
                break
        else:
            continue
        data = subprocess.run(["git", "show", f"{commit}:{up_path}"], cwd=CACHE,
                              capture_output=True, check=True).stdout
        if rel.endswith(".py"):
            data = transform(data.decode("utf-8")).encode("utf-8")
        out = dest / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data.replace(b"\r\n", b"\n"))
        written.append(rel)
    return sorted(written)


def patch_files() -> list[Path]:
    return sorted(PATCHES.glob("*.patch"))


def apply_patches(tree: Path, patches: list[Path]) -> list[str]:
    """Apply patches to a tree laid out like VENDOR. Returns names that failed."""
    failed = []
    for p in patches:
        # Patches are written with paths relative to VENDOR (a/repomap.py ...).
        res = subprocess.run(["git", "apply", "--whitespace=nowarn", str(p)],
                             cwd=tree, capture_output=True, text=True)
        if res.returncode != 0:
            failed.append(p.name)
            print(f"  ! {p.name} did not apply:\n    {res.stderr.strip()}", file=sys.stderr)
        else:
            print(f"  applied {p.name}", file=sys.stderr)
    return failed


def check_imports(tree: Path) -> list[str]:
    """Relative imports the vendored files make that nothing provides."""
    missing = []
    for py in tree.glob("*.py"):
        for mod in re.findall(r"^\s*from \.(\w+) import ", py.read_text(encoding="utf-8"),
                              re.MULTILINE):
            if not (tree / f"{mod}.py").exists() and not (VENDOR / f"{mod}.py").exists():
                missing.append(f"{py.name}: from aider.{mod} (add a shim or vendor it)")
    return missing


def tracked_paths_log(base: str, head: str) -> str:
    return run("git", "log", "--date=short", "--format=%h %ad %an | %s",
               f"{base}..{head}", "--", *TRACKED.keys(), cwd=CACHE)


# ---------------------------------------------------------------- commands


def cmd_status(args) -> int:
    ensure_clone()
    state = load_state()
    base = state.get("commit")
    head = resolve(args.ref)
    if not base:
        print("nothing vendored yet; run: python tools/sync_upstream.py sync")
        return 1
    log = tracked_paths_log(base, head)
    print(f"vendored: {base[:10]} ({state.get('commit_date', '?')})")
    print(f"upstream: {head[:10]}")
    if not log.strip():
        print("up to date: no upstream changes to the repo map files.")
        return 0
    print("\nupstream commits touching the repo map since the vendored commit:\n")
    print(log)
    print("review with: python tools/sync_upstream.py diff")
    return 2


def cmd_diff(args) -> int:
    ensure_clone()
    base = load_state().get("commit")
    head = resolve(args.ref)
    sys.stdout.write(run("git", "diff", f"{base}..{head}", "--", *TRACKED.keys(), cwd=CACHE))
    return 0


def cmd_sync(args) -> int:
    ensure_clone()
    commit = resolve(args.ref)
    date = run("git", "show", "-s", "--format=%cs", commit, cwd=CACHE).strip()
    print(f"vendoring aider {commit[:10]} ({date})", file=sys.stderr)

    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp)
        files = export_tree(commit, tree)
        failed = apply_patches(tree, patch_files())
        missing = check_imports(tree)

        # Replace the upstream-managed part of VENDOR; shims stay.
        for item in VENDOR.iterdir() if VENDOR.exists() else []:
            if item.name in KEEP or item.name == "__pycache__":
                continue
            shutil.rmtree(item) if item.is_dir() else item.unlink()
        VENDOR.mkdir(parents=True, exist_ok=True)
        for rel in files:
            dst = VENDOR / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(tree / rel, dst)

    state = {
        "repo": UPSTREAM_REPO,
        "commit": commit,
        "commit_date": date,
        "synced_on": dt.date.today().isoformat(),
        "tracked": TRACKED,
        "patches": [p.name for p in patch_files() if p.name not in failed],
        "files": files,
    }
    STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")

    if missing:
        print("\nupstream now imports modules we don't provide:", file=sys.stderr)
        for m in missing:
            print(f"  - {m}", file=sys.stderr)
    if failed:
        print("\nsome patches no longer apply. For each one, check whether upstream "
              "fixed the problem itself (then delete the patch), or redo the edit by "
              "hand and run: python tools/sync_upstream.py make-patch <name>",
              file=sys.stderr)
    if missing or failed:
        return 1
    print("\ndone. Next: run the tests (pytest) and rebuild the example map.", file=sys.stderr)
    return 0


def cmd_make_patch(args) -> int:
    """Diff (upstream at the vendored commit + existing patches) against VENDOR."""
    ensure_clone()
    state = load_state()
    commit = state["commit"]
    name = args.name if args.name.endswith(".patch") else args.name + ".patch"
    target = PATCHES / name
    others = [p for p in patch_files() if p.name != name]

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        pristine, edited = tmp / "a", tmp / "b"
        pristine.mkdir()
        export_tree(commit, pristine)
        if apply_patches(pristine, others):
            sys.exit("existing patches do not apply to the vendored commit; fix those first")
        diffs = []
        for rel in state["files"]:
            if (pristine / rel).read_bytes() == (VENDOR / rel).read_bytes():
                continue
            (edited / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(VENDOR / rel, edited / rel)
            # Run from tmp with relative paths so the headers read a/<rel> b/<rel>,
            # which `git apply` (strip 1) maps back to <rel> inside VENDOR.
            res = subprocess.run(
                ["git", "diff", "--no-index", "--no-color", "--no-prefix",
                 f"a/{rel}", f"b/{rel}"],
                cwd=tmp, capture_output=True, text=True, encoding="utf-8")
            diffs.append(res.stdout)
    if not diffs:
        print("no hand edits found in _upstream/ beyond the existing patches")
        return 1
    PATCHES.mkdir(exist_ok=True)
    target.write_text("".join(diffs), encoding="utf-8", newline="\n")
    print(f"wrote {target.relative_to(ROOT)}; describe it in patches/README.md")
    state["patches"] = sorted({*state.get("patches", []), name})
    STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("status", cmd_status), ("diff", cmd_diff), ("sync", cmd_sync)):
        p = sub.add_parser(name)
        p.add_argument("--ref", help="upstream commit, tag or branch (default: origin/HEAD)")
        p.set_defaults(fn=fn)
    p = sub.add_parser("make-patch")
    p.add_argument("name")
    p.set_defaults(fn=cmd_make_patch)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
