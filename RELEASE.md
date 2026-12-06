# Release Process

## Start the release from `main`

Merge the changes you want to release into `main`. On GitHub, open **Actions → Release Automation → Run workflow**, select `main`, and choose a `bump_type` of `patch`, `minor`, or `major`. The default is `patch`. Click **Run workflow** to start the release. [Release workflow](.github/workflows/release.yaml)

The workflow runs pytest and Ruff on Python 3.13 with the minimum supported Home Assistant version and on Python 3.14 with the latest stable version. After the tests pass, the build job uses Python 3.13 and `bump-my-version` to update the version in `custom_components/dreo/manifest.json` and `pyproject.toml`. The tool uses the configuration in `pyproject.toml` to create the bump commit and tag it `vMAJOR.MINOR.PATCH`. [Test workflow](.github/workflows/common-tests.yaml)

The build job creates the `pydreo-community` wheel and source distribution and attests a `release-provenance.txt` file that records the tag, commit, and SHA-256 checksums of both packages. The release job verifies the version bump, pushes the commit and tag atomically, and creates a GitHub draft with generated release notes and all three files.

## Review and publish the draft

1. Open the draft under **Releases**. Confirm that its tag points to the version-bump commit on `main` and that both version files match the tag.
2. Review the generated release notes and add any pending notes that apply.
3. Confirm the draft has one wheel (`.whl`), one source distribution (`.tar.gz`), and `release-provenance.txt` from the same successful build. Check that the filenames match the release version and that the provenance file lists the tag, commit, and matching checksums.
4. Click **Publish release** when ready to publish both the GitHub release and the Python package. Publishing the draft triggers **Publish to PyPI**. PyPI distribution filenames cannot be reused, even after deletion. [Publish workflow](.github/workflows/publish.yaml), [PyPI upload rules](https://docs.pypi.org/publishing/troubleshooting/#why-am-i-getting-a-filename-or-contents-already-exists-or-filename-has-been-previously-used-error)
5. In **Actions**, check that **Publish to PyPI** successfully verified the tag and assets and uploaded the wheel and source distribution. Then confirm that the expected version and both files appear on PyPI. [pydreo-community on PyPI](https://pypi.org/project/pydreo-community/#history)

### Pending Release Notes

Add this entry to the generated GitHub draft for the first release that includes the heater thermostat icons for issue #1009.

**BREAKING** — Heater climate automations and scripts that use the old values must switch to the corresponding slugs.

- `preset_mode` changes `H1` → `h1`, `H2` → `h2`, `H3` → `h3`, `H4` → `h4`, `H5` → `h5`, `Natural` → `natural`, `Sleep` → `sleep`, and `Auto` → `auto`.
- `swing_mode` changes `Oscillate` → `oscillate`, `30°` → `30`, `60°` → `60`, `90°` → `90`, and `120°` → `120`. Quote numeric swing values in YAML to pass them as strings.

See the [heater automation migration guide](HEATERS.md#breaking-change-for-automations).

## Recover from a failed release

- **The bump commit and tag were never pushed.** Check the run logs and remote refs to confirm where the failure occurred. Fix the failure and dispatch from the current tip of `main`. If the tag already exists, inspect its commit and release status before retrying.
- **The bump commit and tag were pushed, but the draft is missing or incomplete.** Use the existing tag and download the `python-package` artifact from the original build. Create or repair the draft with the generated release notes and all three original files, then review it before publishing. A new release dispatch calculates another bump. If the original artifact is unavailable, leave the incomplete version unpublished and use a new release version to generate a fresh set of attested assets.
- **The draft was published, but the PyPI workflow failed.** Check the workflow logs and which files are already on PyPI. For missing or incorrect GitHub attachments, restore the original files and rerun the entire publish workflow so it downloads and verifies them again. For a transient upload failure, rerun the failed jobs if PyPI shows neither file. If PyPI already has both expected files, confirm their checksums against the original build. If only one file is present, a retry with both files can fail on the duplicate. Use a new release version if the published version cannot be completed through the workflow or contains an incorrect file.
