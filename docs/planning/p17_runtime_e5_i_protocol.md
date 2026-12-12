# Fixed P initialization under limited material volume

This opt-in study follows the [E5-A decision](../validation/p17_runtime_e5_a_result.md).
The original [E3 trial](../validation/p17_y_midplane_exposed18_e3_result.md)
remains the latest formal comparison. The [numerical convention](../numerical_conventions.md#opt-in-fixed-p-initial-state-p17y-slackv1)
defines the new version. All weights, input encoding, physics, stopping, terminal
selection and fallback rules retain their existing identities. Uniform remains
the default.

## Hypothesis

Two exposed development cases with less than two OC moves of material above
the lower density bound needed 144 and 135 updates with fixed P/17. Their
matched uniform half solves needed 86 and 84. At higher material volume the
other three matched P/17 starts reduced work. These historical observations
motivated an input-dependent constraint on the learned initial state. Those
same observations cannot establish generalization. The rule receives no case
identifier, historical decision, reference or other method's output.

Compute the measured model output and project it exactly as in E3. Only for a
problem that passes every original midplane eligibility check and has less
than two moves of material above the lower bound, blend the projected design
with the uniform design at the specified binary64 volume. Bound the contribution
of the learned variation to one quarter of one allowed move in maximum norm.
The coefficient is strictly positive and identical across seeds. At equality
and on all other routes, use the original arrays without arithmetic changes.
The bound limits initial contrast. It does not guarantee an available update,
a shorter solve, a particular topology or convergence quality. Retain the
original raw prediction and its projection, the applied coefficient and blended
projection, the solver start and the actual full and reduced density fields.
Independent checks compare each field in its original order of operations.

## Public qualification

The external design and all attempt-level records reside under
`p17-runtime-20261212-e5/I` and its same-host backup. Use the original locked
Apple M2 environment with one CPU thread, a cold process per isolated query
and the same 4 GiB constraints as [E5-A](p17_runtime_e5_a_protocol.md).
The learned worker receives only the current physical problem and selected
checkpoint. Neither uniform worker receives a weight. The physics heuristic
retains the original in-role path. A new uniform reference precedes each
group and stays outside the candidate workers. Each deployed time includes
everything from row entry through packet write plus one second. The study
account additionally charges the entire platform call through its last
return, ten seconds per registered native launch and one second per planned
row. It preserves failed launches, process closures, raw statuses and any
unreconciled tail before another reservation.

Compare both deployment revisions with the locked CPU forward calculation
on synthetic weights. Check the raw bytes, shapes and rejection of a damaged
or substituted checkpoint. Compare the activated worker with E5-A on two
low-volume half-domain fixtures in both version orders. Test a second
synthetic model for sensitivity, the adjacent floating-point values at the
cutoff, symmetry, alternative moves and density floors. Keep the outcomes of
constant and odd fields even when the learned signal vanishes.

The confirmation plan specifies eight logical groups of three small, one large full
and one large half block. Use only the new deployment and its controls.
Pair the new candidate with the full uniform and physics controls 40 times
each and with same-solver half uniform eight times. Reverse order in the
second wave. Balance early and late half controls within each half fixture.
Keep fresh references, timing components, host pressure and every recorded
slowdown. Use the original reference tolerance and full-domain reanalysis
of first and fallback terminals. Check original stopping witnesses including
the scalar trace, retained ordinary windows and every reduced sidecar state.
The design calls for 168 independent public row checks in addition to
the separately accounted pilot.

Report the arithmetic mean of paired ratios and the ratio of sums separately.
For dispersion use both waves, every leave-one-group-out estimate and 10,000
whole-group resamples from a fixed generator seed of 5171213. These describe
repeat timing on public synthetic conditions. They cannot establish a
trained model's quality, historical workload or deployed speed.

## Revised dispatch and numerical readback

The exploratory crossover reached its registered limit after 15 of 18
writer receipts. The last started worker was killed during its solve.
Retain the original packet failure, nonzero parent and platform exits,
all launch and row charges, and the independent diagnostic reanalysis of
the 15 existing receipts. None of these receipts fills a confirmation slot.

The revised public design keeps all eight logical groups and every within-group
order. Execute four groups per physical dispatch. Retain two independent
host admissions, one per wave. Each requires four stable four-second windows,
idle CPU of at least 72 percent, load averages no higher than 6 and 7.5 for
one and five minutes, no page-outs or swap-outs, and no more than 3,000
swap-ins over the four windows. Apply the original thermal, pressure and
process checks as well. Never discard a slow observation after admission.

Each wave pays for 46 native launches and 84 rows plus the full platform
return. Reserve 25 seconds for cleanup, 60 for platform delivery and 20
inside the deadline for evidence. Cap the first release at 1,272 internal
seconds given the prior debits and conditional reserves. The second uses
the actual remaining balance. The minimum internal reservation of 700 seconds
is an admission floor. It cannot guarantee that the wave finishes.

Reserve at least 493 billed seconds for the additional 168 numerical checks.
At a balance of 753 seconds or more reanalyze the full-domain terminal of
every occurrence independently. At 493 to less than 753 seconds verify every
record and use one full numerical reanalysis per distinct public numerical
witness. This latter path requires all 44 classes, exact equality of physical
input, method, role, model, reference, complete time-independent results,
operation counts, fallback and hashed sidecars within each class. Keep
separate identities for reference and uniform. Report which mode ran and
the actual number of independent FEM solves. This public-only option has
no effect on the measured methods or on later scientific runs.

## Controller repair after an interrupted confirmation

The first confirmation ended during the second wave. The first wave returned
84 rows. The second attempted 24 and returned 23. None of these 107 records
can be used as a new admission result. Keep the failed episode, the unused
slots, all charges and pressure observations. Do not compute a 40-block
estimate or the planned complete-group resampling series on that prefix.

The inner observer took more than two seconds for an RSS inventory while a
uniform control was starting. The original controller paid attention to
ambient pressure only at wave admission. Its error path also let the missing
packet obscure the native stop in the parent exception. The next public
design keeps the same initial gate, two-second observation limit,
125-millisecond target interval, original child wait evidence and aggregate
4 GiB limit. It preserves the first observer trigger before reporting
secondary packet failures.

On entry to each charged role, check pressure, one-minute load and the
preceding measured activity's page-out and swap-out rates. Trigger recovery
on pressure outside levels 1 and 2, load of at least 8, or at least 128
page-outs or 4,096 swap-outs per second. Never use the method, reference or
problem identity in that decision. Recovery requires two consecutive windows
of one to two seconds each, at least 65 percent idle CPU, stable pressure at
1 or 2, final one-minute and five-minute loads at most 7 and 7.5, at most
1,500 swap-ins, 1,500 swap-outs and 32 page-outs per window. Limit requests
for a one-second wait to 30 per row and 45 overall. Time each wait in full.
Stop on failure to recover, expiry or any original process defect. These
controls cannot eliminate a sudden stall after dispatch.

Use only the original physical half-domain predicate and the strict volume
test to select a worker in the charged query. An active case uses the new
learning worker. Every other case takes the previously measured D worker
from E5-A, including uniform controls. A separate producer receipt records
the decision. Both paths require the original checkpoint isolation and
numerical verification. The entire previous 40-group D series remains
evidence for unchanged components. It cannot measure the new controller.
Neither the earlier A series nor an interrupted I series contributes a new
query to this design.

The proposed replacement has five synthetic problems and seven fresh
method comparisons. A new blind reference serves each problem. Each
repeat recomputes all queries. Y denotes the fixed learning arm, U full
uniform, V the same-solver half uniform and H the original physics method.

| Physical condition | First execution order | Second execution order |
| --- | --- | --- |
| Exact half-domain threshold, previous stop order | V U Y H | |
| First small problem in the original schedule | Y U H | |
| Lower volume, eligible half | V Y U H | U Y V H |
| Low volume, off center | U Y H | |
| Second active half condition | U Y V H | V Y U H |

The production reservation allows 31 records including five references and
19 isolated cold arms. Verify the complete producer and worker exits, sources,
clocks, raw snapshots and resource evidence before starting a separate
independent numerical reader. Charge it another 31 records. Recheck each
original, including packet bytes, initial states, counts, reference identity
and sidecar hashes. Recompute full-domain terminal states and retained
windows for each of 23 numerical classes. The additional eight occurrences
must match the first occurrence in all time-independent numerical content
including fallback. This rule never applies across campaigns or to scientific
runs.

Require independent approval of the exact design before registration.
Reserve 22 launches and 62 rows for 282 fixed seconds, at most 640 seconds
from entry to producer closure, 20 for the inter-role audit, 126 for the
reader, 20 for final delivery, 25 for cleanup and 60 for transport. Require
the original platform return and account for any outstanding tail. The
1,173-second maximum nearly exhausts the remaining 1,173.779 seconds.
The pressure scenarios can exceed the time limit. Report the complete list
of actual times, recovery waits, per-group and per-problem comparisons and
an adverse view giving no credit for new guard time in controls. This
limited, correlated public sample cannot establish trained-model quality,
family acceptance or a speed advantage.

## Read-only audit closeout

The second design returned the complete, sealed production set. The separate
numerical reader timed out after recording 23 comparisons. Its process
failure stands, and the confirmation reservation expired. Under the
owner's closeout provision a new prospective review allowed the eight
remaining h3 comparisons on the existing originals. The approval excluded
all production, model reads and any repeat of an already resolved numerical
class. The original 23 results must retain their byte identities.

Bind both the pre-audit and stopped snapshots, the original 31 production
packets, the 23 completed comparisons, the independent h3 reference and
their exact source and process records. Only offsets 23 through 30 may be
read as unresolved comparisons. Require the original independent physical
verification for four new representatives and the same duplicate proof
for the four repeated comparisons within that group. The isolated reader
must use the same four-window admission check, observer, native wait and
4 GiB bound. Retain all prior charges. Reserve 150 seconds of the 150.599
remaining after archive provision, comprising 20 in launch fees, eight
in row fees, 67 for execution including five for delivery, 20 for cleanup
and 35 for transport. No further experiment follows. Require a separate
independent ruling on the combined public evidence. No continuation of
a failed scientific run or repeat of a completed check is permitted.

See the [public decision](../validation/p17_runtime_e5_i_result.md) for
the separate exit evidence and the limits on interpretation.

## Transition and cost

E5-I has its own 9 engineering and 4 review person-hours, with 4,800 billed
seconds including 240 FULL for dual filing and closeout. No E5-A remainder
transfers. The independent public decision can admit one initialization
identity for a separately frozen E5-Q historical development replay. E5-Q
requires protected software, independent admission on the exact merged
revision and a separate read grant. No new scientific cases, retraining,
formal panel or product claim follow directly from public qualification.
