"""Exercise the release classifier and the shell decisions used in CI."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".github/scripts/release_version.py"
MANIFEST = Path("custom_components/dreo/manifest.json")
PROJECT = Path("pyproject.toml")


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def commit():
    run("git", "add", "-A")
    run("git", "commit", "-qm", "fixture")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    run("git", "init", "-q")
    run("git", "config", "user.name", "Test")
    run("git", "config", "user.email", "test@example.org")
    run("git", "config", "commit.gpgsign", "false")
    MANIFEST.parent.mkdir(parents=True)
    MANIFEST.write_text('{\n  "domain": "dreo",\n  "version": "1.2.3"\n}\n')
    PROJECT.write_text('[project]\nversion = "1.2.3"\n[tool.bumpversion]\ncurrent_version = "1.2.3"\n')
    commit()


@pytest.mark.parametrize(("part", "version"), [("major", "2.0.0"), ("minor", "1.3.0"), ("patch", "1.2.4")])
def test_exact_bump(repo, part, version):
    assert run(sys.executable, SCRIPT, "prepare", part) == version
    commit()
    assert run(sys.executable, SCRIPT, "classify", "HEAD^", "HEAD") == version


def test_no_bump(repo):
    assert run(sys.executable, SCRIPT, "classify", "HEAD", "HEAD") == ""
    Path("code.py").write_text("print(1)")
    commit()
    assert run(sys.executable, SCRIPT, "classify", "HEAD^", "HEAD") == ""


@pytest.mark.parametrize("change", ["mixed", "mode", "manifest", "project", "partial", "mismatch", "jump", "malformed", "rename"])
def test_requires_full_tests(repo, change):
    run(sys.executable, SCRIPT, "prepare", "patch")
    if change == "mixed":
        Path("code.py").write_text("print(1)")
    elif change == "mode":
        PROJECT.chmod(0o755)
    elif change == "manifest":
        MANIFEST.write_text(MANIFEST.read_text().replace("dreo", "other"))
    elif change == "project":
        PROJECT.write_text(PROJECT.read_text() + "tag = false\n")
    elif change == "partial":
        run("git", "restore", PROJECT)
    elif change == "mismatch":
        PROJECT.write_text(PROJECT.read_text().replace("1.2.4", "1.2.5", 1))
    elif change == "jump":
        for file in (PROJECT, MANIFEST):
            file.write_text(file.read_text().replace("1.2.4", "1.2.9"))
    elif change == "malformed":
        MANIFEST.write_text("{")
    elif change == "rename":
        PROJECT.rename("other.toml")
    commit()
    assert run(sys.executable, SCRIPT, "classify", "HEAD^", "HEAD") == ""


def job(name, workflow="ci"):
    source = (ROOT / f".github/workflows/{workflow}.yaml").read_text()
    return yaml.load(source, Loader=yaml.BaseLoader)["jobs"][name]


@pytest.mark.parametrize(("version", "tests"), [("", "success"), ("1.2.4", "skipped")])
def test_gate_requires_all_expected_results(version, tests):
    gate = job("gate")
    assert gate["if"] == "always()"
    assert set(gate["needs"]) == {"changes", "hacs", "hassfest", "test"}
    command = ["bash", "-ec", gate["steps"][0]["run"]]
    env = dict(os.environ, CHANGES="success", HACS="success", HASSFEST="success", VERSION=version, TESTS=tests)
    subprocess.run(command, env=env, check=True)
    for key in ("CHANGES", "HACS", "HASSFEST", "TESTS"):
        for result in ("failure", "cancelled", "skipped", "success"):
            if result != env[key]:
                assert subprocess.run(command, env={**env, key: result}).returncode != 0


def test_release_requires_matching_merged_bot_pr():
    command = job("verify", "release")["steps"][0]["run"]
    # Substitute only the network call, exercising the workflow's jq filter.
    script = 'gh() { printf "%s" "$PRS"; }\n' + command
    pr = {
        "merged_at": "2026-01-01",
        "merge_commit_sha": "abc",
        "base": {"repo": {"full_name": "owner/repo"}, "ref": "main"},
        "head": {"repo": {"full_name": "owner/repo"}, "ref": "release/1.2.4"},
        "user": {"login": "github-actions[bot]"},
    }

    def verify(**changes):
        env = dict(os.environ, GITHUB_REPOSITORY="owner/repo", GITHUB_SHA="abc", VERSION="1.2.4", PRS=json.dumps([{**pr, **changes}]))
        return subprocess.run(["bash", "-eo", "pipefail", "-c", script], env=env).returncode

    assert verify() == 0
    assert verify(merged_at=None) != 0
    assert verify(merge_commit_sha="def") != 0
    assert verify(head={**pr["head"], "ref": "release/1.2.5"}) != 0
    assert verify(head={**pr["head"], "repo": {"full_name": "fork/repo"}}) != 0
    assert verify(user={"login": "other"}) != 0
