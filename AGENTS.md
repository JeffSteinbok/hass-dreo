# Repository workflow

- Never push directly to `main` or bypass branch protection or required checks.
- Make changes on a branch and open a pull request. Wait for all applicable
  checks to pass and required reviews to complete before merging.
- Use **Release Automation** on `main` to open a version-bump PR. Keep code
  changes in separate PRs. Leave tagging and publishing to CI after merge.
