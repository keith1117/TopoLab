"""Exercise the custody release gate without any scientific payload or case."""

import os
import subprocess
from pathlib import Path

import pytest


@pytest.fixture
def custody(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import p17_y_midplane_inputs as custody

    return custody


def ci(stage, commit, head):
    return {
        "pr": 42,
        "workflow": "ci.yml",
        "event": "pull_request" if stage == "pr" else "push",
        "PRs": [42],
        "pr_head": head,
        "commit": commit,
        "branch": "topic" if stage == "pr" else "main",
        "jobs": [
            dict(name=n, head_sha=commit, status="completed", conclusion="success")
            for n in ("quality", "frontend", "i1-native-software", "clean-linux-smoke")
        ],
    }


def test_both_four_checks_bind_the_pr_head_and_exact_merge(custody):
    pr = ci("pr", "topic-sha", "topic-sha")
    main = ci("main", "merge-sha", "topic-sha")
    custody.verify_ci(pr, main, "merge-sha")
    other = ci("main", "merge-sha", "wrong-topic")
    with pytest.raises(ValueError, match="not bound to this merge"):
        custody.verify_ci(pr, other, "merge-sha")
    main["jobs"][1]["head_sha"] = "stale"
    with pytest.raises(ValueError, match="successful CI job"):
        custody.verify_ci(pr, main, "merge-sha")


def test_previous_public_signature_cannot_admit_another_contract(custody):
    with pytest.raises(ValueError, match="review missing from this merge"):
        custody.verify_public(
            {"status": "PASS_PUBLIC_APPLICABILITY", "contract_sha256": "previous"}, {}, "new"
        )


def test_empty_stdout_stderr_still_need_two_matching_physical_files(custody, tmp_path):
    root = tmp_path / "evidence"
    backup = tmp_path / "evidence-backup"
    root.mkdir()
    backup.mkdir()
    target = root / "negative.stdout"
    target.write_bytes(b"")
    digest = custody.sha(b"")
    (backup / target.name).write_bytes(b"")
    assert custody.paired_bytes(root, target.name, digest) == b""
    (backup / target.name).unlink()
    os.link(target, backup / target.name)
    with pytest.raises(ValueError, match="invalid control"):
        custody.paired_bytes(root, target.name, digest)


@pytest.mark.parametrize(
    "replaced",
    [
        "public_review_sha256",
        "reference_review_sha256",
        "band_review_sha256",
        "history_review_sha256",
        "history_fee_sha256",
    ],
)
def test_exact_merge_refuses_incompletely_bound_public_review(custody, monkeypatch, replaced):
    def fake_control_pair(root, name, expected):
        if name == "contract.json":
            return dict(id=root.name, owner_approved=True, B1_version=custody.VERSION)
        gate = dict(
            status="PASS_EXACT_MERGE_REAL_ENTRY",
            merged_commit="merge",
            entry_sha256="entry",
            contract_sha256=custody.CONTRACT_SHA,
            independent_signoff_sha256="signoff",
            public_review_sha256="release-public",
            custody_review_sha256="custody",
            reference_review_sha256="reference",
            band_review_sha256="boundary",
            history_review_sha256="history",
            history_fee_sha256="history-fee",
            history_verifier_sha256="verifier",
            pr_checks_sha256="pr",
            main_checks_sha256="main",
        )
        if name == "exact-merge-signoff.json":
            gate[replaced] = "signed-another-public-review"
        return gate

    monkeypatch.setattr(custody, "control_pair", fake_control_pair)
    monkeypatch.setattr(custody, "sha", lambda raw: "entry")
    monkeypatch.setattr(subprocess, "run", lambda *args, **kw: None)
    monkeypatch.setattr(
        subprocess, "check_output", lambda cmd, **kw: "merge" if cmd[1] == "rev-parse" else b""
    )
    with pytest.raises(ValueError, match="independent exact-merge signature differs"):
        custody.verify_release("release", "entry")


def test_missing_input_must_be_the_registered_history_file(custody, monkeypatch):
    checkout = custody.REPO
    oid, current = "issuer", "merge"

    def native_return(root, name, expected):
        positive = "positive" in name
        return dict(
            argv=custody.preflight_command(name.split("/")[-1].split(".")[0]),
            cwd=str(checkout),
            exit=0 if positive else 1,
            wait_status=0 if positive else 256,
            end=2,
            start=1,
            peak_rss_bytes=1234,
            native_wait4_rss_bytes=1234,
            interruption=None,
            stdout_sha256="stdout",
            stderr_sha256="stderr",
        )

    def streams(root, name, expected):
        if name.endswith("missing.stderr"):
            return b"FileNotFoundError: [Errno 2] unrelated working directory"
        return b""

    monkeypatch.setattr(custody, "control_pair", native_return)
    monkeypatch.setattr(custody, "paired_bytes", streams)
    review = dict(
        status="PASS_CUSTODY_PREFLIGHT",
        merged_commit=current,
        contract_sha256=custody.CONTRACT_SHA,
        entry_sha256="entry",
        issuer_commit=oid,
        plan_sha256="plan",
        version_id=custody.VERSION,
        source_members_read=0,
        case_dispatches=0,
        proposal_sha256=custody.ISSUER_PROPOSAL_SHA,
        weight_deliveries=0,
        lease_state="NONE",
        raw_exits_sha256=dict.fromkeys((*custody.NEGATIVES, "positive"), "raw"),
    )
    with pytest.raises(ValueError, match="different failure"):
        custody.verify_custody(
            review, {"issuance_commit": oid, "issuance_plan": "plan"}, current, "entry"
        )


def test_a2_readback_alone_cannot_issue_a_custody_permission(custody):
    with pytest.raises(ValueError, match="historical issuer capability required"):
        custody.custody_permission(None, {"status": "PASS_B1_CUSTODY_READBACK"}, {})


def test_all_three_control_paths_are_disjoint_from_live_issuer(custody):
    import scientific_b1_history as history

    for label in custody.NEGATIVES:
        root = custody.CONTROL_ROOT / label
        assert root.parent == custody.CONTROL_ROOT
        assert not root.is_relative_to(history.HISTORY)
        assert custody.preflight_command(label)[-2:] == ["--public-replay-control", label]
        assert custody.expected_refusal(label) != custody.expected_refusal(
            "wrong-digest" if label == "missing" else "missing"
        )
    assert custody.preflight_command("positive")[-1] == "preflight"


def test_reference_signoff_requires_current_contract_and_exact_commit(custody):
    review = dict(
        status="PASS_PUBLIC_REFERENCE_PATH_INDEPENDENT",
        actor="/root/auditor_a3",
        contract_sha256=custody.CONTRACT_SHA,
        merged_commit="current",
        originals=dict.fromkeys(("produce-reference", "positive", "drift")),
    )
    for key in ("contract_sha256", "merged_commit", "actor"):
        with pytest.raises(ValueError, match="review missing from this merge"):
            custody.verify_reference_gate({**review, key: "stale"}, "current")
    with pytest.raises(ValueError, match="review missing from this merge"):
        custody.verify_reference_gate({**review, "originals": {"positive": {}}}, "current")


def test_reference_review_requires_a_measured_drift_refusal(custody, monkeypatch):
    review = dict(
        status="PASS_PUBLIC_REFERENCE_PATH_INDEPENDENT",
        actor="/root/auditor_a3",
        contract_sha256=custody.CONTRACT_SHA,
        merged_commit="merge",
        originals={key: key for key in ("produce-reference", "positive", "drift")},
        wrapper_exit_sha256="wrapper-exit",
        wrapper_stdout_sha256="wrapper-stdout",
    )
    old = {"positive": 3.0, "drift": 3.0 * 1.00001}
    terminal = dict(quality_passed=True, audit_fem=1, compliance=3.0, volume_error=0.0)
    called = []
    decisions = {}
    statuses = {"positive": "PASS_INDEPENDENT_REFERENCE", "drift": "INDETERMINATE_REFERENCE_DRIFT"}

    def original(label, directory, entry, args, reads, writes, code):
        called.append((label, code))
        if label == "produce-reference":
            return dict(role="reference", outcome="TERMINAL_FOR_INDEPENDENT_REVIEW", row_sha256="r")
        decisions[label] = dict(
            status=statuses[label],
            contract_sha256=custody.CONTRACT_SHA,
            science_commit="merge",
            case_id="public",
            problem_sha256="p",
            controls_sha256=label,
            reference_sha256="r",
            terminal=terminal,
            R5_reference=old[label],
            relative_drift=abs(3.0 - old[label]) / old[label],
        )
        return decisions[label]

    def paired(root, path, digest):
        if path == "public-repair/reference-path.exit.json":
            return dict(exit=0, wait_status=0, interruption=None, stdout_sha256="wrapper-stdout")
        if path == "public-repair/reference-path.stdout":
            return dict(
                status="PASS_PUBLIC_REFERENCE_PATH",
                contract_sha256=custody.CONTRACT_SHA,
                science_commit="merge",
                case_id="public",
                dispatched_public_children=4,
                decisions=decisions,
            )
        label = path.parent.name
        if path.name == "controls.json":
            return dict(
                case_id="public",
                sha256={"reference": label},
                paths={"reference": str(root / path.parent / "reference-control.json")},
            )
        return dict(case_id="public", terminal_compliance=old[label])

    monkeypatch.setattr(custody, "public_reference_original", original)
    monkeypatch.setattr(custody, "control_pair", paired)
    monkeypatch.setattr(custody, "paired_bytes", lambda *args: b"public")
    custody.verify_reference_gate(review, "merge")
    assert called == [("produce-reference", 0), ("positive", 0), ("drift", 1)]
    statuses["drift"] = "INDETERMINATE"
    with pytest.raises(ValueError, match="measured drift differs"):
        custody.verify_reference_gate(review, "merge")
    statuses["drift"] = "INDETERMINATE_REFERENCE_DRIFT"
    old["drift"] = old["positive"]
    with pytest.raises(ValueError, match="measured drift differs"):
        custody.verify_reference_gate(review, "merge")


def test_public_band_originals_must_include_adjacent_values(custody, monkeypatch):
    import p17_y_midplane_science_audit as auditor

    head = "a" * 40
    row = auditor.public_quality_boundaries(custody.CONTRACT_SHA, head)
    report = dict(
        status="PASS_EXACT_QUALITY_BOUNDARIES",
        actor="/root/auditor_a3",
        merged_commit=head,
        contract_sha256=custody.CONTRACT_SHA,
        original={},
        wrapper_exit_sha256="exit",
        wrapper_stdout_sha256="stdout",
    )
    dispatch = []

    def fourth(original, directory, entry, args, reads, writes, code):
        dispatch.append((directory, entry, args, reads, writes, code))
        return row

    def pair(root, name, _):
        if name.endswith(".exit.json"):
            return dict(stdout_sha256="stdout", exit=0, wait_status=0, interruption=None)
        return dict(
            status="PASS_PUBLIC_REFERENCE_PATH",
            contract_sha256=custody.CONTRACT_SHA,
            science_commit=head,
            quality_boundaries=row,
            dispatched_public_children=4,
        )

    monkeypatch.setattr(custody, "public_reference_original", fourth)
    monkeypatch.setattr(custody, "control_pair", pair)
    custody.verify_band_gate(report, head)
    assert dispatch[-1][3:] == ([], [], 0)
    row["decisions"][4]["ratio"] = 1.0025
    with pytest.raises(ValueError, match="above_engineering"):
        custody.verify_band_gate(report, head)


def test_first_case_rechecks_archived_ratio_and_meter(custody, monkeypatch):
    head, a4 = "new", "old"
    old_sha = custody.sha(
        (custody.REPO / "docs/planning/p17_y_midplane_reference_retry_contract.json").read_bytes()
    )
    contract = dict(
        previous_id="old-a4",
        previous_repair_commit=a4,
        previous_ledger_sha256="ledger",
        previous_archive_sha256="index",
        previous_terminal_review_sha256="terminal",
        historical_first={"accepted_source": "A4_HISTORICAL_REVIEW"},
    )
    release = dict(
        status="PASS_EXACT_MERGE_REAL_ENTRY",
        merged_commit=head,
        contract_sha256=custody.CONTRACT_SHA,
        independent_signoff_sha256="exact",
        history_fee_sha256="fee",
        history_verifier_sha256="verifier",
        history_review_sha256="history",
    )
    case = dict(
        case_id=custody.CASES[0][0],
        ordinal=1,
        ratio=1.002,
        fallback=False,
        independent_stdout_sha256="old-stdout",
        independent_exit_sha256="old-exit",
    )
    review = dict(
        status="PASS_HISTORICAL_PAIR_REVIEW",
        actor="/root/auditor_a3",
        merged_commit=head,
        contract_sha256=custody.CONTRACT_SHA,
        prior_contract_sha256=old_sha,
        prior_science_commit=a4,
        archive_index_sha256="index",
        terminal_review_sha256="terminal",
        case_id=case["case_id"],
        ordinal=1,
        decision=dict(
            case,
            status="PASS_INDEPENDENT_CASE",
            quality_band="ENGINEERING_BAND",
            evidence_source="A4_HISTORICAL_REVIEW",
        ),
    )
    fee = dict(
        name="history-review",
        account="independent",
        flat_dispatch_fee=10,
        row_fee=1,
        previous_charged_seconds=0,
        start=1,
        end=3,
        controller_peak_rss=1000,
        verifier_sha256_before="verifier",
        verifier_sha256_after="verifier",
        exact_command_freeze_sha256="freeze",
        raw_return_sha256="raw-exit",
        raw_exit=0,
        contract_sha256=custody.CONTRACT_SHA,
        wall_seconds=2,
        charged_seconds=13,
    )
    raw = dict(
        exit=0,
        wait_status=0,
        interruption=None,
        start=1.1,
        end=2.9,
        cwd=str(custody.REPO),
        argv=[
            str(custody.REPO / ".venv/bin/python"),
            "-I",
            "-B",
            "/private/tmp/topolab-y-band-admin-a5/audit/independent_history.py",
            head,
        ],
        stdout_sha256="history",
        stderr_sha256="empty",
        native_wait4_rss_bytes=1000,
        peak_rss_bytes=1000,
    )
    index = {
        "contract.json": {"sha256": old_sha},
        "cases/case-1/review-candidate/stdout.json": {"sha256": "old-stdout"},
        "cases/case-1/review-candidate/exit.json": {"sha256": "old-exit"},
    }
    ledger = dict(
        id="old-a4",
        status="CLOSED",
        merged_commit=a4,
        index_sha256="index",
        terminal_review_sha256="terminal",
        archived_cases=[dict(case, status="REJECT_FIRST_ATTEMPT_QUALITY")],
    )
    originals = {
        "contract.json": contract,
        "release.json": release,
        "exact-merge-signoff.json": release,
        "history-review.json": review,
        "exact-command-freeze.json": {
            "contract_sha256": custody.CONTRACT_SHA,
            "merged_commit": head,
            "control_scripts": {"audit/independent_history.py": "verifier"},
        },
        "independent-budget/history-review.return.json": fee,
        "history-preflight/history-review.exit.json": raw,
        "history-preflight/history-review.stdout": review,
        "final-ledger.json": ledger,
        "archive-index.json": {"files": index},
    }
    monkeypatch.setattr(custody, "control_pair", lambda root, name, sha: originals[name])
    monkeypatch.setattr(custody, "paired_bytes", lambda *args: b"")
    assert custody.first_case_history("release", head)["historical_review_sha256"] == "history"
    review["decision"]["ratio"] = 1.0
    with pytest.raises(ValueError, match="archived first-attempt"):
        custody.first_case_history("release", head)
    fee["charged_seconds"] = 3
    with pytest.raises(ValueError, match="independent charge"):
        custody.first_case_history("release", head)
    fee["charged_seconds"] = 13
    fee["verifier_sha256_after"] = "swapped verifier"
    with pytest.raises(ValueError, match="historical reviewer source"):
        custody.first_case_history("release", head)
    fee["verifier_sha256_after"] = "verifier"
    review.update(status="REQUIRE_FRESH_PAIR", reason="prefer a new observation", decision=None)
    with pytest.raises(ValueError, match="already contains a verified decision"):
        custody.first_case_history("release", head)
    ledger["archived_cases"] = []
    with pytest.raises(ValueError, match="typed historical ineligibility"):
        custody.first_case_history("release", head)
    review["ineligibility"] = {"kind": "INCOMPLETE_ARCHIVED_CASE", "missing_paths": []}
    with pytest.raises(ValueError, match="does not substantiate"):
        custody.first_case_history("release", head)


def test_fresh_pair_needs_exact_evidence_of_a_different_frozen_problem(custody, monkeypatch):
    case = {"fixture": 1}
    monkeypatch.setattr(custody, "case_problem", lambda n: case)
    frozen = custody.sha(b'{"fixture": 1}\n')
    stored = custody.sha(b'{"fixture": 2}\n')
    ledger = {"archived_cases": []}
    index = {"cases/case-1/problem.json": {"sha256": stored}}
    reason = {
        "kind": "DIFFERENT_ARCHIVED_PROBLEM",
        "archived_problem_sha256": stored,
        "required_problem_sha256": frozen,
    }
    custody.verify_historical_ineligibility(reason, ledger, index)
    index["cases/case-1/problem.json"]["sha256"] = frozen
    with pytest.raises(ValueError, match="archived problem matches"):
        custody.verify_historical_ineligibility(reason, ledger, index)
