"""Protect the evidence envelope and complete directory enumeration across closure."""

import json
import os
from pathlib import Path

import pytest


@pytest.fixture
def archive(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import p17_exposed18_archive

    return p17_exposed18_archive


def test_archive_reopens_distinct_files_and_inventories(archive, tmp_path):
    source, left, right = (tmp_path.resolve() / p for p in ("run", "primary", "backup"))
    source.mkdir()
    (source / "rows").mkdir()
    (source / "rows/example").write_bytes(b"one public receipt\n")
    index = archive.copy_tree(source, left, right)
    assert set(index) == {"rows/example"}
    assert len({(p / "rows/example").stat().st_ino for p in (source, left, right)}) == 3
    assert index["rows/example"]["bytes"] == 19


def test_unreadable_subtree_cannot_sign_partial_archive(archive, tmp_path, monkeypatch):
    def broken_walk(root, *, followlinks, onerror):
        assert not followlinks
        yield root, [], ["receipt"]
        onerror(PermissionError("unreadable registered subdirectory"))

    source, left, right = (tmp_path.resolve() / p for p in ("source", "primary", "backup"))
    source.mkdir()
    (source / "receipt").write_bytes(b"partial")
    monkeypatch.setattr(os, "walk", broken_walk)
    with pytest.raises(PermissionError, match="unreadable"):
        archive.copy_tree(source, left, right)


def test_stop_uses_original_return_before_later_handler(archive, tmp_path):
    import p17_exposed18_closeout as closeout

    folder = tmp_path.resolve() / "journal/scientific-producer-reserve"
    folder.mkdir(parents=True)
    proof = closeout.proof
    c = {"e3": {"producer_caller": "/root", "independent_caller": "/independent"}}
    commit = "1" * 40
    binding = dict(
        role=proof.P,
        action="reserve",
        contract_sha256=proof.FORMAL_CONTRACT_SHA,
        commit=commit,
        author="/root",
    )
    cmd = proof.request_cmd(proof.P, "reserve")
    args = dict(cmd=cmd, workdir=str(proof.ROOT), sandbox_permissions="require_escalated")
    (folder / "start.json").write_text(
        json.dumps(dict(binding, cmd=cmd, cwd=str(proof.ROOT), first_ms=1))
    )
    (folder / "0000-intent.json").write_text(
        json.dumps(dict(tool="exec_command", arguments=args, ms=2))
    )
    (folder / "0000-returned.json").write_text(
        json.dumps(
            {
                "tool": "exec_command",
                "arguments": args,
                "result": {"exit_code": 1, "output": "first error"},
                "requested_ms": 3,
                "returned_ms": 100,
            }
        )
    )
    (folder / "exception.json").write_text(
        json.dumps(
            dict(
                binding, error="secondary close handler", observed_ms=125, error_kind="CALLER_STOP"
            )
        )
    )
    assert closeout.first_platform_stop(tmp_path.resolve(), c, commit) == (
        100,
        "journal/scientific-producer-reserve/0000-returned.json",
        1,
    )


def test_closeout_resumes_one_valid_copy_and_preserves_conflicts(archive, tmp_path):
    root = tmp_path.resolve()
    attempt = "p17-y-midplane-exposed18-20261204-e3"
    source = root / "topolab-exposed18-output-e3"
    first = root / attempt
    second = root / (attempt + "-backup")
    for directory in (source, first, second):
        directory.mkdir()
    (source / "output").write_bytes(b"finished")
    (first / "run").mkdir()
    (first / "run/output").write_bytes(b"finished")
    initial = archive.archive_run(source, first, second, attempt)
    assert (second / "run/output").read_bytes() == b"finished"
    assert initial["archive_tree"] == "run"
    assert (
        archive.archive_run(source, first, second, attempt)["index_sha256"]
        == initial["index_sha256"]
    )
    (first / "run/output").write_bytes(b"interrupted")
    recovered = archive.archive_run(source, first, second, attempt)
    assert recovered["archive_tree"] == "run-verified-recovery"
    for directory in (first, second):
        assert (directory / "run-verified-recovery/output").read_bytes() == b"finished"
        assert (directory / "run-fragments/observed-primary/output").read_bytes() == b"interrupted"
        assert (directory / "run-fragments/observed-backup/output").read_bytes() == b"finished"
    assert (first / "run/output").read_bytes() == b"interrupted"
