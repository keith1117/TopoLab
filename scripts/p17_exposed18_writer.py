"""Create and budget the complete E1 scientific row tree, including isolated arm records."""

import hashlib
import os
import stat
from pathlib import Path

import p17_exposed18_native as native
from p17_m2_scientific_orchestration import private_mkdir, scientific_row_writer

MIB = 1024**2
# Per arm, none of the private input views/weights may be placed under the scientific output tree.
ARM_LIMITS = {
    "role.sb": MIB,
    "binding.json": 65536,
    "dispatch.json": 65536,
    "first-trigger.json": 65536,
    "samples.json": 16 * MIB,
    "exit.json": 65536,
    "stdout": native.OUTPUT_CAP,
    "stderr": native.OUTPUT_CAP,
    "output/packet.json": 16 * MIB,
    "output/packet.json.density.f64le": 14_971_392,
}


def inventory(directory, limits, *, arm=False):
    directory = Path(directory)
    native.require(
        directory.resolve(strict=True) == directory and directory.is_dir(),
        "unbound scientific output tree",
    )
    count = total = high = 0
    commit = hashlib.sha256()

    def scan_failed(error):
        raise error

    for root, dirs, files in os.walk(directory, onerror=scan_failed):
        dirs.sort()
        files.sort()
        for name in dirs:
            native.require(not (Path(root) / name).is_symlink(), "aliased scientific directory")
        for name in files:
            path = Path(root) / name
            key = str(path.relative_to(directory))
            cap = limits["single_member_bytes_max"]
            if arm:
                native.require(key in ARM_LIMITS, "unregistered isolated arm output")
                cap = min(cap, ARM_LIMITS[key])
            st = path.lstat()
            native.require(
                stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size <= cap,
                "invalid scientific output file or size",
            )
            count += 1
            total += st.st_size
            high = max(high, st.st_size)
            native.require(
                count <= limits["files_max"] and total <= limits["total_bytes_max"],
                "scientific namespace limit exceeded",
            )
            raw = native.read(path, cap)
            commit.update(native.canonical([key, len(raw), native.digest(raw)]))
    return {
        "files": count,
        "bytes": total,
        "max_file_bytes": high,
        "inventory_sha256": commit.hexdigest(),
    }


def check_inventory(role_root, limits):
    return inventory(Path(role_root) / "rows", limits)


class ScientificWriter:
    def __init__(self, root, limits, raw_writer):
        self.root = Path(root)
        self.limits = limits
        self.raw_writer = raw_writer
        self.files = self.size = 0
        self.arm = None

    def capacity(self, count, size):
        native.require(
            self.files + count <= self.limits["files_max"]
            and self.size + size <= self.limits["total_bytes_max"],
            "scientific output capacity unavailable before dispatch/write",
        )

    def __call__(self, relative, packet):
        native.require(self.arm is None, "finish isolated arm before its scientific row")
        raw = native.canonical(packet)
        self.capacity(1, len(raw))
        desc = self.raw_writer(relative, packet)
        native.require(
            desc["byte_size"] == len(raw)
            and desc["sha256"] == native.digest(raw)
            and native.read(self.root / "rows" / relative, len(raw)) == raw,
            "scientific row write/readback differs",
        )
        self.files += 1
        self.size += len(raw)
        return desc

    def reserve_arm(self, path):
        native.require(
            self.arm is None
            and path.parent == self.root / "rows" / "arms"
            and not os.path.lexists(path)
            and max(ARM_LIMITS.values()) <= self.limits["single_member_bytes_max"],
            "arm output not fresh or member capacity too small",
        )
        self.capacity(len(ARM_LIMITS), sum(ARM_LIMITS.values()))
        self.arm = path

    def finish_arm(self, path):
        native.require(path == self.arm, "wrong isolated arm reservation")
        if os.path.lexists(path):
            actual = inventory(path, self.limits, arm=True)
            self.capacity(actual["files"], actual["bytes"])
            self.files += actual["files"]
            self.size += actual["bytes"]
        self.arm = None

    def closed_inventory(self):
        actual = check_inventory(self.root, self.limits)
        native.require(
            self.arm is None and actual["files"] == self.files and actual["bytes"] == self.size,
            "scientific file/byte accounting differs",
        )
        return actual


def scientific_writer(root, role, limits):
    """The role directory exists; every child below it is created by this entry."""
    root = Path(root)
    extra = {"scientific-producer": "arms", "scientific-auditor": "audit-costs"}[role]
    writer = scientific_row_writer(root, role, limits)
    try:
        private_mkdir(root / "rows" / extra)
    except OSError as exc:
        exc.scientific_row_stage = "BEFORE_PANEL"
        raise
    return ScientificWriter(root, limits, writer)
