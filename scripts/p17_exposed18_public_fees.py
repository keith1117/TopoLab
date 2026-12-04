"""Integer-millisecond fee verification for the exposed-panel public release."""

import hashlib
import json
import struct
from collections.abc import Callable, Iterable


def _integer(value: int, name: str) -> int:
    if type(value) is not int or value < 0:
        raise ValueError(f"{name} must be a nonnegative integer")
    return value


def verify_stage_fee(
    start_ms: int,
    returned_ms: int,
    launches: int,
    launch_rate_ms: int,
    recorded_fee_ms: int,
    cap_ms: int,
) -> int:
    """Recompute a stage from the first operation to the complete caller return."""
    start = _integer(start_ms, "start_ms")
    end = _integer(returned_ms, "returned_ms")
    if end < start:
        raise ValueError("caller clock moved backwards")
    count = _integer(launches, "launches")
    rate = _integer(launch_rate_ms, "launch_rate_ms")
    fee = end - start + count * rate
    if fee != _integer(recorded_fee_ms, "recorded_fee_ms"):
        raise ValueError("stage ledger differs from recomputed integer milliseconds")
    if fee > _integer(cap_ms, "cap_ms"):
        raise ValueError("public stage exceeds its integer-millisecond cap")
    return fee


def verify_public_total(stage_fees_ms: Iterable[int], recorded_total_ms: int, cap_ms: int) -> int:
    """Account for the aggregate independently after each stage has passed its own cap."""
    fee = sum(_integer(value, "stage_fee_ms") for value in stage_fees_ms)
    if fee != _integer(recorded_total_ms, "recorded_total_ms"):
        raise ValueError("public total differs from the integer-millisecond stage sum")
    if fee > _integer(cap_ms, "public_cap_ms"):
        raise ValueError("public total exceeds its integer-millisecond cap")
    return fee


def _same_binary64(stored: float, expected: float, name: str) -> None:
    if type(stored) is not float or struct.pack(">d", stored) != struct.pack(">d", expected):
        raise ValueError(f"E2 binary64 mismatch in {name}")


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _pinned(read: Callable[[str], bytes], path: str, expected: str) -> dict:
    raw = read(path)
    _require(hashlib.sha256(raw).hexdigest() == expected, f"SHA-256 mismatch: {path}")
    return json.loads(raw)


# E2 terminal report db6f5953. 'read' must reopen the two separately identified
# physical copies. These pins authenticate their bytes independently of live E3.
_E2_LEDGER = "727193c8790d2d84f60745d839b795419416e85f9b14007d3cfb550767616cb3"
_E2_REG = "3f7ce3c4935f765f21c1effe674873f812867562bb654102c0416b1dfcd1e73e"
_E2_ORIGINALS = {
    "candidate": "e330f57c443db218a3da5a6638fd2118fe14d5ca1648bd2e326cad55c61b190a",
    "exact": "78149b2ec612f28fa98c7bf398c8f2b77015afd55048c5e97589a29b1dfebec5",
}


def _e2_launch_count(read, prefix, account, registration, outer):
    index = _pinned(read, prefix + "-index.json", account["index_sha256"])
    launches = {k for k in index if k.endswith("/dispatch.json")}
    roots = (
        "producer",
        "auditor",
        "output-overrun",
        "output-overrun/subject",
        "group-denied",
        "group-denied/subject",
        "group-denied/restricted",
    )
    expected = {name + "/dispatch.json" for name in roots}
    workers = registration["registered_dispatches"]["positive_row_workers"]
    expected.update(
        f"producer-output/rows/arms/{i:03}/dispatch.json" for i in range(1, workers + 1)
    )
    _require(launches == expected, "E2 native dispatch inventory differs")
    for path in sorted(launches):
        dispatch = _pinned(read, prefix + "/" + path, index[path]["sha256"])
        _require(
            isinstance(dispatch["argv"], list) and bool(dispatch["argv"]) and dispatch["start"] > 0,
            "incomplete native launch " + path,
        )
    # The outer exec_command is the caller launch; write_stdin records are polls.
    count = 1 + len(launches)
    _require(
        count
        == registration["max_native_dispatches"]
        == account["native_dispatches"]
        == outer["native_dispatches"],
        "E2 native launch count differs",
    )
    return count


def _e2_stage(read, stage, ledger, reg):
    prefix = "public-" + stage
    account_key = prefix + "-account.json"
    entry = ledger["actual_public_accounts"][stage]
    account = _pinned(read, account_key, entry["raw_account_sha256"])
    original = _pinned(read, prefix + "-original.json", _E2_ORIGINALS[stage])
    intent = json.loads(read(prefix + "-intent.json"))
    _require(
        original["stage"] == account["stage"] == intent["stage"] == stage
        and original["commit"] == account["commit"] == intent["commit"]
        and original["contract_sha256"] == account["contract_sha256"] == reg["contract_sha256"]
        and original["exit_code"] == account["original_exit"] == 0,
        "E2 stage identity or original exit differs",
    )
    start = _integer(intent["start"], "first caller clock")
    _require(start == original["start_ms"] == account["start_ms"], "E2 first caller clock differs")
    previous = start
    chain = original["chain"]
    _require(
        bool(chain)
        and chain[0]["method"] == "exec_command"
        and chain[0]["args"] == intent["request"],
        "E2 first caller operation differs",
    )
    for i, original_chunk in enumerate(chain, 1):
        chunk = json.loads(read(f"{prefix}-return-{i:03}.json"))
        _require(chunk == original_chunk, "E2 original caller return differs")
        request = _integer(chunk["t"], "request clock")
        received = _integer(chunk["last"], "receipt clock")
        _require(previous <= request <= received, "E2 caller clock sequence differs")
        previous = received
    _require(
        previous == original["return_ms"] == account["observed_return_ms"]
        and chain[-1]["result"]["exit_code"] == 0
        and chain[-1]["result"].get("session_id") is None,
        "E2 final caller return differs",
    )
    returned = json.loads(original["raw_combined_output"])
    per_stage = reg["per_stage"]
    count = _e2_launch_count(read, prefix, account, per_stage, returned)
    seconds_per_launch = _integer(per_stage["native_launch_surcharge_seconds"], "E2 frozen rate")
    cap_ms = 1000 * _integer(per_stage["budget_billed_seconds"], "E2 stage cap")
    ledger_fee = ledger["charged_ms"][f"public_{stage}_actual"]
    fee = verify_stage_fee(start, previous, count, seconds_per_launch * 1000, ledger_fee, cap_ms)
    wall_ms = previous - start
    _require(
        entry["fee_ms"] == fee
        and entry["wall_ms"] == wall_ms
        and entry["native_launches"] == count,
        "E2 closed stage entry differs",
    )

    # E2 wrote these fields using two separate binary64 operations in seconds.
    # Reproduce their bits solely to authenticate that historical representation.
    wall_seconds = wall_ms / 1000
    legacy = wall_seconds + seconds_per_launch * count
    _same_binary64(original["elapsed_seconds"], wall_seconds, "elapsed_seconds")
    _same_binary64(account["gross_wall_seconds"], wall_seconds, "gross_wall_seconds")
    _same_binary64(account["actual_charge_seconds"], legacy, "actual_charge_seconds")
    _same_binary64(entry["operator_json_value"], legacy, "operator_json_value")
    _require(entry["operator_binary64_hex"] == legacy.hex(), "E2 binary64 hex differs")
    return {
        "wall_ms": wall_ms,
        "native_launches": count,
        "launch_rate_ms": 1000 * seconds_per_launch,
        "fee_ms": fee,
        "cap_ms": cap_ms,
        "original_exit": original["exit_code"],
        "operator_binary64_hex": legacy.hex(),
        "raw_account_sha256": entry["raw_account_sha256"],
        "original_sha256": _E2_ORIGINALS[stage],
    }


def verify_e2_fees(read: Callable[[str], bytes]) -> dict:
    """Verify both closed E2 stages from byte-identical and physically separate archive reads."""
    ledger = _pinned(read, "formal-closed-ledger.json", _E2_LEDGER)
    reg = _pinned(read, "public-registration.json", _E2_REG)
    records = {stage: _e2_stage(read, stage, ledger, reg) for stage in _E2_ORIGINALS}
    cap_ms = sum(1000 * ledger["caps"][f"public_{stage}_actual"] for stage in records)
    total = verify_public_total(
        (record["fee_ms"] for record in records.values()), ledger["current_charge_ms"], cap_ms
    )
    return {
        "stages": records,
        "total_fee_ms": total,
        "public_cap_ms": cap_ms,
        "registration_sha256": _E2_REG,
        "closed_ledger_sha256": _E2_LEDGER,
    }


def fee_boundary_checks() -> dict:
    """Exercise the real fee comparisons before signing the E3 public receipt."""
    cap = 240_000
    records = {}
    for label, wall, claimed, expected in (
        ("e2_exact_integer", 49_831, 179_831, None),
        ("ledger_plus_one_ms", 49_831, 179_832, "ledger differs"),
        ("ledger_minus_one_ms", 49_831, 179_830, "ledger differs"),
        ("stage_at_cap", 110_000, 240_000, None),
        ("stage_above_cap", 110_001, 240_001, "exceeds"),
    ):
        try:
            fee = verify_stage_fee(1000, 1000 + wall, 13, 10_000, claimed, cap)
        except ValueError as error:
            if expected is None or expected not in str(error):
                raise
            records[label] = {"decision": "REJECT", "error": str(error), "recorded_ms": claimed}
        else:
            _require(expected is None, "fee checker accepted an invalid public fixture")
            records[label] = {"decision": "ACCEPT", "fee_ms": fee}
    records["public_total_at_cap_ms"] = verify_public_total([cap, cap], 480_000, 480_000)
    return records
