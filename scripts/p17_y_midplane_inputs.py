"""Restricted custody and independent views for the one approved three-case experiment."""

import argparse
import base64
import hashlib
import json
import math
import os
import stat
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "scripts"), str(REPO / "src")]
DATA = Path("/Users/keith1117/Documents/TopoLab-data")
ROOT = DATA / "p17-y-midplane-20261202-a4"
VAULT = Path("/private/tmp/topolab-p17-y-midplane-20261202-a4-private")
CONTROL_ROOT = Path("/private/tmp/topolab-p17-y-midplane-20261202-a4-controls")
NEGATIVES = ("missing", "wrong-digest", "wrong-commit")
READER = "three-case-weight-custodian"
B1_MEMBER_ROLES = {
    "scientific-producer": True,
    "scientific-auditor": True,
    "reference-compatibility": False,
}
R5 = DATA / "native-bc-entry-20261127-r5"
R5_RUN = Path("runs/topolab-native-bc-run-20261127-r5")
CONTRACT_SHA = "1dafaab702d40b301fdb1fef68d0a0952c5861efd9721cd8edfbc716ff9b0bf8"
R5_CONTRACT_SHA = "dc658f4ef38d9af93b6dd0bc80f7eb29986c5e3a967fa0851cd09156e88c2b6d"
VERSION = "94e1ccdd7629cfbb697797da4235351c1fdefbcde8c40085dd0876ab3b6b23a7"
MEMBER = "checkpoints/P-17.safetensors"
P17_SHA = "4473bedccc8cdacb5e9a4c61ff071125bf006f81fe6ba9b715d8926d7e0cef4e"
CONTEXT_SHA = "122ec9e18c1b0c04c9ea1ac318ad7c5ee0dde208dba6c5de15b10c35f1ae0fae"
P17_MODEL = {"family": "P", "seed": 17, "epoch": 123, "context_sha256": CONTEXT_SHA}
# Only the three sealed audit-reference row hashes from R5's protected closure index.
CASES = (
    (
        "tlcase-v1-55c1b3e64135c23125fc286de5d780fc5d9a1e226d5e43ff0dbc8925b423936a",
        5,
        "7adcf1199a9bad6865ba4e8b758ff0e96a7f92c165dfb43315d1a654906e3cf7",
    ),
    (
        "tlcase-v1-033f380c2181d9d1f94fc7f3d4b4a6507992c5e1a5004018bff779ca92add82a",
        1,
        "c905f7ad819a702f26b7497a6d1ef510a88717e11d538609850697408722d8ff",
    ),
    (
        "tlcase-v1-838e2ccc7891b194c1ab5d5b9854c658320e5b191a3d4ca38b78bbb4fc04d16e",
        7,
        "ef3092d84dd8db95599476fb8cc141921f19b610361437283c55ba137e475f2b",
    ),
)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def case_row(ordinal):
    require(type(ordinal) is int and 1 <= ordinal <= len(CASES), "invalid authorized ordinal")
    return CASES[ordinal - 1]


def paired_bytes(root, name, expected):
    contents, identities = [], []
    for parent in (root, root.with_name(root.name + "-backup")):
        path = parent / name
        require(path.resolve(strict=True) == path, "aliased control path")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            before = os.fstat(fd)
            require(
                stat.S_ISREG(before.st_mode)
                and before.st_nlink == 1
                and 0 <= before.st_size < 1024**2,
                "invalid control record",
            )
            raw = stream.read(before.st_size + 1)
            require(
                len(raw) == before.st_size
                and sha(raw) == expected
                and physical(before) == physical(os.fstat(fd)) == physical(path.lstat()),
                "unbound control bytes",
            )
            contents.append(raw)
            identities.append((before.st_dev, before.st_ino))
    require(contents[0] == contents[1] and identities[0] != identities[1], "control pair differs")
    return contents[0]


def control_pair(root, name, expected):
    return json.loads(paired_bytes(root, name, expected))


def physical(info):
    return {key: getattr(info, key) for key in ("st_dev", "st_ino", "st_size", "st_mtime_ns")}


def case_problem(ordinal):
    """Controller projects one frozen problem into a candidate or fresh-reference sandbox."""
    case_id, _, _ = case_row(ordinal)
    raw = (REPO / "docs/planning/p17_m2_scientific_execution_protocol.json").read_bytes()
    require(sha(raw) == R5_CONTRACT_SHA, "R5 definitions changed")
    rows = [x for x in json.loads(raw)["case_definitions"] if x["case_id"] == case_id]
    require(len(rows) == 1, "missing authorized case")
    return rows[0]["problem"]


def auditor_reference(ordinal):
    """Independent-only view. Caller grants the selected row after dispatch of this case."""
    case_id, index, expected = case_row(ordinal)
    relative = R5_RUN / f"roles/scientific-auditor/rows/audited/reference-{index:03d}.json"
    record = control_pair(R5, relative, expected)
    value = record["terminal_compliance"]
    require(
        record["phase"] == "reference"
        and record["ordinal"] == index
        and record["case_id"] == case_id
        and record["method"] == "uniform"
        and record["attempt_accepted"] is True
        and record["fallback_occurred"] is False
        and isinstance(value, (float, int))
        and value > 0
        and math.isfinite(value),
        "unaccepted historical uniform reference",
    )
    return value


def private_write(path, raw):
    fd = os.open(path, os.O_NOFOLLOW | os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(fd)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def record_event(name, event):
    raw = (json.dumps(event, sort_keys=True, allow_nan=False) + "\n").encode("ascii")
    for root in (ROOT, ROOT.with_name(ROOT.name + "-backup")):
        private_write(root / name, raw)
    control_pair(ROOT, name, sha(raw))
    return sha(raw)


def verify_ci(pr, main, head):
    jobs = {"quality", "frontend", "clean-linux-smoke", "i1-native-software"}
    require(
        pr["event"] == "pull_request"
        and main["event"] == "push"
        and main["branch"] == "main"
        and pr["pr"] == main["pr"]
        and pr["pr"] in pr["PRs"]
        and pr["commit"] == pr["pr_head"] == main["pr_head"]
        and main["commit"] == head,
        "PR and main runs are not bound to this merge",
    )
    for receipt in (pr, main):
        rows = receipt["jobs"]
        require(
            receipt["workflow"] == "ci.yml"
            and len(rows) == len(jobs)
            and {row["name"] for row in rows} == jobs
            and all(
                row["head_sha"] == receipt["commit"]
                and row["status"] == "completed"
                and row["conclusion"] == "success"
                for row in rows
            ),
            "missing successful CI job on its exact commit",
        )


def verify_public(review, contract, head):
    require(
        review["status"] == "PASS_PUBLIC_APPLICABILITY"
        and review["contract_sha256"] == CONTRACT_SHA
        and review["merged_commit"] == head
        and all(
            review[field] is True
            for field in (
                "fixture_equivalent",
                "numerical_implementation_equivalent",
                "timing_scope_equivalent",
                "runtime_equivalent",
            )
        ),
        "public applicability review missing from this merge",
    )
    require(
        review["previous_applicability_sha256"] == contract["previous_applicability_sha256"],
        "previous public applicability hash differs",
    )
    previous = control_pair(
        ROOT.with_name(contract["previous_id"]),
        "public-applicability.json",
        contract["previous_applicability_sha256"],
    )
    require(
        review["mode"] == previous["mode"] == "REUSE_A1"
        and review["repeated_pairs"] == previous["repeated_pairs"] == 0
        and review["controller_return_sha256"] == contract["previous_public_return_sha256"]
        and review["public_signoff_sha256"] == contract["previous_public_signoff_sha256"]
        and review["independent_stdout_sha256"] == contract["previous_public_audit_sha256"]
        and all(
            review[field] == previous[field]
            for field in (
                "freeze_sha256",
                "controller_return_sha256",
                "public_signoff_sha256",
                "independent_stdout_sha256",
                "public_stdout_sha256",
                "fraction_saved",
            )
        ),
        "timing differs from the two archived applicability decisions",
    )
    public_root = ROOT.with_name(contract["previous_public_id"])
    bound = control_pair(public_root, "public-signoff.json", review["public_signoff_sha256"])
    source = control_pair(public_root, "contract.json", bound["input_contract_sha256"])
    freeze = control_pair(public_root, "public-freeze.json", review["freeze_sha256"])
    result = control_pair(public_root, "public/return.json", review["controller_return_sha256"])
    measured = control_pair(public_root, "public/pair.stdout", review["public_stdout_sha256"])
    audit = control_pair(public_root, "public/audit.stdout", review["independent_stdout_sha256"])
    roles = result["roles"]
    require(
        source["id"] == public_root.name
        and bound["input_contract_sha256"] == review["source_contract_sha256"]
        and freeze["contract_sha256"] == review["source_contract_sha256"]
        and bound["status"] == "INDEPENDENT_PUBLIC_GATE_SIGNED"
        and bound["freeze_sha256"] == result["freeze_sha256"] == review["freeze_sha256"]
        and bound["controller_return_sha256"] == review["controller_return_sha256"]
        and roles[0]["stdout_sha256"] == bound["public_stdout_sha256"]
        and roles[0]["stdout_sha256"] == review["public_stdout_sha256"]
        and roles[1]["stdout_sha256"] == bound["independent_stdout_sha256"]
        and roles[1]["stdout_sha256"] == review["independent_stdout_sha256"]
        and bound["raw_exit"] == [r["exit"] for r in roles] == [0, 0]
        and all(r["interruption"] is None and 0 < r["peak_rss_bytes"] <= 2**32 for r in roles)
        and result["pair_dispatches"] == 1
        and result["chip"] == "Apple M2"
        and freeze["threads"] == result["threads"]
        and result["threads"] == {k: os.environ.get(k) for k in freeze["threads"]}
        and audit["status"] == "PASS_PUBLIC_EQUIVALENCE_AND_TIMING"
        and measured["paid_updates_per_arm"] == audit["steps_per_arm"] == 40
        and audit["states_each"] == 41
        and audit["pair_sha256"] == review["public_stdout_sha256"]
        and audit["savings_fraction"] == bound["fraction_saved"] == review["fraction_saved"]
        and 0.3 <= audit["savings_fraction"] < 1,
        "incomplete public trajectory, timing, environment or originals",
    )
    require(
        all(sha((REPO / k).read_bytes()) == v for k, v in freeze["software"].items()),
        "public software or fixture changed after independent applicability review",
    )


def preflight_command(label):
    require(label in (*NEGATIVES, "positive"), "unknown custody preflight")
    command = [
        str(REPO / ".venv/bin/python"),
        "-I",
        "-B",
        str(REPO / "scripts/p17_y_midplane_inputs.py"),
        "preflight",
    ]
    if label in NEGATIVES:
        command.extend(("--public-replay-control", label))
    return command


def expected_refusal(label):
    checkout = CONTROL_ROOT / label
    if label == "missing":
        path = checkout / ISSUER_PROPOSAL
        return f"FileNotFoundError: [Errno 2] No such file or directory: '{path}'"
    if label == "wrong-digest":
        return f"ValueError: historical source digest differs: {ISSUER_PROPOSAL}"
    require(label == "wrong-commit", "unregistered control")
    return f"ValueError: historical checkout commit differs: {checkout}"


def verify_custody(review, contract, head, entry_sha):
    require(
        review["status"] == "PASS_CUSTODY_PREFLIGHT"
        and review["contract_sha256"] == CONTRACT_SHA
        and review["merged_commit"] == head
        and review["entry_sha256"] == entry_sha
        and review["issuer_commit"] == contract["issuance_commit"]
        and review["plan_sha256"] == contract["issuance_plan"]
        and review["version_id"] == VERSION
        and review["source_members_read"]
        == review["case_dispatches"]
        == review["weight_deliveries"]
        == 0
        and review["lease_state"] == "NONE"
        and set(review["raw_exits_sha256"]) == {*NEGATIVES, "positive"},
        "complete custody admission review missing from this merge",
    )
    for label in (*NEGATIVES, "positive"):
        prefix = "custody-preflight/" + label
        raw = control_pair(ROOT, prefix + ".exit.json", review["raw_exits_sha256"][label])
        stdout = paired_bytes(ROOT, prefix + ".stdout", raw["stdout_sha256"])
        stderr = paired_bytes(ROOT, prefix + ".stderr", raw["stderr_sha256"])
        require(
            raw["argv"] == preflight_command(label)
            and raw["cwd"] == str(REPO)
            and raw["exit"] == (0 if label == "positive" else 1)
            and os.waitstatus_to_exitcode(raw["wait_status"]) == raw["exit"]
            and raw["interruption"] is None
            and raw["end"] >= raw["start"]
            and 0 < raw["native_wait4_rss_bytes"] <= raw["peak_rss_bytes"] <= 2**32,
            "incomplete original custody preflight return",
        )
        if label != "positive":
            require(
                not stdout and stderr.decode().splitlines()[-1:] == [expected_refusal(label)],
                "custody negative returned a different failure",
            )
            continue
        require(not stderr and sha(stdout) == review["admission_sha256"], "unbound admission bytes")
        verify_admission_packet(stdout, contract, head, entry_sha)


def verify_admission_packet(stdout, contract, head, entry_sha):
    import scientific_b1_history as history

    packet = json.loads(stdout)
    scope = packet["permission"]
    sources = packet["replay_sources"]
    proposal = history.HISTORY / ISSUER_PROPOSAL
    git = ["git", "--no-replace-objects"]
    spec = contract["issuance_commit"] + ":" + ISSUER_PROPOSAL
    oid = subprocess.check_output(
        [*git, "rev-parse", "--verify", spec], cwd=REPO, text=True
    ).strip()
    issued = subprocess.check_output([*git, "cat-file", "blob", oid], cwd=REPO)
    blob = base64.b64decode(packet["proposal_base64"], validate=True)
    require(
        packet["status"] == "PASS_P17_CUSTODY_ADMISSION"
        and packet["contract_sha256"] == CONTRACT_SHA
        and packet["science_commit"] == head
        and packet["science_entry_sha256"] == entry_sha
        and packet["issuer_commit"] == contract["issuance_commit"]
        and packet["plan_sha256"] == contract["issuance_plan"]
        and packet["version_id"] == packet["manifest_sha256"] == VERSION
        and packet["proposal_path"] == str(proposal)
        and packet["physical"] == physical(proposal.lstat())
        and packet["proposal_sha256"] == sha(blob) == ISSUER_PROPOSAL_SHA
        and packet["proposal_bytes"] == len(blob)
        and packet["proposal_blob_oid"] == oid
        and blob == issued
        and packet["certificate_original_sha256"] == history.CERT_ACTUAL
        and packet["runtime"] == {"cwd": str(REPO), "python": str(REPO / ".venv/bin/python")}
        and sources["issuer"]["commit"] == contract["issuance_commit"]
        and sources["staged"]["commit"] == contract["replay_commit"]
        and scope["reader"] == READER
        and scope["role"] == "scientific-producer"
        and scope["view"] == [contract["member"]] == [MEMBER]
        and scope["member"]["path"] == MEMBER
        and scope["member"]["type"] == "checkpoint"
        and scope["member"]["sha256"] == contract["member_sha256"] == P17_SHA
        and scope["role_membership"] == B1_MEMBER_ROLES
        and packet["source_members_read"] == packet["case_dispatches"] == 0,
        "custody admission does not bind the complete historical and scientific authorization",
    )


def public_reference_original(original, directory, entry, args, reads, writable, expected_exit):
    from p17_y_midplane_cases import sandbox_policy

    prefix = directory.relative_to(ROOT)
    dispatch = control_pair(ROOT, prefix / "dispatch.json", original["dispatch_sha256"])
    receipt = control_pair(ROOT, prefix / "exit.json", original["exit_sha256"])
    policy = paired_bytes(ROOT, prefix / "role.sb", original["policy_sha256"])
    reply = control_pair(ROOT, prefix / "stdout.json", original["stdout_sha256"])
    stderr = paired_bytes(ROOT, prefix / "stderr.txt", original["stderr_sha256"])
    tmp = directory / "tmp"
    argv = [
        "/usr/bin/sandbox-exec",
        "-f",
        str(directory / "role.sb"),
        str(REPO / ".venv/bin/python"),
        "-I",
        "-B",
        str(entry),
        *map(str, args),
    ]
    require(
        dispatch["argv"] == receipt["argv"] == argv
        and dispatch["cwd"] == receipt["cwd"] == str(tmp)
        and dispatch["role_policy_sha256"]
        == receipt["role_policy_sha256"]
        == original["policy_sha256"]
        and policy == sandbox_policy(entry, reads, [*writable, tmp]).encode()
        and receipt["exit"] == original["raw_exit"] == expected_exit
        and os.waitstatus_to_exitcode(receipt["wait_status"]) == expected_exit
        and receipt["stdout_sha256"] == original["stdout_sha256"]
        and receipt["stderr_sha256"] == original["stderr_sha256"]
        and not stderr
        and receipt["interruption"] is None
        and receipt["end"] >= receipt["start"] == dispatch["start"]
        and 0 < receipt["native_wait4_rss_bytes"] <= receipt["peak_rss_bytes"] <= 2**32
        and receipt["peak_rss_bytes"] == original["peak_rss_bytes"],
        "public reference role, grants, native exit or original streams differ",
    )
    return reply


def verify_reference_gate(review, head):
    from p17_y_midplane_cases import AUDIT, SCIENCE

    require(
        review["status"] == "PASS_PUBLIC_REFERENCE_PATH_INDEPENDENT"
        and review["actor"] == "/root/independent_a4"
        and review["contract_sha256"] == CONTRACT_SHA
        and review["merged_commit"] == head
        and set(review["originals"]) == {"produce-reference", "positive", "drift"},
        "independent public reference review missing from this merge",
    )
    originals = review["originals"]
    root = ROOT / "public-reference"
    problem, row = root / "problem.json", root / "reference/row.json"
    producer = public_reference_original(
        originals["produce-reference"],
        root / "produce-reference",
        SCIENCE,
        ["reference", "--problem", problem, "--output", row],
        [problem],
        [row.parent],
        0,
    )
    require(
        producer["role"] == "reference"
        and producer["outcome"] == "TERMINAL_FOR_INDEPENDENT_REVIEW",
        "incomplete public uniform production",
    )
    replies = []
    for label in ("positive", "drift"):
        parent = root / label
        control, old_row = parent / "controls.json", parent / "reference-control.json"
        positive = label == "positive"
        reply = public_reference_original(
            originals[label],
            parent / "review-reference",
            AUDIT,
            [
                "--problem",
                problem,
                "--reference",
                row,
                "--controls",
                control,
                "--contract-sha256",
                CONTRACT_SHA,
                "--science-commit",
                head,
                "--reference-only",
            ],
            [problem, row, control, old_row],
            [],
            0 if positive else 1,
        )
        manifest = control_pair(ROOT, control.relative_to(ROOT), reply["controls_sha256"])
        matched = control_pair(ROOT, old_row.relative_to(ROOT), manifest["sha256"]["reference"])
        old = matched["terminal_compliance"]
        terminal = reply["terminal"]
        actual = terminal["compliance"]
        require(
            old == reply["R5_reference"] and 0 < old < math.inf and 0 < actual < math.inf,
            "invalid public reference compliance",
        )
        drift = abs(actual - old) / old
        expected = "PASS_INDEPENDENT_REFERENCE" if positive else "INDETERMINATE_REFERENCE_DRIFT"
        require(
            reply["status"] == expected
            and reply["contract_sha256"] == CONTRACT_SHA
            and reply["science_commit"] == head
            and reply["case_id"] == manifest["case_id"] == matched["case_id"]
            and manifest["paths"]["reference"] == str(old_row)
            and reply["reference_sha256"] == producer["row_sha256"]
            and terminal["quality_passed"] is True
            and terminal["audit_fem"] > 0
            and 0 <= terminal["volume_error"] <= 0.005
            and math.isclose(reply["relative_drift"], drift, rel_tol=1e-9, abs_tol=2e-16)
            and (drift <= 1e-9) == positive,
            "public reference return, full solve or measured drift differs",
        )
        replies.append(reply)
    admitted, refused = replies
    require(
        admitted["terminal"] == refused["terminal"]
        and admitted["problem_sha256"] == refused["problem_sha256"]
        and admitted["case_id"] == refused["case_id"]
        and admitted["controls_sha256"] != refused["controls_sha256"]
        and refused["R5_reference"] == admitted["R5_reference"] * 1.00001,
        "drift counterexample does not use the same public trajectory",
    )
    paired_bytes(ROOT, problem.relative_to(ROOT), admitted["problem_sha256"])
    paired_bytes(ROOT, row.relative_to(ROOT), producer["row_sha256"])
    wrapper = control_pair(
        ROOT, "public-repair/reference-path.exit.json", review["wrapper_exit_sha256"]
    )
    returned = control_pair(
        ROOT, "public-repair/reference-path.stdout", review["wrapper_stdout_sha256"]
    )
    require(
        wrapper["exit"] == os.waitstatus_to_exitcode(wrapper["wait_status"]) == 0
        and wrapper["interruption"] is None
        and wrapper["stdout_sha256"] == review["wrapper_stdout_sha256"]
        and returned["status"] == "PASS_PUBLIC_REFERENCE_PATH"
        and returned["contract_sha256"] == CONTRACT_SHA
        and returned["science_commit"] == head
        and returned["case_id"] == admitted["case_id"]
        and returned["dispatched_public_children"] == 3
        and returned["decisions"] == {"positive": admitted, "drift": refused},
        "missing original complete public reference caller return",
    )


def verify_release(release_sha, entry_sha):
    contract = control_pair(ROOT, "contract.json", CONTRACT_SHA)
    release = control_pair(ROOT, "release.json", release_sha)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    require(
        contract["id"] == ROOT.name
        and contract["owner_approved"] is True
        and contract["B1_version"] == VERSION
        and release["status"] == "PASS_EXACT_MERGE_REAL_ENTRY"
        and release["contract_sha256"] == CONTRACT_SHA
        and release["merged_commit"] == head
        and release["entry_sha256"] == entry_sha,
        "missing independently admitted exact-merge release",
    )
    entry = REPO / "scripts/p17_y_midplane_science.py"
    require(sha(entry.read_bytes()) == entry_sha, "on-disk scientific entry differs")
    subprocess.run(
        [
            "git",
            "diff",
            "--quiet",
            "HEAD",
            "--",
            "scripts",
            "src/topolab",
            "docs/planning",
            "uv.lock",
            "pyproject.toml",
        ],
        cwd=REPO,
        check=True,
    )
    untracked = subprocess.check_output(
        [
            "git",
            "ls-files",
            "--others",
            "--exclude-standard",
            "--",
            "scripts",
            "src/topolab",
            "docs/planning",
        ],
        cwd=REPO,
    )
    require(not untracked, "unreviewed file in software search path")
    exact = control_pair(ROOT, "exact-merge-signoff.json", release["independent_signoff_sha256"])
    keys = (
        "status",
        "contract_sha256",
        "merged_commit",
        "entry_sha256",
        "public_review_sha256",
        "custody_review_sha256",
        "reference_review_sha256",
        "pr_checks_sha256",
        "main_checks_sha256",
    )
    require(all(exact[k] == release[k] for k in keys), "independent exact-merge signature differs")
    verify_ci(
        control_pair(ROOT, "pr-checks.json", exact["pr_checks_sha256"]),
        control_pair(ROOT, "main-checks.json", exact["main_checks_sha256"]),
        head,
    )
    verify_public(
        control_pair(ROOT, "public-applicability.json", exact["public_review_sha256"]),
        contract,
        head,
    )
    verify_custody(
        control_pair(ROOT, "custody-preflight-signoff.json", exact["custody_review_sha256"]),
        contract,
        head,
        entry_sha,
    )
    verify_reference_gate(
        control_pair(ROOT, "public-reference-signoff.json", exact["reference_review_sha256"]),
        head,
    )
    return head


ISSUER_PROPOSAL = "docs/planning/p17_m2_content_verified_custody_proposal.json"
ISSUER_PROPOSAL_SHA = "8fa602f3d86be03da0c336f7569a35a68ce31052517249e0bf32b35f098aa7e0"


def read_issuer_proposal(checkout, commit, plan, expected):
    """Read the issued proposal at the path the historical verifier will actually use."""
    import base64

    require(plan["runtime"]["cwd"] == str(checkout), "issuer checkout path differs")
    path = checkout / ISSUER_PROPOSAL
    # Open first so that a missing frozen file leaves its original filename and errno.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(fd)
        require(
            path.resolve(strict=True) == path
            and stat.S_ISREG(before.st_mode)
            and before.st_nlink == 1
            and 0 < before.st_size <= 1024**2,
            "invalid B1 proposal physical file",
        )
        raw = stream.read(before.st_size + 1)
        identity = physical(before)
        require(
            len(raw) == before.st_size
            and identity == physical(os.fstat(fd)) == physical(path.lstat()),
            "B1 proposal changed during readback",
        )
    git = ["git", "--no-replace-objects", "-C", str(checkout)]
    head = subprocess.check_output([*git, "rev-parse", "HEAD"]).decode("ascii").strip()
    require(head == commit, "B1 issuer checkout is on the wrong commit")
    revpath = commit + ":" + ISSUER_PROPOSAL
    blob = subprocess.check_output([*git, "rev-parse", "--verify", revpath]).decode("ascii").strip()
    issued_bytes = subprocess.check_output([*git, "cat-file", "blob", blob])
    observed = sha(raw)
    require(
        raw == issued_bytes and observed == plan["source_tree"][ISSUER_PROPOSAL] == expected,
        "B1 proposal bytes, sealed plan or expected digest differ",
    )
    return dict(
        issuer_commit=head,
        proposal_path=str(path),
        proposal_sha256=observed,
        proposal_bytes=len(raw),
        proposal_base64=base64.b64encode(raw).decode("ascii"),
        proposal_blob_oid=blob,
        physical=identity,
    )


def custody_permission(issuer, certificate, contract):
    """Authorize just the registered weight and observe its identity without opening it."""
    import scientific_b1_history as history

    require(
        issuer is not None and type(certificate) is issuer.CheckedAcquisitionInput,
        "historical issuer capability required",
    )
    binding = certificate._binding
    require(
        binding["plan_sha256"] == contract["issuance_plan"] == history.PLAN
        and binding["version_id"] == contract["B1_version"] == VERSION
        and history.digest(history.canonical(binding["manifest"])) == VERSION
        and binding["scope"] == issuer.FORMAL_SCOPE
        and binding["formal_authority"] is True
        and binding["source_input_accepted"] is True
        and binding["B_C_admission"] is False
        and binding["role_views"] == binding["manifest"]["role_views"],
        "restricted B1 manifest or formal authorization differs",
    )
    access = {role: MEMBER in view for role, view in binding["role_views"].items()}
    require(
        access == B1_MEMBER_ROLES
        and contract["member"] == MEMBER
        and contract["member_sha256"] == P17_SHA,
        "registered singleton role permission differs",
    )
    content_root = Path(binding["root"])
    require(
        str(content_root) == binding["verified_plan"]["content_root"]
        and content_root.resolve(strict=True) == content_root,
        "B1 root differs",
    )
    root_id = issuer.native._checked_root(content_root, root_guard=lambda path: path)
    require(root_id == binding["root_identity"], "B1 root physical identity changed")
    members = [r for r in binding["manifest"]["members"] if r["path"] == MEMBER]
    identities = [r for r in binding["local_identity_rows"] if r["path"] == MEMBER]
    require(len(members) == len(identities) == 1, "unique certified P/17 member required")
    item, identity = members[0], identities[0]
    path = content_root / MEMBER
    info = path.lstat()
    require(
        path.resolve(strict=True) == path
        and stat.S_ISREG(info.st_mode)
        and stat.S_IMODE(info.st_mode) == 0o600
        and info.st_uid == os.geteuid()
        and info.st_nlink == 1
        and item["type"] == "checkpoint"
        and item["sha256"] == identity["sha256"] == P17_SHA
        and item["byte_size"] == identity["byte_size"] == info.st_size
        and all(physical(info) == identity[k] for k in ("declared", "before", "after", "closing")),
        "certified P/17 member identity differs",
    )
    return {
        "scope": binding["scope"],
        "reader": READER,
        "role": "scientific-producer",
        "role_membership": access,
        "role_views_sha256": history.digest(history.canonical(binding["role_views"])),
        "view": [MEMBER],
        "source": str(content_root),
        "root_identity": root_id,
        "member": item,
        "identity": identity,
    }


def checked_custody_issuer(public_control=None):
    """The live admission and leased stage use the same complete authority chain."""
    import p17_y_midplane_replay_chain as replay
    import scientific_b1_history as history

    require(
        Path.cwd() == REPO
        and sys.executable == str(REPO / ".venv/bin/python")
        and sys.flags.isolated
        and sys.flags.dont_write_bytecode,
        "custodian must start in the registered isolated scientific environment",
    )
    contract = control_pair(ROOT, "contract.json", CONTRACT_SHA)
    require(
        contract["id"] == ROOT.name
        and contract["owner_approved"] is True
        and contract["issuance_commit"] == history.COMMIT
        and contract["issuance_plan"] == history.PLAN,
        "current contract does not bind the historical issuer",
    )
    plan_raw = history.sealed_controls()["native/plan.json"]
    require(sha(plan_raw) == history.PLAN, "sealed B1 plan differs")
    plan = json.loads(plan_raw)
    if public_control is not None:
        require(public_control in NEGATIVES, "unregistered public replay control")
    checkout = CONTROL_ROOT / public_control if public_control is not None else None
    sources = replay.verify_historical_sources(plan, staged_checkout=checkout)
    require(
        public_control is None,
        "isolated public replay input unexpectedly passed its registered counterexample",
    )
    proof = read_issuer_proposal(history.HISTORY, history.COMMIT, plan, ISSUER_PROPOSAL_SHA)
    certificate = history.verify_certificate(history.PLAN, VERSION)
    issuer = history.historical_issuer(certificate)
    permission = custody_permission(issuer, certificate, contract)
    proof.update(
        status="PASS_P17_CUSTODY_ADMISSION",
        contract_sha256=CONTRACT_SHA,
        science_commit=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO, text=True
        ).strip(),
        science_entry_sha256=sha((REPO / "scripts/p17_y_midplane_science.py").read_bytes()),
        runtime={"cwd": str(Path.cwd()), "python": sys.executable},
        plan_sha256=history.PLAN,
        version_id=VERSION,
        manifest_sha256=VERSION,
        certificate_original_sha256=history.CERT_ACTUAL,
        permission=permission,
        replay_sources=sources,
        source_members_read=0,
        case_dispatches=0,
    )
    return proof, issuer


def stage_weight(release_sha, entry_sha):
    """One trusted input custodian invocation, inside the scientific production clock."""
    import p17_m2_input_export as export

    commit = verify_release(release_sha, entry_sha)
    held_name = "weight-read-lease.json"
    require(not (ROOT / held_name).exists() and not VAULT.exists(), "weight slot already used")
    proof, issuer = checked_custody_issuer()
    proof_sha = sha((json.dumps(proof, allow_nan=False, sort_keys=True) + "\n").encode("ascii"))
    require(
        control_pair(ROOT, "custody-preflight/positive.stdout", proof_sha) == proof,
        "live complete custody admission differs from independent original",
    )
    access = proof["permission"]
    content_root = Path(access["source"])
    item, identity = access["member"], access["identity"]
    lease_sha = record_event(
        held_name,
        {
            **access,
            "state": "HELD",
            "contract_sha256": CONTRACT_SHA,
            "version": VERSION,
            "plan": proof["plan_sha256"],
            "release_sha256": release_sha,
            "merged_commit": commit,
            "entry_sha256": entry_sha,
            "admission_sha256": proof_sha,
        },
    )

    class SingleWeightReader(export.Reader):
        def _identity(self, stage, info):
            super()._identity(stage, info)
            require(
                stat.S_ISREG(info.st_mode)
                and stat.S_IMODE(info.st_mode) == 0o600
                and info.st_uid == os.geteuid()
                and info.st_nlink == 1
                and physical(info) == identity[stage],
                "certified file identity differs",
            )

    reader = SingleWeightReader(
        content_root, execution_identity=export.LOCAL_IDENTITY, source_identity_checks=True
    )
    raw = reader.read(
        MEMBER, 1024**2, expected=P17_SHA, size=item["byte_size"], group="checkpoint", total=1024**2
    )
    require(
        reader.source_observations == [identity]
        and issuer.native._checked_root(content_root, root_guard=lambda path: path)
        == access["root_identity"],
        "custody changed during weight read",
    )
    content_policy = REPO / "docs/planning/p17_m2_input_export_preparation_proposal.json"
    export.check_weights(raw, P17_MODEL, json.loads(content_policy.read_bytes()))
    VAULT.mkdir(mode=0o700)
    private_write(VAULT / "P-17.safetensors", raw)
    return {
        "state": "STAGED_AWAITING_RECEIVER",
        "lease_sha256": lease_sha,
        "member_sha256": P17_SHA,
        "source_members_read": 1,
    }


def acknowledge_weight(release_sha, entry_sha, lease_sha):
    """Receiver verifies the single staged member before releasing this attempt's reader."""
    head = verify_release(release_sha, entry_sha)
    lease = control_pair(ROOT, "weight-read-lease.json", lease_sha)
    require(
        lease["state"] == "HELD"
        and lease["contract_sha256"] == CONTRACT_SHA
        and lease["merged_commit"] == head
        and lease["entry_sha256"] == entry_sha
        and lease["release_sha256"] == release_sha
        and lease["version"] == VERSION
        and lease["view"] == [MEMBER]
        and lease["reader"] == READER
        and lease["role"] == "scientific-producer"
        and control_pair(ROOT, "custody-preflight/positive.stdout", lease["admission_sha256"])[
            "permission"
        ]["identity"]
        == lease["identity"],
        "wrong receiver lease",
    )
    path = VAULT / "P-17.safetensors"
    require(
        path.resolve(strict=True) == path and stat.S_IMODE(VAULT.stat().st_mode) == 0o700,
        "invalid private staging root",
    )
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        info = os.fstat(stream.fileno())
        require(
            stat.S_ISREG(info.st_mode)
            and stat.S_IMODE(info.st_mode) == 0o600
            and info.st_uid == os.geteuid()
            and info.st_nlink == 1
            and info.st_size == lease["member"]["byte_size"],
            "invalid receiver view",
        )
        require(
            sha(stream.read(1024**2 + 1)) == P17_SHA
            and physical(info) == physical(os.fstat(stream.fileno())) == physical(path.lstat()),
            "receiver view does not match the certified weight",
        )
    release = {
        "state": "RELEASED",
        "lease_sha256": lease_sha,
        "contract_sha256": CONTRACT_SHA,
        "admission_sha256": lease["admission_sha256"],
        "recipient_verified_sha256": P17_SHA,
        "recipient_physical": physical(info),
    }
    return {**release, "receipt_sha256": record_event("weight-read-release.json", release)}


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    subs = arg.add_subparsers(required=True, dest="action")
    preflight = subs.add_parser("preflight")
    preflight.add_argument("--public-replay-control", choices=NEGATIVES)
    for name in ("stage", "ack"):
        cmd = subs.add_parser(name)
        cmd.add_argument("--release-sha256", required=True)
        cmd.add_argument("--entry-sha256", required=True)
        if name == "ack":
            cmd.add_argument("--lease-sha256", required=True)
    for name in ("problem", "auditor-reference"):
        subs.add_parser(name).add_argument("--ordinal", type=int, choices=(1, 2, 3), required=True)
    opts = arg.parse_args()
    if opts.action == "preflight":
        result, _ = checked_custody_issuer(opts.public_replay_control)
    elif opts.action == "stage":
        result = stage_weight(opts.release_sha256, opts.entry_sha256)
    elif opts.action == "ack":
        result = acknowledge_weight(opts.release_sha256, opts.entry_sha256, opts.lease_sha256)
    elif opts.action == "problem":
        result = case_problem(opts.ordinal)
    else:
        result = {"terminal_compliance": auditor_reference(opts.ordinal)}
    print(json.dumps(result, allow_nan=False, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
