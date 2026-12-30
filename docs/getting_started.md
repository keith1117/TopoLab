# Getting started

Use the browser workspace to run three small beams and compare two layouts.
The [earlier recording](demo.md) and [project status](project_status.md)
describe different points in the project. The [portfolio plan](planning/TopoLab_portfolio_delivery.md)
tracks the current delivery. Uniform initialization is the default.
The [v2 research roadmap](planning/TopoLab_v2_development_roadmap.md)
is archived with its original criteria.

## Local API and frontend stack

Start Docker with Linux containers. You need Git, the Docker Compose plugin
with `--wait` support, network access for the first build and a browser
with WebGL for 3D inspection. The build installs the locked Python and
frontend packages inside Docker. You can start with an empty history.
There is no need to copy databases, model weights or environment files.

Run these commands in a terminal. With an existing checkout, run only the
last command from its root. Use the same folder for subsequent commands.

```bash
git clone https://github.com/keith1117/TopoLab.git
cd TopoLab
docker compose up --build -d --wait
```

Open <http://127.0.0.1:8080>. Look for **API connected** and **Problem
inputs**. The startup command waits for both the API and the web service.
The web service checks the page and the same route the browser uses to
read run history. Keep the app on this computer. It has no authentication
or resource quotas.

### Run and compare two beams

1. Choose **Beam examples → Reference beam → Load example**. Inspect
   the striped fixed face and orange arrows. Select **Submit optimization**
   and follow the progress until the result shows **Converged**.
2. Repeat with **More material**. The budget increases from 30% to 40%.
   Keep the examples' 80-step limit. The second example needed 48 steps
   in the [local check](validation/portfolio_reproduction.md#walkthrough).
3. In **Run history**, choose **Compare runs**. Use **Show setups** if
   you see only IDs. Select the reference first, then the 40% run.
   Choose **View comparison**. Drag either view to rotate both. Lower
   compliance means a stiffer design under this same load.
4. Try **Side load** at 30% and compare it with the reference. Inspect
   how the layout changes when the force turns sideways. This pair
   cannot establish which design is stiffer under a common load.

**Volume fraction** sets the material budget before a run. **Density
threshold** only hides cells in the display. Start at 0.30. If both
views look empty, lower the threshold. The saved results stay unchanged.
See the [example guide](frontend.md#try-the-three-beam-examples) and
[comparison controls](frontend.md#compare-two-saved-runs).

### Keep your results

Let each run finish or select **Cancel run** and wait for **Cancelled**.
Check **Run history** before stopping the stack.

```bash
docker compose down
```

When you return, start Docker and run this from the same checkout.

```bash
docker compose up -d --wait
```

Open the same address, then **Run history**. Revisit a result or choose
**Reopen comparison**. That shortcut remembers only two IDs in the
browser. In a fresh browser or on a different port, use **Compare runs**
and **Show setups** to select the pair again.

The SQLite database lives in the Compose project's named volume.
**Keep the volume.** Adding `-v` to the shutdown command deletes the
project's saved history. Changing the project name can open a different
volume. If you update the source, use the original build command again.

A solve that loses its worker cannot resume. After an API crash, the
manager can take a few seconds to mark an interrupted running job as
failed. A queued job may still start. Check the final status before
deciding to submit a new run. [Check the saved inputs](frontend.md#if-a-run-was-interrupted)
first. Your editable draft may have different settings.

### Troubleshooting

| What you see | What to do |
|---|---|
| Docker is unavailable or `--wait` is unknown | Start Docker. Check that `docker version` shows a server and `docker compose up --help` lists `--wait`. Use the Compose plugin with Linux containers. |
| Build stalls on an image, registry token or package download | Check the first failing host in the build output. If your network requires a proxy, check that Docker and the terminal can use the approved connection. Retry the build after connectivity returns. Keep credentials out of the repository. |
| Port 8080 is busy | In the checkout's local `.env` file, set `TOPOLAB_PORT=8188` on its own line. Keep other settings intact. Run the startup command again and open <http://127.0.0.1:8188>. Use another free port if necessary. |
| Page cannot connect | Check `docker compose ps` and `docker compose logs --tail=60 api web`. Both services should be healthy. Confirm the port with `docker compose port web 8080`. Refresh the page when the services recover. |
| A submission seems lost | Choose **Refresh** in **Run history**. Check the most recent entry and **Run info** before submitting again. A job may exist even if the response never arrived. |
| History looks empty | Check the folder, Compose project, port and Docker environment used on the first run. Use `docker volume ls` to check which volumes exist. Keep them while investigating. |
| The 3D view is unavailable | Check WebGL support and use the retry control. You can still inspect the saved numbers and curves. |

See [reproduction checks](validation/portfolio_reproduction.md) for the
Mac environment and the first startup errors. Windows remains untested.

### Optional API check

With the stack running, send the [point-load example](#canonical-local-demo)
from the repository root. This creates another run. Adjust the port if needed.

```bash
curl -fsS -X POST -H 'Content-Type: application/json' \
  --data-binary @src/topolab/examples/canonical_demo_v1.json \
  http://127.0.0.1:8080/runs
```

Read the returned `run_id` at `http://127.0.0.1:8080/runs/<run_id>`.
The [local process worker](platform_worker_protocol.md) and
[leased run ownership](run_ownership.md) govern execution. The
[architecture diagram](architecture.md), [original stack check](validation/a1_2_local_stack.md)
and [walkthrough evidence](validation/a1_3_architecture_demo.md) describe
the earlier deployment.

## Development setup

To work on the source, install Python 3.12, [uv](https://docs.astral.sh/uv/)
and Node.js 24 or a compatible later version.

```bash
uv sync --dev --locked
uv run ruff check .
uv run mypy src
uv run pytest

cd frontend
npm ci
npm run typecheck
npm test
npm run build
cd ..
```

Run the following commands from the repository root.

## Canonical local demo

Run the versioned `canonical-demo.v1` problem with one command after installing the
locked Python environment.

```bash
PYTHONPATH=src uv run --locked python -m topolab.demo --output-dir /tmp/topolab-demo
```

The command prints one JSON line with the run ID, terminal status, convergence flag,
compliance, final physical volume fraction, and absolute result path. The result file
contains the complete public run snapshot, including the problem, iteration history,
and final density fields. Choose an output directory outside any Git repository.
Omitting `--output-dir` creates a new temporary directory. The example input is
[`src/topolab/examples/canonical_demo_v1.json`](../src/topolab/examples/canonical_demo_v1.json)
and can also be submitted unchanged to `POST /runs`.

This small `4 x 2 x 2` cantilever is a local numerical demonstration. It does not
establish a hosted demo, production service, or broad performance claim. A1.1 smoke
evidence is recorded in
[`docs/validation/a1_1_canonical_demo.md`](validation/a1_1_canonical_demo.md).

## Clean Linux stack smoke

From a fresh Linux checkout with Docker Engine, Compose, and Python 3 installed, use
an unused project named `topolab-a14` to repeat the A1.4 end-to-end check.
**The last command deletes this project's database.** Keep personal runs
in a separate project. Check that the chosen port is free.

```bash
docker compose -p topolab-a14 up --build --wait -d
python3 scripts/a1_clean_linux_smoke.py
docker compose -p topolab-a14 down -v
```

The build installs locked Python and frontend dependencies inside the images. The
smoke reads the built frontend and its JavaScript and icon, submits the unchanged
canonical problem through `/runs`, checks its result and the SQLite file, restarts
the API, and verifies that the terminal result and run-history entry survive. It
prints one JSON summary with elapsed times. The final command removes only this
project's disposable database volume.

The script reads the loopback port for the selected project before making
a request. It follows `TOPOLAB_PORT` automatically. A supplied `--base-url`
must match that project's address. If you change the project name, pass
the same name with `--project` to the script and `-p` to both Compose commands.

The same path runs on a fresh Ubuntu runner in CI. Its recorded environment,
timings, and Gate A1 decision are in
[`docs/validation/a1_4_clean_linux_smoke.md`](validation/a1_4_clean_linux_smoke.md).

## Sparse solver benchmark

The fixed local benchmark uses isolated single-threaded workers, one cold numerical
run, and three repeated runs at each of four mesh sizes. On the recorded Apple M2
environment, the `45 x 18 x 9` case completed with 726.44 MiB peak process RSS. One
equivalent dense global `float64` matrix would require an estimated 5.12 GiB before
factorization or workspace. These results support the sparse solver design without
claiming that the entire platform is universally scalable.

Reproduce the machine-readable report with this command.

```bash
PYTHONPATH=src uv run python -m topolab.benchmark \
  --repeated-runs 3 \
  --output /tmp/topolab-sparse-benchmark.json
```

Methodology, full measurements, numerical guards, and limitations are recorded in
[`docs/validation/sparse_solver_benchmark.md`](validation/sparse_solver_benchmark.md).
