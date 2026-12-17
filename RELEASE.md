# Release Process

## Repository setup

Have an administrator review and approve these settings separately before the first release. The workflows do not change repository settings. Keeping the old matrix checks required can leave a version PR waiting for jobs that intentionally did not run.

- In **Settings → Actions → General → Workflow permissions**, allow GitHub Actions to create and approve pull requests. The proposal job uses the repository `GITHUB_TOKEN` to create a branch and PR. It never approves or merges. No release PAT is needed.
- After [CI Validation](.github/workflows/ci.yaml) has reported `gate`, require that single check from GitHub Actions in the `main` ruleset. Replace individual test and validation contexts, including any old names. Require a PR and an up-to-date branch. Change administrator bypass from **Always** to **For pull requests only**. Never use a bypass to merge.
- In **Settings → Environments → pypi**, choose **Selected branches and tags** and [add a deployment rule](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments) with **Ref type** set to **Tag** and the pattern `v*`. Allow only matching tags to deploy. Configure the PyPI trusted publisher for the [publish workflow](.github/workflows/publish.yaml) and the `pypi` environment. Protect `v*` tags against changes and deletion while allowing the draft job to create them.

## Propose and merge a release

1. Merge the changes to release and confirm CI is green on `main`. Open **Actions → [Release Automation](.github/workflows/prepare-release.yaml) → Run workflow**, select `main` and choose `patch` (default), `minor` or `major`. Dispatch once. The workflow creates a new `release/MAJOR.MINOR.PATCH` branch and a PR targeting `main`.
2. Review the PR and select **Approve workflows to run** if prompted. [GitHub requires approval for workflow runs on PRs created with the repository token](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow#triggering-a-workflow-from-a-workflow). Check the integration manifest's `version` and both `project.version` and `tool.bumpversion.current_version` in `pyproject.toml`. Keep all other changes in separate PRs.
3. Wait for all checks and reviews before merging. The `gate` job requires HACS and hassfest validation. Only an exact patch, minor or major increment across all three fields can skip the [pytest and Ruff matrix](.github/workflows/common-tests.yaml). CI checks the PR diff and merge result. Other edits, including mode changes and changes elsewhere in the same files, run the full suite.
4. Watch **CI Validation** on the resulting `main` commit. After the same lightweight gate passes, the [draft workflow](.github/workflows/release.yaml) confirms that the commit merged the matching in-repository release PR from `github-actions[bot]`. It builds the wheel and source distribution on Python 3.13 from that exact SHA. It attests a record of the tag, commit and SHA-256 checksums, then a separate job creates the annotated `vMAJOR.MINOR.PATCH` tag and a draft with generated notes. HACS reads the integration and version from the tagged tree.

## Review and publish the draft

1. Open the draft under **Releases**. Confirm that its tag points to the version-bump commit on `main` and that both version files match the tag.
2. Review the generated release notes and add any pending notes that apply.
3. Confirm the draft has one wheel (`.whl`), one source distribution (`.tar.gz`), and `release-provenance.txt` from the same successful build. Check that the filenames match the release version and that the provenance file lists the tag, commit, and matching checksums.
4. Click **Publish release** when ready to publish both the GitHub release and the Python package. Publishing the draft triggers **Publish to PyPI**. The [published event includes prereleases](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#release), so marking a numeric tag as a prerelease will still trigger package verification and upload if verification passes. Keep the draft unpublished while testing. PyPI distribution filenames cannot be reused, even after deletion. [PyPI upload rules](https://docs.pypi.org/publishing/troubleshooting/#why-am-i-getting-a-filename-or-contents-already-exists-or-filename-has-been-previously-used-error)
5. In **Actions**, check that **Publish to PyPI** successfully verified the tag and assets and uploaded the wheel and source distribution. Then confirm that the expected version and both files appear on PyPI. [pydreo-community on PyPI](https://pypi.org/project/pydreo-community/#history)

### Retire the old release token

1. Verify that the new PR-based process completed a release without the old token. With explicit approval from the repository administrator, remove the `PAT_TOKEN` repository secret.
2. Confirm that no other repository, workflow or service uses the underlying personal access token. With separate authorization from the token owner, revoke that token.

### Pending Release Notes

Add this entry to the generated GitHub draft for the first release that includes the heater thermostat icons for issue #1009.

**BREAKING** — Heater climate automations and scripts that use the old values must switch to the corresponding slugs.

- `preset_mode` changes `H1` → `h1`, `H2` → `h2`, `H3` → `h3`, `H4` → `h4`, `H5` → `h5`, `Natural` → `natural`, `Sleep` → `sleep`, and `Auto` → `auto`.
- `swing_mode` changes `Oscillate` → `oscillate`, `30°` → `30`, `60°` → `60`, `90°` → `90`, and `120°` → `120`. Quote numeric swing values in YAML to pass them as strings.

See the [heater automation migration guide](HEATERS.md#breaking-change-for-automations).

## Recover from a failed release

- **The proposal failed.** Inspect the branch, tag and PR first. An existing branch or tag will not be overwritten. If the branch was created but the PR failed, resolve the permissions problem and remove the unused branch after confirming nobody has changed it. Dispatch again from current `main`.
- **The PR merged but the tag is missing.** Inspect CI for the merge SHA. Resolve transient errors and rerun the failed jobs on that same push. A fresh dispatch proposes another version.
- **The tag exists but the draft is missing or incomplete.** Confirm the tag points to the merged SHA. Restore all three files from the original run's `python-package` artifact to a draft for that tag. Never move a tag or mix assets from different builds. If the originals are unavailable, leave the version unpublished and prepare a new release.
- **The draft was published, but the PyPI workflow failed.** Check the workflow logs and which files are already on PyPI. For missing or incorrect GitHub attachments, restore the original files and rerun the entire publish workflow so it downloads and verifies them again. For a transient upload failure, rerun the failed jobs if PyPI shows neither file. If PyPI already has both expected files, confirm their checksums against the original build. If only one file is present, a retry with both files can fail on the duplicate. Use a new release version if the published version cannot be completed through the workflow or contains an incorrect file.
