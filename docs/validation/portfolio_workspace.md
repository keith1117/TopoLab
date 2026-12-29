# Plan B workspace review

**29 December 2026 UTC · Workspace accepted.** The owner accepted the local
workspace after the checks on 28–29 December. The working tree was based on
`689ab743527c596f41a543e853e3d8c7794df5e0`. The checks below cover the
workspace changes on top of that base. They apply to the first Plan B
deliverable only.

[Current checklist](../project_status.md) · [Delivery criteria](../planning/TopoLab_portfolio_delivery.md) · [Workspace guide](../frontend.md) · [Browser checks](#workspace-follow-up-checks) · [Local acceptance](#local-acceptance)

## What changed

The form and the model preview now share a single problem definition. The
preview draws the domain, fixed face and load direction without solving.
Only the view simplifies dense grids. The API receives the entered counts.
Invalid fields open in their own group and receive focus on submission.
The saved run keeps its own load, settings and result when the draft changes.
The history list keeps summaries and fetches full details on selection.

A late refresh, poll or cancellation reply could previously displace newer
information. The client now checks which request and selection a reply belongs
to. Only an API snapshot can establish a terminal status. The setup column
stops above the plots. A change between nonempty density views preserves
rotation and the physical axis extents.

## Check the public beam

Start the [local frontend and API](../frontend.md#local-development).
Use the browser defaults, with an 8 × 4 × 3 mesh over 1 × 0.4 × 0.3 m,
the X-min face fixed and a total of −1,000 N along Y on the X-max face.
The material target is 30%. The browser sends `initial_density: null`.
This face load differs from the command-line point-load demonstration.

The API reported `succeeded`. The local run reached **Converged** in
33 of 40 allowed iterations. Its saved snapshot gave the following values.

| Observation | Value |
|---|---:|
| First recorded compliance | 0.03299036640482596 N·m |
| Final compliance | 0.015694445373840564 N·m |
| Final physical volume fraction | 0.29999999959474777 |
| Final maximum design-density change | 0.00925171898512378 |
| Configured tolerance | 0.01 |

The displayed −52.43% is the within-run change in compliance from the first
recorded post-update state to the last. It describes this beam under the recorded
load. Thresholds of 0, 0.30, 0.35 and 1 showed 96, 44, 32 and 0 cells
respectively. The visible cell count and the volume fraction
describe different quantities. Filtering changes only the display.

## Rotation and convergence follow-up

The previous 0.98 opacity allowed outlines of rear cells to show through
front faces at some angles. The result mesh now uses opacity 1 and directional
lighting. It keeps the same physical-density values, 0–1 colour range,
surface geometry and inclusive threshold. The input preview stays separate.
Four camera angles on the same saved 30% result were checked against the
earlier view. The final local preview matched the isolated build at all four
angles. Changing the threshold from 0.30 to 0.35 retained the rotated camera.
After an empty view at 1, lowering the threshold to 0 restored 96 cells.

A completed summary has a neutral label until a detail snapshot supplies the
solver’s verdict. The list keeps this flag across a refresh of the same
record in the current page. A page reload starts from summaries again.
A false verdict displays a warning above the plot. Only a false verdict
at the saved iteration limit enables the higher-limit action.
A true verdict at the final allowed step remains a converged result.

Two saved public beam problems used the same inputs as the default example
apart from volume fraction. In a separate local database the browser opened
each result and submitted a new total limit of 80. Every other input,
including uniform initialization and tolerance 0.01, matched the saved
problem. Both runs started from the beginning. Each of their first 40
recorded states matched the respective original history exactly.

| Material target | Steps allowed | Last step | Final change | Converged | Visible at 0.30 |
|---|---:|---:|---:|---|---:|
| 20% | 40 | 40 | 0.024607 | No | 18 |
| 20% | 80 | 59 | 0.009632 | Yes | 18 |
| 30% | 40 | 33 | 0.009252 | Yes | 44 |
| 40% | 40 | 40 | 0.044502 | No | 52 |
| 40% | 80 | 48 | 0.009891 | Yes | 56 |

The 20% run kept the same 18 visible cells while their values continued to
change. A stable-looking image alone cannot establish convergence. These two
checks do not establish a universal iteration budget. The default remains 40.
Neither new record entered the owner’s preview history. Both original inputs
and results retained their hashes. Preset selection remains separate work.

## Model and result tabs

The blue grid describes the available space, supports and load for
the editable problem. The solid cells belong to a selected result. Both
views are available at the same material target. The tabs show the draft
and saved targets separately. Editing the form opens the draft. Selecting
a run or submitting the form opens the result panel. An empty result tab
guides the user to their inputs or to existing history.

The browser check opened a saved 20% run while the draft target was 30%.
It rotated the result, changed the display threshold to 0.35, then changed
the draft target to 40%. Returning to the selected result restored the exact
camera and threshold. The saved target stayed at 20%. The draft retained
its front view. Tab changes and draft edits made no run requests in this
check. Opening a different record restored the default display threshold.
The three original 20%, 30% and 40% runs still showed 18, 44 and 52 cells
at 0.30. Each selection fetched its detail once.

A single explicit default submission in an isolated local database showed
queued and running states. The selected job continued while the setup tab
was open. It converged at step 33. The saved input and result matched the
earlier 30% run byte for byte. Five original preview records kept their
input and result hashes. The check did not submit to the owner’s preview.

The two tabs stayed side by side at the nine sizes below and at
484 × 690, 381 × 812 and 375 × 812. On narrow screens the submit action
now follows the form fields, so it leaves the volume slider uncovered.
At all eight narrow widths the default form’s submit button was in the
viewport after navigating to **Inputs**. Tests cover keyboard switching,
history errors, invalid drafts, late responses and switching during a run.

## Evidence and limits

- Chrome with Playwright CLI exercised the local API through Vite and the
  built frontend with separate fresh SQLite files. Opening the successful
  run after reload restored its inputs, 3D view and three curves. The
  numerical values above were checked against its saved response.
- The default problem reached queued, running and succeeded states. A separate
  cancellation check showed running, cancellation requested and cancelled.
  Desktop and narrow checks reopened cancelled records after refresh,
  with no density plot. Component tests covered failures, completion without
  convergence, empty histories, retries and out-of-order responses. No solver
  fault was induced.
- A zero load reopened the closed group, focused the offending control
  and produced no submission. Verified the quick guide, reset, view selector,
  zoom, drag, threshold extremes and return to the previous rotated view.
- At 1440 × 900, 1280 × 720 and 1024 × 768, the submit button was visible
  without page scrolling. Also checked 820 × 1100, 390 × 844 and 320 × 640.
  No page overflow along the horizontal axis or overlap of the setup form
  with the curves remained. These were browser viewports on macOS.
- The follow-up checked completed and provisional results at those six
  viewport sizes plus 981 × 710, 660 × 820 and 520 × 850. The restart
  dialog rejected unchanged and fractional limits. Closing it sent no
  request. Two explicit confirmations produced two separate runs. Tests
  also cover a supplied initial density, a point load, an edited draft,
  a repeated click, missing results and a failed submission.
- The frontend at this point passed TypeScript, 44 tests in four files and the Vite
  production build. The two lazy Plotly chunks still exceed Vite’s 500 kB
  warning threshold. They load when a suitable result opens.
- The first local workspace check used macOS arm64, Python 3.12.10,
  Node 26.2.0 and npm 11.13.0. Locked setup, Ruff, mypy and the full
  Python suite passed with 4,903 passes and one Linux x86-64-only skip.
  The fresh public coordination parent enabled
  the macOS integration test. The five numerical thread limits were set
  to one. Python sources and numerical conventions remained unchanged.
  The follow-up repeated locked setup, Ruff, mypy and all 45 tests in
  the API, persistence, problem and optimizer suites. The full Python
  count above comes from the earlier workspace check. This tab change
  received the frontend and browser checks, including a local API run.
  Both Python test counts predate the tab change.
- Local screenshots, databases, responses and logs stay outside Git.
  The [repository checks](../repository_policy.md) also apply to the
  complete change before a commit.

This is the workspace item only. Presets, two-run comparison, clean
reproduction, Windows verification and the final presentation are pending.
No research track has reopened.

## Follow-up review findings

**28 December 2026 UTC · Findings before the fixes.** This local review
used the same build as the tab checks above. See the
[follow-up checks](#workspace-follow-up-checks) for the later local fixes.

- **History navigation.** Select the converged 30% record with a mouse,
  then the provisional 20% record by keyboard. At 320 × 568, 390 × 844,
  484 × 688, 820 × 740 and 980 × 780 in Chrome on macOS, the drawing
  ended above the usable viewport on all ten selections. The earlier
  component test checks that a scroll was requested. Check the final
  plot position and keyboard focus after data and layout settle.
  A temporary browser probe disabled scroll anchoring on the workspace
  and focused the result tab on selection. Nine plots were fully visible.
  The 320 × 568 view with a warning showed 96% of the plot height.
  Two further widths, 981 and 1366 pixels, showed the full plot in the
  probe. The change was limited to the test browser.
- **Input recovery.** With the default fixed X-min face, change the
  loaded side to min. The form accepted it. The solver failed at step
  zero with an all-zero objective gradient. Returning just the load to
  X max produced the original 33-step result byte for byte. Check the
  conflicting faces before submission and show errors beside the field.
  At 390 × 844 the invalid volume field received focus but its message
  was below the screen. For a valid 30.5% target the slider reports 31%.
- **Reopening a result.** At 30% material, tab switching retained
  the rotated view and 32 cells at 0.35. Selecting the same history row
  fetched the snapshot again, reset the camera and showed 44 cells at
  0.30. Preserve the view for the same unchanged terminal record.
  Two 40-step rows could only be distinguished by ID and time before
  inspection. Keep the summary API lightweight and label inspected runs
  with their saved inputs.
- **Simulated responses.** After a failed poll, refreshing history
  could show a cancelled row while detail still offered cancellation.
  Retrying detail resolved it. A late cancellation after switching away
  and back caused a similar conflict until the next poll. A stale summary
  within the same millisecond could move the displayed step backward.
  Refreshing and reloading a second page lost an inspected verdict.
  Reconcile status by run and full update time. Retain server authority.
  A synthetic change of 0.01000004 and tolerance of 0.01 both appeared
  as 0.01 in the summary. Keep the difference visible near the boundary.
- **Capacity.** A 100 × 100 × 100 mesh passed the input checks. The
  three 24 × 24 arrays per element in global assembly alone would total
  about 12.87 GiB at that size. This is an allocation estimate.
  Only the small array layout was checked. No large solve was submitted.
  Consider a warning before dispatch.

The isolated database kept its seven existing public records intact.
Only the conflicting input and the restored default were submitted.
Type checking, 44 frontend tests, a byte-identical rebuild and 45 Python
tests covering the API, persistence, problem definition and optimizer
passed in this review. These checks do not replace the full pre-commit
suite or protected CI. Test outputs and screenshots remain outside Git.

## Workspace follow-up checks

**28 December 2026 UTC · Local working tree only.** This section resolves
the [review findings](#follow-up-review-findings) above and records the
limits of the checks. The implementation uses the existing HTTP endpoints.
The solver, stopping rules, request format, storage and default uniform
initialization remain unchanged.

### Three public application requests

A local production build served a separate database with seven previous
public application records. The browser submitted the default beam,
restarted the saved 20% beam with a higher step limit and requested one
cancellation of a new default run. The server accepted exactly three
new jobs and one cancellation. Existing records retained all column
values. All ten rows ended with no live job or owner. A file digest
check also covered the separate owner's database.

| Action | Observed outcome |
|---|---|
| Default 30%, up to 40 steps | Converged in 33. Final compliance 0.015694445373840564 N·m. The saved problem and full result JSON matched the earlier 30% run byte for byte. |
| Saved 20%, new limit of 80 | Converged in 59. Final compliance 0.040041442114969614 N·m. Only the limit differed from the original 40-step input. Its first 40 recorded states matched, and both JSON fields matched the previous 80-step run. |
| Request cancellation | The server acknowledged the request while the job was running. History and detail then showed cancelled at step 0. Refreshing and reloading preserved the terminal state. |

The first browser script used a missing host helper during observation
of the default submission. Its exit did not stop the server. The log and
database identified the accepted record. Checks resumed from that ID
without submitting it again. A final follow-up changed only click handling,
range positioning and tests. Its browser checks reopened these saved
results and submitted the cancellation case.

### Browser and interaction checks

Playwright exercised local Chrome on macOS. The checks used ordinary
browser windows at different CSS viewport sizes. They do not establish
mobile hardware, Safari or Windows support.

- **Navigation.** At 320 × 568, 390 × 844, 484 × 688, 820 × 740,
  980 × 780, 981 × 740 and 1366 × 768, the entire plot height remained
  visible after opening the converged 30% run by mouse and the provisional
  20% run by keyboard. The selected result tab took focus in all 14 checks.
  Tab after the mouse opening reached Run info. A separate 14-size sweep
  checked document width and clipping in both views.
- **Editing.** A browser check caught a second jump when an edit replaced
  a tall result above the form with the shorter draft. Across six windows
  the input now stayed within one CSS pixel of its previous position.
  At 320, 390 and 1366 pixels wide, clicking submit once focused the
  rejected value with its explanation in view. The completely fixed load
  face was rejected before dispatch. An intersecting but distinct face
  remained available.
- **Budget.** Both numeric inputs, the slider and the caption agreed.
  In nine intercepted requests across three window sizes, 30.5%, 0.4%
  and 30.1234% sent 0.305, 0.004 and 0.301234 respectively. The arrow
  key moved 30.5% to 31.5%. Entering the default density floor of 0.1%
  prompted a correction beside the budget while solver settings stayed
  closed. These boundary requests were not executed by the solver.
- **Resource warning.** At 100 × 100 × 100 the browser estimated
  1,000,000 × 24 × 24 × 3 × 8 bytes, about 12.87 GiB for three assembly
  arrays alone. No large solve ran. Four windows verified that restoring
  the 8 × 4 × 3 mesh preserved the edited length of 2 m and the 33.5%
  budget. Confirmation resets on mesh changes and on reopening a restart.
  The threshold is a prompt based on the largest grid in the
  [public example benchmark](../getting_started.md), 7,290 elements, with no
  claim about safe capacity or the current host's available memory.
- **History.** Only inspected or submitted runs acquire problem labels.
  The row shows the target, grid, signed load or multiple-load count,
  used and allowed steps, ID and UTC update. A verdict requires the
  full result. No array prefetch or browser persistence was added.
  The checked version survives a list refresh and cursor paging within
  the same page. A full reload starts with neutral summaries.
- **3D.** On the 30% result, increasing the display threshold from
  0.30 to 0.35 changed the visible count from 44 to 32. Switching tabs
  and reopening the same result kept the edited view. A rapid double click
  initially landed on a different row when the layout changed. After the
  fix, single and double clicks in two window sizes kept the expected ID,
  threshold and count with one detail read. Moving to the empty threshold
  no longer displaced the slider. Choosing a different result resets the view.
- **Reading the result.** The draft explains the blue design grid and
  the result explains what compliance means with the beam, supports and
  load held fixed. A simulated change of 0.01000004 above 0.01 retained
  its digits in the summary, curve cards and point hover. Tests also cover
  0.009999999 below 0.01. The UI displays the server's convergence flag.
- **Loading.** Neither plotting runtime loaded with the initial form.
  At 1366 × 850 the first selected result loaded the 1,686,363-byte
  3D chunk. Following View curves loaded the 1,150,816-byte basic
  plotting chunk. These are decoded asset sizes. No wall-time or
  solver performance claim follows. The default result had 33 points in
  each of three traces. The narrow-screen Curves link also opened the chart.

### Isolated failure tests

HTTP response substitution covered interrupted polling, a terminal summary,
stale cursor pages, timestamps differing by less than one millisecond and
late cancellations after leaving and returning to a job. The client kept
the latest step and accepted stop request after the selected row moved
off the page. A late 503 left a visible failure and a retry action. A 409
triggered a final read when needed and preserved an already loaded terminal
result. The simulated responses did not write to the database.

A browser test disabled WebGL and then separately simulated context loss.
The page kept the numeric result and curves, offered a 3D retry, and hid
inapplicable controls. Recovery restored 44 cells at 0.30, then 32 at 0.35
after the second interruption. Both retries shared one GET with no POST.
Both interruptions were simulated. No hardware fault was observed.

### Local software checks

The linked working tree passed dependency inspection, TypeScript checking,
68 frontend tests and a production build that matched the isolated assets
byte for byte. The two plotting distributions still exceed Vite's
500 kB warning threshold. A test that moved between views before the
mocked plot was ready exposed a canvas warning. Waiting for each tested
view to be ready removed it. Rapid switching was also exercised in Chrome.

Locked Python setup, Ruff, mypy and the full Python suite completed
successfully on macOS arm64 with five numerical thread limits set to one.
The suite reported 4,903 passes and one Linux x86-64-specific skip in
`test_i1_native.py`. The source diff passed the whitespace check. This
software regression used public test fixtures. It did not reopen research.

Two independent read-only reviews covered the code and acceptance criteria.
Follow-up inspection confirmed fixes to the minimum-density message,
cross-page progress and late 503 and 409 replies. Browser checks and test
execution were separate. The seven static preview responses matched the
tested build and local walkthrough. The owner database digest was unchanged.
This review covered local behaviour on macOS. It did not test Windows
or the hosted CI workflow.

## Density threshold hint

**29 December 2026 UTC · Local preview.** The slider now says “Hidden
cells still count in the calculation.” On a saved 60% beam, moving the
threshold from 0.70 to 0.60 and back showed 32, 60 and 32 of 96 cells
without a network request. The saved run still reported 60% material
and no convergence at the limit of 50 steps.

In Chrome on macOS the hint, slider and count stayed visible without
overlap at 12 window widths from 320 to 1410 CSS pixels. Wrapping the
hint at intermediate widths increased the slider width from 85 to 147
pixels at a 981-pixel viewport. Type checking, all 68 frontend tests and
the build passed. The two Plotly size warnings remain. The calculation
and API are unchanged. This wording check required no new solve.

## Local acceptance

The 29 December check used a clean copy of the frontend inputs and the
locked npm dependencies. TypeScript, all 68 frontend tests and the
production build passed. The output matched the assets served during
owner review byte for byte. Both large Plotly chunks still triggered
the build size warning.

Locked Python setup, Ruff, mypy and the full suite passed again on macOS
arm64. The suite reported 4,903 passes and one Linux x86-64-only skip.
The solver, convergence criteria, API and storage format remain unchanged.
