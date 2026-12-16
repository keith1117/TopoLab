# TopoLab agent instructions

## Active delivery and handoff

Follow the [portfolio delivery plan (Plan B)](docs/planning/TopoLab_portfolio_delivery.md)
([中文阅读版](docs/planning/TopoLab_portfolio_delivery.zh.md)). Finish a local
demonstration with real, comparable results and a reproducible walkthrough.
The v2 research track is archived in place. Its acceleration criteria remain
unmet and do not gate Plan B. Uniform initialization remains the default.

At session start, slice start and context recovery, read in order:

1. `PROVENANCE.md`
2. `docs/numerical_conventions.md`
3. `docs/reference_baseline.md`
4. [English Plan B](docs/planning/TopoLab_portfolio_delivery.md) for scope and completion criteria
5. The first section of [project status](docs/project_status.md) for progress, hours and next work
6. The contracts and latest validation reports relevant to the requested change
7. [Repository policy](docs/repository_policy.md) before staging or publishing changes

Check the checkout against protected main. Preserve local edits. Follow the
owner's current scope. A request to continue Plan B resumes only the next
unfinished item in current status, subject to the plan's stop rules. Record
evidence, hours and remaining gaps there. Do not infer permission to implement
features from a planning request.

## Research archive

[E3](docs/validation/p17_y_midplane_exposed18_e3_result.md) remains the last
formal panel. [E7](docs/validation/p17_observer_e7_result.md) stopped during
host admission. No further observation, P/Q/F, B1 access, new research samples,
formal B/C or full B4/B5 are authorized. Preserve fixed P/17, all failures,
costs, unknowns, closed accounts, attempts, seals and lease dispositions.

The [B1 certificate](docs/validation/formal_input_receipt_certificate.md) remains
issued with its lease released. Keep R2 and R3's stopped scientific leases in
custody. R5 released its scientific lease. Each subsequent C needs its own
contract, protected release and verified B.

For separately requested research review, also read the reimplementation
strategy, timeline, v2 reassessment and [v2 roadmap](docs/planning/TopoLab_v2_development_roadmap.md)
in that order, then the applicable contracts, reports and terminal handoff.
Historical instructions cannot restart work.

## Provenance boundary

The Hack3D reference repository has no declared open-source license. Do not copy,
translate, patch, vendor, or redistribute its code, comments, file structure, or
figures. Implement from published equations and independent derivation. Use the fixed
upstream commit only for historical behavior comparison, and record any comparison or
new source in `PROVENANCE.md`.

## Development rules

- Specify deliverable-linked acceptance and obtainable resource evidence before
  choosing an algorithm; satisfy existing applicable contracts. Debug public
  software and complete checks before freeze; enforce preflight/freeze/STOP.
- In research reviews distinguish P/17 failures and quality gaps, fully charged
  speed, resource admission and budgets. Unmeasured stays UNKNOWN. Two ineffective
  attempts on the same blocker require a route decision.
- Before commit/push, recheck current rules/status and actual records; do not rely
  only on memory or rerun completed formal experiments.
- Keep each change scoped to one numerical behavior with tests.
- Freeze conventions in `docs/numerical_conventions.md` before relying on them.
- Prefer the current small module plan; split modules only when stable responsibilities
  or multiple callers justify it.
- Do not add FastAPI, React, Redis, PyTorch, data generation, or ML before gate N2.
- Do not claim `validated`, `scalable`, or `accelerated` until the documented evidence
  gate is complete.
- Never commit generated datasets, run artifacts, caches, secrets, or device IDs.
- Follow `docs/repository_policy.md`: keep protocols and validation reports in Git,
  keep generated evidence external, and stage only reviewed paths.
- Close slices by updating current status, one history entry and the relevant
  plan or index. Keep this file concise and keep the chronology in history.
  Update README for public usage/claims changes or final delivery, not every slice.
- Name branches by deliverable without `codex` or other agent-name tokens;
  merge PRs only after CI passes and report the next slice after each slice.

## Required validation

Run before every commit:

```bash
uv sync --dev --locked
uv run ruff check .
uv run mypy src
uv run pytest
git diff --check
```

If a numerical test requires a tolerance change, explain the scale/conditioning reason
in the validation report; do not silently loosen it.
