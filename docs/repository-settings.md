# Release and branch protection settings

A repository administrator must apply these settings in GitHub. The workflows do not change them.

## Main branch ruleset

In **Settings → Rules → Rulesets**, create or update an active branch ruleset targeting `main`.
Let **CI Validation** run on a PR first so GitHub offers the check in the picker.

- Require a pull request before merging.
- Require status checks to pass. Select only `gate` from GitHub Actions and require
  branches to be up to date.
- Block force pushes and restrict deletions.
- Change the administrator bypass from **Always** to **For pull requests only**. Remove any
  other always-on bypass. The release workflow needs none.

## Actions

Under **Settings → Actions → General → Workflow permissions**, allow GitHub Actions to create
and approve pull requests. Release Automation uses the repository token to open the PR and never
approves or merges it.

PRs opened by the repository token do not start workflows by themselves; a writer may need to
select **Approve workflows to run** in the PR. After the first release works, delete the
`PAT_TOKEN` secret and revoke the PAT.
