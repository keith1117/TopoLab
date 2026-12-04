"""Regression guards for E1 custody and empty role output trees without starting B or C."""

from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def runtime_scripts(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))


def test_ack_binds_separately_observed_child_and_outer_commands(runtime_scripts):
    import p17_exposed18_reader as reader
    import p17_exposed18_receipts as receipts

    runtime = {
        "python_entry": str(receipts.ROOT / ".venv/bin/python"),
        "python_startup_entry": "/test/registered/startup",
    }
    for role in (receipts.A, receipts.P):
        narrow_view = SimpleNamespace(
            _reader_failed=False,
            _binding={"role_views": {role: []}},
            _scientific_contract={"runtime": runtime},
        )
        actual = reader.ExposedReader._reader_argv(narrow_view, "reader-ack", role)
        assert actual == [runtime["python_startup_entry"], *receipts.argv(role, "ack-child")[1:]]
        assert actual[1:] != receipts.argv(role, "ack")[1:]
        consumer = reader.ExposedReader._reader_argv(narrow_view, "public-consumer", role)
        assert consumer[1:] == receipts.argv(role, "payload")[1:]


@pytest.mark.parametrize(
    ("role", "subdir"),
    [
        ("scientific-producer", "arms"),
        ("scientific-auditor", "audit-costs"),
    ],
)
def test_writer_creates_every_e1_output_directory(runtime_scripts, tmp_path, role, subdir):
    import p17_exposed18_writer as module

    root = tmp_path.resolve() / role
    root.mkdir()
    writer = module.scientific_writer(
        root, role, {"files_max": 2, "total_bytes_max": 4000, "single_member_bytes_max": 2000}
    )
    assert (root / "rows" / subdir).is_dir()
    original = writer(subdir + "/public.json", {"public": "write and reopen"})
    member = root / "rows" / original["path"]
    assert member.stat().st_size == original["byte_size"]
    with pytest.raises(FileExistsError):
        module.scientific_writer(
            root, role, {"files_max": 2, "total_bytes_max": 4000, "single_member_bytes_max": 2000}
        )


def test_arm_reservation_covers_native_and_scientific_files(runtime_scripts, tmp_path):
    import p17_exposed18_writer as module

    root = tmp_path.resolve() / "producer"
    root.mkdir()
    number = len(module.ARM_LIMITS)
    maximum_bytes = sum(module.ARM_LIMITS.values())
    limits = {
        "files_max": number,
        "total_bytes_max": maximum_bytes,
        "single_member_bytes_max": 16 * 1024**2,
    }
    writer = module.scientific_writer(root, "scientific-producer", limits)
    path = root / "rows" / "arms" / "001"
    writer.reserve_arm(path)
    assert not path.exists()
    path.mkdir()
    # Owned subprocess records count along with the scientific packet and sidecar.
    for name in ("stdout", "stderr", "binding.json"):
        (path / name).write_bytes(b"012345")
    writer.finish_arm(path)
    writer("queries/query.json", {"public": True})
    assert writer.closed_inventory()["files"] == 4
    second = path.with_name("002")
    with pytest.raises(ValueError, match="capacity unavailable before dispatch"):
        writer.reserve_arm(second)
    assert not second.exists()
    (path / "unaccounted").write_bytes(b"unexpected")
    with pytest.raises(ValueError, match="accounting differs"):
        writer.closed_inventory()


def test_separate_groups_and_reparented_children_have_identity_guard(runtime_scripts):
    from p17_exposed18_native import owned_tree

    rows = [
        [12, 1, 12, 1024, "a"],
        [13, 12, 13, 512, "b"],
        [14, 13, 13, 512, "c"],
        [15, 1, 15, 256, "new"],
    ]
    assert owned_tree(rows, 12, 12, {}) == rows[:3]
    after = [[13, 1, 13, 512, "b"], [14, 1, 13, 512, "reused"], rows[3]]
    assert owned_tree(after, None, None, {13: (13, "b"), 14: (13, "c")}) == after[:1]


def test_scientific_inventory_propagates_subdirectory_permission_error(
    runtime_scripts, tmp_path, monkeypatch
):
    import p17_exposed18_writer as module

    rows = tmp_path.resolve() / "rows"
    rows.mkdir()

    def denied(path, *, onerror):
        onerror(PermissionError("unreadable nested scientific output"))

    monkeypatch.setattr(module.os, "walk", denied)
    with pytest.raises(PermissionError, match="nested scientific output"):
        module.check_inventory(
            rows.parent, {"files_max": 9, "total_bytes_max": 1000, "single_member_bytes_max": 400}
        )


@pytest.mark.parametrize("delta", [0, 1])
def test_raw_b_gate_time_reaches_the_final_receiver(runtime_scripts, monkeypatch, delta):
    import p17_exposed18_receipts as proof

    c = {
        "e2": {"independent_caller": "independent"},
        "acquisition": {"plan_sha256": "plan"},
        "input_version_id": "input",
    }
    commit = "d" * 40
    prefix = dict(
        status="PASS_PREFLIGHT_RSS_EXIT_EMPIRICAL",
        b_caller_start_ms=50000,
        b_caller_end_ms=51000,
        raw_sha256="inner",
        peak_rss_bytes=100,
    )
    monkeypatch.setattr(proof, "verified_b_prefix", lambda c, commit: prefix)
    gate = proof.gate_packet(c, commit, proof.B, prefix)
    original = dict(
        gate, action="gate", role=proof.B, commit=commit, contract_sha256=proof.CONTRACT_SHA
    )
    monkeypatch.setattr(
        proof,
        "helper_return",
        lambda *args: (original, b"complete gate", 52000, 215000, {"peak_rss_bytes": 110}),
    )
    decision = dict(
        original=original,
        status="ACCEPT",
        role=proof.B,
        action="gate",
        commit=commit,
        author="independent",
        contract_sha256=proof.CONTRACT_SHA,
        terminal_ms=215000,
        received_ms=220000 + delta,
    )
    monkeypatch.setattr(proof.n, "packet", lambda path: decision)
    if delta:
        with pytest.raises(ValueError, match="did not accept in time"):
            proof.b_admission(c, commit)
    else:
        accepted = proof.b_admission(c, commit)
        assert accepted["known_complete_charge_seconds"] == 180
        assert accepted["b_caller_end_ms"] == 220000
        assert accepted["raw_sha256"] == proof.n.digest(b"complete gate")


def test_archive_recognizes_verified_exit_zero_but_late_gate(
    runtime_scripts, tmp_path, monkeypatch
):
    import p17_exposed18_closeout as close
    import p17_exposed18_receipts as proof

    root = tmp_path.resolve()
    folder = root / "journal" / (proof.B + "-gate")
    folder.mkdir(parents=True)
    c = {"e2": {"producer_caller": "producer", "independent_caller": "independent"}}
    commit = "1" * 40
    binding = dict(
        role=proof.B,
        action="gate",
        author="independent",
        commit=commit,
        contract_sha256=proof.CONTRACT_SHA,
    )
    proof.n.put(
        folder / "start.json",
        dict(binding, first_ms=200, cwd=str(proof.ROOT), cmd=proof.request_cmd(proof.B, "gate")),
    )
    raw = dict(binding, deadline_ms=300)
    decision = dict(
        binding,
        status="REJECT",
        reason="FINAL_CALLER_CLOCK_OR_RESOURCE",
        original=raw,
        received_ms=301,
        terminal_ms=295,
        deadline_ms=300,
    )
    proof.n.put(folder / "decision.json", decision)
    monkeypatch.setattr(proof, "original", lambda *args: (raw, b"original", 200, 295))
    assert close.first_platform_stop(root, c, commit) == (
        301,
        "journal/resource-preflight-gate/decision.json",
        "FINAL_CALLER_CLOCK_OR_RESOURCE",
    )
    # An unrelated run's delayed receipt cannot terminate this one.
    with pytest.raises(ValueError, match="unbound terminal-stop source"):
        close.first_platform_stop(root, c, "d" * 40)


def test_tool_caller_files_actual_late_refusal_after_successful_gate():
    import shutil
    import subprocess

    node = shutil.which("node")
    if not node:
        pytest.skip("Node required to replay actual platform-caller implementation")
    path = Path(__file__).resolve().parents[1] / "scripts/p17_exposed18_caller.js"
    script = r"""
const assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm');
const code=fs.readFileSync(process.argv[1],'utf8');
async function exercise(role,extra,expectedStatus) {
    let now=1000, receipt=null;
    const delivered=[],files=[];
    const dispatch=vm.runInNewContext(code+';e2Dispatch',{Date:{now:()=>now}});
    const commit='a'.repeat(40), author='/root/e2_numerical';
    const packet={role,action:'gate',commit,contract_sha256:
      '76f42976df70502dbb1d91f52e80c456b3f96ea5b686425cba02fde1bf027605',
      status:role==='resource-preflight'?'PASS_PREFLIGHT_RSS_EXIT_EMPIRICAL':
               'COMPLETE_EXPOSED_C_NUMERICAL_REVIEW',
      preceding_terminal_ms:900, deadline_ms:1002,
      bound_status:'PENDING_NATIVE_GATE_RETURN_AND_CALLER_CLOCK',
      helper_native_seconds:1,preceding_shared_native_seconds:1,preceding_helper_charges:2};
    const tools={exec_command:async arg=>{
      if(arg.cmd.includes('p17_exposed18_journal.py')){
        if(arg.cmd.includes(' gate terminal ')) now=1002+extra;
        if(arg.cmd.includes(' gate decision ')) files.push('decision');
        if(arg.cmd.includes(' gate exception ')) files.push('exception');
        return {exit_code:0,output:''};
      }
      now=1001;
      return {exit_code:0,output:JSON.stringify(packet)};
    }};
    try{receipt=await dispatch(tools,{role,action:'gate',commit,author,
                                     onDecision:d=>delivered.push(d)});}
    catch(e){if(expectedStatus==='ACCEPT')throw e;}
    assert.equal(delivered.length,1);
    assert.equal(delivered[0].status,expectedStatus);
    assert.equal(delivered[0].terminal_ms,1001);
    assert.equal(delivered[0].received_ms,1002+extra);
    assert.equal(delivered[0].original.status,packet.status);
    assert.deepEqual(files,expectedStatus==='ACCEPT'?['decision']:['decision','exception']);
    assert.equal(receipt?.exit_code,expectedStatus==='ACCEPT'?0:undefined);
}
(async()=>{for(const role of ['resource-preflight','scientific-auditor']){
 await exercise(role,0,'ACCEPT');await exercise(role,1,'REJECT');}})()
 .catch(e=>{console.error(e);process.exitCode=1;});
"""
    subprocess.run([node, "-e", script, str(path)], check=True, timeout=15)


def test_e2_public_admission_requires_the_exact_stage_and_all_control_dispatches(
    runtime_scripts, tmp_path
):
    import json

    import p17_exposed18_receipts as proof

    head = "f" * 40
    complete = {"stage": "exact"}
    limits = proof.public_registration()["per_stage"]
    assert sum(limits["registered_dispatches"].values()) == limits["max_native_dispatches"] == 13
    assert (
        limits["max_native_dispatches"] * limits["native_launch_surcharge_seconds"]
        + limits["native_work_deadline_seconds"]
        + limits["caller_margin_seconds"]
        == limits["budget_billed_seconds"]
    )
    primary = tmp_path / "e2"

    def write(name, obj):
        for root in (primary, tmp_path / "e2-backup"):
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(proof.n.canonical(obj))

    write("public-exact/complete.json", complete)
    for count in (13, 9):
        stdout = json.dumps(
            {
                "commit": head,
                "contract_sha256": proof.CONTRACT_SHA,
                "status": "PASS_PUBLIC_REAL_ENTRY",
                "complete_sha256": proof.n.digest(proof.n.canonical(complete)),
                "native_dispatches": count,
            }
        )
        write(
            "public-exact-original.json",
            {
                "stage": "exact",
                "commit": head,
                "contract_sha256": proof.CONTRACT_SHA,
                "exit_code": 0,
                "chain": [{"result": {"exit_code": 0, "output": stdout}}],
                "raw_combined_output": stdout,
                "start_ms": 1000,
                "return_ms": 2000,
                "elapsed_seconds": 1.0,
            },
        )
        if count == 13:
            assert proof.public_original(primary, "exact", head) == 131.0
            with pytest.raises(ValueError, match="public original"):
                proof.public_original(primary, "exact", "0" * 40)
        else:
            with pytest.raises(ValueError, match="public original"):
                proof.public_original(primary, "exact", head)
