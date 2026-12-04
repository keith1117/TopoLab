"""The public controls reject a prefix-only overrun and a foreign signal return."""

from pathlib import Path

import pytest


@pytest.fixture
def scripts(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))


@pytest.mark.parametrize(
    "fault", [None, "exact_limit", "extra_unretained_byte", "wrong_hash", "first_only"]
)
def test_real_overrun_needs_original_counts_and_reconstructible_bytes(scripts, fault):
    import p17_exposed18_native as n
    import p17_exposed18_public_controls as controls
    import p17_exposed18_public_observer_audit as audit

    raw = controls.MARKER + b"q" * (n.OUTPUT_CAP - len(controls.MARKER))
    facts = {
        "retained": n.OUTPUT_CAP,
        "bytes": n.OUTPUT_CAP + 1,
        "retained_sha256": n.digest(raw),
        "sha256": n.digest(raw + b"q"),
    }
    first = {"reason": "stderr exceeded 4 MiB", "observed_bytes": {"stderr": facts["bytes"]}}
    if fault == "exact_limit":
        facts.update(bytes=n.OUTPUT_CAP, sha256=n.digest(raw))
        first["observed_bytes"]["stderr"] = n.OUTPUT_CAP
    if fault == "extra_unretained_byte":
        facts["bytes"] += 1
    if fault == "wrong_hash":
        facts["sha256"] = n.digest(raw + b"x")
    if fault == "first_only":
        facts["bytes"] = n.OUTPUT_CAP
    if fault:
        with pytest.raises(ValueError):
            audit.check_overrun(facts, first, raw)
    else:
        audit.check_overrun(facts, first, raw)


def test_restricted_control_uses_private_group_and_self_only_signal_policy(scripts):
    import p17_exposed18_public_controls as c

    p = Path("/fixture")
    denial = c.denial_argv(p / ".venv/bin/python", p / "role.sb", 1234)
    assert denial[:7] == [
        "/usr/bin/sandbox-exec",
        "-f",
        str(p / "role.sb"),
        str(p / ".venv/bin/python"),
        "-I",
        "-B",
        "-c",
    ]
    assert denial[-1] == "1234"
    source = c.denial_profile(p)
    assert b"(deny default)" in source
    assert source.count(b"(allow signal") == 1
    assert b"(allow signal (target self))" in source
    assert b"file-write" not in source
