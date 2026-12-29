# Three editable beam examples

**29 December 2026 UTC · Local acceptance.** All three examples converged in
the ordinary application. The reference and higher-budget runs differ
only in material allowance. The side-load run changes only the force
direction relative to the reference. This covers the second
[Plan B deliverable](../planning/TopoLab_portfolio_delivery.md#work-in-order).

[Try the examples](../frontend.md#try-the-three-beam-examples) · [Delivery checklist](../project_status.md)

## Setup

The beam measures 1 × 0.4 × 0.3 m. Its 8 × 4 × 3 grid contains 96 equal
cells. All directions are fixed on the minimum-X face. The maximum-X
face carries a total of 1,000 N distributed over its nodes. The
[command-line example](../../src/topolab/examples/canonical_demo_v1.json)
uses a different load.

The solid and minimum elastic moduli are 200 GPa and 200,000 Pa.
Poisson’s ratio is 0.3. All three use a uniform start, filter radius
0.15 m, penalty 3, minimum density 0.001, move limit 0.2 and convergence
tolerance 0.01. The common 80-step limit gives the 40% case room to
finish. It [previously reached 40 steps without converging](portfolio_workspace.md#rotation-and-convergence-follow-up).
The ordinary form and **Reset** retain 40 steps.

## Saved results

The browser submitted three jobs to an empty local database, one per
example. Each returned HTTP 202 and then reached `succeeded`. The saved
result reported convergence in every case. The actual fraction and final
change below come from the last recorded step. The displayed count uses
physical density ≥ 0.30.

| Example | Force | Target | Actual fraction | Compliance (N·m) | Steps | Final change | Visible cells |
|---|---|---:|---:|---:|---:|---:|---:|
| Reference beam | −Y | 30% | 0.2999999996 | 0.0156944454 | 33 | 0.00925172 | 44 |
| More material | −Y | 40% | 0.4000000099 | 0.0063399947 | 48 | 0.00989073 | 56 |
| Side load | −Z | 30% | 0.2999999906 | 0.0229100560 | 32 | 0.00749285 | 44 |

For this beam under the same downward load, compliance fell by **59.60%**
when the material budget rose by ten percentage points. The higher-budget
layout was stiffer under that load. The percentage uses the unrounded
final values and the reference compliance as the denominator.

With the direction changed, the two 30% layouts had 22 visible positions
in common. Each also had 22 visible positions absent from the other.
This observation depends on the display threshold. All 96 physical
densities contribute to the material fraction. The two loads answer
different questions and cannot establish a stiffness ranking.

## Record checks

Before changing the interface, the same three inputs were submitted
through the unmodified public API in a separate local database. For each
new browser run, a separate HTTP read after reload matched the submitted
problem and the saved problem returned at creation. The parsed result
matched the earlier API run exactly, including the full step history,
density arrays, displacements and reactions. The final physical mean
agreed with the recorded volume fraction within 10⁻¹⁵. Each history ran
from step 1 to the reported iteration count.

The following SHA-256 values identify the original response bodies of
the three saved runs in table order. The full run IDs, database, JSON
responses, screenshots and test logs stay outside Git. A fresh run
will have a different ID and timestamps.

| Example | Saved response SHA-256 |
|---|---|
| Reference beam | `24ade911fb3488f849a5893c09af3685e2cf6e593637d591df30d8cd809ad970` |
| More material | `afbc50954a554bed5b8c11673f7b1b831ee042c842ff70122b8871d3471f8adb` |
| Side load | `a5de03f342907c35f095ebeeef288bb047720198171b25d128834c89f30f34d1` |

## Browser checks

- Loading a card returns to the editable model. The change list follows
  the actual draft. Moving from 40% downward to 30% sideways showed both
  changes. Adjusting a 30.5% draft, navigating with arrow keys and pressing
  Escape preserved the draft and restored focus. Browsing, cancelling and
  loading sent no job requests.
- In a narrow window the picker listed twelve edits, including a missing
  force. Cancelling preserved the error. Loading a valid example replaced
  the draft. Long values use separate lines on small screens.
- A separate edited job used 36.5%, −870 N along Z and a two-step cap.
  It completed without convergence. The result and history showed that
  verdict and carried no preset name. Loading the reference kept the
  edited job's ID, settings and result intact.
- Reloading initially fetched only summaries. Opening each row fetched
  one saved record. Exact inputs restored the name. Switching to the
  draft and back retained a changed threshold of 0.35. Returning to
  0.30 restored the cell counts and left the result values unchanged.
- Early checks found the submit button below the fold on short screens,
  a partly obscured change list and awkward wrapping of long values.
  After those fixes, all three choices fit at 27 browser sizes
  from 320 × 568 to 1600 × 1000 CSS pixels. The initial inputs, action
  and standard changes fit after opening **Inputs** on stacked layouts.
  The three saved results also opened at seven sizes. Expanded names
  and run IDs fit, with no horizontal overflow.

## Release checks

A clean build ran all three presets again through the browser with a fresh
database. Each submission sent one request. Independent reads matched the
posted inputs, the saved problems and the displayed results. All **113**
steps across the three parsed results matched the first browser runs
exactly, including both density fields. The new response hashes differ
because the jobs have new IDs and timestamps.

| Example | Release check response SHA-256 |
|---|---|
| Reference beam | `a6354f231c94632805771119ab3e3685cccd89a75ff567e019d823bbf6eaaea0` |
| More material | `d4ce70a292805bccb8a6bd5f1e756cfffbf79d81f4d1eaa3c9a2826ee445a1ef` |
| Side load | `093604c443d65f16538cf90db3a90beb0ff2456f633cc83cd11fca5064fe020d` |

- **Unintended submissions.** At 320 × 568, double-clicking **Load example**
  or **Cancel** could put the second click on **Submit optimization**.
  Interception caught four requests across 14 mouse sequences, including
  rapid clicks that arrived as two single clicks. After the fix, the same
  sequences and six emulated touch sequences sent zero requests.
  Separate tests cover a later tap in the same spot and keyboard submission.
- **Position and orientation.** Loading the same example over an expanded
  result moved the form by up to 204 CSS pixels. After the fix the largest
  shift was one pixel across four stacked layouts. The two 30% tabs showed
  the draft and saved load directions on one line at all nine sizes tested.
- **Recovery.** A simulated HTTP 422 focused the rejected force input.
  A simulated lost connection kept the edited −875 N value and the saved
  rows. The message now asks users to refresh run history before retrying.
  The client never retries a submission automatically. Tests also cover an
  incomplete HTTP 202 response.
- **Lost confirmation after acceptance.** Two test submissions reached
  the local API and received HTTP 202. Browser interception replaced one
  reply with HTTP 502 and the other with HTTP 504. Both messages kept the
  status code and advised checking history. Refresh recovered each job
  with its original ID and inputs. Each action created exactly one row.
  Two earlier checks used a cached script and showed the old message.
  The repeat checks verified the loaded build before submission. These
  simulations exercised the browser response path on a local service.
- **Layout and history.** Each of the three choices fit at 31 viewport
  sizes from 320 × 568 to 1600 × 1000 CSS pixels. Reopening three results
  at seven sizes preserved the full identifiers in **Run info** without
  horizontal overflow. All six files served by the local preview matched
  the clean build. Its three original saved responses were byte-identical
  after the interface update.

## Software checks and limits

The local changes used base `95a5ecee9fb330ef784b7036337e4e7d47082fb2`
on macOS arm64 with Python 3.12.10, Node 26.2.0 and npm 11.13.0.
The initial frontend suite passed 77 tests. The release build passed a
fresh locked install, type check, all 88 tests and the production build.
Two large Plotly bundles still trigger a size warning.

Locked Python setup, Ruff, mypy and the full suite passed. The suite
reported 4,903 passes and one Linux x86-64-only skip. This work changed
no solver code, tolerances, API contract or storage format. These are
local Chrome checks on one small beam family. They do not establish
Windows support, safety for manufacture or a speed gain. Side-by-side
comparison of saved runs is a separate deliverable.
