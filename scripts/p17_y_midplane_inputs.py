"""Restricted custody and independent views for the one approved three-case experiment."""

import argparse
import hashlib
import json
import math
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "scripts"), str(REPO / "src")]
DATA = Path("/Users/keith1117/Documents/TopoLab-data")
ROOT = DATA / "p17-y-midplane-20261201-a1"
VAULT = Path("/private/tmp/topolab-p17-y-midplane-20261201-a1-private")
R5 = DATA / "native-bc-entry-20261127-r5"
R5_RUN = Path("runs/topolab-native-bc-run-20261127-r5")
CONTRACT_SHA = "9abd02632b4a7701281d7e7f735cd9ebf071fb8104f6b4265c492ce01fdfb19e"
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


def control_pair(root, name, expected):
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
                and 0 < before.st_size < 1024**2,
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
    return json.loads(contents[0])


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
        and release["entry_sha256"] == entry_sha
        and all(
            re.fullmatch("[0-9a-f]{64}", release[k])
            for k in ("entry_sha256", "public_audit_sha256", "independent_signoff_sha256")
        ),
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
    public = control_pair(ROOT, Path("public/audit.stdout"), release["public_audit_sha256"])
    signed = control_pair(ROOT, "public-signoff.json", release["public_signoff_sha256"])
    exact = control_pair(ROOT, "exact-merge-signoff.json", release["independent_signoff_sha256"])
    require(
        public["status"] == "PASS_PUBLIC_EQUIVALENCE_AND_TIMING"
        and public["savings_fraction"] >= 0.3
        and signed["status"] == "INDEPENDENT_PUBLIC_GATE_SIGNED"
        and signed["input_contract_sha256"] == CONTRACT_SHA
        and signed["independent_stdout_sha256"] == release["public_audit_sha256"]
        and signed["raw_exit"] == [0, 0]
        and exact["merged_commit"] == head
        and exact["entry_sha256"] == entry_sha
        and exact["contract_sha256"] == CONTRACT_SHA
        and exact["status"] == release["status"],
        "independent public or exact-merge signature differs",
    )
    for label in ("pr", "main"):
        control_pair(ROOT, label + "-checks.json", release[label + "_checks_sha256"])
    return head


def stage_weight(release_sha, entry_sha):
    """One trusted input custodian invocation, inside the scientific production clock."""
    import p17_m2_input_export as export
    import scientific_b1_history as history

    commit = verify_release(release_sha, entry_sha)
    held_name = "weight-read-lease.json"
    require(not (ROOT / held_name).exists() and not VAULT.exists(), "weight slot already used")
    certificate = history.verify_certificate(history.PLAN, VERSION)
    issuer = history.historical_issuer(certificate)
    binding = certificate._binding
    require(
        issuer is not None
        and type(certificate) is issuer.CheckedAcquisitionInput
        and binding["plan_sha256"] == history.PLAN
        and binding["version_id"] == VERSION
        and history.digest(history.canonical(binding["manifest"])) == VERSION
        and binding["scope"] == issuer.FORMAL_SCOPE
        and binding["formal_authority"] is True
        and binding["source_input_accepted"] is True
        and binding["B_C_admission"] is False
        and binding["role_views"] == binding["manifest"]["role_views"]
        and MEMBER in binding["role_views"]["scientific-producer"],
        "sealed B1 issuer, scope or single-member provenance missing",
    )
    content_root = Path(binding["root"])
    require(
        str(content_root) == binding["verified_plan"]["content_root"]
        and content_root.resolve(strict=True) == content_root,
        "B1 root differs",
    )
    physical_root = issuer.native._checked_root(content_root, root_guard=lambda path: path)
    require(physical_root == binding["root_identity"], "B1 root physical identity changed")
    members = [r for r in binding["manifest"]["members"] if r["path"] == MEMBER]
    identities = [r for r in binding["local_identity_rows"] if r["path"] == MEMBER]
    require(
        len(members) == len(identities) == 1
        and members[0]["type"] == "checkpoint"
        and members[0]["sha256"] == P17_SHA,
        "registered P/17 checkpoint differs",
    )
    item, identity = members[0], identities[0]
    lease_sha = record_event(
        held_name,
        {
            "state": "HELD",
            "contract_sha256": CONTRACT_SHA,
            "version": VERSION,
            "plan": history.PLAN,
            "release_sha256": release_sha,
            "merged_commit": commit,
            "entry_sha256": entry_sha,
            "view": [MEMBER],
            "source": str(content_root),
            "root_identity": physical_root,
            "member": item,
            "identity": identity,
            "reader": "three-case-weight-custodian",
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
        == physical_root,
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
        and lease["view"] == [MEMBER],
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
        "recipient_verified_sha256": P17_SHA,
        "recipient_physical": physical(info),
    }
    return {**release, "receipt_sha256": record_event("weight-read-release.json", release)}


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    subs = arg.add_subparsers(required=True, dest="action")
    for name in ("stage", "ack"):
        cmd = subs.add_parser(name)
        cmd.add_argument("--release-sha256", required=True)
        cmd.add_argument("--entry-sha256", required=True)
        if name == "ack":
            cmd.add_argument("--lease-sha256", required=True)
    for name in ("problem", "auditor-reference"):
        subs.add_parser(name).add_argument("--ordinal", type=int, choices=(1, 2, 3), required=True)
    opts = arg.parse_args()
    if opts.action == "stage":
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
