"""Receipt-bound E3 development fields. Only the Q custodian and reviewer import this."""

import json
import math
import os
import re
import struct
from pathlib import Path

import p17_e5_native as n
from p17_q_rows import RowInput

E3 = "p17-y-midplane-exposed18-20261204-e3"
PANEL = "f46fc0113f4c6857d991599872569f57fff6e5b69f56f2d89d044fbdefb6c36b"
SCIENCE = "99c7b4428ebd6e8d80cc9b2227cd312fea5ead97"
RESULT = "431334b61a75d26e6c3847593699d762ed177cd9"
ANCHORS = {
    "final-publication-verification.json": (
        "0b8197c6cb2eefa97bcbafc03e0c070092a696c72b68e48a02c98f2f7fb50660"
    ),
    "final-publication-index.json": (
        "651a025cb07d2ca7b08f3d1ef805fba24d13b637db0bed19645b8473bb999db8"
    ),
    "run-index.json": "410dfc6b8b67b3b1b955e74c329f84e574dac13a6c19f99028e0c5a665dbd699",
    "final-handoff.json": "9577eaef129a07271ae2ac10c7658ebe872bf41b95fefc7061f583c4b4570a91",
    "contract.json": PANEL,
}
SCHEMA = "topolab.p17-y-midplane.exposed18-query.v1"
PARENT = "run/roles/scientific-producer/rows/arms"
AUDIT = "run/roles/scientific-auditor/rows/audited"
SEEDS = (17, 29, 43)


def both(roots, name, entry):
    """Authenticate both physical copies before any parsing. Never follow a linked path."""
    n.require(
        len(roots) == 2 and not Path(name).is_absolute() and ".." not in Path(name).parts,
        "invalid source path",
    )
    paths = [root / name for root in roots]
    n.require(not paths[0].samefile(paths[1]), "one file in place of two")
    limit = entry["bytes"]
    n.require(type(limit) is int and 0 < limit <= 16 * 1024**2, "unexpected source length")
    raw = n.read(paths[0], limit)
    n.require(
        len(raw) == limit and n.digest(raw) == entry["sha256"] and n.read(paths[1], limit) == raw,
        "sealed source identity",
    )
    return raw


def member(raw, key, *, level=1):
    # The frozen E3 serializer writes sorted, indented JSON. Parse the requested value
    # alone, even though the sealed carrier also contains downstream solver results.
    token = ("\n" + "  " * level + json.dumps(key) + ": ").encode()
    at = raw.find(token)
    n.require(at >= 0 and raw.find(token, at + len(token)) < 0, "ambiguous field " + key)
    value = raw[at + len(token) : at + len(token) + 128 * 1024]
    obj, end = json.JSONDecoder().raw_decode(value.decode("ascii"))
    n.require(value[end : end + 1] in (b",", b"\n"), "field boundary")
    return obj


def extract(raw, case, seed, problem, checkpoint):
    """Decode only identity fields and the authenticated pre-projection prediction."""
    n.require(type(seed) is int and seed in SEEDS, "wrong model")
    for name, expected in {
        "schema": SCHEMA,
        "case_id": case.case_id,
        "role": "candidate",
        "method": f"Y/{seed}",
        "seed": seed,
        "problem_sha256": n.digest(problem),
        "weight_loads": 1,
        "weight_sha256": checkpoint,
    }.items():
        actual = member(raw, name)
        n.require(type(actual) is type(expected) and actual == expected, "wrong " + name)
    ident = member(raw, "selected_weight_identity")
    keys = ("context_sha256", "checkpoint_sha256", "parameter_sha256")
    n.require(
        type(ident) is dict
        and set(ident) == {"family", "seed", "epoch", *keys}
        and ident["family"] == "P"
        and type(ident["seed"]) is int
        and ident["seed"] == seed
        and type(ident["epoch"]) is int
        and ident["epoch"] > 0
        and all(re.fullmatch(r"[0-9a-f]{64}", ident[k]) for k in keys)
        and ident["checkpoint_sha256"] == checkpoint
        and ident["parameter_sha256"] == member(raw, "parameter_sha256"),
        "frozen model metadata",
    )
    shape = member(raw, "raw_shape", level=2)
    nx, ny, nz = case.problem.mesh.element_counts
    n.require(
        (nx, ny, nz) in ((12, 6, 3), (24, 12, 6))
        and shape == [1, nz, ny, nx]
        and all(type(v) is int for v in shape),
        "wrong prediction shape",
    )
    values = member(raw, "raw_density", level=2)
    count = nx * ny * nz
    n.require(
        type(values) is list
        and len(values) == count
        and all(type(v) is float and 0 <= v <= 1 for v in values),
        "prediction values",
    )
    blob = struct.pack(f"<{count}f", *values)
    n.require(
        struct.unpack(f"<{count}f", blob) == tuple(values)
        and n.digest(blob) == member(raw, "raw_sha256", level=2),
        "prediction byte identity",
    )
    return blob, ident


def ordered(plan):
    """The E3 panel ordinal includes 18 references. Its arm directory uses query ordinal."""
    rows = plan["panel_rows"]
    n.require(len(rows) == 419 and len(plan["case_definitions"]) == 18, "E3 panel shape")
    refs = {row["case_id"]: row["ordinal"] for row in rows[:18]}
    n.require(len(refs) == 18 and set(refs.values()) == set(range(1, 19)), "reference order")
    out = []
    for number, row in enumerate(rows, 1):
        n.require(
            row["ordinal"] == number and row["kind"] == ("reference" if number <= 18 else "query"),
            "panel order",
        )
        if row["method"] not in ("Y/17", "Y/29", "Y/43"):
            continue
        cid = row["case_id"]
        out.append(
            dict(
                case_id=cid,
                seed=int(row["method"][2:]),
                query=number - 18,
                panel=number,
                reference=refs[cid],
                route=row["expected_route"],
            )
        )
    n.require(
        len(out) == 54
        and {(r["case_id"], r["seed"]) for r in out} == {(c, s) for c in refs for s in SEEDS},
        "wrong replay scope",
    )
    return out


def paths(row):
    number = row["query"]
    root = f"{PARENT}/{number:03}"
    inputs = [
        f"{root}/{key}" for key in ("binding.json", "stdout", "exit.json", "output/packet.json")
    ]
    audit = [f"{AUDIT}/reference-{row['reference']:03}.json", f"{AUDIT}/query-{number:03}.json"]
    return inputs, audit


def metadata(parent):
    """Read only the registered indexes and physical contract. Never open an arm packet here."""
    roots = (parent / E3, parent / (E3 + "-backup"))
    anchors = {}
    for name, signature in ANCHORS.items():
        z = dict(bytes=(roots[0] / name).stat().st_size, sha256=signature)
        anchors[name] = json.loads(both(roots, name, z))
    final = anchors["final-publication-index.json"]
    proof = anchors["final-publication-verification.json"]
    run = anchors["run-index.json"]
    handoff = anchors["final-handoff.json"]
    n.require(
        proof["final_index_sha256"] == ANCHORS["final-publication-index.json"]
        and proof["protected_report"] == RESULT
        and handoff["science_commit"] == SCIENCE
        and handoff["contract_sha256"] == PANEL
        and handoff["lease"]["state"] == "RELEASED",
        "original final custody",
    )
    for key in ("run-index.json", "contract.json"):
        n.require(final[key]["sha256"] == ANCHORS[key], "unbound index")
    panel = anchors["contract.json"]
    rows = ordered(panel)
    allowed = {}
    for row in rows:
        for subset in paths(row):
            for filename in subset:
                item = final[filename]
                n.require(
                    item == run[filename.removeprefix("run/")] and item["bytes"] > 0,
                    "inconsistent original run index",
                )
                allowed[filename] = item
    n.require(len(allowed) == 288, "input whitelist")
    return roots, panel, dict(rows=rows, anchors=ANCHORS, members=allowed)


class Archive:
    """One ordered, single-use view under a checked Q grant. References stay audit-only."""

    def __init__(self, parent, grant, role, directory, ticket):
        from topolab.experiment import ExperimentCase

        n.require(
            role in ("producer", "audit")
            and grant["role"] == role
            and grant["stage"] == "Q"
            and grant["scope"] == "E3_REPLAY_54",
            "wrong lease",
        )
        n.require(
            directory.resolve(strict=True) == directory
            and directory.name == role
            and directory.parents[3] == parent
            and directory.parent.name == "leases"
            and ticket == n.packet(directory / "claimed.json")
            and ticket["pid"] == os.getpid()
            and ticket["parent"] == os.getppid()
            and not (directory / "closed.json").exists()
            and ticket["lease"] == n.digest(n.read(directory / "grant.json"))
            and grant == n.packet(directory / "grant.json"),
            "missing or spent role ticket",
        )
        from p17_q_gate import grant_fields, validate_job

        job = directory.parents[1] / "receipts" / (role + "-01")
        spec, seal, _ = validate_job(job, ticket["registration"])
        n.require(
            spec["batch"] == role
            and ticket["lease"] == spec["grant"]
            and grant
            == grant_fields(
                role,
                seal["commit"],
                spec["freeze"],
                spec["approval"],
                spec["activation"],
                spec["producer"],
            ),
            "different archive grant",
        )
        self.directory = directory
        self.ticket = ticket
        n.put(directory / "view.json", ticket)
        roots, panel, scope = metadata(parent)
        n.require(n.digest(n.canonical(scope)) == grant["whitelist"], "grant scope")
        self.roots = roots
        self.members = scope["members"]
        self.rows = scope["rows"]
        self.cases = {}
        for item in panel["case_definitions"]:
            case = ExperimentCase.model_validate(item)
            n.require(
                case.problem.initial_density is None and case.case_id == item["case_id"],
                "problem override",
            )
            self.cases[case.case_id] = case
        n.require(set(self.cases) == {r["case_id"] for r in self.rows}, "case set")
        self.role = role
        self.count = 0
        self.models = {}
        self.references = {}

    def next(self, index):
        n.require(type(index) is int and index == self.count and 0 <= index < 54, "order or replay")
        n.require(
            not (self.directory / "closed.json").exists()
            and n.packet(self.directory / "view.json") == self.ticket
            and self.ticket["pid"] == os.getpid()
            and self.ticket["parent"] == os.getppid(),
            "reader has closed",
        )
        self.count += 1
        row = self.rows[index]
        case = self.cases[row["case_id"]]
        problem = n.canonical(case.problem.model_dump(mode="json"))
        seed = row["seed"]
        first, second = paths(row)

        def get(key):
            n.require(key in first or (self.role == "audit" and key in second), "reader role")
            return both(self.roots, key, self.members[key])

        binding = json.loads(get(first[0]))
        stream = get(first[1])
        exit_report = json.loads(get(first[2]))
        key = first[3]
        signature = self.members[key]["sha256"]
        n.require(
            binding["commit"] == SCIENCE
            and binding["contract_sha256"] == PANEL
            and binding["case_id"] == case.case_id
            and binding["method"] == f"Y/{seed}"
            and binding["problem_sha256"] == n.digest(problem)
            and exit_report["exit"] == exit_report["wait_status"] == 0
            and all(
                stream.count((json.dumps(k) + ": " + json.dumps(v)).encode("ascii")) == 1
                for k, v in dict(
                    case_id=case.case_id, method=f"Y/{seed}", row_sha256=signature
                ).items()
            ),
            "source arm receipt",
        )
        raw, identity = extract(get(key), case, seed, problem, binding["weight_sha256"])
        n.require(self.models.setdefault(seed, identity) == identity, "mixed checkpoint identity")
        if seed == 17:
            n.require(
                identity["checkpoint_sha256"]
                == "4473bedccc8cdacb5e9a4c61ff071125bf006f81fe6ba9b715d8926d7e0cef4e",
                "fixed P/17",
            )
        reference = None
        if self.role == "audit":
            ref = self.references.get(case.case_id)
            if ref is None:
                ref = json.loads(get(second[0]))
                self.references[case.case_id] = ref
            prior = json.loads(get(second[1]))
            reference = ref["terminal_compliance"]
            n.require(
                ref["phase"] == "reference"
                and ref["method"] == "uniform"
                and ref["ordinal"] == ref["panel_ordinal"] == row["reference"]
                and ref["case_id"] == prior["case_id"] == case.case_id
                and ref["attempt_accepted"]
                and not ref["fallback_occurred"]
                and math.isfinite(reference)
                and reference > 0
                and abs(reference - ref["reference_compliance"])
                <= 1e-9 * ref["reference_compliance"]
                and prior["reference_compliance"] == reference
                and prior["ordinal"] == row["query"]
                and prior["panel_ordinal"] == row["panel"]
                and prior["method"] == f"Y/{seed}"
                and prior["phase"] == "query"
                and prior["arm_runtime"]["worker_output_sha256"] == signature,
                "archived independent reference or witness mismatch",
            )
        receipt = dict(
            source=signature,
            model=identity,
            raw_sha256=n.digest(raw),
            problem_sha256=n.digest(problem),
            layout=row,
        )
        return RowInput(case, seed, raw, receipt, reference)

    def finish(self):
        n.require(
            self.count == 54
            and set(self.models) == set(SEEDS)
            and len({x["parameter_sha256"] for x in self.models.values()}) == 3
            and len(self.references) == (18 if self.role == "audit" else 0),
            "incomplete custody",
        )
        return dict(count=self.count, models=self.models, references=len(self.references))
