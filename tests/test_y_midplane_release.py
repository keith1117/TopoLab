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


@pytest.mark.parametrize("replaced", ["public_review_sha256", "reference_review_sha256"])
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
        actor="/root/independent_a4",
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
        actor="/root/independent_a4",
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
                dispatched_public_children=3,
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
