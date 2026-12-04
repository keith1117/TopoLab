"""Copy and read back the two independently allocated E1 evidence trees."""

import hashlib
import json
import os
import shutil
import stat
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

from p17_exposed18_native import canonical, write_new

MIB = 2**20
GIB = 2**30
# R5 ground truth plus both E1 output registrations and 512 control files.
MAX_FILES = 37156 + 2048 + 1024 + 512
MAX_BYTES = 12 * GIB


class ArchiveConflict(ValueError):
    """An existing archived member disagrees with the unchanged source."""


def regular(stream):
    s = os.fstat(stream.fileno())
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        raise ValueError("evidence member must be a single-link regular file")
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns


def open_input(path):
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError("aliased evidence input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    return os.fdopen(fd, "rb")


def sha(path):
    with open_input(path) as stream:
        identity = regular(stream)
        h = hashlib.file_digest(stream, "sha256").hexdigest()
        if regular(stream) != identity or path.lstat().st_ino != identity[1]:
            raise ValueError("evidence changed during readback")
        return identity, h


def copy_member(src, left, right):
    # A completed physical copy may be reused after interruption. Existing differing bytes
    # are evidence and cause a conflict, never a truncate or overwrite.
    for target in (left, right):
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if target.parent.resolve(strict=True) != target.parent:
            raise ValueError("aliased archive directory")
    with open_input(src) as inp, ExitStack() as opened:
        original = regular(inp)
        outputs = [
            opened.enter_context(p.open("xb")) for p in (left, right) if not os.path.lexists(p)
        ]
        digest = hashlib.sha256()
        while chunk := inp.read(MIB):
            digest.update(chunk)
            for stream in outputs:
                stream.write(chunk)
        if regular(inp) != original or src.lstat().st_ino != original[1]:
            raise ValueError("source changed during copy")
        for stream in outputs:
            stream.flush()
            os.fsync(stream.fileno())
    a, ah = sha(left)
    b, bh = sha(right)
    if len({a[:2], b[:2], original[:2]}) != 3 or {a[2], b[2]} != {original[2]}:
        raise ArchiveConflict("copy identity or length differs: " + str(src))
    if ah != bh or ah != digest.hexdigest():
        raise ArchiveConflict("archive bytes failed readback: " + str(src))
    return {"sha256": ah, "bytes": a[2]}


def sync_tree_dirs(roots, relative_names):
    directories = {Path(".")}
    for name in relative_names:
        directories.update(Path(name).parents)
    for root in roots:
        for subdir in sorted(directories, key=lambda p: len(p.parts), reverse=True):
            fd = os.open(root / subdir, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)


def members(root):
    def fail(error):
        raise error

    for directory, dirs, files in os.walk(root, followlinks=False, onerror=fail):
        parent = Path(directory)
        if any((parent / name).is_symlink() for name in dirs):
            raise ValueError("unexpected linked output directory")
        for name in sorted(files):
            path = parent / name
            if not stat.S_ISREG(path.lstat().st_mode):
                raise ValueError("unexpected non-regular evidence member")
            yield path.relative_to(root).as_posix()


def copy_tree(source, left, right):
    if any(not p.is_absolute() or p != p.resolve() for p in (source, left, right)):
        raise ValueError("noncanonical archive path")
    if not source.is_dir() or any(
        x == y or x in y.parents or y in x.parents
        for x, y in ((source, left), (source, right), (left, right))
    ):
        raise ValueError("archive destinations overlap")
    left.mkdir(mode=0o700, exist_ok=True)
    right.mkdir(mode=0o700, exist_ok=True)
    entries = {}
    size = 0
    for rel in members(source):
        src = source / rel
        size += src.lstat().st_size
        if len(entries) >= MAX_FILES or size > MAX_BYTES:
            raise ValueError("archive exceeded the registered inventory envelope")
        entries[rel] = copy_member(src, left / rel, right / rel)
    if not entries or any(set(members(root)) != entries.keys() for root in (source, left, right)):
        raise ArchiveConflict("final archive member inventory differs: " + str(source))
    sync_tree_dirs((left, right), entries)
    return entries


def public_capacity(work, registered_roots):
    """Time the actual dual-copy and verification operations on synthetic material."""
    dev = work.stat().st_dev
    if any(root.stat().st_dev != dev for root in registered_roots):
        raise ValueError("public capacity fixture and archive must cover the same volume")
    free = shutil.disk_usage(work).free
    if free < 3 * MAX_BYTES:
        raise ValueError("insufficient space for workspace, two archives and registered overhead")
    with tempfile.TemporaryDirectory(dir=work) as name:
        directory = Path(name)
        rates = {}
        for label, count, length in (("metadata", 768, 512), ("large", 6, 16 * MIB)):
            source = directory / label
            source.mkdir()
            block = hashlib.shake_256(label.encode()).digest(length)
            for i in range(count):
                (source / f"{i:04}").write_bytes(block)
            start = time.monotonic()
            index = copy_tree(
                source, directory / (label + "-first"), directory / (label + "-second")
            )
            elapsed = time.monotonic() - start
            if len(index) != count or sum(row["bytes"] for row in index.values()) != count * length:
                raise ValueError("synthetic archive inventory differs")
            rates[label] = {
                "count": count,
                "bytes_each": length,
                "wall_seconds": elapsed,
                "verified_index_sha256": hashlib.sha256(canonical(index)).hexdigest(),
            }
    # Add the small-file and large-byte terms, with a separate 24-second closeout allocation.
    small = rates["metadata"]
    big = rates["large"]
    seconds = MAX_FILES * small["wall_seconds"] / small["count"] + MAX_BYTES * big[
        "wall_seconds"
    ] / (big["count"] * big["bytes_each"])
    return {
        "status": "PASS" if seconds + 24 <= 240 else "STOP_ARCHIVE_HEADROOM",
        "measured": rates,
        "projected_copy_seconds": seconds,
        "closeout_reserved_seconds": 24,
        "file_envelope": MAX_FILES,
        "byte_envelope": MAX_BYTES,
        "free_bytes": free,
        "scope": "same-volume projection; actual archive clock remains binding",
    }


def archive_run(source, primary, backup, token):
    if (
        source.name != "topolab-exposed18-output-e2"
        or token != "p17-y-midplane-exposed18-20261204-e2"
    ):
        raise ValueError("unregistered run or destination")
    if primary.name != token or backup != primary.with_name(token + "-backup"):
        raise ValueError("invalid target pair")
    start = time.monotonic()
    roots = (primary, backup)
    active = "run"
    fragments = {}
    try:
        index = copy_tree(source, primary / active, backup / active)
    except ArchiveConflict as exc:
        # Keep both original attempts in place. Preserve what each side actually contained
        # under separate, byte-verified names before making the complete recovery copy.
        for root in roots:
            (root / "run-fragments").mkdir(mode=0o700, exist_ok=True)
        for name, old in zip(("observed-primary", "observed-backup"), roots, strict=True):
            part = old / "run"
            captured = {}
            if part.exists() and next(members(part), None) is not None:
                captured = copy_tree(part, *(root / "run-fragments" / name for root in roots))
            fragments[name] = captured
        active = "run-verified-recovery"
        original = canonical({"source_conflict": str(exc), "fragments": fragments})
        for root in roots:
            path = root / "run-fragment-index.json"
            if not path.exists():
                write_new(path, original)
            elif sha(path)[1] != hashlib.sha256(original).hexdigest():
                raise ValueError("preserved original archive failure changed") from exc
        index = copy_tree(source, *(root / active for root in roots))
    raw = (json.dumps(index, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
    index_name = "run-index.json" if active == "run" else "run-recovery-index.json"
    for root in roots:
        path = root / index_name
        if path.exists():
            if sha(path)[1] != hashlib.sha256(raw).hexdigest():
                raise ValueError("existing run index differs; preserve for recovery")
        else:
            write_new(path, raw)
    if sha(primary / index_name)[1] != sha(backup / index_name)[1]:
        raise ValueError("final index mismatch")
    return {
        "members": len(index),
        "bytes": sum(v["bytes"] for v in index.values()),
        "archive_tree": active,
        "index_file": index_name,
        "index_sha256": hashlib.sha256(raw).hexdigest(),
        "observed_seconds": time.monotonic() - start,
    }
