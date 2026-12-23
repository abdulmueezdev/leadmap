# Owner action — require LeadMap CI before merge

## Observed repository state

GitHub currently reports no repository rulesets. The connected account has push permission but lacks repository administration permission, so this branch cannot configure rules. Branch governance remains an owner/admin action. The Phase 3E workflow run is recorded in the final engineering handoff.

## Configure the ruleset

In GitHub, open **Settings → Rules → Rulesets → New branch ruleset** and create an active ruleset that targets:

- `main`
- `codex/phase*`

Require the status check **`LeadMap CI / verify`** before merging. Select the check from a recent `LeadMap CI` run. Also block force pushes and branch deletion for the protected targets. Keep the bypass list limited to the repository owner/admins needed for emergency maintenance; do not add ordinary contributors as bypasses.

The existing `.github/workflows/ci.yml` already triggers on pushes to `codex/phase*`, pull requests targeting `main`, and manual dispatch. The workflow job is named `verify`; this task did not weaken CI, merge to `main`, or deploy.

After saving the ruleset, verify that it applies to both the default branch and future Phase branches, and that the required check is exactly `LeadMap CI / verify`. If the owner chooses a different pattern or check name, update the policy deliberately and confirm a test PR is blocked until verification succeeds.
