"""Check the replay boundary using artificial binary32 words, without a solve."""

import hashlib
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import p17_q_replay as replay  # noqa: E402


def material():
    raw = np.linspace(0.0, 1.0, 216, dtype="<f4").tobytes()
    case = SimpleNamespace(problem=SimpleNamespace(mesh=SimpleNamespace(element_counts=(12, 6, 3))))
    binding = dict(
        seed=17,
        raw_sha256=hashlib.sha256(raw).hexdigest(),
        shape=[1, 3, 6, 12],
        problem_sha256=hashlib.sha256(b"physical").hexdigest(),
    )
    return raw, case, binding


def test_original_precision_and_order():
    raw, case, binding = material()
    data = replay.field(case, 17, b"physical", raw, binding)
    assert data.shape == (1, 3, 6, 12)
    assert data.tobytes() == raw and data.dtype.str == "<f4"
    assert not data.flags.writeable


@pytest.mark.parametrize(
    "diff",
    [
        dict(shape=[1, 6, 3, 12]),
        dict(seed=29),
        dict(seed=17.0),
        dict(raw_sha256="0" * 64),
        dict(reference=1.0),
        dict(initial=[]),
        dict(weight="checkpoint"),
        dict(terminal=1),
        dict(problem_sha256="1" * 64),
    ],
)
def test_only_current_seed_and_field(diff):
    raw, case, binding = material()
    with pytest.raises(ValueError):
        replay.field(case, 17, b"physical", raw, binding | diff)


@pytest.mark.parametrize("bad", [np.nan, np.inf, -0.01, 1.1])
def test_digest_never_certifies_bad_values(bad):
    raw, case, binding = material()
    invalid = np.float32(bad).tobytes() + raw[4:]
    binding["raw_sha256"] = hashlib.sha256(invalid).hexdigest()
    with pytest.raises(ValueError):
        replay.field(case, 17, b"physical", invalid, binding)


def test_one_prediction_without_a_checkpoint():
    raw, case, binding = material()
    state = replay.field(case, 17, b"physical", raw, binding)
    route = replay.ArchivedPrediction(case, state)

    def unavailable(*args, **kwargs):
        raise AssertionError("deployment loader or network called")

    with pytest.raises(ValueError):
        route("predict", unavailable, case, None)
    lease = route("weights", unavailable)
    assert route("predict", unavailable, case, lease) is state
    with pytest.raises(ValueError):
        route("weights", unavailable)
    with pytest.raises(ValueError):
        route("predict", unavailable, case, lease)
    with pytest.raises(ValueError):
        route("other", unavailable)
