"""Verify the current executable tree and the E2 public-control implementation."""

import ast
import ctypes
import hashlib
import json
import os
import re
import sys
from importlib import metadata
from pathlib import Path

from p17_exposed18_native import digest, require

# The baseline below includes all tracked scripts, numerical packages and locked
# dependencies except these formal-only paths, the new fee gate and the three
# functions entered solely by formal production, audit or archive.
FORMAL_ONLY = {
    "p17_exposed18_runtime.py",
    "p17_exposed18_journal.py",
    "p17_exposed18_caller.js",
    "p17_exposed18_closeout.py",
    "p17_exposed18_reader.py",
}
NEW_REVIEW = {
    "p17_exposed18_fee_caller.js",
    "p17_exposed18_fee_release.py",
    "p17_exposed18_public_fees.py",
    "p17_exposed18_reuse_software.py",
    "p17_exposed18_reuse_controls.py",
}
FORMAL_FUNCTION = {
    "p17_exposed18_archive.py": "archive_run",
    "p17_exposed18_producer.py": "produce",
    "p17_exposed18_independent.py": "audit_panel",
}

# Computed from the original E2 source commit, 5cfbd384.
E2_PUBLIC_SOURCES = "bb592918b06f0e4df8785813bc7f35b54d764f3b604851039083e0a835650dda"


def object_id(kind, raw):
    return hashlib.sha1(kind + b" " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def source_signature(entries, source):
    retained = {}
    for name, (_, blob) in entries.items():
        if name in {"uv.lock", "pyproject.toml"} or name.startswith(("src/", "scripts/")):
            leaf = Path(name).name
            if name == "scripts/" + leaf and leaf in FORMAL_ONLY | NEW_REVIEW:
                continue
            if name == "scripts/p17_exposed18_receipts.py":
                # public_lane reads only these identity/role constants and the
                # historical public registration function from the receipts module.
                names = {
                    "ROOT",
                    "CONTRACT",
                    "CONTRACT_SHA",
                    "PUBLIC_REGISTRATION",
                    "PUBLIC_REGISTRATION_SHA",
                    "ATTEMPT",
                    "P",
                    "A",
                }
                module = ast.parse(source(name))
                module.body = [
                    node
                    for node in module.body
                    if isinstance(node, ast.Import | ast.ImportFrom)
                    or (
                        isinstance(node, ast.Assign)
                        and any(isinstance(t, ast.Name) and t.id in names for t in node.targets)
                    )
                    or (isinstance(node, ast.FunctionDef) and node.name == "public_registration")
                ]
                blob = digest(ast.dump(module, include_attributes=False).encode())
            elif name == "scripts/" + leaf and leaf in FORMAL_FUNCTION:
                module = ast.parse(source(name))
                module.body = [
                    node
                    for node in module.body
                    if not (
                        isinstance(node, ast.FunctionDef) and node.name == FORMAL_FUNCTION[leaf]
                    )
                ]
                blob = digest(ast.dump(module, include_attributes=False).encode())
            retained[name] = blob
    raw = json.dumps(retained, sort_keys=True, separators=(",", ":")).encode()
    return digest(raw)


def tree_id(listing):
    root = {}
    for name, entry in listing.items():
        path = Path(name)
        require(
            path.as_posix() == name and not path.is_absolute() and ".." not in path.parts,
            "invalid Git manifest path",
        )
        mode, blob = entry
        require(
            mode in ("100644", "100755") and re.fullmatch(r"[0-9a-f]{40}", blob), "invalid Git leaf"
        )
        tree = root
        for parent in path.parts[:-1]:
            tree = tree.setdefault(parent, {})
        tree[path.name] = (mode, blob)

    def pack(tree):
        nodes = []
        for name, entry in tree.items():
            encoded = name.encode()
            folder = isinstance(entry, dict)
            mode, oid = ("40000", pack(entry)) if folder else entry
            sort_key = encoded + (b"/" if folder else b"")
            nodes.append((sort_key, mode.encode() + b" " + encoded + b"\0" + bytes.fromhex(oid)))
        return object_id(b"tree", b"".join(row for _, row in sorted(nodes)))

    return pack(root)


def current_commit(repo):
    git = repo / ".git"
    head = (git / "HEAD").read_text().strip()
    if head.startswith("ref: "):
        ref = head[5:]
        require(ref.startswith("refs/heads/") and ".." not in Path(ref).parts, "unexpected ref")
        if (git / ref).is_file():
            head = (git / ref).read_text().strip()
        else:
            packed = (git / "packed-refs").read_text().splitlines()
            matches = [line.split()[0] for line in packed if line.endswith(" " + ref)]
            require(len(matches) == 1, "unresolved checkout head")
            head = matches[0]
    require(re.fullmatch(r"[0-9a-f]{40}", head), "invalid checkout revision")
    return head


def verify_checkout(repo, software, base):
    sha = current_commit(repo)
    commit = bytes.fromhex(software["commit_object_hex"])
    require(object_id(b"commit", commit) == sha, "Git commit bytes differ from checkout")
    headers = commit.split(b"\n\n", 1)[0].splitlines()
    parents = [h[7:].decode() for h in headers if h.startswith(b"parent ")]
    require(parents == [base], "registered protected parent differs")
    listing = software["tree_listing"]
    tree = tree_id(listing)
    require(headers[0] == b"tree " + tree.encode(), "source inventory differs from committed tree")

    def read(name):
        path = repo / name
        require(path.resolve(strict=True) == path and path.is_file(), "aliased source: " + name)
        return path.read_bytes()

    tracked = {s for s in listing if s.startswith(("src/", "scripts/"))}
    for name in sorted(tracked | {"uv.lock", "pyproject.toml"}):
        require(object_id(b"blob", read(name)) == listing[name][1], "working file differs: " + name)
    for folder in ("scripts", "src"):
        for path in (repo / folder).rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                require(
                    path.relative_to(repo).as_posix() in tracked, "untracked source: " + str(path)
                )
    signature = source_signature(listing, read)
    require(
        signature == E2_PUBLIC_SOURCES, "E2 public implementation or numerical dependency changed"
    )
    return sha, tree, signature


def runtime(repo, contract):
    frozen = contract["runtime"]
    exe = repo / ".venv/bin/python"
    physical = Path(frozen["python_physical"])
    host = os.uname()
    size = ctypes.c_size_t(256)
    brand = ctypes.create_string_buffer(size.value)
    require(
        ctypes.CDLL(None).sysctlbyname(
            b"machdep.cpu.brand_string", brand, ctypes.byref(size), None, 0
        )
        == 0,
        "cannot read physical CPU brand",
    )
    require(
        host.sysname == "Darwin" and host.machine == "arm64" and brand.value == b"Apple M2",
        "public M2 host differs",
    )
    require(
        os.path.samefile(sys.executable, exe)
        and Path(sys.executable) == exe
        and exe.resolve() == physical
        and digest(physical.read_bytes()) == frozen["python_sha256"]
        and sys.version == frozen["python_version"]
        and sys.flags.isolated
        and sys.dont_write_bytecode,
        "registered interpreter or flags differ",
    )
    require(
        sys.orig_argv[:-1]
        == [
            frozen["python_startup_entry"],
            "-I",
            "-B",
            str(repo / "scripts/p17_exposed18_fee_release.py"),
        ],
        "actual process entry differs",
    )
    require(
        digest(Path(frozen["python_startup_entry"]).read_bytes()) == frozen["python_startup_sha256"]
        and digest((repo / ".venv/pyvenv.cfg").read_bytes()) == frozen["pyvenv_cfg_sha256"]
        and digest((repo / "uv.lock").read_bytes()) == frozen["lock_sha256"],
        "locked native environment differs",
    )
    require(
        all(os.environ.get(k) == v for k, v in frozen["threads"].items())
        and all(metadata.version(k) == v for k, v in frozen["distributions"].items()),
        "registered package version or thread environment differs",
    )
    origins = {}
    for group in ("import_origins", "native_origins"):
        for module, entry in frozen[group].items():
            suffix = Path(entry["origin"]).relative_to(frozen["cwd"])
            origin = repo / suffix
            origins[module] = digest(origin.read_bytes())
            require(origins[module] == entry["sha256"], "native module changed: " + module)
    return dict(
        cpu=brand.value.decode(),
        machine=host.machine,
        python_sha256=frozen["python_sha256"],
        executable=str(exe),
        lock_sha256=frozen["lock_sha256"],
        origins=origins,
        threads=frozen["threads"],
        distributions=frozen["distributions"],
    )
