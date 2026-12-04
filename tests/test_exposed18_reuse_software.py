"""Source binding and public-behavior regression checks with a tiny synthetic Git tree."""

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import p17_exposed18_reuse_software as software  # noqa: E402


def test_recursive_tree_matches_git_with_file_directory_collation(tmp_path):
    subprocess.run(["git", "init", "-q", tmp_path], check=True)
    for name in ("normal.txt", "proj.txt", "proj/a", "proj/a.deep/b", "中文.txt"):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(name)
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    tree = subprocess.check_output(["git", "write-tree"], cwd=tmp_path, text=True).strip()
    listing = {}
    for row in subprocess.check_output(["git", "ls-tree", "-rz", tree], cwd=tmp_path).split(b"\0"):
        if row:
            desc, name = row.split(b"\t")
            mode, _, blob = desc.decode().split()
            listing[name.decode()] = (mode, blob)
    assert software.tree_id(listing) == tree
    listing["normal.txt"] = ("100644", "0" * 40)
    assert software.tree_id(listing) != tree


def test_public_rate_or_lane_dependency_change_invalidates_reuse():
    path = "scripts/p17_exposed18_receipts.py"
    listing = {path: ["100644", "0" * 40]}
    fixed = b'CONTRACT_SHA="e2"\ndef public_registration():\n    return 240\n'
    signature = software.source_signature(listing, lambda _: fixed)
    formal = fixed + b'\ndef frozen():\n    return "new formal attempt"\n'
    assert software.source_signature(listing, lambda _: formal) == signature
    assert software.source_signature(listing, lambda _: fixed.replace(b"240", b"241")) != signature
    assert software.source_signature(listing, lambda _: fixed.replace(b"e2", b"x")) != signature


@pytest.mark.parametrize("name", ("/tmp/other", "../other", "scripts/../other", "x//file"))
def test_malformed_tree_paths_do_not_resolve_to_existing_source(name):
    with pytest.raises(ValueError, match="invalid Git manifest path"):
        software.tree_id({name: ["100644", "2" * 40]})


def test_verifier_timer_accounts_for_approval_and_final_delivery():
    from p17_exposed18_fee_release import remaining_work_ms

    first = 1_000_000
    assert remaining_work_ms(first, first) == 229_000
    assert remaining_work_ms(first, first + 228_999) == 1
    for time_ms in (first + 229_000, first + 230_000):
        with pytest.raises(TimeoutError, match="caller wall exhausted"):
            remaining_work_ms(first, time_ms)
    with pytest.raises(ValueError, match="invalid first"):
        remaining_work_ms(first, first - 1)
