# TopoLab portfolio delivery (Plan B)

**Decision of 16 December 2026.** Finish a local application that a new
user can run, inspect and explain. Success means a working demonstration
with traceable results. The project can reach that finish line without a
positive finding about AI speed.

[中文阅读版](TopoLab_portfolio_delivery.zh.md) · [Current checklist](../project_status.md) · [Run locally](../getting_started.md) · [Existing recording](../demo.md)

This English plan defines scope. The first section of **project status**
records progress, evidence and the next task. Update that section after each
delivery. This decision publishes the plan and entry points only. Development,
remote access and research have separate scopes.

## Why the goal changed

The [original plan](https://github.com/keith1117/TopoLab/blob/9e08cbbf1c02e426720189f79d8e8563a4d045e6/docs/planning/TopoLab_development_timeline_and_resources.md#L248-L265)
allowed the software to stand on its own after a negative learning result.
[v1.0.0](../validation/v1_release_validation.md) shipped. Later work demonstrated
the local application on a [clean Linux checkout](../validation/a1_4_clean_linux_smoke.md).
The [v2 research roadmap](TopoLab_v2_development_roadmap.md) requires
reproducible speed gains at the same quality for a full v2 release.

On the 18 previously examined [E3 cases](../validation/p17_y_midplane_exposed18_e3_result.md),
fixed P/17 met the first-attempt quality limit in all 18. The learned start
saved 6.623 seconds (8.76%) across **five** matched half-domain comparisons,
with three wins and two losses. The small-grid speed targets, overall comparison
with the physics heuristic and multi-seed requirement remained unmet.
[E7](../validation/p17_observer_e7_result.md) stopped during host admission,
before a new scientific evaluation. The evidence supports a useful application
and a bounded research finding. Further research has no predictable finish.

**The v2 research track is paused and archived in place. Its criteria remain unmet.**
Retain its original criteria and records. Plan B is a delivery plan, carries
no version bump and creates no v3. The default remains uniform initialization.
The letter B here grants no experimental preflight or panel.

## What a visitor should be able to do

Once the local application is running, a visitor should be able to answer
one question in a five-minute walkthrough. How does the shape of a beam
change when more material is available? Select a small example, inspect the fixed
face and load, run it, then compare it with a second run. Locate the change
in material, the response under load and the final 3D layouts. Explain one
limitation. Installation time is separate. This is a presentation target,
with no machine-independent runtime promise.

## Work in order

| Deliverable | Observable acceptance | Planned hours |
|---|---|---:|
| Workspace | A newcomer can find the editable default problem, units, run action, progress and result. Form errors identify the invalid input. Queued, running, cancellation requested, cancelled, failed and completed states remain distinguishable. History, cancellation, curves and 3D controls work on laptop and narrow layouts. | 4–6 |
| Examples | Offer three small, editable public presets. Show what changes before submission. Each runs through the ordinary local application, retains its actual inputs and yields an inspectable result. Check that the intended comparison pair converges. | 3–4 |
| Comparison | Select two distinct saved runs, show the changed inputs and the actual results side by side, and reopen the pair from history. Check the comparison rules below on valid and incomplete records. | 5–7 |
| Reproduction | Document one short local start path, prerequisites and troubleshooting. Check it from a clean checkout with no historical data. Exercise the complete flow and restart to verify retained terminal records. Record the separate Windows outcome. | 4–6 |
| Presentation | Update the public entry, show a short walkthrough of the delivered revision and document design choices, evidence, contributions and limitations. Follow the instructions from a new user's perspective and check them against the application. | 4–7 |

Start with the [existing workspace](../frontend.md) and public run interface.
Keep the solver, tolerances, storage semantics and behavior of old records
unchanged. Avoid new infrastructure when the current application suffices.

### Examples and comparison rules

- Start from the [current browser form](../../frontend/src/RunSubmissionForm.tsx).
  The beam uses an `8 × 4 × 3` mesh, a fixed face at minimum x, a force of
  −1,000 N along y distributed over the opposite face and a 30% material
  allowance. Compare this with a 40% allowance, then return to 30% and
  change only the load direction to z. Verify these proposed choices in use.
  The separate [command-line example](../../src/topolab/examples/canonical_demo_v1.json)
  uses a point load. Keep it distinct from the browser presets.
- Use stored run IDs, inputs and results. Show the requested and actual material
  fractions, compliance (how readily the structure deforms under the given load),
  iteration count, convergence and the final 3D views with a common display
  threshold. If showing progress within a run, label the first recorded step
  and the final step accurately. Never invent an initial result.
- The 30% and 40% runs show the trade-off between material and stiffness.
  The third shows how a different load changes the layout. Flag differences
  in geometry, grid, material, supports, load or solver settings. Avoid ranking
  different problems or claiming speedups. Distinguish completion from
  convergence. Explain missing data, failure, cancellation or non-convergence
  and suppress misleading comparisons. Keep a single-run view available.

### Windows in two steps

1. **Optional early check.** When the owner offers access, check the Windows
   version, processor architecture, available disk space and whether the local
   Linux container environment is available. A verbal or on-screen inventory
   suffices. No connection is needed to start the workspace work.
2. **Full check after comparison works, before final recording.** On an agreed
   Windows machine, use a fresh checkout of the intended revision, the documented
   local container path and the same public examples. Check startup, submission,
   progress, completion, 3D inspection, comparison, cancellation and history
   after restart. Record the revision, environment, results and any first error.
   Distinguish a Linux container on Windows from native Windows execution.

Keep the service on loopback. Remote access, installations and changes to another
computer require the owner's agreement. No historical files, weights or account
credentials need to be copied. Record **passed**, **failed** or **untested** and
the reason. A missing Windows check cannot establish Windows support. A
Windows-only limitation can remain documented if the primary local path passes.
Any shared correctness or data-loss defect blocks delivery. This check cannot
replace the historical native M2 experiments.

## When to stop

Estimate 20–30 engineering hours over roughly one to two weeks once implementation
is requested. Count implementation, verification, review, publication and
attended waits. This estimate grants no research budget. At 20 hours prioritize
the unfinished acceptance path and cut optional work. At 30 hours, or after
two attempts without material progress on the same blocker, stop and report
the evidence, remaining gap and scope decision. Time spent never counts as
acceptance. Do not start another cycle automatically.

Mark **portfolio delivery complete** only when the five items above have
linked evidence in [current status](../project_status.md), including the
following checks.

- An identified clean revision supports the local walkthrough, two genuine
  comparable results, cancellation and saved history after restart. A restart
  does not resume an interrupted solve. The Windows disposition is explicit.
- The README links to startup, examples, comparison, the updated demonstration
  and a short account of implementation and testing. Distinguish recorded
  examples from live calculations and preserve the earlier demo's provenance.
- A reader can explain the problem, one engineering decision, one measured result
  and one failure. Link the original research reports. State the limits of the
  simple problem family and avoid claims of certified designs, a hosted service
  or general AI acceleration.
- The [repository checks](../repository_policy.md), required frontend checks
  for frontend changes and protected PR and merged-commit checks pass.
  Record the final commit, tested environment, evidence and known limitations.
  Stop there. No further research or release number follows automatically.

## Records and boundaries

Keep historical commits, paths, contracts, negative results, costs, unknowns,
seals and lease dispositions intact. Public source, tests, plans and evidence
summaries belong in Git. Generated data, weights, raw receipts and databases
stay outside it. Use a clean branch from the current protected main and stage
only reviewed paths. Preserve unrelated local work. Do not rewrite history
or remove evidence as a cleanup shortcut.

Plan B covers public application examples and ordinary software checks only.
No new research samples, restricted data, fitting, host admission, preflight,
formal B/C, full B4 or B5 are included. Only a separate explicit research
decision could revisit those activities. An old handoff or a request to
continue this plan cannot revive an experiment.
