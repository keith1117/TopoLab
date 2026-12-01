"""Public regression for the issued-file readback before a weight transfer."""

import base64
import hashlib
import subprocess
from pathlib import Path

import pytest


@pytest.fixture
def issued_proposal(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import p17_y_midplane_inputs as custody

    checkout = tmp_path.resolve()
    path = checkout / custody.ISSUER_PROPOSAL
    path.parent.mkdir(parents=True)
    raw = b'{"public":"issuance"}\n'
    path.write_bytes(raw)
    git = ["git", "-C", str(checkout)]
    subprocess.run([*git, "init", "--quiet"], check=True)
    subprocess.run([*git, "add", "--", custody.ISSUER_PROPOSAL], check=True)
    subprocess.run(
        [
            *git,
            "-c",
            "user.name=Public",
            "-c",
            "user.email=fixture@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "--quiet",
            "-m",
            "public issuer fixture",
        ],
        check=True,
    )
    commit = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
    digest = hashlib.sha256(raw).hexdigest()
    plan = {"runtime": {"cwd": str(checkout)}, "source_tree": {custody.ISSUER_PROPOSAL: digest}}
    return custody, checkout, path, raw, commit, plan, digest


def test_proposal_readback_binds_actual_bytes_and_git_blob(issued_proposal):
    custody, checkout, path, raw, commit, plan, digest = issued_proposal
    proof = custody.read_issuer_proposal(checkout, commit, plan, digest)
    assert proof["proposal_bytes"] == len(raw)
    assert base64.b64decode(proof["proposal_base64"], validate=True) == raw
    assert proof["issuer_commit"] == commit
    assert proof["proposal_sha256"] == digest
    assert proof["proposal_path"] == str(path)
    assert proof["physical"]["st_ino"] == path.stat().st_ino


@pytest.mark.parametrize("failure", ["missing", "changed", "wrong-commit", "wrong-binding"])
def test_proposal_refuses_an_unusable_issuer_before_transfer(issued_proposal, failure):
    custody, checkout, path, raw, commit, plan, digest = issued_proposal
    if failure == "missing":
        path.unlink()
        with pytest.raises(FileNotFoundError) as exc:
            custody.read_issuer_proposal(checkout, commit, plan, digest)
        assert exc.value.filename == str(path)
        return
    if failure == "changed":
        path.write_bytes(raw.replace(b"issuance", b"ISSUANCE"))
    elif failure == "wrong-commit":
        commit = "0" * 40
    else:
        digest = "0" * 64
    with pytest.raises(ValueError, match="B1 (issuer|proposal)"):
        custody.read_issuer_proposal(checkout, commit, plan, digest)
