"""Exercise release validation with real committed diffs, without a GitHub token."""

from pathlib import Path

import pytest

from scripts.release import MANIFEST, PYPROJECT, git, verify_release, version_only

REPO = "JeffSteinbok/hass-dreo"


def commit():
    git("add", "-A")
    git("commit", "-qm", "test")
    return git("rev-parse", "HEAD").decode().strip()


def set_version(version, manifest=None, project=None, config=None):
    Path(MANIFEST).write_text(f'{{\n  "domain": "dreo",\n  "version": "{manifest or version}"\n}}\n')
    Path(PYPROJECT).write_text(
        f'[project]\nname = "x"\nversion = "{project or version}"\n\n'
        f'[tool.bumpversion]\ncurrent_version = "{config or version}"\ncommit = true\n'
    )


@pytest.fixture
def base(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    git("init", "-q")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.org")
    git("config", "commit.gpgsign", "false")
    Path(MANIFEST).parent.mkdir(parents=True)
    set_version("1.2.3")
    return commit()


@pytest.mark.parametrize("new", ["1.2.4", "1.3.0", "2.0.0"])
def test_only_an_exact_bump_is_fast(base, new):
    set_version(new)
    commit()
    assert version_only(base) == new


def test_code_and_mixed_multicommit_changes_require_tests(base):
    Path("integration.py").write_text("enabled = True\n")
    commit()
    assert version_only(base) == ""
    set_version("1.2.4")
    commit()
    assert version_only(base) == ""


@pytest.mark.parametrize("path", [MANIFEST, PYPROJECT])
def test_other_edits_inside_version_files_require_tests(base, path):
    set_version("1.2.4")
    file = Path(path)
    file.write_text(file.read_text() + ("# extra\n" if path == PYPROJECT else " "))
    commit()
    assert version_only(base) == ""


def test_dependency_edit_in_pyproject_requires_tests(base):
    set_version("1.2.4")
    file = Path(PYPROJECT)
    file.write_text(file.read_text().replace('name = "x"', 'name = "x"\ndependencies = ["evil"]'))
    commit()
    assert version_only(base) == ""


def test_mode_change_requires_tests(base):
    set_version("1.2.4")
    git("add", "-A")
    git("update-index", "--chmod=+x", PYPROJECT)
    commit()
    assert version_only(base) == ""


def test_no_diff_dispatch_new_branch_and_downgrade_require_tests(base):
    assert version_only(base) == ""
    assert version_only("") == ""
    assert version_only("0" * 40) == ""
    set_version("1.2.2")
    commit()
    assert version_only(base) == ""


@pytest.mark.parametrize("version", ["1.2", "v1.2.4", "1.2.4-rc", "01.2.4"])
def test_invalid_versions_fail_validation(base, version):
    set_version(version)
    commit()
    with pytest.raises(ValueError):
        version_only(base)


@pytest.mark.parametrize("field", ["manifest", "project", "config"])
def test_mismatched_version_fails_validation(base, field):
    set_version("1.2.3", **{field: "1.2.4"})
    commit()
    with pytest.raises(ValueError, match="disagree"):
        version_only(base)


@pytest.mark.parametrize("manifest", ["{", '{"domain": "dreo"}', '{"domain": "other", "version": "1.2.3"}'])
def test_invalid_manifest_fails_validation(base, manifest):
    Path(MANIFEST).write_text(manifest)
    commit()
    with pytest.raises(ValueError):
        version_only(base)


def test_publish_requires_merged_release_pr_exact_checkout_and_tag(base):
    set_version("1.2.4")
    sha = commit()
    pr = {
        "merged_at": "2026-01-01T00:00:00Z",
        "merge_commit_sha": sha,
        "base": {"ref": "main"},
        "head": {"ref": "release/1.2.4", "repo": {"full_name": REPO}},
    }
    verify_release(REPO, sha, "v1.2.4", [pr])
    for change in [
        {"merged_at": None},
        {"merge_commit_sha": base},
        {"base": {"ref": "develop"}},
        {"head": {**pr["head"], "ref": "release/1.2.5"}},
        {"head": {**pr["head"], "repo": {"full_name": "other/fork"}}},
    ]:
        with pytest.raises(ValueError):
            verify_release(REPO, sha, "v1.2.4", [{**pr, **change}])
    with pytest.raises(ValueError):
        verify_release(REPO, sha, "v1.2.5", [pr])
    with pytest.raises(ValueError):
        verify_release(REPO, base, "v1.2.4", [{**pr, "merge_commit_sha": base}])
