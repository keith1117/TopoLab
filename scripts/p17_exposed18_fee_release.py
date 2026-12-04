"""E3 independent public release through the reconstructed E2 original evidence."""

import json
import resource
import shlex
import signal
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from p17_exposed18_native import THREADS, digest, packet, require  # noqa: E402
from p17_exposed18_public_fees import fee_boundary_checks, verify_e2_fees  # noqa: E402
from p17_exposed18_reuse_controls import Paired, replay_controls  # noqa: E402
from p17_exposed18_reuse_software import current_commit, runtime, verify_checkout  # noqa: E402
from p17_y_midplane_inputs import verify_ci  # noqa: E402

ATTEMPT = "p17-y-midplane-exposed18-20261204-e3"
CONTRACT = "f46fc0113f4c6857d991599872569f57fff6e5b69f56f2d89d044fbdefb6c36b"
REGISTRATION = "e88c08d69e2d0dd9a2e2b6df5458f8230426a24cf0f2386ed91e7640e0a4da8a"
AUTHOR = "/root/e3_independent"
DATA = Path("/Users/keith1117/Documents/TopoLab-data")


# The receiver measures through final delivery. Leave one second of its registered
# 230 s wall for the tool to deliver the complete stdout and native exit.
MAX_WALL_MS = 230_000
DELIVERY_RESERVE_MS = 1000


def remaining_work_ms(start_ms, observed_ms):
    require(
        type(start_ms) is int and type(observed_ms) is int and 0 <= start_ms <= observed_ms,
        "invalid first operation or receiving clock",
    )
    remaining = MAX_WALL_MS - DELIVERY_RESERVE_MS - (observed_ms - start_ms)
    if remaining <= 0:
        raise TimeoutError("E3 public caller wall exhausted before complete native delivery")
    return remaining


def verify_and_deliver(stage):
    require(
        stage in ("candidate", "exact") and Path.cwd() == ROOT,
        "unregistered public stage or checkout",
    )
    evidence = Path("/private/tmp/topolab-exposed18-admin-e3") / f"public-{stage}-intent.json"
    intent = packet(evidence)
    words = [
        "exec",
        "env",
        *(f"{key}={value}" for key, value in THREADS.items()),
        str(ROOT / ".venv/bin/python"),
        "-I",
        "-B",
        str(ROOT / "scripts/p17_exposed18_fee_release.py"),
        stage,
    ]
    require(
        intent["attempt"] == ATTEMPT
        and intent["stage"] == stage
        and intent["author"] == AUTHOR
        and intent["commit"] == current_commit(ROOT)
        and intent["contract_sha256"] == CONTRACT
        and intent["request"]["workdir"] == str(ROOT)
        and shlex.split(intent["request"]["cmd"]) == words
        and intent["request"]["sandbox_permissions"] == "require_escalated",
        "public caller intent, authorized command or checkout mismatch",
    )
    start = intent["start"]

    def timed_out(signum, frame):
        raise TimeoutError("E3 public verifier reached its caller-bound work deadline")

    previous = signal.signal(signal.SIGALRM, timed_out)
    try:
        allowance = remaining_work_ms(start, time.time_ns() // 1_000_000)
        signal.setitimer(signal.ITIMER_REAL, allowance / 1000)
        result = verify(stage)
        require(result["commit"] == intent["commit"], "commit changed after caller intent")
        result["caller_first_ms"] = start
        result["caller_wall_limit_ms"] = MAX_WALL_MS
        result["native_work_deadline_ms"] = start + MAX_WALL_MS - DELIVERY_RESERVE_MS
        remaining_work_ms(start, time.time_ns() // 1_000_000)
        print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def verify(stage):
    repo = ROOT
    require(stage in ("candidate", "exact") and Path.cwd() == repo, "unregistered stage or cwd")
    current = Paired(DATA / ATTEMPT)
    contract_raw = current.read("contract.json")
    registration_raw = current.read("public-registration.json")
    contract, registration = json.loads(contract_raw), json.loads(registration_raw)
    local = repo / "docs/planning"
    require(
        contract_raw == (local / "p17_y_midplane_exposed18_e3_contract.json").read_bytes()
        and digest(contract_raw) == CONTRACT
        and registration["contract_sha256"] == CONTRACT
        and registration_raw
        == (local / "p17_y_midplane_exposed18_e3_public_registration.json").read_bytes()
        and digest(registration_raw) == REGISTRATION
        and contract["attempt_id"] == registration["attempt"] == ATTEMPT
        and contract["e3"]["independent_caller"] == registration["author"] == AUTHOR,
        "versioned and paired authorization differ",
    )
    required_root = Path(contract["e3"]["runtime_root"])
    if stage == "candidate":
        required_root = required_root.with_name("topolab-exposed18-dev-e3")
    require(
        required_root == repo
        and sys.argv == [str(repo / "scripts/p17_exposed18_fee_release.py"), stage],
        "actual entry differs",
    )
    software_raw = current.read(f"public-{stage}-software.json")
    sha, tree, source_signature = verify_checkout(
        repo, json.loads(software_raw), contract["e3"]["release_parent"]
    )
    env = runtime(repo, contract)
    history = registration["historical_evidence"]
    old = Paired(DATA / history["attempt_id"])
    for name, expected in history["evidence_sha256"].items():
        require(digest(old.read(name)) == expected, "E2 historical seal differs: " + name)
    old.index = old.json("final-publication-index.json")
    previous = old.json("contract.json")
    require(
        previous["acquisition"] == contract["acquisition"]
        and previous["input_version_id"] == contract["input_version_id"]
        and previous["host_requirement"] == contract["host_requirement"]
        and previous["runtime"]
        == json.loads(
            json.dumps(contract["runtime"]).replace(
                "topolab-exposed18-run-e3", "topolab-exposed18-run-e2"
            )
        )
        and previous["panel_rows"] == contract["panel_rows"]
        and previous["call_plan"] == contract["call_plan"]
        and previous["numerical_caps"] == contract["numerical_caps"]
        and previous["caps_seconds"] == contract["caps_seconds"]
        and previous["input_role_views"] == contract["input_role_views"]
        and old.json("independent/exact-exact-a1.original.json")["exit"] == 1,
        "frozen E2 scope, runtime, ordered row or retained stop differs",
    )
    fees = verify_e2_fees(old.read)
    boundary = fee_boundary_checks()
    reused = {
        s: replay_controls(old, s, f, previous["runtime"]["threads"])
        for s, f in fees["stages"].items()
    }
    ci = {}
    if stage == "exact":
        pr, main = [current.json(label + "-checks.json") for label in ("pr", "main")]
        verify_ci(pr, main, sha)
        require(pr["run_id"] != main["run_id"], "distinct PR and exact-main runs required")
        for label in ("pr", "main"):
            ci[label] = digest(current.read(label + "-checks.json"))
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    require(0 < peak <= contract["resource_limit_bytes"], "independent release RSS exceeded")
    return dict(
        status="PASS_PUBLIC_" + stage.upper() + "_REAL_ENTRY",
        stage=stage,
        attempt=ATTEMPT,
        author=AUTHOR,
        commit=sha,
        contract_sha256=CONTRACT,
        public_registration_sha256=REGISTRATION,
        B1_plan_sha256=contract["acquisition"]["plan_sha256"],
        input_version_id=contract["input_version_id"],
        e2_originals=reused,
        fee_boundaries=boundary,
        e2_fee_replay=fees,
        environment=env,
        ci_sha256=ci,
        committed_tree=tree,
        software_manifest_sha256=digest(software_raw),
        e2_public_source_signature=source_signature,
        peak_rss_bytes=peak,
        historical_independent_exit=1,
        prior_unused_balance_carried_ms=0,
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise ValueError("exactly one public stage required")
    verify_and_deliver(sys.argv[1])
