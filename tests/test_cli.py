import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from sethrakmap import mapfile
from sethrakmap.files import matches

FIXTURE = Path(__file__).parent / "fixtures" / "sample"
ROOT = Path(__file__).resolve().parent.parent


def run(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    res = subprocess.run(
        [sys.executable, "-m", "sethrakmap", *args, "--root", str(repo)],
        capture_output=True, text=True, encoding="utf-8",
    )
    if check and res.returncode != 0:
        raise AssertionError(f"exit {res.returncode}\n{res.stdout}\n{res.stderr}")
    return res


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    dest = tmp_path / "sample"
    shutil.copytree(FIXTURE, dest)
    return dest


def read_map(repo: Path) -> str:
    return (repo / "REPO_MAP.md").read_text(encoding="utf-8")


def test_build_writes_map_with_definitions(repo):
    run(repo, "build")
    text = read_map(repo)
    section = mapfile.read_map(text)
    assert section is not None
    assert "app/services/billing.py:" in section  # forward slashes on every OS
    assert "class BillingService" in section
    assert "def create_invoice" in section
    assert "export class ApiClient" in section or "class ApiClient" in section
    assert mapfile.read_notes(text) == mapfile.DEFAULT_NOTES.strip("\n")


def test_rebuild_keeps_notes(repo):
    run(repo, "build")
    text = read_map(repo).replace(
        mapfile.DEFAULT_NOTES.strip("\n"), "## Notes\n\nBilling lives in app/services."
    )
    (repo / "REPO_MAP.md").write_text(text, encoding="utf-8")
    (repo / "app" / "audit.py").write_text("def record_event(name):\n    return name\n")
    run(repo, "build")
    new = read_map(repo)
    assert "Billing lives in app/services." in new
    assert "def record_event" in new


def test_check_detects_stale_map(repo):
    run(repo, "build")
    assert run(repo, "check").returncode == 0
    billing = repo / "app" / "services" / "billing.py"
    billing.write_text(billing.read_text() + "\n\ndef void_invoice(invoice):\n    return None\n")
    res = run(repo, "check", check=False)
    assert res.returncode == 1
    assert "out of date" in res.stderr
    run(repo, "build")
    assert run(repo, "check").returncode == 0


def test_check_ignores_notes_edits(repo):
    run(repo, "build")
    text = read_map(repo).replace("Agents read it often", "Agents read it a lot")
    (repo / "REPO_MAP.md").write_text(text, encoding="utf-8")
    assert run(repo, "check").returncode == 0


def test_build_is_repeatable(repo):
    run(repo, "build")
    first = read_map(repo)
    shutil.rmtree(repo / ".sethrakmap-cache")
    assert "up to date" in run(repo, "build").stdout
    assert read_map(repo) == first


def test_show_focus_writes_nothing_and_ranks_focus(repo):
    res = run(repo, "show", "--focus", "web/client.js", "--tokens", "64")
    assert "web/client.js" in res.stdout
    assert not (repo / "REPO_MAP.md").exists()


def test_show_have_leaves_out_open_files_and_adds_neighbours(repo):
    out = run(repo, "show", "--have", "app/cli.py").stdout
    assert "app/cli.py" not in out
    # cli.py uses BillingService and Customer, so their files rank in.
    assert "app/services/billing.py:" in out
    assert "app/models.py:" in out


def test_show_have_accepts_absolute_paths_and_folders(repo):
    out = run(repo, "show", "--have", str(repo / "app")).stdout
    assert "app/" not in out
    out = run(repo, "show", "--have", str(repo)).stdout
    assert "nothing new to show" in out


def test_show_lines_adds_line_numbers_build_does_not(repo):
    out = run(repo, "show", "--lines").stdout
    assert any(line.lstrip().startswith("4│class BillingService") for line in out.splitlines())
    run(repo, "build")
    assert "4│" not in read_map(repo)


def test_refs_shows_callers_in_context(repo):
    cli = repo / "app" / "cli.py"
    cli.write_text(cli.read_text() + "\n\n# create_invoice in a comment\nX = 'create_invoice'\n")
    out = run(repo, "refs", "create_invoice").stdout
    assert "referenced on 1 line in 1 file" in out
    assert "app/services/billing.py:8" in out  # where it's defined
    assert "app/cli.py:\n" in out
    assert "5│def main() -> None:" in out  # the caller
    assert "7│    invoice = service.create_invoice(" in out
    assert "in a comment" not in out and "X = " not in out
    assert not (repo / "REPO_MAP.md").exists()


def test_refs_finds_lines_when_the_language_has_no_reference_query(repo):
    (repo / "mesh.cpp").write_text(
        "int weld(int a) {\n  return a;\n}\n\n// weld in a comment\n"
        "int build(int b) {\n  int c = b;\n  int d = c;\n  return weld(d);\n}\n"
    )
    out = run(repo, "refs", "weld").stdout
    assert "referenced on 1 line in 1 file" in out
    assert "Defined: mesh.cpp:1" in out
    assert "6│int build(int b) {" in out
    assert "9│  return weld(d);" in out
    assert "in a comment" not in out


def test_refs_respects_budget_and_reports_the_rest(repo):
    calls = "".join(f"def f{i}():\n    x = {i}\n    y = x\n    touch(y)\n\n\n" for i in range(60))
    (repo / "many.py").write_text(calls)
    (repo / "other.py").write_text("def g():\n    touch(1)\n")
    out = run(repo, "refs", "touch", "--tokens", "200").stdout
    assert "referenced on 61 lines in 2 files" in out
    assert "left out to fit --tokens: many.py (" in out
    assert len(out) / 4 < 300


def test_refs_unknown_name(repo):
    out = run(repo, "refs", "no_such_name").stdout
    assert "no references recorded" in out
    assert "not in the map" in out


def test_refs_leaves_the_map_unchanged(repo):
    run(repo, "build")
    before = read_map(repo)
    run(repo, "refs", "Invoice")
    assert run(repo, "check").returncode == 0
    assert "up to date" in run(repo, "build").stdout
    assert read_map(repo) == before


def test_long_notes_warn(repo):
    run(repo, "build")
    text = read_map(repo).replace("Agents read it often", "x " * 1500)
    (repo / "REPO_MAP.md").write_text(text, encoding="utf-8")
    assert "keep it under" in run(repo, "build").stderr


def test_config_exclude(repo):
    (repo / ".sethrakmap.toml").write_text('exclude = ["web/"]\n')
    run(repo, "build")
    assert "web/client.js" not in read_map(repo)


def test_unknown_config_key_fails(repo):
    (repo / ".sethrakmap.toml").write_text("tokenz = 10\n")
    res = run(repo, "build", check=False)
    assert res.returncode != 0
    assert "tokenz" in res.stderr


def test_git_ignored_files_are_skipped(repo):
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    (repo / ".gitignore").write_text("web/\n")
    run(repo, "build")
    assert "web/client.js" not in read_map(repo)


def test_init_sets_up_agents_and_is_idempotent(repo):
    (repo / "AGENTS.md").write_text("# Agents\n\nUse tabs.\n")
    run(repo, "init", "--ci", "--install-spec", "sethrakmap==0.1.0")
    run(repo, "init")

    agents = (repo / "AGENTS.md").read_text()
    assert agents.startswith("# Agents\n\nUse tabs.\n")
    assert agents.count("<!-- sethrakmap:agents:start -->") == 1
    assert "sethrakmap build" in agents
    assert ".claude/skills/repo-map/SKILL.md" in agents

    skill_dir = repo / ".claude" / "skills" / "repo-map"
    skill = (skill_dir / "SKILL.md").read_text()
    assert skill.startswith("---\nname: repo-map\n")
    assert "{{" not in skill + (skill_dir / "reference.md").read_text()

    assert (repo / "CLAUDE.md").read_text().strip() == "@AGENTS.md"
    assert (repo / ".gitignore").read_text().count(".sethrakmap-cache/") == 1
    assert "REPO_MAP.md text eol=lf" in (repo / ".gitattributes").read_text()
    assert (repo / ".sethrakmap.toml").exists()
    wf = (repo / ".github" / "workflows" / "repo-map.yml").read_text()
    assert 'pip install "sethrakmap==0.1.0"' in wf
    assert (repo / "REPO_MAP.md").exists()


@pytest.mark.parametrize("path,patterns,expected", [
    ("vendor/lib/a.py", ["vendor/**"], True),
    ("vendor/lib/a.py", ["vendor/"], True),
    ("src/vendor/a.py", ["vendor/"], True),        # no leading slash: any depth
    ("src/vendor/a.py", ["/vendor/"], False),      # leading slash: root only
    ("a/b/c_pb2.py", ["**/*_pb2.py"], True),
    ("c_pb2.py", ["**/*_pb2.py"], True),
    ("src/main.py", ["*.js"], False),
    ("web/x.js", ["*.js"], True),
])
def test_glob_matching(path, patterns, expected):
    assert matches(path, patterns) is expected


def test_vendored_upstream_is_patched_and_recorded():
    state = json.loads((ROOT / "src/sethrakmap/_upstream/UPSTREAM.json").read_text())
    assert len(state["commit"]) == 40
    assert "0001-fix-duplicate-capture.patch" in state["patches"]
    src = (ROOT / "src/sethrakmap/_upstream/repomap.py").read_text(encoding="utf-8")
    assert "from aider." not in src
    assert "            captures_by_tag[tag].append(node)\n            matches" not in src


def test_import_rewrite():
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        from sync_upstream import transform
    finally:
        sys.path.pop(0)
    assert transform("from aider.dump import dump\n") == "from .dump import dump\n"
    assert transform("    from aider.x import y") == "    from .x import y"
    assert transform("import aider_like\n") == "import aider_like\n"
