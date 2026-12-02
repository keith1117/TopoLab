"""Protect the isolated auditor's literal software reads and the one-reference view."""

from pathlib import Path


def test_only_auditor_can_read_its_import_time_helpers(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import p17_y_midplane_cases as cases

    auditor = cases.sandbox_policy(cases.AUDIT, [], [tmp_path / "review"])
    candidate = cases.sandbox_policy(cases.SCIENCE, [], [tmp_path / "produce"])
    for filename in (
        "p17_m2_scientific_independent.py",
        "p17_m2_source_acquisition_independent.py",
        "p17_m2_content_verified_independent.py",
        "p17_m2_input_export_independent.py",
    ):
        literal = f'(literal "{cases.SCRIPTS / filename}")'
        assert literal in auditor
        assert literal not in candidate
    assert f'(subpath "{cases.SCRIPTS}")' not in auditor
    assert "(deny default)" in auditor


def test_reference_role_only_receives_matched_control(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import p17_y_midplane_cases as cases

    control, matched = tmp_path / "controls.json", tmp_path / "matched.json"
    problem, ref = tmp_path / "problem.json", tmp_path / "row.json"
    cases.write(control, {"paths": {"reference": str(matched), "h": str(tmp_path / "h.json")}})
    launch = {}

    def intercept(directory, argv, deadline, **kwargs):
        launch.update(argv=argv, **kwargs)
        return 0, {"status": "recorded"}

    monkeypatch.setattr(cases, "invoke", intercept)
    revision = "b" * 40
    cases.reference_review(tmp_path / "audit", problem, ref, control, revision, lambda: 1000)
    assert launch["entry"] == cases.AUDIT
    assert launch["reads"] == [problem, ref, control, matched]
    assert launch["argv"] == [
        cases.AUDIT,
        "--problem",
        problem,
        "--reference",
        ref,
        "--controls",
        control,
        "--contract-sha256",
        cases.custody.CONTRACT_SHA,
        "--science-commit",
        revision,
        "--reference-only",
    ]
