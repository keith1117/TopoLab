# Local reproduction on an Apple M2

**30 December 2026 UTC.** The [browser walkthrough](../getting_started.md#local-api-and-frontend-stack)
worked from an empty database on this Mac. All three beams converged.
Their inputs and full results matched across the three independent
workspaces. A fourth, unrelated job was cancelled in each. Terminal
records survived container replacement.

**Windows is untested.** There was no agreed Windows session. The
[Windows check](../planning/TopoLab_portfolio_delivery.md#windows-in-two-steps)
would require a fresh checkout on that machine, its own local Docker
environment and the same checks. It does not require any historical files.

## Scope and environment

The baseline was [the comparison merge](https://github.com/keith1117/TopoLab/commit/ada4b9cd3c85ef5c0715881c9f050c97b242e1db).
The pull request and merged revision each passed four checks
([PR](https://github.com/keith1117/TopoLab/actions/runs/52629747227),
[main](https://github.com/keith1117/TopoLab/actions/runs/52635690074)).
The changes described below were tested locally on that base. Those
earlier CI runs only cover the baseline.

- Apple M2, 8 GiB, macOS 27.2.1, Docker Desktop with Engine 29.5.2
  and Compose 5.1.4. The Linux arm64 engine reported 4,108,828,672 bytes
  of memory. Python 3.12.10, NumPy 2.5.3 and SciPy 1.18.1 ran inside it.
- A clean public clone and independent copies of that revision started
  without a host virtual environment, installed frontend modules, built
  UI, previous jobs or model files in the checkout. Each project had
  distinct containers, a new volume and a fresh Chrome 159.0.8154.113 profile.
  The engine retained its existing image layers and package caches.
- The browser used the loopback web port. The API had no published port.
  The production containers ran as non-root users. The solver, filter,
  convergence criteria, initialization, API and SQLite schema stayed fixed.
- The external record identifies the initial application and smoke script by SHA-256
  `494292f81c44ed8978e856a6f64aa3717231b2f3649b2b288ad210f0210dbfb7`
  for the output of `git diff --full-index` against the baseline restricted
  to `.github/workflows/ci.yml`, `compose.yaml`, `docker`, `frontend` and
  `scripts/a1_clean_linux_smoke.py`. After the Linux asset correction,
  the same comparison produced SHA-256
  `ea5f29c25cd0ca7f32f5efdec71185cd1a92f5e031f9181cad5ea13cb5dd0b7d`. Each new revision needs its own checks.

## Startup findings

1. The first build stopped before application code ran. The registry token
   request timed out. A minimal build reproduced it. Passing the existing
   system proxy to that command let the probe complete. The successful
   builds used the same command-scoped network setting. Nothing in the
   repository supplies proxy credentials or changes system settings.
2. The next attempt built the images but the API could not read
   `/app/api_app.py`. With a private checkout, the image had root-owned,
   owner-only copies of the entry point, web configuration and icon.
   Separate non-root read checks failed in both containers. The same
   baseline with normal read permissions started successfully.
3. The [API](../../docker/api.Dockerfile) and [web](../../docker/web.Dockerfile)
   builds now set read permissions in the images. Both read checks passed
   on a fresh private checkout. The configuration, entry point and icon
   remained root-owned and readable with mode 0644. Host files stayed
   private. The [CI setup](../../.github/workflows/ci.yml) recreates the
   restrictive input modes on its disposable runner. The
   [smoke check](../../scripts/a1_clean_linux_smoke.py) compares the served
   icon bytes with the source to catch an HTML fallback.
4. [Compose](../../compose.yaml) now checks the web page and a proxied
   history request. With just the test API stopped, the page alone
   returned success. The combined probe failed. After restart the probe
   passed and both earlier records were unchanged. The default port
   remained 8080. With 8080 occupied, the documented `TOPOLAB_PORT=8188`
   in a local `.env` worked on loopback. Both services reported healthy
   before the start command returned.
5. The smoke script originally chose 8080 even when a different port
   belonged to its disposable project. An isolated request check caught
   this before any wrong submission. The script now looks up that project's
   actual binding before sending a request. [Six cases](../../tests/test_a1_clean_linux_smoke.py)
   cover port selection and rejection. In a real test on port 8189,
   explicitly specifying 8080 exited with code 2 and left history intact.
   Automatic discovery then submitted exactly one case to 8189. The
   result matched the earlier point-load runs. All older rows were intact.
6. The initial lockfile audit reported six development findings, including
   one critical finding. The production-only audit reported zero.
   Updating Vite and Vitest within their existing major versions and
   refreshing the affected tooling dependencies left every production
   lock entry unchanged. The full audit then reported zero findings.
   This is an observation from that audit, with no broader security claim.

## Linux asset access

The [first PR smoke check](https://github.com/keith1117/TopoLab/actions/runs/52715593567/job/163148282151)
on [d06fa4d](https://github.com/keith1117/TopoLab/commit/d06fa4d9062c8bd5654cf49984541843ac1a9e37)
ran on Linux amd64 with Docker Engine 28.0.4. The page and API probes
passed. Nginx then logged a permission error while looking up the entry
script. Its fallback returned the 596-byte home page with HTTP 200. The
JavaScript check failed before submission and exited with code 1.

A local check with the same non-root server reproduced that response by
removing directory traversal from a temporary copy of the assets. Restoring
it returned the 310,993-byte script. Denying read access to the script alone
returned HTTP 403. The original runner did not record the directory mode.
The failing image had used a symbolic permission expression while copying
the file tree between build stages.

The [web build](../../docker/web.Dockerfile) now sets directories to 0755
and files to 0644 in the builder, then copies the tree without a mode override.
The final image checks traversal and file access as its server user. On this
Mac, a fresh checkout with the same three owner-only inputs as CI served
all six files from the final browser walkthrough byte for byte. A new
point-load job converged at step 16 and retained its complete record
after API restart. The three browser walkthroughs preceded this packaging
correction.

## Walkthrough

Use [the three presets](../frontend.md#try-the-three-beam-examples).
Each uses an 8 × 4 × 3 mesh, a fixed minimum-x face, a distributed
1,000 N force on the opposite face and an 80-step limit. Every browser
submission received HTTP 202, entered the running state and produced
a new saved ID. The final step in each history met the original 0.01
density-change criterion.

| Example | Force | Final material | Compliance (N·m) | Steps | Final change | Visible cells at 0.30 |
|---|---|---:|---:|---:|---:|---:|
| Reference beam | −Y | 30.00% | 0.0156944454 | 33 | 0.009252 | 44 |
| More material | −Y | 40.00% | 0.0063399947 | 48 | 0.009891 | 56 |
| Side load | −Z | 30.00% | 0.0229100560 | 32 | 0.007493 | 44 |

The 40% run had 59.6% lower compliance under the same load. It shared
44 visible cells with the reference. With a sideways force, the two
30% examples shared only 22 positions. The comparison explained the load
change without ranking stiffness. Linked rotation, view reset, individual
curves, reopening and the saved targets all agreed with the records.

An initial display check incorrectly waited for two plots at threshold
0.70. The maximum densities of the two 30% examples were 0.698500 and
0.662850. Both empty-state messages were correct. Moving the threshold
to zero restored all 96 cells on each side. Measurements stayed unchanged
and these controls made no run requests.

On the clean baseline, the packaging update and the final local changes,
the browser submitted the same three problems. The check matched each
payload to its server record. It also matched the entire result objects
across projects, including the design and physical fields at all 113
steps, final displacements and reactions. A separate check of the mean
of each physical field agreed with the recorded volume within 1e-12.
That comparison only checks roundoff in the saved data.

The walkthrough build and startup took 228 seconds with some cached
layers. Once open, the automated browser reached the first comparison
in about 20 seconds and saw all three results in about 25 seconds.
These are observations from one run. Installation is separate from
the five-minute presentation target. These timings do not measure a
visitor's pace or a solver speedup.

## Recovery

- **Cancellation.** The browser submitted a separate 35% job, waited
  until it was running, then requested cancellation. The acknowledgement
  preceded the terminal state. History and detail showed **Cancelled**
  with no second cancel action and no result.
- **Restart.** For each four-record workspace, `docker compose down`
  followed by `docker compose up -d --wait` replaced both containers
  and retained the same volume. The history response and all four full
  record responses matched byte for byte. The same browser reopened the
  last pair. A fresh browser had no shortcut. It could identify the
  examples, compare the saved records, open the cancelled job and read
  the 48-step curves. These checks issued only reads to the run API.
- **Interruption.** In a separate test project, the API container was
  forcibly stopped after a job entered the running state, before its first
  recorded step. On restart the record initially still showed running.
  About 11 seconds after the stop, [lease recovery](../run_ownership.md#recovery)
  marked the original ID failed with `RunInterruptedError`, zero saved
  steps and no result. Another restart preserved that failure and the
  earlier successful job. There was no replay or additional job.
- **Guidance.** The original error alone did not explain recovery. The
  new notice identifies an exact example when available and directs
  other users to the saved inputs. The original error remains in **Run
  info**. The real failed record showed the notice at 1440 and 390 CSS
  pixels. Reloading **Reference beam** restored the saved 80-step limit
  from the 40-step draft without submitting. Comparing the failure with
  a completed run showed no stiffness verdict.
- **Separate point load.** The [canonical test](../getting_started.md#clean-linux-stack-smoke)
  reached convergence at 16 steps on its 4 × 2 × 2 problem before and
  after the notice change. The full results matched. Each survived its
  own API restart. This was the local Linux container path on macOS.

## Software checks and limits

The three new interruption checks first failed against the previous UI.
After the change, locked installation, type checking, all 186 frontend
tests and the production build passed with Node 26.2.0 and npm 11.13.0.
The web images from the final walkthrough and the packaging recheck
served the six checked files byte for byte. The two deferred Plotly bundles still trigger size
warnings. Chrome also reported a canvas readback performance warning.

The [repository checks](../repository_policy.md#required-checks) passed
locally with the locked environment, Ruff, mypy, the complete pytest
suite and the whitespace check. Of 4,910 collected tests, 4,909 passed.
The freestanding Linux x86-64 check was skipped on this Mac. This was
ordinary software regression with the documented single-thread settings.
No scientific run, threshold change or tolerance adjustment was involved.

Raw browser traces, clocks, failures, database responses and digests
stay outside Git. The examples cover this small beam family on one Mac.
The browser checks do not cover other browsers, a physical phone or a
different host system. The results do not certify a manufactured design.
These checks leave the [research results](p17_y_midplane_exposed18_e3_result.md) unchanged.
