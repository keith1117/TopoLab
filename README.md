# TopoLab — Reproducible 3D Topology Optimization Platform

TopoLab independently implements structured Hex8 finite elements and 3D SIMP
minimum-compliance optimization, with a local web workspace and reproducible
ML warm-start experiments.

**Try the local application.** Set a material limit, fix one end of a beam,
apply a load and inspect the resulting 3D layout. [Run it locally](#run-locally)
or [watch the existing demo](docs/demo.md). Uniform initialization is the default.

[Try three editable beams](docs/frontend.md#try-the-three-beam-examples)
and [compare two saved runs](docs/frontend.md#compare-two-saved-runs)
to see how the layout changes with the material budget or load direction.
The [portfolio plan](docs/planning/TopoLab_portfolio_delivery.md)
([Chinese edition](docs/planning/TopoLab_portfolio_delivery.zh.md)) and
[current checklist](docs/project_status.md) track the remaining delivery checks.

The v2 research track is paused. The [last formal evaluation](docs/validation/p17_y_midplane_exposed18_e3_result.md)
did not establish reliable end-to-end acceleration from learning.

## Capabilities

- Sparse finite-element assembly and solving, density filtering and OC updates.
- Typed API, local process workers, cancellation and SQLite run persistence.
- React workspace for setup, run history, convergence and side-by-side 3D results.
- Versioned experiment contracts, independent quality audits and charged fallbacks.

Scope: structured rectangular meshes, isotropic linear elasticity, small
deformation and a single load case with point or face loads. Optimizer
checkpoint/resume, hosted production operation and general ML acceleration
remain outside the current delivery evidence.

## Run locally

You'll need Git, Docker running Linux containers, Docker Compose with
`--wait` support and a browser with WebGL for the 3D views. The first
build needs internet access. It runs Python and Node inside Docker.

```bash
git clone https://github.com/keith1117/TopoLab.git
cd TopoLab
docker compose up --build -d --wait
```

Open <http://127.0.0.1:8080> and look for **API connected**.
Already have a checkout? Run just the last command from its root.
See [startup help](docs/getting_started.md#troubleshooting) if the build
stalls or port 8080 is busy.

In the [workspace](docs/frontend.md#inspect-a-beam-locally), open
**Beam examples**, choose **Reference beam** and select **Load example**.
Check the striped fixed face and orange load arrows. Choose **Submit
optimization**, then check convergence in **Optimization result**.

Repeat with **More material** for a 40% budget under the same load.
**Volume fraction** sets the material budget for a run. Keep **Density
threshold** at 0.30 for both views. It only changes which cells you see.
In **Run history**, choose **Compare runs**. If names are missing, use
**Show setups**. Select the reference first and the 40% run second, then
choose **View comparison**. Check that both runs converged before
comparing compliance.

Stop the stack with `docker compose down` after your runs finish.
From the same folder, use `docker compose up -d --wait` and reopen
**Run history**. The [database volume](docs/getting_started.md#keep-your-results)
keeps your results. An interrupted solve cannot resume.

For the separate [command-line demo](docs/getting_started.md#canonical-local-demo),
install Python 3.12 and [uv](https://docs.astral.sh/uv/).

## Documentation

| Entry | Purpose |
|---|---|
| [Documentation guide](docs/README.md) | Architecture, usage, contracts and evidence |
| [Project status](docs/project_status.md) | Delivery checklist, evidence and next task |
| [Planning](docs/planning/README.md) | Portfolio plan, research archive and frozen protocols |
| [Validation](docs/validation/README.md) | Numerical checks, experiments and retained failures |
| [Contributing](CONTRIBUTING.md) | Development checks and repository policy |

## Provenance and license

TopoLab's implementation is independently derived from published SIMP and Hex8
equations. The unlicensed Hack3D reference is used only for historical behavior
comparison; see [PROVENANCE.md](PROVENANCE.md).

Original TopoLab code and documentation use the [MIT License](LICENSE).
