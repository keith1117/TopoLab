"""The opt-in runtime must reproduce every frozen numerical function without editing E3."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import p17_e5_build as build  # noqa: E402


def test_both_numerical_variants_are_exact(tmp_path):
    left = build.stage(ROOT, tmp_path / "D", "D")
    right = build.stage(ROOT, tmp_path / "I", "I")
    assert left["identity"] == right["identity"] == build.FROZEN
    assert len(left["modules"]) == 48 and len(right["modules"]) == 49
    assert len(left["functions"]) == len(right["functions"]) == 9
    changed = [k for k in left["functions"] if left["functions"][k] != right["functions"][k]]
    assert changed == ["compute_first"]
    for key in ["D", "I"]:
        saved = tmp_path / key
        assert not (saved / "scripts/p17_q_replay.py").exists()
        assert not (saved / "scripts/p17_q_audit.py").exists()
        assert not (saved / "docs/planning/p17_y_midplane_exposed18_e3_contract.json").exists()
        assert "weight_loader" in (saved / "scripts/p17_exposed18_arm.py").read_text()
    with pytest.raises(FileExistsError):
        build.stage(ROOT, tmp_path / "I", "I")
    with pytest.raises(ValueError):
        build.stage(ROOT, tmp_path / "D2", "D2")


def test_overlays_are_locked_to_both_endpoints():
    spec = json.loads((ROOT / "native/p17/e5/overlay.json").read_bytes())
    name, patch = next(iter(spec["common"].items()))
    raw = (ROOT / name).read_bytes()
    assert hashlib.sha256(build.change(raw, patch)).hexdigest() == patch["sha256"]
    with pytest.raises(ValueError):
        build.change(raw + b"\n", patch)
    with pytest.raises(ValueError):
        build.change(raw, dict(patch, edits=[]))
    with pytest.raises(ValueError):
        build.change(raw, dict(patch, edits=[{"start": -1, "stop": 0, "lines": []}]))


def test_bound_selector_and_solver_bytes(tmp_path):
    saved = tmp_path / "I"
    build.stage(ROOT, saved, "I")
    core = json.loads((ROOT / "native/p17/e5/numerics.json").read_bytes())
    script = saved / "scripts/p17_y_midplane_science.py"
    script.write_bytes(script.read_bytes().replace(b"def compute_first(", b"def compute_first( "))
    with pytest.raises(ValueError):
        build.verify(saved, core, "I")
    with pytest.raises(ValueError):
        build.verify(saved, dict(core, seeds=[17]), "I")
