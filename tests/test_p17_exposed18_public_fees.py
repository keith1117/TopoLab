"""Public fees are accepted at the exact cap and independently reconstructed for both stages."""

import math
from pathlib import Path

import pytest


@pytest.fixture
def fees(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import p17_exposed18_public_fees as fees

    return fees


def test_e2_exact_fee_and_public_boundaries(fees):
    verdicts = fees.fee_boundary_checks()
    assert verdicts["e2_exact_integer"]["fee_ms"] == 179831
    assert verdicts["ledger_plus_one_ms"]["decision"] == "REJECT"
    assert verdicts["ledger_minus_one_ms"]["decision"] == "REJECT"
    assert verdicts["stage_at_cap"]["fee_ms"] == 240000
    assert verdicts["stage_above_cap"]["decision"] == "REJECT"
    assert verdicts["public_total_at_cap_ms"] == 480000


@pytest.mark.parametrize("index", range(6))
@pytest.mark.parametrize("value", [True, -1, 0.0, "0"])
def test_integer_fee_types(fees, index, value):
    args = [1000, 2000, 13, 10000, 131000, 240000]
    args[index] = value
    with pytest.raises(ValueError, match="nonnegative integer"):
        fees.verify_stage_fee(*args)


def test_stage_clock_and_total(fees):
    with pytest.raises(ValueError, match="backwards"):
        fees.verify_stage_fee(101, 100, 1, 10, 9, 240000)
    assert fees.verify_public_total([156398, 179831], 336229, 480000) == 336229
    with pytest.raises(ValueError, match="differs"):
        fees.verify_public_total([156398, 179831], 336228, 480000)
    with pytest.raises(ValueError, match="exceeds"):
        fees.verify_public_total([240000, 240000], 480000, 479999)


def test_historical_binary64_uses_recorded_operation_order(fees):
    historic = 49831 / 1000 + 13 * 10
    assert historic.hex() == "0x1.67a978d4fdf3cp+7"
    fees._same_binary64(179.83100000000002, historic, "exact fee")
    for other in (179831 / 1000, math.nextafter(historic, math.inf)):
        with pytest.raises(ValueError, match="binary64"):
            fees._same_binary64(other, historic, "exact fee")


def test_count_actual_registered_launches_with_distinct_process_models(fees):
    import hashlib
    import json

    def encode(value):
        return json.dumps(value).encode()

    def sha(data):
        return hashlib.sha256(data).hexdigest()

    prefix = "public-exact"
    roots = [
        "producer",
        "auditor",
        "output-overrun",
        "output-overrun/subject",
        "group-denied",
        "group-denied/subject",
        "group-denied/restricted",
        *(f"producer-output/rows/arms/{i:03}" for i in range(1, 6)),
    ]
    index = {}
    files = {}
    for i, root in enumerate(roots):
        dispatch = encode({"argv": ["fixture", root], "start": i + 1, "start_new_session": i < 7})
        member = root + "/dispatch.json"
        index[member] = {"sha256": sha(dispatch), "bytes": len(dispatch)}
        files[f"{prefix}/{member}"] = dispatch
    files[prefix + "-index.json"] = encode(index)
    reg = {"registered_dispatches": {"positive_row_workers": 5}, "max_native_dispatches": 13}
    account = {"index_sha256": sha(encode(index)), "native_dispatches": 13}
    outer = {"native_dispatches": 13}
    assert fees._e2_launch_count(files.__getitem__, prefix, account, reg, outer) == 13
    files[f"{prefix}/producer/dispatch.json"] = files[f"{prefix}/auditor/dispatch.json"]
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        fees._e2_launch_count(files.__getitem__, prefix, account, reg, outer)
