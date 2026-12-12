"""Scalar cost and census tests use no scientific inputs."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/p17_q_pricing"))
from qhistory import EXTERNAL, INNER, check_quality, validate_work  # noqa: E402
from qresample import selections  # noqa: E402


@pytest.mark.parametrize(
    "ratio,converged,error,tier",
    [
        (1.001, True, 0.005, "original"),
        (1.0025, True, 0.0, "engineering_band"),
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
