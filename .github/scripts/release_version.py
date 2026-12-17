"""Prepare or recognize the three version edits allowed to skip the test matrix."""

import argparse
import json
import re
import subprocess
import tomllib
from pathlib import Path

MANIFEST = "custom_components/dreo/manifest.json"
PROJECT = "pyproject.toml"
PARTS = ("major", "minor", "patch")
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args])


def read_versions(ref: str) -> tuple[str, dict[str, str]]:
    files = {path: git("show", f"{ref}:{path}").decode() for path in (MANIFEST, PROJECT)}
    project = tomllib.loads(files[PROJECT])
    version = project["project"]["version"]
    if (
        not VERSION.fullmatch(version)
        or version != project["tool"]["bumpversion"]["current_version"]
        or version != json.loads(files[MANIFEST])["version"]
    ):
        raise ValueError("Expected matching MAJOR.MINOR.PATCH versions")
    return version, files


def bump(current: str, part: str) -> str:
    numbers = list(map(int, current.split(".")))
    index = PARTS.index(part)
    numbers[index] += 1
    numbers[index + 1 :] = [0] * (2 - index)
    return ".".join(map(str, numbers))


def updated(files: dict[str, str], old: str, new: str) -> dict[str, str]:
    result = files.copy()
    for path, field in ((MANIFEST, '"version": '), (PROJECT, "version = "), (PROJECT, "current_version = ")):
        pattern = rf'^([ \t]*{field})"{re.escape(old)}"$'
        result[path], count = re.subn(pattern, rf'\g<1>"{new}"', result[path], flags=re.MULTILINE)
        if count != 1:
            raise ValueError(f"Expected exactly one {field}field in {path}")
    return result


def classify(base: str, head: str) -> str:
    """Return an empty string for anything except an exact, regular-file bump."""
    paths = git("diff", "--no-renames", "--ignore-submodules=none", "--name-only", "-z", base, head, "--")
    if paths != f"{MANIFEST}\0{PROJECT}\0".encode():
        return ""
    for ref in (base, head):
        modes = git("ls-tree", ref, "--", MANIFEST, PROJECT).splitlines()
        if len(modes) != 2 or not all(line.startswith(b"100644 blob ") for line in modes):
            return ""
    try:
        old, before = read_versions(base)
        new, after = read_versions(head)
        if new in {bump(old, part) for part in PARTS} and after == updated(before, old, new):
            return new
    except (KeyError, TypeError, ValueError):
        # Unrecognized formats and configuration changes need the full suite.
        pass
    return ""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_subparsers(required=True)
    prepare = command.add_parser("prepare")
    prepare.add_argument("part", choices=PARTS)
    check = command.add_parser("classify")
    check.add_argument("base")
    check.add_argument("head")
    args = parser.parse_args()
    if hasattr(args, "part"):
        old, files = read_versions("HEAD")
        version = bump(old, args.part)
        for path, content in updated(files, old, version).items():
            Path(path).write_text(content, encoding="utf-8")
    else:
        version = classify(args.base, args.head)
    print(version)


if __name__ == "__main__":
    main()
