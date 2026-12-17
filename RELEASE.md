# Release Process

Releases go through a version-bump pull request. Nothing pushes to `main` directly.

1. Run **Actions → Release Automation** on `main` and choose patch, minor or major.
   It bumps `custom_components/dreo/manifest.json` and `pyproject.toml` (via
   `bump-my-version`) and opens a `release/<version>` PR.
2. Review the PR and approve workflows if prompted. The `gate` check validates the
   manifest and skips Ruff/pytest **only** for an exact version bump of those two
   files. Anything else runs the full tests. Keep code changes in separate PRs.
3. Merge the PR. **CI Validation** verifies the merge of the release PR, tags that
   exact commit `v<version>`, builds the Python package and creates a **draft**
   GitHub release with the artifacts.
4. Publish the draft release. `publish.yaml` then uploads to PyPI.

`scripts/release.py` holds the bump classification and release provenance checks;
`tests/test_release.py` covers it. See `docs/repository-settings.md` for the required
GitHub settings.
