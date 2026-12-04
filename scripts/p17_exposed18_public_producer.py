"""Public, newly constructed E1 routing, writeback and paired-clock fixture."""

import hashlib
import json
import os
from time import perf_counter

import p17_exposed18_producer as producer
import p17_m2_scientific_control as legacy
from p17_y_midplane_science import ENV_THREADS

PUBLIC = "topolab.p17-y-midplane.e1-non-scientific-public-fixture.v1"


def fixture():
    """Two synthetic cantilevers; near-uniform feasible density shortens only this fixture."""
    import torch
    from p17_y_midplane_public import fixture as base
    from safetensors.torch import save

    from topolab.b2_12_context_cnn import ContextCNN
    from topolab.experiment import ExperimentCase
    from topolab.problem import TopologyProblem

    cases = []
    for nx, ny, nz, y in ((24, 12, 6, 6), (12, 6, 3, 1)):
        definition = base("symmetric").model_dump(mode="json")
        definition["mesh"].update(element_counts=[nx, ny, nz], lengths=[nx / 2, ny / 2, nz / 2])
        definition["loads"][0]["node"] = nx + (nx + 1) * (y + (ny + 1) * (nz // 2))
        definition["optimization"].update(
            minimum_density=0.499999, convergence_tolerance=0.01, max_iterations=360
        )
        cases.append(ExperimentCase.from_problem(TopologyProblem.model_validate(definition)))
    rows = [
        dict(
            ordinal=i,
            kind="reference",
            case_id=case.case_id,
            method="uniform",
            expected_route="reference",
        )
        for i, case in enumerate(cases, 1)
    ]
    for i, ordered in enumerate((("uniform", "Y/17", "uniform-y-midplane"), ("uniform", "Y/17"))):
        for method in ordered:
            rows.append(
                dict(
                    ordinal=len(rows) + 17,
                    kind="query",
                    case_id=cases[i].case_id,
                    method=method,
                    expected_route=("legacy" if method == "uniform" else ("full" if i else "half")),
                )
            )
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(170003)
        model = ContextCNN().cpu().eval()
    context = hashlib.sha256(PUBLIC.encode()).hexdigest()
    metadata = dict(
        checkpoint_version="topolab.b3.checkpoint.v1",
        recipe="P",
        seed=17,
        selected_epoch=1,
        context_sha256=context,
    )
    raw = save(model.state_dict(), metadata={"topolab": json.dumps(metadata, sort_keys=True)})
    identity = dict(
        family="P",
        seed=17,
        epoch=1,
        context_sha256=context,
        checkpoint_sha256=hashlib.sha256(raw).hexdigest(),
        parameter_sha256=legacy.parameter_digest(model),
    )
    return cases, rows, raw, identity


def public_panel(*, role_root, contract_sha256, commit, checkpoint, writer, run_candidate):
    """Run one public 7-row dispatch; all side effects are in the public role output."""
    import torch

    started = perf_counter()
    if not commit or any(os.environ.get(k) != "1" for k in ENV_THREADS):
        raise ValueError("public E1 native environment or software identity missing")
    torch.set_num_threads(1)
    if torch.get_num_interop_threads() != 8:
        torch.set_num_interop_threads(8)
    cases, rows, raw, identity = fixture()
    assets = legacy.ScientificAssets(
        {},
        {},
        {("P", 17): identity},
        {"new_public_assets": PUBLIC, "source_member_reads": 0},
        _authority=legacy._ASSET_AUTHORITY,
    )
    assets.row_buffers["checkpoints/P-17.safetensors"] = raw
    return producer._stream(
        {case.case_id: case for case in cases},
        rows,
        assets,
        None,
        contract=dict(execution_identity=legacy.IDENTITY, public_fixture_only=True),
        contract_sha256=contract_sha256,
        checkpoint=checkpoint,
        writer=writer,
        role_root=role_root,
        run_candidate=run_candidate,
        started=started,
    )
