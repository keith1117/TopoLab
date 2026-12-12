"""Authenticate the E5 development release, account, platform receipt and one-shot views."""

import hashlib
import json
import os
import platform
import re
import sys
from pathlib import Path

import p17_e5_build as build
import p17_e5_native as n
import p17_e5_pressure as pressure
import p17_q_custody as custody
import p17_q_rows as rows

AUTH = "76ebcd7f0b90ce964d7a7e7c22c122af628d2ea949dfbbd81ef294d50252274b"
WHITELIST = "b0a2cd4c7818610b185339356fde85848d76e0bd9983b8ad23f21b24f3598061"
PUBLIC = "df8fb4c69567f49b4cd653bf69a1ab164595b2121367a4cb87d27dfc782cb4cd"
FORMAL = ("producer", "audit")
DECISIONS = {
    "candidate": "ADMIT_PUBLIC_CHECK",
    "exact": "ADMIT_EXACT_PUBLIC_CHECK",
    "preflight": "ADMIT_RESOURCE_CHECK",
    "producer": "ADMIT_RESTRICTED_REPLAY",
    "audit": "ADMIT_RESTRICTED_REPLAY",
}


def budget(batch):
    if batch in ("candidate", "exact"):
        cap, launches, records, deadline, account = 300, 9, 12, 145, batch
    elif batch == "preflight":
        cap, launches, records, deadline, account = 180, 5, 4, 78, "preflight_FULL"
    elif batch == "producer":
        cap, launches, records, deadline, account = 2400, 56, 54, 1660, "producer_FULL"
    else:
        n.require(batch == "audit", "unknown Q role")
        cap, launches, records, deadline, account = 1080, 2, 54, 900, "independent_FULL"
    return dict(
        cap_ms=1000 * cap,
        launches=launches,
        rows=records,
        deadline_s=deadline,
        return_ms=1000 * (cap - 10 * launches - records - deadline),
        account=account,
    )


def hex_id(value, width=64):
    n.require(
        isinstance(value, str) and re.fullmatch("[0-9a-f]{" + str(width) + "}", value),
        "missing digest or commit",
    )
    return value


def sha(p):
    return n.digest(n.read(p, 32 * 1024**2))


def bound(path, signature):
    raw = n.read(path, 32 * 1024**2)
    n.require(n.digest(raw) == hex_id(signature), "evidence binding " + path.name)
    return json.loads(raw)


def grant_fields(role, commit, freeze, release, activation, producer):
    n.require(role in FORMAL and (producer is not None) == (role == "audit"), "wrong previous role")
    return dict(
        stage="Q",
        scope="E3_REPLAY_54",
        role=role,
        job=role + "-01",
        count=54,
        numerical=build.FROZEN,
        whitelist=WHITELIST,
        commit=hex_id(commit, 40),
        freeze=hex_id(freeze),
        release=hex_id(release),
        activation=hex_id(activation),
        producer=None if producer is None else hex_id(producer),
    )


def check_grant(value, *args):
    n.require(value == grant_fields(*args), "invalid Q grant")


def claim(directory, signed, signature, expected):
    n.require(
        not (directory / "closed.json").exists()
        and not (directory / "claimed.json").exists()
        and bound(directory / "grant.json", signed) == expected,
        "spent or changed lease",
    )
    ticket = dict(
        registration=hex_id(signature), lease=signed, pid=os.getpid(), parent=os.getppid()
    )
    n.put(directory / "claimed.json", ticket)
    return ticket


def file_set(folder):
    """Hash a closed, non-linked file set. Used for the cold sources and returned evidence."""
    n.require(folder.resolve(strict=True) == folder, "root alias")
    result = {}
    for p in sorted(folder.rglob("*")):
        n.require(not p.is_symlink(), "linked member")
        if p.is_dir():
            continue
        result[p.relative_to(folder).as_posix()] = sha(p)
    return result


def package_seal(venv, *, content):
    """Capture the installed environment at build and close. Never load libraries to check them."""
    h = hashlib.sha256()
    for base, dirs, names in os.walk(venv):
        dirs.sort()
        for key in sorted(dirs + names):
            p = Path(base) / key
            info = p.lstat()
            entry = [str(p.relative_to(venv)), info.st_mode, info.st_size, info.st_mtime_ns]
            if p.is_symlink():
                entry.append(os.readlink(p))
            elif p.is_file() and content:
                with p.open("rb") as f:
                    entry.append(hashlib.file_digest(f, "sha256").hexdigest())
            else:
                n.require(p.is_file() or p.is_dir(), "unexpected package file")
            h.update(n.canonical(entry))
    return h.hexdigest()


def code_id(repo):
    members = {}
    for name in ("src", "scripts", "native/p17/e5"):
        members.update({name + "/" + k: v for k, v in file_set(repo / name).items()})
    for name in (
        "pyproject.toml",
        "uv.lock",
        "docs/planning/p17_m2_input_export_preparation_proposal.json",
        "docs/planning/p17_runtime_e5_q_protocol.md",
    ):
        members[name] = sha(repo / name)
    return n.digest(n.canonical(members))


def runtime(seal, q):
    root = rows.ROOT
    home = root.parent
    n.require(
        seal["home"] == str(home)
        and root.name == "repo"
        and root == Path.cwd()
        and str(rows.PYTHON) == sys.executable
        and Path(sys.prefix) == root / ".venv"
        and sys.version == seal["python"]
        and sys.flags.isolated
        and not sys.flags.optimize
        and sys.dont_write_bytecode
        and platform.system() == "Darwin"
        and platform.machine() == "arm64"
        and platform.mac_ver()[0] == seal["os"]
        and seal["threads"] == n.THREADS
        and all(os.environ[k] == v for k, v in n.THREADS.items()),
        "runtime",
    )
    n.require(
        seal["code"] == code_id(root)
        and seal["native"] == build.LIBRARY == sha(root / ".venv/lib/topolab_e5_context.dylib")
        and seal["environment"] == package_seal(root / ".venv", content=False),
        "changed software or installation",
    )
    bundle = bound(rows.WORKERS / "build.json", seal["workers"])
    for branch in ("I", "D"):
        data = bundle[branch]
        n.require(
            data["identity"] == build.FROZEN
            and data["sources"] == file_set(rows.WORKERS / branch)
            and len(data["functions"]) == 9,
            "worker identity",
        )
    n.require(
        bundle["native"]["library"] == build.LIBRARY
        and seal["public"] == PUBLIC == sha(q / "docs/public-files.json"),
        "public identity",
    )
    return bundle


def prior_receipts(q, batch, seal, freeze):
    """Pin four PR checks, four merge checks, and the last successful public stages."""
    if batch == "candidate":
        return {}
    release = bound(q / "releases" / (seal["tag"] + ".json"), seal["release"])
    required = {"quality", "frontend", "clean-linux-smoke", "i1-native-software"}
    n.require(
        release["protected"] is True
        and release["merge"] == seal["commit"]
        and release["tree_equal"] is True
        and release["pr"] > 0,
        "protected publication missing",
    )
    for review in ("pull_request", "push"):
        cells = release["checks"][review]
        n.require(
            set(cells) == required
            and all(v["conclusion"] == "success" and int(v["id"]) > 0 for v in cells.values())
            and release["revisions"][review]
            == (release["head"] if review == "pull_request" else seal["commit"]),
            "incomplete CI",
        )
    jobs = [release["candidate"]]
    n.require(re.fullmatch("candidate-[0-9]{2}", jobs[0]), "candidate identity")
    if batch != "exact":
        jobs.append(seal["tag"])
    if batch in FORMAL:
        jobs.append("preflight-01")
    pinned = {}
    for job in jobs:
        folder = q / "receipts" / job
        result = n.packet(folder / "settled.json")
        n.require(
            result["complete"] is True
            and result["job"] == job
            and result["count"] == (2 if job.startswith("preflight") else 6)
            and result["inventory"] == sha(folder / "inventory.json")
            and result["code"] == seal["code"]
            and (
                result["commit"] == release["head"]
                if job == jobs[0]
                else result["commit"] == seal["commit"] and result["freeze"] == freeze
            ),
            "missing prior public qualification",
        )
        pinned[job] = sha(folder / "settled.json")
    n.require(pinned[jobs[0]] == release["candidate_return"], "candidate receipt")
    return pinned


def validate_job(folder, signature):
    spec = bound(folder / "registration.json", signature)
    q = folder.parents[1]
    batch = spec["batch"]
    tag = spec["tag"]
    job = spec["job"]
    n.require(
        folder == q / "receipts" / job
        and q.name == "Q"
        and not (q / "closed.json").exists()
        and not any((folder / f).exists() for f in ("settled.json", "cancelled.json"))
        and re.fullmatch(batch + "-[0-9]{2}", job)
        and batch in DECISIONS
        and (batch in ("candidate", "exact") or job == batch + "-01")
        and re.fullmatch(("candidate" if batch == "candidate" else "exact") + "-[0-9]{2}", tag)
        and spec["budget"] == budget(batch)
        and spec["authority"] == AUTH
        and sha(q.parent / "authorization.zh.md") == AUTH,
        "Q registration",
    )
    seal = bound(q / "freezes" / tag / "binding.json", spec["freeze"])
    n.require(
        seal["tag"] == tag
        and seal["commit"] == hex_id(spec["commit"], 40)
        and seal["numerical"] == build.FROZEN
        and seal["whitelist"] == WHITELIST
        and seal["contract"] == sha(q / "contract.json")
        and (batch == "candidate" or seal["protected"] is True),
        "software freeze",
    )
    for filename, sig in seal["controls"].items():
        path = q / filename
        n.require(
            path.resolve(strict=True).is_relative_to(q) and sha(path) == sig,
            "changed execution control " + filename,
        )
    key = "replay" if batch in FORMAL else job
    approval = bound(q / "review" / (key + "-permit.json"), spec["approval"])
    n.require(
        approval["decision"] == DECISIONS[batch]
        and approval["freeze"] == spec["freeze"]
        and approval["commit"] == seal["commit"]
        and approval["reviewer"]
        and approval["independent"] is True
        and approval["prior"] == prior_receipts(q, batch, seal, spec["freeze"]),
        "independent approval",
    )
    intent = n.packet(folder / "intent.json")
    n.require(
        intent["sha"] == signature and intent["job"] == job and intent["budget"] == spec["budget"],
        "missing or changed dispatch intent",
    )
    health = folder / "host" / intent["admission"] / "ready.json"
    n.require(
        health.resolve(strict=True).is_relative_to(folder / "host")
        and sha(health) == intent["health"],
        "admission identity",
    )
    pressure.check_admission(health, signature, intent["first"] * 10**6)
    return spec, seal, intent


def acquire(folder, signature, role):
    """Called by the observed custodian only, after protected merge and fresh approval."""
    spec, seal, _ = validate_job(folder, signature)
    q = folder.parents[1]
    n.require(role == spec["batch"] and role in FORMAL, "lease batch")
    start = n.packet(folder / "outer-start.json")
    n.require(
        start["registration"] == signature
        and start["pid"] == os.getppid()
        and not (folder / "outer-error.json").exists()
        and not (folder / "outer-end.json").exists(),
        "parent and session",
    )
    activation = bound(q / "records" / (role + "-01.json"), spec["activation"])
    n.require(
        activation["key"] == spec["budget"]["account"]
        and activation["amount_ms"] == spec["budget"]["cap_ms"]
        and activation["status"] == "FULL_ACTIVATED"
        and activation["freeze"] == spec["freeze"],
        "formal debit",
    )
    previous = None
    if role == "audit":
        previous = spec["producer"]
        closed = bound(q / "leases/producer/closed.json", previous)
        prod = q / "receipts/producer-01"
        done = bound(prod / "settled.json", closed["settlement"])
        n.require(
            closed["state"] == "RELEASED"
            and done["complete"] is True
            and done["freeze"] == spec["freeze"]
            and done["count"] == 54
            and done["inventory"] == sha(prod / "inventory.json"),
            "producer close",
        )
    expected = grant_fields(
        role, seal["commit"], spec["freeze"], spec["approval"], spec["activation"], previous
    )
    directory = q / "leases" / role
    ticket = claim(directory, spec["grant"], signature, expected)
    return custody.Archive(q.parent.parent, expected, role, directory, ticket)
