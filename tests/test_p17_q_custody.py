"""Source binding tests using public, synthetic packets only."""

import hashlib
import json
import struct
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import p17_q_custody as custody  # noqa: E402


def sample():
    def digest(b):
        return hashlib.sha256(b).hexdigest()

    seed = 29
    case = SimpleNamespace(
        case_id="x", problem=SimpleNamespace(mesh=SimpleNamespace(element_counts=(12, 6, 3)))
    )
    raw = struct.pack("<216f", *([0.5] * 216))
    ident = dict(
        family="P",
        seed=seed,
        epoch=3,
        context_sha256="f" * 64,
        parameter_sha256="c" * 64,
        checkpoint_sha256="b" * 64,
    )
    packet = dict(
        schema=custody.SCHEMA,
        seed=seed,
        method="Y/29",
        case_id="x",
        role="candidate",
        problem_sha256=digest(b"test"),
        selected_weight_identity=ident,
        weight_loads=1,
        weight_sha256=ident["checkpoint_sha256"],
        parameter_sha256=ident["parameter_sha256"],
        initialization=dict(
            raw_density=[0.5] * 216, raw_shape=[1, 3, 6, 12], raw_sha256=digest(raw)
        ),
        fallback={"initialization": {"raw_density": [3]}},
        answer="hidden",
    )
    return case, packet, raw


def encode(obj):
    return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode()


def test_no_reference_or_posterior_is_transferred():
    case, p, raw = sample()
    value, ident = custody.extract(encode(p), case, 29, b"test", "b" * 64)
    assert value == raw and ident == p["selected_weight_identity"]
    assert b"hidden" not in value and "answer" not in ident


@pytest.mark.parametrize(
    "key,bad",
    [
        ("raw_density", [0.50000000000001] * 216),
        ("raw_density", [True] * 216),
        ("raw_density", [1.0] * 215),
        ("raw_sha256", "0" * 64),
        ("raw_shape", [1, 3, 12, 6]),
        ("raw_shape", [True, 3, 6, 12]),
    ],
)
def test_rejects_lossy_or_reoriented_fields(key, bad):
    case, p, _ = sample()
    p["initialization"][key] = bad
    with pytest.raises(ValueError):
        custody.extract(encode(p), case, 29, b"test", "b" * 64)


@pytest.mark.parametrize(
    "key,bad",
    [
        ("method", "Y/43"),
        ("case_id", "elsewhere"),
        ("seed", 17),
        ("weight_loads", 2),
        ("weight_sha256", "1" * 64),
        ("parameter_sha256", "9" * 64),
        ("problem_sha256", "3" * 64),
    ],
)
def test_wrong_source(key, bad):
    case, p, _ = sample()
    p[key] = bad
    with pytest.raises(ValueError):
        custody.extract(encode(p), case, 29, b"test", "b" * 64)


def test_both_seals_are_required(tmp_path):
    a, b = tmp_path / "first", tmp_path / "other"
    a.mkdir()
    b.mkdir()
    data = b"sample"
    entry = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    for path in (a, b):
        (path / "receipt").write_bytes(data)
    assert custody.both((a, b), "receipt", entry) == data
    (b / "receipt").write_bytes(b"tamper")
    with pytest.raises(ValueError):
        custody.both((a, b), "receipt", entry)
    with pytest.raises(ValueError):
        custody.both((a, a), "receipt", entry)
    with pytest.raises(ValueError):
        custody.both((a, b), "../first/receipt", entry)
