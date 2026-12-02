"""Authenticate both working copies used by the fixed P/17 custody replay."""

import hashlib
import json
import os
import stat
import subprocess
from pathlib import Path

import scientific_b1_history as history

INNER = Path("/private/tmp/topolab-staged-input-20261121")
INNER_COMMIT = "259766dbe6ee1598a6100e58fe2b669fd2907841"
PUBLIC_PLAN = "6c72973b963c9ab744458fcc4dc64c2c7b8d7315b2cc75a6b5fd46250a2f4d71"
PUBLIC_BUNDLE = "b5ffbe59de881707a2794118470c8c01fdef62e8860b668d91c9b312c3bb8f53"
PUBLIC_FREEZE = "87603950955b1d077f7e8c633bf17411fe5c87186f9b9aba2588e94f2bc27833"
STAGED = history.ROOT.parent / "staged-input-acceptance-20261121"
FORMAL = history.ROOT.with_name(history.ROOT.name + "-formal")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read_regular(path, *, private=False):
    require(path.resolve(strict=True) == path, "aliased historical path: " + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(fd)
        require(
            stat.S_ISREG(before.st_mode)
            and before.st_nlink == 1
            and before.st_uid == os.geteuid()
            and 0 <= before.st_size <= 16 * 1024**2
            and (not private or stat.S_IMODE(before.st_mode) == 0o600),
            "invalid historical file: " + str(path),
        )
        data = stream.read(before.st_size + 1)
        after = os.fstat(fd)
        closing = path.lstat()
    keys = ("st_dev", "st_ino", "st_mode", "st_uid", "st_nlink",
            "st_size", "st_mtime_ns", "st_ctime_ns")
    require(
        len(data) == before.st_size
        and all(getattr(before, k) == getattr(after, k) == getattr(closing, k) for k in keys),
        "historical file changed: " + str(path),
    )
    return data, (before.st_dev, before.st_ino)


def control(root, relative, expected):
    first, a = read_regular(root / relative, private=True)
    second, b = read_regular(root.with_name(root.name + "-backup") / relative, private=True)
    require(
        first == second and a != b and history.digest(first) == expected,
        "historical control pair differs: " + relative,
    )
    return json.loads(first)


def registered_inner_sources(issuer_plan):
    require(
        history.digest(history.canonical(issuer_plan)) == history.PLAN,
        "historical input issuer plan differs",
    )
    # The fixed B1 policy binds the public bundle; its public plan in turn
    # binds the strict registration certificate and that certificate's software freeze.
    bundle = control(FORMAL, "prior-public-bundle.json", PUBLIC_BUNDLE)["bundle"]
    plan = bundle["plan"]
    require(
        history.digest(history.canonical(plan)) == PUBLIC_PLAN
        and plan["runtime"]["cwd"] == str(INNER)
        and plan["formal_authority"] is False
        and len(plan["source_tree"]) == 74,
        "historical public plan differs",
    )
    registration = plan["binding"]["strict23_registration"]
    name = "public-registration-a1.json"
    require(registration["certificate_path"] == str(STAGED / name), "registration path differs")
    cert = control(STAGED, name, registration["certificate_sha256"])
    freeze_sha = cert["core_bundle"]["certificate"]["registered_context"]["authority_sha256"]
    require(freeze_sha == PUBLIC_FREEZE, "registered public software authority differs")
    freeze = control(STAGED, "software-main-freeze.json", freeze_sha)
    require(
        freeze["publication"]["main"] == INNER_COMMIT and len(freeze["sources"]) == 305,
        "staged registration software freeze differs",
    )
    combined = freeze["sources"].copy()
    for name, expected in plan["source_tree"].items():
        require(combined.setdefault(name, expected) == expected, "conflicting source pins: " + name)
    require(len(combined) == 306, "incomplete historical public source inventory")
    return combined


def git(checkout, *argv):
    return subprocess.check_output(["git", "--no-replace-objects", "-C", str(checkout), *argv])


def check_registered_sources(checkout, commit, expected):
    checkout = Path(checkout)
    require(checkout.resolve(strict=True) == checkout, "aliased historical checkout")
    require(
        git(checkout, "rev-parse", "--show-toplevel").decode().strip() == str(checkout)
        and git(checkout, "rev-parse", "HEAD").decode().strip() == commit,
        "historical checkout commit differs: " + str(checkout),
    )
    listing = git(checkout, "ls-tree", "-rz", "--full-tree", commit, "--", *sorted(expected))
    objects = {}
    for entry in listing.rstrip(b"\x00").split(b"\x00"):
        meta, name = entry.split(b"\t", 1)
        mode, kind, oid = meta.split()
        require(mode in {b"100644", b"100755"} and kind == b"blob", "invalid historical Git entry")
        objects[name.decode()] = oid.decode()
    require(objects.keys() == expected.keys(), "historical Git inventory differs")
    for name, pin in sorted(expected.items()):
        raw, _ = read_regular(checkout / name)
        require(history.digest(raw) == pin, "historical source digest differs: " + name)
        obj = b"blob " + str(len(raw)).encode() + b"\0" + raw
        require(
            hashlib.sha1(obj).hexdigest() == objects[name], "historical Git blob differs: " + name
        )
    return dict(
        checkout=str(checkout),
        commit=commit,
        members=len(expected),
        sources_sha256=history.digest(history.canonical(expected)),
    )


def verify_historical_sources(issuer_plan, *, staged_checkout=None):
    """The fixed-entry control lane may substitute only its isolated inner checkout."""
    sources = registered_inner_sources(issuer_plan)
    issuer = check_registered_sources(history.HISTORY, history.COMMIT, issuer_plan["source_tree"])
    checkout = INNER if staged_checkout is None else staged_checkout
    staged = check_registered_sources(checkout, INNER_COMMIT, sources)
    return dict(
        issuer=issuer,
        staged=staged,
        public_plan_sha256=PUBLIC_PLAN,
        public_software_freeze_sha256=PUBLIC_FREEZE,
    )
