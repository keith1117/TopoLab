# Compare two saved runs

**29 December 2026 UTC · Local acceptance.** The comparison reads two
different saved records. It identifies changes to the problem, shows the
final layouts at one display threshold and keeps measurements alongside
their convergence flags. This covers the third [Plan B deliverable](../planning/TopoLab_portfolio_delivery.md#work-in-order).

[Try the comparison](../frontend.md#compare-two-saved-runs) · [Delivery checklist](../project_status.md)

## Saved results

The browser submitted the [three public examples](portfolio_examples.md#setup)
and a deliberately short run to a separate, initially empty local history.
All four requests returned HTTP 202. The worker completed the four jobs.
Only the first three met the convergence test. The fourth used a −870 N
force along Z and a two-step cap to exercise the warning. It stays out
of the three-example preview.

| Run | Target | Actual fraction | Compliance (N·m) | Steps | Converged | Visible at 0.30 |
|---|---:|---:|---:|---:|---|---:|
| Reference beam | 30% | 0.2999999996 | 0.0156944454 | 33 | Yes | 44 |
| More material | 40% | 0.4000000099 | 0.0063399947 | 48 | Yes | 56 |
| Side load | 30% | 0.2999999906 | 0.0229100560 | 32 | Yes | 44 |
| Two-step check | 36.5% | 0.3650000028 | 0.0192916262 | 2 | No | 84 |

**What changed with more material?** Only the target changed. For this
beam under the same load, B used about ten percentage points more
material. Its compliance was **59.6% lower**, indicating a stiffer layout.
The relative change uses `100 × (B − A) / A` with unrounded compliance.
After **Swap**, the original 30% case has **147.5% higher** compliance
relative to the 40% case. The reference changed. The calculation says
nothing about runtime.

**What changed with a sideways force?** Only the load direction changed
relative to the reference. Both layouts showed 44 of 96 cells, with 22
positions in common. The interface identifies the change and withholds
a stiffness ranking. All 96 physical densities contribute to material use,
including hidden cells.

### Record checks

Separate HTTP reads matched the history summaries, IDs, step counts and
final fields. For the three examples, the saved inputs and entire parsed
results matched the earlier application runs, including all 113 recorded
steps. A separate preview used a local copy of those earlier three runs.
The original database stayed unchanged and the three preview response
bodies matched the earlier responses byte for byte.

Each digest below covers the complete response body of `GET /runs/{id}`.
New submissions have different IDs and timestamps. The raw bodies, logs,
screenshots and local databases stay outside Git.

| Record | SHA-256 of new response | SHA-256 of earlier response and preview |
|---|---|---|
| Reference beam | `a029ae93b675ba64399cf67beb778316a217a2be63c53138f582dff8fcbb4a59` | `24ade911fb3488f849a5893c09af3685e2cf6e593637d591df30d8cd809ad970` |
| More material | `d27c0fd8344aa131c1f6f89304e21f24c29a22840a57f3840deb46eaf3ab1cd1` | `afbc50954a554bed5b8c11673f7b1b831ee042c842ff70122b8871d3471f8adb` |
| Side load | `e3ad5749e612c8cf4acce729b7c7edd3f388de87f2888c4ca382bca8217d3105` | `a5de03f342907c35f095ebeeef288bb047720198171b25d128834c89f30f34d1` |
| Two-step check | `555d83ea9a40500c582f9a3c601d7b83bd440b5addf3340a5d89c47baadedc1e` | No earlier run |

## Browser checks

Headless Chrome 159 exercised the production build on macOS. Comparison
actions made only read requests. These checks used real saved runs except
where a fault was deliberately introduced.

- **Choose and return.** Select A then B from history or start from a
  single result. Swap, replace one run, close with Escape and reopen from
  history after reload. Check focus, the full IDs, order, labels, values
  and dates. Reopening the original local link over an edited pair restores
  the requested order. Returning to one run leaves the draft intact.
  With browser storage blocked, the shortcut lasted until reload.
  Clearing a working shortcut left all four saved runs in history.
- **Inspect the shape.** Drag each layout and zoom. Check that the
  orientations and scale agree. Exercise Front, Top, End and Reset.
  Use the full beam dimensions to keep the physical proportions stable
  when exterior cells disappear.
- **Check the slider.** For both example pairs, compare every setting
  from 0 to 1 in steps of 0.05 with an independent count of physical
  densities at or above the threshold. The counts and intersections
  matched at all 42 settings. At 0.70 the reference showed zero cells
  and the 40% example showed 18. Lowering the threshold restored the
  views. All saved measurements stayed available.
- **Read on smaller screens.** Inspect the picker and results at 24
  viewport sizes from 320 × 568 to 1600 × 1000, including 568 × 320.
  Neither surface required horizontal scrolling. The pairs stayed aligned.
  A short screen scrolls vertically. Keyboard controls reached the two
  layouts and the shared slider.
- **Handle unavailable data.** The actual two-step run retained its
  provisional layout and warning in both views. Intercepted responses
  exercised a missing run, a wrong ID, a missing metric, an inconsistent
  field, a contradictory volume and an active job. Retry and refresh
  recovered the intended record without replacing the other selection.
  The automated tests also cover failures, cancellation, late replies,
  pagination, different grids and rounding boundaries.

### Review and corrections

Independent static review found paths that could show contradictory
measurements, conceal a target difference or restore an old order when
following the same link twice. A missing metric could reach the single-run
formatter. The fixes share input and final-state checks across views,
discard stale verdicts and reload the requested pair. Regression tests
cover each case. Consistent partial curves remain available in the single
view. A stiffness comparison requires complete results and convergence
on both sides with matching inputs apart from the material target.

The viewer checks the last reported volume against the mean final
physical density using compensated summation. An absolute allowance
of `1e-12` on the unit interval covers summation order differences far
below display precision. The viewer reports the saved value. Solver
tolerances and numerical tests are unchanged.

Repeated opening and closing exposed an intermittent graphics failure.
The browser could discard the underlying single view on the seventh
reopening. A diagnostic probe held references to observe canvas disposal.
After three cycles it found six detached WebGL contexts still active.
After cleanup it found zero, with the current view intact. The same
check passed with a longer interval. The renderer releases discarded
contexts after plot cleanup when the browser supports that extension.

An induced graphics interruption also exposed a conflict between the
renderer and the application's retry path. The application now handles
recovery once. With WebGL disabled, the saved values remained readable.
After enabling it, the two views recovered individually. Triggering
context loss on either side left the other view usable. The final build
passed nine rapid cycles and ten further reopenings with the original
camera, 0.45 single-view threshold and 36.5% draft preserved.

## Release checks

Review focused on what a visitor could conclude from two saved records.
The checks reused the four public runs and the separate three-run preview.
They submitted no jobs. The response digests above still matched. The
examples matched the earlier 113 steps, including both density fields.

- **Identify the runs.** On a fresh page, history initially gave the
  visitor IDs and dates without the input values. **Show setups** now
  reads at most ten records on request, one at a time. The picker
  retains labels. Selecting a pair reads its records again. Tests
  cover stopping the reads, partial failure, retries and access to
  later records after ten failed reads. At four viewport sizes the
  picker showed all four setups with no selections. Each visit made
  one list request, four setup reads and two fresh selections.
- **Handle damaged history.** A missing step count or an invalid date
  could blank the workspace. The history list now flags unreadable
  entries and keeps the other runs accessible. Even an entirely
  unreadable page can lead to the next page when a cursor is available.
  A separate test returned an invalid list and opened an intact pair
  from a local link.
- **Check the evidence before comparing.** A late active response could
  outlive a completion notice. A success could also mask a cancellation
  or a solver error. The viewer reconciles each detail with the history
  entry for that run and checks the reported outcome before displaying
  a relative change. A terminal history entry can trigger one extra read
  for an active response. An unresolved conflict has a retry action.
  A failed run alongside a provisional layout retains both explanations.
- **Vary the response order.** With history delayed, a direct link could
  briefly show a verdict before withdrawing it. The viewer now waits
  for the initial history request to settle. Test responses paired a
  successful detail with a cancellation, a solver error, a higher or
  lower step count or a pending cancellation. Both arrival orders
  withheld the disputed result and kept the previous shortcut. Corrected
  records restored the result. A failed refresh kept the other plot,
  its threshold and the focused control.
- **Return to a pair.** Swapping or clearing the shortcut in another
  tab now updates history without changing the open pair. The guide
  restores the 30% reference after **Swap**. The comparison identifies
  the two signed load directions above the plots.

The release build repeated the 24 viewport checks, all 42 threshold
settings, linked camera operations, context disposal and recovery.
Tab and Shift+Tab reached the picker, layouts and expanded record
details on two screen sizes. At the end of a tab sequence Chrome
could temporarily move focus to browser controls. No underlying
workspace control received focus while the dialog was open. Escape
returned to the comparison entry. These are browser checks with
simulated screen sizes.

## Software checks and limits

The initial comparison was checked against the [examples merge](https://github.com/keith1117/TopoLab/commit/0b682c34b6b8bd1b0ed33cae3cf26b1a21eeafa8).
Its production entry script had SHA-256
`6607917ad8d0950c084fd789cdc7bce0452f3e972f90ac2c83ff0672c7f09e2f`.
The build from a clean frontend directory matched the tested preview
byte for byte.

- On macOS 27.2.1 arm64 with Python 3.12.10, locked sync, Ruff, mypy
  and the whitespace check passed. Pytest reported 4,903 passes and
  one skip for a freestanding program requiring Linux x86-64. The
  subsequent graphics fixes touched only frontend code and tests.
- With Node 26.2.0 and npm 11.13.0, the locked install, type check,
  163 tests across six files and production build passed. This includes
  75 comparison tests. Vite still warns about the size of the two Plotly
  chunks. The history page and picker loaded neither. Drawing the pair
  loaded the 3D library once. Opening the curves loaded the 2D library.

The release candidate used the same environment and lockfiles. The
entry script had SHA-256
`e73f513d004501b405d2663ef4e461669445896100e46d6d172d0fa167227600`.
The locked frontend install, type check, **183 tests** in six files
(including 95 comparison tests) and build passed. A clean build matched
the served files byte for byte. Plotly still produced size warnings.
The locked Python sync, Ruff, mypy, full local pytest run and whitespace
checks passed again with 4,903 passes and the same one platform skip.
No solver, service, data format or dependency changed.

The shortcut stores only the last two IDs in the current browser.
Links require the same run history. The checks cover small public beams
and Chrome viewport simulations. Other browsers, physical phones and
Windows remain untested here. The separate clean-start and restart check
belongs to the next delivery. These results establish no design
certification, hosted deployment or learning-based acceleration.
