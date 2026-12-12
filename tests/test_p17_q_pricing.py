"""Scalar cost and census tests use no scientific inputs."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/p17_q_pricing"))
from qhistory import EXTERNAL, INNER, check_quality, validate_work  # noqa: E402
from qresample import selections  # noqa: E402

ORIGINAL_RATIO_LIMIT = 1.001
ENGINEERING_RATIO_LIMIT = 1.0025
VOLUME_LIMIT = 0.005


@pytest.mark.parametrize(
    "ratio,converged,error,tier",
    [
        (ORIGINAL_RATIO_LIMIT, True, VOLUME_LIMIT, "original"),
        (ENGINEERING_RATIO_LIMIT, True, 0.0, "engineering_band"),
        (1.0025001, True, 0.0, "failed"),
        (1.00, True, 0.005001, "failed"),
        (0.999, False, 0.0, "failed"),
    ],
)
def test_fallback_never_overwrites_first_quality(ratio, converged, error, tier):
    row = dict(
        first_ratio=ratio,
        converged=converged,
        first_volume_error=error,
        audited=True,
        fallback=True,
        fallback_passed=True,
    )
    assert check_quality(row) == tier
    with pytest.raises(ValueError):
        check_quality(row | {"audited": False})


def test_full_and_replay_clocks_are_not_substitutable():
    ns = dict.fromkeys([*INNER, *EXTERNAL], 20)
    ns.update(guard=2, selector=3, model=0, fallback=0, polish=0, verify=0)
    row = dict(
        case_id="test",
        seed=43,
        branch="y_midplane",
        alpha=0.1,
        raw_sha256="f" * 64,
        packet_numerical_sha256="a" * 64,
        OC_updates=80,
        half_FEM=81,
        full_FEM=1,
        polish_updates=0,
        ns=ns,
        wall_ns=sum(ns.values()) - 5,
        fallback=False,
        output_bytes=4,
    )
    validate_work(row, "h+")
    with pytest.raises(ValueError):
        validate_work(row, "h+", full=True)
    with pytest.raises(ValueError):
        validate_work(row | {"wall_ns": sum(ns.values())}, "h+")
    with pytest.raises(ValueError):
        validate_work(row | {"half_FEM": 80}, "h+")
    with pytest.raises(ValueError):
        validate_work(row, "h-")
    paid = row | {"ns": ns | {"model": 200}, "wall_ns": row["wall_ns"] + 200}
    validate_work(paid, "h+", full=True)
    with pytest.raises(ValueError):
        validate_work(paid, "h+")


@pytest.mark.parametrize("design", ["batch", "cohort"])
def test_both_repeated_strata_resample_the_same_session(design):
    meta = {}
    routes = {
        "Ih+": [],
        "Is": [71],
        "Il": [72],
        "Ih-": [73],
        "Qs": [81, 82],
        "Qh+": [91, 92],
        "Qh-": [93],
        "Ql": [94],
    }
    for batch in range(8):
        for t in ("s", "l", "h-", "s", "s"):
            ix = len(meta)
            meta[ix] = dict(source="A", t=t, batch=batch, cohort=batch % 2)
            routes.setdefault("A" + t, []).append(ix)
    for f in range(4):
        ix = len(meta)
        meta[ix] = dict(source="I", t="h+", fixture=f // 2)
        routes["Ih+"].append(ix)
    src = SimpleNamespace(meta=meta, routes=routes)
    samples = list(selections(src, design, 100))
    assert samples == list(selections(src, design, 100))
    assert len({tuple(s["Qs"]) for s in samples}) == 4
    for sample in samples:
        assert sample["Qh+"] == [x + 10 for x in sample["Qs"]]
        assert sample["Qh-"] == [93] and sample["Ql"] == [94]
        assert sum(len(sample[t]) for t in ("As", "Al", "Ah-")) == 40
        assert len(sample["Ih+"]) == 4


def test_only_method_fails_pooled_time_even_at_upper_endpoint(monkeypatch):
    """A heavy but eligible small-y row fails the method sum, never the seed test."""
    import qresample
    from qgates import Gates
    from qhistory import CONTROLS, MODELS, U, V, W

    groups = {
        "all": range(18),
        "small": range(3),
        "large": range(3, 18),
        "small-y": [0],
        "small-z": [1, 2],
        "large-y": range(3, 17),
        "large-z": [17],
        "target": range(3, 16),
    }
    gates = Gates.__new__(Gates)
    gates.hist = SimpleNamespace(
        ids=groups["all"],
        groups=groups,
        half=range(3, 8),
        methods=(*MODELS, U, V, W, *CONTROLS),
    )
    gates.seed_quality = gates.quality_ok = dict.fromkeys(("17", "29", "43"), True)
    gates.main = gates.half = True
    gates.preserve = {"historical_49": True}
    gates.rel = True
    gates.define_limits()
    assert len(gates.seed_criteria["17"]) == 8
    assert "Y/17_small_S" not in gates.seed_criteria["17"]
    costs = {}
    for i in groups["all"]:
        uniform = 100 if i == 0 else 5
        for m in gates.hist.methods:
            costs[i, m] = uniform * (0.75 if m in MODELS else 1.0)
    costs[0, "Y/17"] = 98
    assert gates.score(costs)[1] == {
        "17": True,
        "29": True,
        "43": True,
        "gain": True,
        "method": False,
        "family": True,
        "joint": False,
    }
    monkeypatch.setattr(qresample, "selections", lambda src, design, n: [{}] * n)
    engine = SimpleNamespace(
        sources=SimpleNamespace(routes={}), context=lambda draw: draw, price=lambda ctx, mode: costs
    )
    writer = SimpleNamespace(writerow=lambda _: None)
    result = qresample.bootstrap(engine, gates, "batch", writer, n=40)
    for data in result["models"].values():
        assert data["joint_draw_counts"]["family"] == 40
        assert data["joint_draw_counts"]["method"] == 0
        support = data["adverse_support"]
        assert support["seed"]["17"] and support["family"] and support["gain"]
        assert not support["method"] and not support["strict_joint_margin"]


def public_pairs():
    layout = (
        ("candidate-s0", "s", "YR"),
        ("candidate-h2", "h+", "RY"),
        ("candidate-h4", "h-", "YR"),
        ("exact-h2", "h+", "YR"),
        ("exact-l2", "l", "RY"),
        ("exact-s0", "s", "RY"),
    )
    pairs = []
    for key, stratum, order in layout:
        half = stratum.startswith("h")
        ns = dict.fromkeys([*INNER, *EXTERNAL], 20)
        ns.update(guard=2, selector=3, model=0, fallback=0, polish=0)
        r = dict(
            case_id="synthetic-" + key.split("-")[1],
            seed=17,
            alpha=0.1 if stratum == "h+" else 1.0,
            branch="y_midplane" if half else "P-keep/17",
            raw_sha256="f" * 64,
            packet_numerical_sha256="a" * 64,
            OC_updates=80,
            half_FEM=81 if half else 0,
            full_FEM=1 if half else 82,
            polish_updates=0,
            ns=ns,
            wall_ns=sum(ns.values()) - 5,
            fallback=False,
            output_bytes=4,
            first_ratio=1.0,
            first_volume_error=0.0,
            audited=True,
            converged=True,
        )
        y = r | {"ns": ns | {"model": 200}, "wall_ns": r["wall_ns"] + 200}
        pairs.append(dict(id=key, stratum=stratum, order=order, full=y, replay=r))
    return pairs


@pytest.mark.parametrize(
    "defect", ["order", "preflight", "missing", "audit", "quality", "fallback", "pair"]
)
def test_calibration_uses_only_registered_successful_pairs(defect):
    from qpublic import calibrations

    pairs = public_pairs()
    assert len(calibrations(pairs)) == 6
    if defect == "order":
        pairs[0], pairs[-1] = pairs[-1], pairs[0]
    elif defect == "preflight":
        pairs.append(pairs[1] | {"id": "preflight-h3"})
    elif defect == "missing":
        pairs.pop()
    elif defect == "audit":
        pairs[0]["replay"]["audited"] = False
    elif defect == "quality":
        pairs[0]["replay"]["first_ratio"] = 1.003
    elif defect == "pair":
        for side in ("full", "replay"):
            pairs[-1][side]["case_id"] += "-other"
    else:
        for side in ("full", "replay"):
            row = pairs[0][side]
            row.update(fallback=True, fallback_passed=True)
            row["ns"]["fallback"] = 1
            row["wall_ns"] += 1
    with pytest.raises(ValueError):
        calibrations(pairs)
