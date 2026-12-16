# Repository and publication policy

GitHub is TopoLab's reviewable source, contract and evidence record throughout
development. A clear public entry point and complete research trace belong in
different documents. Generated experiment payloads remain outside the source
repository, bound to the committed implementation by immutable identities.

## What belongs in GitHub

| Content | Destination and rule |
|---|---|
| Source, tests, small reviewed public fixtures and example inputs | `src/`, `native/`, `tests/`, `scripts/`, `frontend/`; retain meaningful checks |
| Dependency locks, build/CI configuration, license and provenance | Commit so a clean checkout can reproduce the environment and implementation |
| Overall project plans and English/Chinese reading companions | `docs/planning/`; English controls current development decisions |
| Frozen slice protocols and numerical/platform/ML contracts | Keep in Git before execution, at their existing paths and version identities |
| Validation reports, including failed and interrupted Gates | `docs/validation/`; retain completeness, source revision, resource charges, limitations and artifact hashes |
| Current status, history and directory indices | `docs/`; update at closeout without duplicating the growing chronology |
| Reviewed original architecture and demonstration assets | `docs/assets/`; document provenance and scope, use a deliberately bounded asset size |

The protocol files alongside the overall plans are preregistrations.
They make the declared population, tolerances, budgets and
stopping rules reviewable before results exist. Validation reports make the
outcome auditable, including negative results. **Both stay on GitHub.** Removing
failed records would break the evidence trail rather than improve presentation.

Existing protocols have path and byte bindings in scripts and external release
receipts. Keep those paths and historical contents stable; use indices to improve
navigation. A protocol change requires a separate version and compatibility
boundary, not a formatting-only rewrite of the frozen record. Old Git revisions
and external release bindings remain part of reproduction.

## What stays outside Git

| Content | Storage |
|---|---|
| Generated labels, densities, trajectories, datasets and model weights | External experiment root such as the sibling `TopoLab-data` directory |
| Outcome indices, raw audit receipts/journals, native profiles, execution logs and caches | Same external root, with the complete successful and failed attempts retained |
| Runtime databases, run histories and temporary build outputs | Runtime volumes or ignored output/cache directories |
| Credentials, tokens, local environment values and device identifiers | Local configuration or secret storage; never in commits or reports |
| Personal drafts, scratch notes and incidental screenshots | Ignored repository-root `local/` or another directory outside Git |

The external root is not an expendable cache. Preserve the original files and
before-call journals, use an independent backup outside the repository, and
verify their identities through the committed reports and replay/audit tools.
`.gitignore` prevents accidental staging; it does not provide backup or access
control. Sealed evidence keeps its existing access guards during documentation
and repository maintenance.

Do not globally ignore Markdown, JSON, CSV, images or whole documentation
directories: protocols, public examples and reviewed fixtures use these formats.
The ignore rules target runtime roots, local secrets and generated array/model
formats, with explicit support for reviewed `tests/fixtures/` and `.env.example`.
New large assets need a deliberate distribution decision; Git history should not
become experiment storage. Do not delete or silently ignore another person's
untracked documents just to obtain a clean status.

## Stable document roles

- `README.md`: concise purpose, current usable capabilities, quick start and links.
  Keep it stable during research; update public usage when it changes and finish
  the presentation when the delivery Gates pass. Do not append slice metrics.
- `AGENTS.md`: reading order, non-negotiable boundaries, concise current stop and
  next slice. Read the linked current status at session start; retrieve relevant
  history and contracts on demand rather than injecting all history into context.
- `docs/project_status.md`: update the first section at each closeout with
  progress, evidence, hours, gaps and next work. Keep the latest research
  result, fixed primary, unresolved evidence and sealed boundaries explicit.
- `docs/development_history.md`: add one concise, linked entry per delivery or research slice.
  Historical results and old next-slice decisions retain their original context.
- The English portfolio plan defines delivery scope and completion criteria.
  The v2 roadmap preserves the archived research criteria and Gate dependencies.
  Chinese companions point to the English originals and current status.
- Planning/validation indices: add links when a protocol/report is published.
  Claims, full measurements and hash tables remain in the original reports.

Documentation maintenance may update these entry points and policies without
creating a new scientific Gate or repeating a numerical experiment. Preserve
frozen scientific files and all prior outcomes.

## Delivery progress and planning authority

The [portfolio plan](planning/TopoLab_portfolio_delivery.md) and the first
section of [project status](project_status.md) govern current delivery.
The v2 research track is paused. Its original controls and evidence stand.
Historical schedules and grants below cannot initiate work. The publication
workflow and required checks still apply.

### Historical research scope

The owner-approved [delivery reassessment](planning/TopoLab_v2_delivery_reassessment.md)
records the v2 methods in Section 4. The
[English roadmap Section6](planning/TopoLab_v2_development_roadmap.md#6-current-sequence-after-the-delivery-reassessment)
keeps acceptance-linked order, scoped blocker metrics, pending advice and
platform acceptance separate. Specify requirements/resource evidence before
algorithm selection, debug public software before freeze and measure actual
blocker change. At most two ineffective capability slices require a route
review, not a default sequel or experiment grant. Existing checks and
preflight/freeze/STOP remain; scientific, resource, process and UNKNOWN outcomes
stay distinct.

The completed owner-approved [M2 native H stage-A protocol](planning/p17_m2_native_homotopy_a_protocol.md)
granted at most6 implementation and4 distinct independent-review hours, versioned
source and new public fixtures only, plus mandatory regression/normal publication.
The new native identity uses prospectively adopted B4.30-style RSS/complete-exit
empirical evidence at4GiB with independent preflight; it is not an a-priori
allocation/mapping guarantee and changes no old native or B guest contract.
B guest-capacity adoption remains effective in its separate scope; excluded host
overhead UNKNOWN and environment unadmitted. Old I1/D1 stops, fixed P/17,
FULL_V2_OPEN_NO_ADMITTED_ROUTE, uniform default,
known-paid`12721.16417100014444982>7200`, consumed quotas and every seal remain.
B4.52 NOT_SELECTED_BY_R1.

No old input/export preparation, formal B preflight or C scientific panel, new
provider/installation/VM, A2.3, reset or automatic successor is authorized by A.
[Current status](project_status.md) records the missing finite input/domain/role/
call/fee registration and separate owner decision before B. No Ubuntu/KVM package
is a prerequisite to this native A. Proposed FULL180/14580 seconds remain
unapproved, as do the separate guest12-hour/4-start/1800-second proposal.
A is published through PR202/203/main65bbbd3; unused caps are closed. Later owner
authority grants [R preparation](planning/p17_m2_input_export_preparation_protocol.md):
3h exporter +2h distinct review/1860s IO and exact source-byte/temporary-parse
exception, after clean merged all-CI tools and independent public IO; R0 before
R1. No B/C, input expansion, retry/reset or automatic successor. Every existing
check and normal protected publication rule below remains required.

That R identity now closed STOP_NO_RETRY at its first public IO role: actual
whole-wall charging failed; R0/R1 unlaunched and old source stat/reads0. Preserve
the original20s receipt and failed FULL120/shared FULL60 costs, source PR204 and
new-prefix backup. Source tools/contracts stay frozen; append actual execution
supplements to the original reports and publish the failure under normal rules.
No unused grant permits a fix or repeated entry. Further R work needs a new
finite identity/call-cost proposal and explicit owner decision; B/C remain
unapproved. Result publication has since closed through PR205/main3459dd5 and
all four main CI jobs. This creates no additional allocation/kernel proof requirement.

The later owner grant expressly authorizes NEW R/v2 under its
[protocol](planning/p17_m2_input_export_billing_revision_protocol.md):3h exporter,
2h newly delegated different author,1860s six-role FULL and unchanged exact
source-byte/temporary-parse exception. Closed v1 budgets/roles/receipts do not
transfer. Clean merged locked source/all-four-main-CI and frozen call/identity
plan precede the once-only independent public IO; accepted R0 before R1. First
named failure STOP/no retry, only one reserved NEW-only shared backup. No B/C,
extra source, old backup/seal, new proof or automatic successor. All five checks,
reviewed staging/all-upload guards/protected PR and main CI remain required.

R/v2 source tools were protected-merged through PR206/main04d14c9 after four
exact-head CI jobs passed. Exact merged-main CI quality remained in progress
past06:21:17 UTC, the latest original independent-window start for the later
exporter-r1 FULL780. The finite formal R/v2 sequence was therefore closed
**unlaunched**, without a frozen plan, NEW root, old source access or role charge;
restricted I/O paid0/1860s and actual source/RSS/exit acceptance UNKNOWN_NOT_RUN.
The same merged-SHA main run later passed all four jobs; this is not a named-role
FAIL or a reusable grant. Publish the zero-launch report under these same rules. Any later preparation
requires a new explicit finite owner decision, not an automatic restart.

The subsequent owner decision authorizes ONE new R/v3 preparation under the
[readiness protocol](planning/p17_m2_input_export_readiness_protocol.md), with
same total3h/2h and six FULL roles1860s/same exact input exception. Its prospective
continuous preparation/formal/result phase maxima sum10800/7200; formal2700s each
starts once after clean locked protected-merged all-four-main-CI readiness.
No old clock or unused allowance reopens, no directed wait/cost is erased. First
failure STOP, no B/C, proof work, expanded source, old backup/seal or successor.
Publish the actual source-bound result or concrete STOP/UNKNOWN and stop.

R/v3 has now closed STOP_NO_RETRY at exporter-r0 after source PR208/main5b01c13
and all-four-main-CI readiness.3/6 roles launched;12 metadata attempted/11
complete hashes;12th before/after fstat identity changed, exact cause UNKNOWN.
No independent R0/R1 or12/528/18 payload reads. Failed-role full RSSUNKNOWN;
FULL300 paid,1560 unused closed. The reserved NEW-only shared closeout passed. Publish the
actual failed result under the predeclared result caps and STOP; no defaultv4,
further old access or source/protocol mutation. Read the
[actual supplement](validation/p17_m2_input_export_readiness.md#actual-rv3-execution--stopped-during-metadata-registration).

Subsequent R/v3 result publication completed through PR209/main85644c4 and
all-four exact-main CI; original reports stay frozen. Original result-phase
18.633086s overrun and later separately granted335.755696s verification/cleanup
remain cost history, with no retroactive permission or remaining transfer.
The current [failure diagnosis/recording-repair proposal](planning/p17_m2_input_failure_diagnostic_repair_proposal.md)
and [JSON](planning/p17_m2_input_failure_diagnostic_repair_proposal.json) retain
their original **documents-only** proposal snapshot. The owner subsequently
authorizes **F only**: versioned source/new public fixtures, executor2h preparation,
fresh different author1h, then one90min normal regression/protected publication.
See the [F report](validation/p17_m2_input_failure_recording_repair.md). D and its
optional log/read exception remain unapproved; no old stat/read, D/environment-identity/power query,
R retry, B/C or successor follows. The workflow/protection rules below are unchanged.

F subsequently completed through PR211/mainb0fe235 and all four exact-main
CI39473450571 jobs. Its frozen reports keep their earlier publication wording;
first unchanged cleanup failure/cost/cause UNKNOWN remains.

The later owner approves PR212's new R-STABLE budgets, exact source exception
and fresh review under the [new protocol](planning/p17_m2_source_stability_export_protocol.md)/
[JSON](planning/p17_m2_source_stability_export_protocol.json). Minimal software and
normal protected publication are authorized. Unknown writer coverage now closes
formal entry NO_SOURCE_ADMISSION_KEEP_STOP,0/6/old stat-read0/no plan or DATA root.
The [software/zero-launch report](validation/p17_m2_source_stability_export.md)
retains that actual outcome and costs. After publication STOP; no old grant,
source replacement, D/environment probe, B/C, cap transfer or automatic sequel.
The original proposal/reports stay frozen and publication protections below stay.

A later owner grant permits one20min related runtime-metadata custody check,
new finite preparation/review/publication and conditional six roles under
[R-CUSTODY](planning/p17_m2_source_custody_export_protocol.md)/
[JSON](planning/p17_m2_source_custody_export_protocol.json). This narrow local
configuration/process/open-path exception does not permit original stat/read,
source scans/mutations, generic service shutdown, B/C/D or successors. Actual
747.144801625/1200s without reset confirms iCloud Documents scope but no actual
project-scoped control, and unresolved OneDrive Documents mapping.
[Report](validation/p17_m2_source_custody_export.md): NO_SOURCE_ADMISSION_KEEP_STOP,
formal0/6/source0/no DATA root or plan. Publish only the concrete stopped result
under unchanged rules; do not implement an unused source binding after admission closes or reuse its
closed allowances. R-STABLE PR213/main6654ca2/all-four CI is already complete;
its original frozen reports retain bytes.

All four existing CI jobs remain applicable on latest PR head and main:
quality, frontend, clean-linux-smoke and i1-native-software. Their software
success cannot admit M2 resources or pass a scientific Gate.

## Slice and GitHub workflow

1. Inspect current `main`, open PRs, current status and relevant contracts. Start
   one deliverable-named branch (`docs/`, `feat/`, `fix/`, `test/`, `bench/` or
   `experiment/`); keep `main` the only long-lived branch.
2. Freeze a numerical/experimental contract and commit its implementation before
   production access. Execute only from the required clean, CI-passed merged
   revision with a locked environment and external output root.
3. At closeout publish the relevant validation report, including failed Gates;
   retain provenance, full cost and immutable external artifact bindings. Update
   current status, one history entry and the relevant roadmap/index links. Adjust
   the concise AGENTS current boundary when needed; README changes only for public
   usage or evidence-backed claims. Routine maintenance needs no history entry.
4. Run every mandatory check before each commit, review `git status`, the complete
   diff and the staged paths, then stage only the intended files. Inspect ignore
   behavior for any new output format; do not rely on a blanket `git add .`.
5. Open a PR with the concrete behavior/document change, validation and any
   material limitations. Attach source/evidence PRs to the slice as applicable.
   Require `quality`, `frontend` and `clean-linux-smoke` on the exact PR head;
   intentionally skipped feature-push smoke is not the PR's acceptance evidence.
6. Keep `main` protected: require an up-to-date PR with those three checks and
   resolved review conversations, apply the rules to administrators, and disable
   force pushes and branch deletion. A solo maintainer need not require another
   human approver. Never merge while a required check is pending or failed.
7. Squash merge after CI passes, remove the merged short-lived remote branch,
   verify merged `main` and its CI, and report the next permitted slice without
   automatically starting it.

A hosted-runner interruption may be retried on the same source after inspecting
its cause; retain the failed/interrupted attempt when it is part of experimental
release evidence. Changing source requires fresh exact-head validation.

## Required checks

Run before every commit, including documentation-only changes:

```bash
uv sync --dev --locked
uv run ruff check .
uv run mypy src
uv run pytest
git diff --check
```

For bounded local numerical-test CPU usage, prefix the complete pytest command
with `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1`. Run the same complete test
population and preserve every tolerance; this is a test-resource setting.

Run the frontend checks when its workspace changes; CI covers them on every PR.
For documentation changes, also verify relative links, preserved protocol/report
identities, Markdown paragraph separation and the intended `.gitignore` behavior.
For numerical changes, follow the relevant contract's independent audit and
explain any conditioning/scale reason for a tolerance change in its report.
