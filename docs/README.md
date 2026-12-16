# Documentation guide

The current goal is a local demonstration with reproducible results. Start
with the [delivery checklist](project_status.md). Uniform initialization
remains the default. The v2 research track is paused with its criteria intact.

## Choose an entry point

| Purpose | Read |
|---|---|
| Run or understand the local application | [Getting started](getting_started.md), [recorded demo](demo.md), [architecture](architecture.md), [frontend](frontend.md) |
| Continue development or hand off | [Plan B](planning/TopoLab_portfolio_delivery.md) ([中文阅读版](planning/TopoLab_portfolio_delivery.zh.md)), [current status](project_status.md) |
| Understand the research decision | [Last formal results](validation/p17_y_midplane_exposed18_e3_result.md), [host admission stop](validation/p17_observer_e7_result.md), [archived v2 roadmap](planning/TopoLab_v2_development_roadmap.md), [earlier reassessment](planning/TopoLab_v2_delivery_reassessment.md) ([中文阅读版](planning/TopoLab_v2_交付复盘与后续开发约束.md)) |
| Trace earlier feasibility decisions | [P/17 bounded-runtime homotopy proposal](planning/TopoLab_v2_P17_bounded_homotopy_proposal.md), [prior learning-candidate elimination](planning/TopoLab_v2_solver_internal_learning_route_decision.md), [rescue-program closure](planning/TopoLab_v2_rescue_program_closure_handoff.md), [R1 execution plan](planning/TopoLab_v2_delivery_execution_plan.md), [D1 resource-admission stop](validation/d1_physics_resource_feasibility.md) |
| Review I1 software and its resource UNKNOWN stop | [Software/resource protocol](planning/i1_bounded_native_software_protocol.md), [contract](planning/i1_bounded_native_software_contract.json), [source guide](../native/i1/README.md), [implementation report](validation/i1_bounded_native_software.md), [independent review](validation/i1_independent_resource_review.md) |
| Browse overall plans and preregistrations | [Planning index](planning/README.md) |
| Inspect positive and negative evidence | [Validation index](validation/README.md), [development history](development_history.md) |
| Change or contribute to the repository | [Contributing](../CONTRIBUTING.md), [repository policy](repository_policy.md), [agent instructions](../AGENTS.md) |
| Check implementation ownership | [Provenance](../PROVENANCE.md), [reference baseline](reference_baseline.md) |

## Implementation contracts

[Numerical conventions](numerical_conventions.md) freeze indexing, physics,
projection, termination and quality semantics. The [platform contract](platform_contract.md),
[persistence contract](run_persistence.md), [worker protocol](platform_worker_protocol.md)
and [run ownership](run_ownership.md) define execution and recovery boundaries.
[Development environment](development_environment.md) records the local setup.

The archived ML program includes the [B3 experiment contract](b3_experiment_contract.md),
[training contract](b3_training_contract.md) and [screening contract](b3_screening_contract.md).
Later bounded interventions have their own [slice protocols](planning/README.md).
Historical [M0](ml_experiment_contract.md), [M1](m1_training_contract.md),
[M2](m2_experiment_contract.md) and [superseded M3](m3_preregistration.md) contracts
remain public evidence, each with its original outcome and exposure boundary.

## Document responsibilities

README is the public entry point. Plan B defines completion. The first section
of project status records progress, evidence, hours and the next task.
AGENTS.md records working constraints and the reading order. Development history
preserves the chronology. The v2 roadmap, protocols and validation reports
preserve the research criteria, commitments and evidence.

Update the current status and relevant indices when closing a slice. Add one
history entry, preserve the original protocols/results, and avoid copying the
same growing chronology into every document. Public claims change only after
the supporting Gate passes. See the [repository policy](repository_policy.md)
for the exact publication boundary.
