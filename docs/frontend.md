# Frontend optimization workspace

The [v1.0.0 release](validation/v1_release_validation.md) includes the
local run workflow. This guide describes the [Plan B workspace](validation/portfolio_workspace.md)
for the same API. [Try three editable examples](#try-the-three-beam-examples)
and [compare saved results](#compare-two-saved-runs) to explore material
limits and load direction.

## Inspect a beam locally

Start the [local stack](getting_started.md#local-api-and-frontend-stack)
and open <http://127.0.0.1:8080> or your [chosen port](getting_started.md#troubleshooting).
For a development session, start the two processes under
[local development](#local-development) and open the Vite address.

1. In **Problem inputs**, enter the material budget as a fraction or a
   percentage. For example, 0.305 and 30.5% specify the same target.
   The slider mirrors it. Set lengths in metres and element counts under
   **Geometry & mesh**. Expand **Supports & load**, **Material** or
   **Solver settings** for other inputs. **Reset** restores all defaults.
   Submitting an invalid form brings the field and its explanation into view.
2. **Model setup** shows the full space available to the draft. The blue
   grid stays the same shape when only the material budget changes.
   The striped face is fixed and orange arrows indicate
   the direction of the signed face load. The arrows are schematic. Drag
   to rotate or select a view. The grid drawing skips lines above 80 cells
   on an axis and labels that simplification. The submitted counts stay exact.
3. Choose **Submit optimization** to open **Optimization result**. The tab
   reports the job state even if you return to **Model setup**. A cancellation
   request remains pending until the server reports an outcome. Open
   **Run history** to revisit a saved result. **Run info** shows the
   recorded inputs. The editable form remains a separate draft.
4. Open a grey **Completed** entry to check convergence. The history list
   initially shows **Open for inputs**. After submission or inspection
   it shows the target, mesh, load and step limit. A saved verdict gives
   **Converged** or **Not converged**. **Refresh** and **Load more runs**
   preserve checked labels for the same record version. Reloading the
   browser page clears them. **Saved target** identifies the selected run’s
   material allowance. **Draft target** identifies the editable value.
   Editing the form returns to **Model setup**. Switching tabs never submits
   a job. With no selection, the result tab links to existing history when
   available and offers a way back to the inputs.
5. Drag the opaque **3D density** result to rotate it. Colour indicates
   physical density and lighting helps distinguish faces. Hover for a
   value. **Density threshold** hides cells below the selected value
   without changing the calculation. If gaps appear, move the slider left
   to bring lower-density cells back into view. **View curves** opens the
   recorded steps. For the same beam, supports and load, lower compliance means a
   stiffer design. The compliance change starts at the first recorded update.
6. When an unconverged result reaches the iteration limit, choose
   **Increase limit** and enter a higher total number of steps. Only
   **Start new run** submits it. The new run starts from the saved problem’s
   original starting density and changes only the limit. The original run
   and current form stay intact. More steps may still end without convergence.

Switch with the two tabs or use Left, Right, Home and End while a tab has
focus. Opening a run moves focus to **Optimization result**. Tab then
reaches **Run info**. Returning to the same selected, complete result
through either its tab or its history row restores the camera and threshold.
A different run starts with the default view and threshold of 0.30.
On narrow screens use **Inputs** to reach the form and **Viewer** to reach
both tabs. **History** and **Curves** link to the list and available plots.
The development API below keeps runs in memory. Use the
[local stack](getting_started.md#local-api-and-frontend-stack) for persistence.

## Try the three beam examples

Open **Beam examples** under **Problem inputs**. On a narrow screen,
start with **Inputs**. Choose a card or use the arrow keys. Review every
field that will change, including the iteration limit. **Cancel** or
Escape keeps the current draft. **Load example** replaces it and opens
**Model setup**. The saved result stays available in **Optimization result**.
If the two budgets match but the force directions differ, check the tab
labels. For example, **Draft 30% · −Z** points sideways while **Saved
30% · −Y** points down.

| Example | Material target | Applied force | What to look for |
|---|---:|---|---|
| Reference beam | 30% | 1,000 N downward (−Y) | Locate the fixed face and the loaded end. |
| More material | 40% | 1,000 N downward (−Y) | Keep the load fixed. How does more material affect stiffness? |
| Side load | 30% | 1,000 N sideways (−Z) | Return to the reference budget. Where does the material move? |

Each example uses the same 96-cell beam and allows up to 80 steps. The
40% example needed 48 steps in the [local checks](validation/portfolio_examples.md).
**Reset** restores the regular form, including its 40-step limit.

1. Start with **Reference beam**. Choose **Submit optimization** and
   check the convergence flag. You can edit any input before submitting.
2. Repeat with **More material**, then **Side load**. Use **Run info**
   to check the saved target, force and limit. To see the full run ID
   on a small screen, expand this section.
3. Open each run in **Run history**. An example name appears when
   every saved input matches, even if entered by hand. Editing a loaded
   example changes the draft label to **Edited from**. The saved record
   keeps its own label. Loading or editing never starts a calculation.
4. Keep **Density threshold** at 0.30 for all three views. Read
   **Final material** for the actual material use. The threshold only
   controls which cells appear. In the local check the two 30% cases
   each showed 44 cells, but only 22 positions were common to both.

If submission is unconfirmed, open **Run history** and choose **Refresh**
once the connection returns. Check the newest run's time and **Run info**
before submitting again. A server can accept a job even if the response
never reaches the browser.

Compare stiffness only for the first two runs, after both converge. The
third changes the direction of the force. The browser examples distribute
the force over the end face. The [command-line example](../src/topolab/examples/canonical_demo_v1.json)
applies a point load.

## Compare two saved runs

Start with two completed [beam examples](#try-the-three-beam-examples).
The comparison reads saved results. It leaves the editable form alone and
never starts a calculation.

1. In **Run history**, choose **Compare runs**. If you see IDs without
   names, choose **Show setups** to see saved inputs before selecting.
   Select **Reference beam** as A and **More material** as B. Select a
   row again to remove it. **Load more runs** keeps A and B. From a
   single result, **Compare** starts with that run in A.
2. Choose **View comparison**. **Changed inputs** should show just the
   material target, 30% and 40%. Check both convergence flags and the
   **Final material** row. Under the same load, lower compliance means a
   stiffer design. **Swap** reverses the reference, so the percentage
   changes. If you tried **Swap**, swap back so **Reference beam** is A.
   [See the measured example](validation/portfolio_comparison.md#saved-results).
3. Drag either layout to rotate both. Zoom with a wheel or trackpad.
   **Front**, **Top**, **End** and **Reset** act on both views. Raising
   **Density threshold** hides less dense cells in both layouts. It leaves
   material use and compliance unchanged. **Visible in both** counts
   matching cell positions that reach the threshold in both runs.
4. With the 30% **Reference beam** in A, choose **Change runs**, remove
   B and select **Side load**. Choose **View comparison** and set the
   threshold to 0.30. Look at the middle of each beam. In the local
   check both showed 44 cells, but only 22 occupied the same positions.
   The force changes from −Y to −Z, ruling out a direct stiffness ranking.

**Show setups** reads up to ten unread records, one at a time. History
omits the inputs, so each read includes the whole saved run. Use **Stop**
to interrupt the reads. Unread records take priority over retries. Use
**Retry setups** for any remaining failures. The list keeps only short
labels in memory. Selecting a run reads its record again. With damaged
entries, **Reload history** checks again. **Load more runs** can still
reach an older page even if every row on this page is unreadable.

**Open** returns to one run and its curves. Press Escape or close the
dialog to return to the workspace. **Reopen comparison** in history reads
both records again in the last viewed order. Swapping or clearing the
shortcut in another tab updates the shortcut here and leaves an open
comparison alone. Clearing the shortcut keeps the records intact. The
shortcut stores only two IDs in this browser. With storage blocked it
lasts until the page reloads. Expand **Run IDs and dates** to check the
full IDs or open the pair in a new tab.
The link needs the same local run history. It carries no result data.
When following a link on a fresh page, the comparison waits for the
initial history request to finish before showing a verdict.

A completed run can still be unconverged. Treat its shape as provisional.
**Refresh active runs** checks progress without submitting another job.
The other layout stays in place during the request. A newly completed
history entry triggers one more read if its details still say it is active.
If necessary, retry the affected side or choose another run. If saved
measurements or completion details disagree, the comparison withholds
that layout and its final values. A conflicting success cannot override
a saved failure or cancellation. Different grids are scaled separately
and have no cell overlap count. Changes to settings, supports, material
properties, loading, geometry, mesh or starting density rule out a
material-only conclusion.

## Scope

The React/TypeScript workspace in `frontend/` consumes the frozen run-history
contract without importing numerical-core code. It provides:

- a newest-first list of lightweight run summaries;
- a structured problem form for mesh, material, one fully fixed face, one signed
  face-resultant load, and SIMP settings;
- client-side cross-field validation followed by authoritative API validation;
- immediate insertion and selection of a newly submitted asynchronous run;
- polling of the selected active run until it reaches a terminal state;
- cancellation requests for the selected queued or running run;
- status totals for the currently loaded pages;
- cursor-based incremental loading;
- final compliance, convergence, element count, iteration, volume, and density-change
  inspection;
- aligned compliance, physical-volume, and maximum design-density-change histories;
- an interactive thresholded 3D view of the final physical-density field; and
- explicit loading, empty, API-error, failed-run, and cancelled-run states.

History pages omit displacement, reaction and density arrays. Selecting a
run or opening a saved pair requests the full records for those IDs.
The comparison adds linked density views and a table of changed inputs.
Dynamic multiple-support/load editing, point-load editing, initial-density
import, history filtering, and authentication remain outside the current frontend
scope.

## Problem submission contract

The first form deliberately exposes one common cantilever-style problem without
inventing a second frontend schema. Its JSON payload is the frozen `TopologyProblem`:
structured element counts and lengths, isotropic material values, one fully fixed
face, one equal-node face resultant, and all current SIMP controls. The signed load
value carries direction; the axis selector never encodes sign.

The browser rejects non-finite values, invalid integer counts, invalid material and
density bounds, and zero loads before requesting the API. With one fully fixed
face, putting the entire load on that exact face leaves no load free to move.
The form directs the user to another face. Two different faces may share an edge.

Above 7,290 elements, the largest mesh in the [local benchmark](getting_started.md),
both submission paths ask for confirmation. The estimate covers only the two
64-bit indices and one 64-bit value for each of 24 × 24 matrix entries per
element. The solve needs additional memory. This warning does not measure
free RAM or establish a safe limit. **Use 8 × 4 × 3** resets only the draft
mesh. Trying a different mesh or reopening the restart dialog clears consent.

The API remains authoritative. Structured validation errors point to known
fields. A successful `202` response is placed at the top of the loaded history and
selected without a redundant detail request. While that selection is `queued` or
`running`, the client polls its detail every 500 ms and stops on a terminal state.

## Cancellation contract

The detail panel offers cancellation only while the selected run is `queued` or
`running`. It sends `POST /runs/{run_id}/cancel` and replaces the detail and history
summary with the returned server snapshot; the browser never invents a terminal
state. The control is disabled while the request is in flight and while the returned
snapshot has `cancel_requested=true`.

A queued run may return `cancelled` immediately. A running solve may remain `running`
with cancellation requested because the numerical core observes its cooperative
token between iterations. In that case polling continues until the API reports a
terminal state. A request failure is shown next to the control and leaves the action
available for retry. Switching selections cannot allow a late cancellation response
to replace another run's detail. The client retains the newest confirmed
progress even when a refresh moves the selected row to a different page.
A newly terminal summary disables cancellation and prompts a fresh detail
read. A conflict response alone does not establish how a run ended.

### If a run was interrupted

If a running job loses its owner, [recovery](run_ownership.md#recovery)
marks it failed after the lease expires. **Calculation interrupted**
means a new run is needed to try again. Open **Run info** for the original
solver message and saved inputs. The form still holds your current draft.
For an exact example match, reload the named example before submitting.
Loading it will let you check the changes without starting a job.

## Convergence visualization contract

The convergence panel reads the result's existing post-update `history`; it does not
derive new numerical states or combine metrics from different iterations. Three
vertically aligned plots share the recorded iteration axis:

- compliance;
- physical volume fraction in percent, with the requested target; and
- maximum design-density change, with the configured convergence tolerance.

The volume plot uses a physical window of five percentage points on either side of
the target, clamped to `[0%, 100%]`. This prevents the browser from magnifying the
machine-scale volume noise produced by the constrained OC update into a misleading
trend. Exact values remain available on hover. Summary cards report the recorded
state count, first-to-final compliance change, final volume, and final density
change. A result with no history renders an explicit empty state.

Near a tolerance boundary the summary retains enough digits to preserve the
comparison. The verdict always comes from the saved result. The summary is
available immediately. For a non-empty history the separate 2D Plotly bundle
loads when the curves section enters view, including via **View curves**.
Browsers without IntersectionObserver load it on selection. The initial
bundle contains neither plotting runtime.

## Density visualization contract

The renderer uses the final filtered `physical_density`, not design density or an
intermediate iteration. It reconstructs element coordinates from the frozen
x-fast convention:

```text
element(ex, ey, ez) = ex + nx * (ey + ny * ez)
```

Each selected element occupies its physical cell within the problem's declared
`lengths`. The density threshold is inclusive (`rho >= threshold`). Only faces next
to the domain boundary or a hidden neighbor are sent to Plotly, so internal faces
between adjacent visible cells are removed. The color scale remains fixed to
`rho in [0, 1]` so different thresholds and runs remain visually comparable.

Plotly's GL3D-only distribution is loaded only after a successful result is selected.
This keeps the run-history entry bundle independent from the larger WebGL
visualization chunk and avoids shipping unrelated 2D trace implementations.
If WebGL fails or its context is lost, **Retry 3D view** redraws the saved
field without starting a job. The metrics and curves remain accessible.

## Local development

Install both locked environments from the repository root:

```bash
uv sync --dev --locked
cd frontend
npm ci
```

Run the API in one terminal:

```bash
uv run uvicorn --app-dir src topolab.api:create_app --factory --reload
```

Run Vite from `frontend/` in another terminal:

```bash
npm run dev
```

Vite proxies `/runs` to `http://127.0.0.1:8000`. A deployed frontend uses the same
origin by default; `VITE_API_BASE_URL` can set an explicit API origin when the hosting
topology also provides the required routing or CORS policy.

## Quality checks

```bash
cd frontend
npm run typecheck
npm test
npm run build
```

Component, API-client, and geometry tests cover form validation, exact submission and
cancellation requests, cooperative-cancellation polling, cancellation retry behavior,
readable API errors, active-run polling, empty history, cursor pagination, detail
loading, result metrics, convergence trace/reference-line mapping, x-fast density
mapping, interior-face removal, thresholding, UTC labeling, small-screen detail
navigation, and recovery from an API error. CI runs these checks independently from
the Python quality job. Browser QA uses Playwright CLI against the real Vite
application and API; generated screenshots and traces remain untracked artifacts.
