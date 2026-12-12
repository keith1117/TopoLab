"""All registrations and read rights are independent, one-use and bound to raw returns."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import p17_q_gate as gate  # noqa: E402


@pytest.mark.parametrize(
    "batch,amount,starts,records,seconds",
    [
        ("candidate", 300, 9, 12, 145),
        ("exact", 300, 9, 12, 145),
        ("preflight", 180, 5, 4, 78),
        ("producer", 2400, 56, 54, 1660),
        ("audit", 1080, 2, 54, 900),
    ],
)
def test_cost_envelope(batch, amount, starts, records, seconds):
    rule = gate.budget(batch)
    assert rule["cap_ms"] == amount * 1000
    assert rule["launches"] == starts
    assert rule["rows"] == records
    assert rule["deadline_s"] == seconds
    assert rule["return_ms"] + seconds * 1000 + starts * 10000 + records * 1000 == amount * 1000
    assert rule["return_ms"] >= 48000
    with pytest.raises(ValueError):
        gate.budget("formal-C")


@pytest.mark.parametrize(
    "bad",
    [
        "role",
        "scope",
        "numerical",
        "stage",
        "release",
        "whitelist",
        "commit",
        "producer",
        "count",
        "job",
        "activation",
        "extra",
    ],
)
def test_grant_binds_every_field(tmp_path, bad):
    grant = gate.grant_fields("producer", "a" * 40, "b" * 64, "c" * 64, "d" * 64, None)
    gate.n.put(tmp_path / "grant.json", grant | {bad: "other"})
    signed = gate.sha(tmp_path / "grant.json")
    with pytest.raises(ValueError):
        gate.claim(tmp_path, signed, "f" * 64, grant)
    assert not (tmp_path / "claimed.json").exists()


def test_no_second_claim(tmp_path):
    grant = gate.grant_fields("audit", "a" * 40, "b" * 64, "c" * 64, "d" * 64, "e" * 64)
    gate.n.put(tmp_path / "grant.json", grant)
    signed = gate.sha(tmp_path / "grant.json")
    with pytest.raises(ValueError):
        gate.claim(tmp_path, "0" * 64, "f" * 64, grant)
    gate.claim(tmp_path, signed, "f" * 64, grant)
    with pytest.raises((ValueError, FileExistsError)):
        gate.claim(tmp_path, signed, "f" * 64, grant)


def test_no_public_lease_or_audit_without_receipt():
    for bad in ["candidate", "audit", "preflight", "foreign"]:
        with pytest.raises(ValueError):
            gate.grant_fields(bad, "a" * 40, "b" * 64, "c" * 64, "d" * 64, None)
    with pytest.raises(ValueError):
        gate.grant_fields("producer", "a" * 40, "b" * 64, "c" * 64, "d" * 64, "e" * 64)


def test_closed_accounts_never_reopen(tmp_path):
    grant = gate.grant_fields("producer", "a" * 40, "b" * 64, "c" * 64, "d" * 64, None)
    gate.n.put(tmp_path / "grant.json", grant)
    gate.n.put(tmp_path / "closed.json", {})
    with pytest.raises(ValueError):
        gate.claim(tmp_path, gate.sha(tmp_path / "grant.json"), "f" * 64, grant)


def protected(tmp_path, broken=None):
    merge, head, freeze = ("1" * 40, "2" * 40, "3" * 64)
    checks = {}
    for event in ("pull_request", "push"):
        checks[event] = {
            key: {"id": 100 + j, "conclusion": "success"}
            for j, key in enumerate(
                ["quality", "frontend", "clean-linux-smoke", "i1-native-software"]
            )
        }
    if broken == "job":
        checks["push"]["frontend"]["conclusion"] = "cancelled"
    if broken == "missing":
        checks["pull_request"].pop("quality")
    if broken == "commit":
        merge = "9" * 40
    candidate = "candidate-01"
    release = dict(
        merge=merge,
        head=head,
        protected=True,
        tree_equal=broken != "different",
        pr=1,
        checks=checks,
        candidate=candidate,
        revisions=dict(pull_request=head, push=merge),
    )
    for job in [candidate, "exact-01", "preflight-01"]:
        folder = tmp_path / "receipts" / job
        folder.mkdir(parents=True)
        gate.n.put(folder / "inventory.json", {})
        gate.n.put(
            folder / "settled.json",
            dict(
                job=job,
                count=2 if job == "preflight-01" else 6,
                complete=job != broken,
                code="4" * 64,
                commit=head if job == candidate else merge,
                freeze=freeze,
                inventory=gate.sha(folder / "inventory.json"),
            ),
        )
        if job == candidate:
            release["candidate_return"] = gate.sha(folder / "settled.json")
    target = tmp_path / "releases/exact-01.json"
    target.parent.mkdir()
    gate.n.put(target, release)
    return dict(release=gate.sha(target), commit="1" * 40, tag="exact-01", code="4" * 64), freeze


def test_all_preconditions_survive_release(tmp_path):
    seal, token = protected(tmp_path)
    for k, n in [("candidate", 0), ("exact", 1), ("preflight", 2), ("producer", 3), ("audit", 3)]:
        assert len(gate.prior_receipts(tmp_path, k, seal, token)) == n


@pytest.mark.parametrize(
    "issue", ["job", "missing", "commit", "different", "candidate-01", "exact-01", "preflight-01"]
)
def test_failed_release_or_prior_preflight(tmp_path, issue):
    seal, token = protected(tmp_path, issue)
    with pytest.raises(ValueError):
        gate.prior_receipts(tmp_path, "producer", seal, token)
