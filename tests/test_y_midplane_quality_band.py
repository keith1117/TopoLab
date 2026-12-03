"""Exercise the A5 first-attempt endpoints and the mixed evidence sequence."""

import json
import math
from pathlib import Path

import pytest


@pytest.fixture
def modules(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import p17_y_midplane_cases as cases
    import p17_y_midplane_science_audit as audit

    return audit, cases


@pytest.mark.parametrize(
    ("candidate", "status", "band"),
    [
        (math.nextafter(1.001, 0), "PASS_INDEPENDENT_CASE", "ORIGINAL_TARGET"),
        (1.001, "PASS_INDEPENDENT_CASE", "ORIGINAL_TARGET"),
        (math.nextafter(1.001, math.inf), "PASS_INDEPENDENT_CASE", "ENGINEERING_BAND"),
        (1.0025, "PASS_INDEPENDENT_CASE", "ENGINEERING_BAND"),
        (math.nextafter(1.0025, math.inf), "REJECT_FIRST_ATTEMPT_QUALITY", "ABOVE_LIMIT"),
    ],
)
def test_unrounded_science_ratio_matches_controller(modules, candidate, status, band):
    audit, cases = modules
    decision = audit.first_attempt_decision(candidate * 2, 2, True, 0.005, False)
    assert decision == {"status": status, "quality_band": band, "ratio": candidate}
    cases.check_classification(decision["ratio"], False, status, band)


def test_incomplete_or_nonfinite_scientific_evidence_cannot_pass(modules):
    audit, _ = modules
    for candidate, reference in ((math.nan, 1), (math.inf, 1), (1, 0), (1, math.inf)):
        with pytest.raises(ValueError):
            audit.first_attempt_decision(candidate, reference, True, 0, False)
    for converged, volume in ((False, 0), (True, math.nextafter(0.005, math.inf))):
        with pytest.raises(ValueError, match="fallback evidence"):
            audit.first_attempt_decision(1, 1, converged, volume, False)
        verdict = audit.first_attempt_decision(1, 1, converged, volume, True)
        assert (verdict["status"], verdict["quality_band"]) == (
            "REJECT_FALLBACK_TRIGGERED",
            "FALLBACK",
        )


@pytest.mark.parametrize(
    ("reuse", "reject", "issued"),
    [(True, False, [2, 3]), (False, False, [1, 2, 3]), (True, True, [])],
)
def test_controller_uses_matched_historical_case_only_once(
    modules, tmp_path, monkeypatch, reuse, reject, issued, capsys
):
    _, cases = modules
    monkeypatch.setattr(cases, "ROOT", tmp_path / "cases")
    monkeypatch.setattr(cases.custody, "ROOT", tmp_path)
    monkeypatch.setattr(cases.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(cases.platform, "machine", lambda: "arm64")
    monkeypatch.setattr(cases.subprocess, "check_output", lambda *_args, **_kw: "Apple M2")
    monkeypatch.setattr(cases.custody, "verify_release", lambda *_: "d" * 40)

    def controls(root, name, expected):
        assert root == tmp_path
        if name == "release.json":
            assert expected == "release"
            return {"history_fee_sha256": "fee"}
        assert name == "independent-budget/history-review.return.json" and expected == "fee"
        return {
            "contract_sha256": cases.custody.CONTRACT_SHA,
            "raw_exit": 0,
            "wall_seconds": 3.0,
            "charged_seconds": 14.0,
        }

    monkeypatch.setattr(cases.custody, "control_pair", controls)
    first_id = cases.custody.case_row(1)[0]
    historical = {
        "ordinal": 1,
        "case_id": first_id,
        "evidence_source": "A4_HISTORICAL_REVIEW",
        "status": "REJECT_FIRST_ATTEMPT_QUALITY" if reject else "PASS_INDEPENDENT_CASE",
        "quality_band": "ABOVE_LIMIT" if reject else "ENGINEERING_BAND",
        "ratio": 1.01 if reject else 1.002,
        "fallback": False,
        "historical_review_sha256": "a" * 64,
        "independent_stdout_sha256": "b" * 64,
        "independent_exit_sha256": "c" * 64,
    }
    monkeypatch.setattr(
        cases.custody, "first_case_history", lambda *_: historical if reuse else None
    )
    roles = []

    def invoke(path, argv, deadline):
        roles.append(path.name)
        deadline()
        if path.name == "weight-custody":
            return 0, {
                "state": "STAGED_AWAITING_RECEIVER",
                "source_members_read": 1,
                "member_sha256": cases.custody.P17_SHA,
                "lease_sha256": "lease",
            }
        assert path.name == "weight-receiver"
        return 0, {
            "state": "RELEASED",
            "lease_sha256": "lease",
            "recipient_verified_sha256": cases.custody.P17_SHA,
        }

    monkeypatch.setattr(cases, "invoke", invoke)
    dispatches = []

    def run_case(ordinal, accounts, commit):
        dispatches.append(ordinal)
        folder = cases.ROOT / f"case-{ordinal}"
        review = folder / "review-candidate"
        review.mkdir(parents=True)
        out, rc = (
            cases.write(review / "stdout.json", {"ordinal": ordinal}),
            cases.write(review / "exit.json", {"exit": 0}),
        )
        result = {
            "ordinal": ordinal,
            "case_id": cases.custody.case_row(ordinal)[0],
            "status": "PASS_INDEPENDENT_CASE",
            "quality_band": "ORIGINAL_TARGET",
            "ratio": 1.0,
            "fallback": False,
            "evidence_source": "A5_CURRENT_RUN",
            "independent_stdout_sha256": out,
            "independent_exit_sha256": rc,
        }
        cases.write(folder / "decision.json", result)
        return result

    monkeypatch.setattr(cases, "run_case", run_case)
    code = cases.run("release", "entry")
    terminal = json.loads(capsys.readouterr().out)
    assert dispatches == issued and code == (2 if reject else 0)
    assert roles == ([] if reject else ["weight-custody", "weight-receiver"])
    assert terminal["charge_seconds"]["independent"] == 14.0
    assert (
        sum(e["prior_to_controller"] for e in terminal["intervals"] if "prior_to_controller" in e)
        == 1
    )
    if reuse:
        assert terminal["cases"][0] == historical
        assert [p.name for p in (cases.ROOT / "case-1").iterdir()] == ["decision.json"]
