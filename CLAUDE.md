# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

`agent-lab`: a personal lab for the Anthropic Terraform provider (`anthropics/anthropic`, beta). Terraform declares a
Claude Managed Agents setup (sandbox environment, vault, `spec-coder` agent, optional nightly deployments) that
implements markdown specs living in *other* GitHub repos and opens PRs. Python scripts add a credit guard that picks a
model/budget tier from remaining API credit. Everything (README, comments, prompts, CLI messages, test names) is
written in French: keep it that way.

## Commands

```bash
# Offline tests (stdlib unittest, no network, no dependencies to install)
python scripts/test_offline.py
python scripts/test_offline.py Tiers.test_paliers      # a single test

# Terraform (needs Terraform >= 1.11 for write-only args, ANTHROPIC_API_KEY, TF_VAR_github_token,
# and Scaleway keys in AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY for the S3 backend)
terraform -chdir=terraform fmt -check -recursive
terraform -chdir=terraform init -backend=false && terraform -chdir=terraform validate   # offline
terraform -chdir=terraform init -backend-config=backend.hcl -backend-config="bucket=<bucket>"
terraform -chdir=terraform plan
terraform -chdir=terraform output -json lab > lab.json   # consumed by run_spec.py

# Scripts (both hit the real Admin API even with --dry-run, to compute spend)
python scripts/credit_guard.py --dry-run
python scripts/run_spec.py --dry-run --repo https://github.com/<owner>/<repo> --spec specs/001-x.md
```

## Architecture and cross-file contracts

- **Two launch paths, same agent.** Nightly runs are `anthropic_beta_deployment.nightly` (one per entry of
  `var.nightly_projects`, cron, fixed `session_budget_cents`). On-demand runs are `scripts/run_spec.py` (locally or
  via the `run-spec` workflow), which creates a session with `agent_with_overrides` so the tier's model and budget
  apply to that session only. Both send a `user.define_outcome` initial event whose rubric is `rubrics/default.md`,
  graded by a separate-context grader (max 3 iterations).
- **`rubrics/default.md` is read in two places**: by Terraform (`local.rubric`, baked into deployments) and by
  `run_spec.build_request` at runtime. A test asserts the rubric contains `Critères d'acceptation`. Editing it needs a
  `terraform apply` to reach nightly deployments.
- **`prompts/spec-coder.md` is the agent's system prompt** via Terraform; changes only take effect after
  `terraform apply` (deployments pin `agent.version` to the latest agent version on each apply).
- **`metadata.managed-by = "agent-lab"`** (`local.lab_metadata` in `main.tf`) is the contract with
  `lab_api.list_lab_deployments`: the credit guard only touches deployments carrying it.
- **The credit guard only pauses/unpauses** nightly deployments, never edits their budget, so `terraform plan` shows
  no drift. It unpauses only deployments whose `paused_reason` is `manual`; error pauses stay visible.
- **Tier logic** (`credit_guard.compute_state`) is pure and testable: it takes `spent_cents`/`now` as injectable
  args. Remaining = `CREDIT_TOTAL_USD` − org cost since `CREDIT_START` (Admin API `cost_report`, amounts in cents)
  − 5 $ margin. Tier thresholds and models live in `TIERS`; with `CREDIT_EXPIRES`, the session budget is capped at ¼ of
  the daily allowance (floor 50 cents). Model IDs also appear in `var.default_model` (`variables.tf`).
- **`scripts/lab_api.py`** is a stdlib-only HTTP client (no SDK, no requirements file): Admin key for costs,
  workspace API key + `managed-agents-2026-04-01` beta header and `?beta=true` for Managed Agents calls. Keep scripts
  dependency-free so the GitHub Actions jobs need only `setup-python`.
- **Workflows**: `ci.yml` (jobs `tests` and `terraform` are the required checks of the `main` ruleset, keep those
  names; `plan` runs on same-repo PRs), `deploy.yml` (push on main → plan → apply gated by the `production`
  environment), `destroy.yml` (manual, input `destroy`, lifts `deletion_protection` with a targeted apply then
  destroys), `credit-guard.yml` hourly, `run-spec.yml` (`workflow_dispatch`, reads IDs with `terraform output` from the
  remote state, then calls `run_spec.py`). Terraform jobs share `.github/actions/tf-init` and `scripts/tf_plan.sh`;
  CI gets Terraform vars from repo variables (`ANTHROPIC_ORG_ID`, `NIGHTLY_PROJECTS`, `LAB_GITHUB_TOKEN_VERSION`), not
  from `terraform.tfvars`. Jobs needing secrets skip themselves while `TF_STATE_BUCKET` / `CREDIT_TOTAL_USD` are unset.
- **State**: S3 backend on Scaleway Object Storage (`terraform/backend.hcl`, partial config, bucket passed at init),
  locked with `use_lockfile`.
- **Specs** live in the target repo's `specs/NNN-name.md` with `status: todo` front matter and a numbered
  "Critères d'acceptation" section (see `examples/specs/`). The agent moves them to `in-review` (with `pr:`) or
  `blocked`, works on `agent/<spec-name>` branches and never merges.

## Gotchas

- Terraform state holds the prompt and rubric in clear: never commit `*.tfstate`, `terraform.tfvars` or `lab.json`
  (all gitignored). Do commit `terraform/.terraform.lock.hcl` (provider is v0.1, upgrades are deliberate).
- After rotating the GitHub token, bump `var.github_token_version` (repo variable `LAB_GITHUB_TOKEN_VERSION` in CI;
  write-only args are otherwise not re-sent).
- `terraform destroy` is blocked by `deletion_protection` (`var.deletion_protection`, default `true`, wired on the
  agent, environment and vault) until it is set to `false` and applied: use the `destroy` workflow.
- Cost reports lag: the per-session budget cap is the real safeguard, tiers are only regulation.
