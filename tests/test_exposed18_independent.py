"""Regression controls for the two E1 questions and the independent charge boundary."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_all_scientific_outcomes_are_distinct(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from p17_exposed18_public_audit import public_matrix

    result = public_matrix()
    assert len(result["independent_outcomes"]) == 4
    assert result["unequal_ratio_example"]["sum_ratio"] < 1
    assert result["unequal_ratio_example"]["mean_ratio"] > 1
    assert len(result["boundary_cases"]) == 4
    assert set(result["clock_negative"]) == {
        "omitted_startup",
        "omitted_worker_exit",
        "overlapping_rows",
        "foreign_observer",
        "missing_worker",
    }
    assert result["clock_positive"]["cold_start_seconds"] == 0.25
    assert result["clock_positive"]["result_to_observed_exit_seconds"] == 0.125
    assert len(result["invalid_denominators_and_cost_receipts"]) == 7
    assert all(v["rejected"] for v in result["invalid_denominators_and_cost_receipts"].values())


def test_physical_route_and_frozen_order_without_scientific_inputs(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from p17_exposed18_metrics import half_problem

    from topolab.experiment import ExperimentCase

    contract = json.loads(
        (ROOT / "docs/planning/p17_y_midplane_exposed18_e2_contract.json").read_bytes()
    )
    cases = [ExperimentCase.model_validate(c) for c in contract["case_definitions"]]
    half = [c.case_id for c in cases if half_problem(c.problem)]
    enrolled = [r["case_id"] for r in contract["panel_rows"] if r["method"] == "uniform-y-midplane"]
    assert len(half) == 5
    assert enrolled == half
    assert contract["panel_rows"][18]["ordinal"] == 19


def test_independent_new_row_budget_fails_before_forty_ninth_solve(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from p17_exposed18_independent import NewRowBudget

    checkpoints = []
    b = NewRowBudget(lambda: checkpoints.append(True))
    for _ in range(48):
        b.before("terminal_and_windows")
    with pytest.raises(ValueError, match="FEM cap"):
        b.before("terminal_and_windows")
    assert b.solves == 48
    assert len(checkpoints) == 49
