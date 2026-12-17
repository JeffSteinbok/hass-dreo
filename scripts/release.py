"""Validate version bumps and release provenance using committed files only."""

import argparse
import json
import re
import subprocess
import sys
import tomllib

MANIFEST = "custom_components/dreo/manifest.json"
PYPROJECT = "pyproject.toml"
NUMBER = r"(?:0|[1-9][0-9]*)"
SEMVER = re.compile(rf"{NUMBER}\.{NUMBER}\.{NUMBER}")


def git(*args):
    return subprocess.check_output(["git", *args])


def version_at(ref):
    manifest = json.loads(git("show", f"{ref}:{MANIFEST}"))
    pyproject = tomllib.loads(git("show", f"{ref}:{PYPROJECT}").decode())
    version = manifest.get("version")
    if manifest.get("domain") != "dreo" or not isinstance(version, str) or not SEMVER.fullmatch(version):
        raise ValueError("Expected a dreo manifest with a major.minor.patch version")
    if pyproject["project"]["version"] != version or pyproject["tool"]["bumpversion"]["current_version"] != version:
        raise ValueError("Manifest, project and bumpversion versions disagree")
    return version


def replace_once(data, old, new):
    """Replace exactly one occurrence so a bump can only touch the version lines."""
    if data.count(old) != 1:
        raise ValueError(f"Expected exactly one {old!r}")
    return data.replace(old, new)


def expected_bump(original, path, old, new):
    if path == MANIFEST:
        return replace_once(original, f'"version": "{old}"'.encode(), f'"version": "{new}"'.encode())
    original = replace_once(original, f'\nversion = "{old}"\n'.encode(), f'\nversion = "{new}"\n'.encode())
    return replace_once(original, f'\ncurrent_version = "{old}"\n'.encode(), f'\ncurrent_version = "{new}"\n'.encode())


def version_only(base):
    """Return the new version for an exact bump, or an empty string for full CI."""
    new = version_at("HEAD")
    if not base or set(base) == {"0"}:
        return ""
    paths = git("diff", "--no-renames", "--name-only", "-z", base, "HEAD", "--").split(b"\0")
    # --summary catches mode changes, additions and deletions.
    if paths != [MANIFEST.encode(), PYPROJECT.encode(), b""] or git("diff", "--summary", base, "HEAD", "--"):
        return ""

    old = version_at(base)
    major, minor, patch = map(int, old.split("."))
    if new not in (f"{major + 1}.0.0", f"{major}.{minor + 1}.0", f"{major}.{minor}.{patch + 1}"):
        return ""

    try:
        for path in (MANIFEST, PYPROJECT):
            if git("show", f"HEAD:{path}") != expected_bump(git("show", f"{base}:{path}"), path, old, new):
                return ""
    except ValueError:
        return ""
    return new


def verify_release(repository, sha, tag, pulls):
    version = version_at("HEAD")
    if git("rev-parse", "HEAD").decode().strip() != sha or tag != f"v{version}":
        raise ValueError("Checkout or tag does not match the release")
    if not any(
        pr["merged_at"]
        and pr["merge_commit_sha"] == sha
        and pr["base"]["ref"] == "main"
        and pr["head"]["repo"]
        and pr["head"]["repo"]["full_name"] == repository
        and pr["head"]["ref"] == f"release/{version}"
        for pr in pulls
    ):
        raise ValueError("Expected the exact merge of a release PR from this repository into main")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="command")
    classify = commands.add_parser("classify")
    classify.add_argument("base")
    verify = commands.add_parser("verify")
    verify.add_argument("repository")
    verify.add_argument("sha")
    verify.add_argument("tag")
    args = parser.parse_args()
    if args.command == "classify":
        print(version_only(args.base))
    else:
        verify_release(args.repository, args.sha, args.tag, json.load(sys.stdin))
