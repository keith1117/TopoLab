"""Materialize isolated E5 workers from protected source without modifying any E3 file."""

import argparse
import ast
import hashlib
import json
import subprocess
from pathlib import Path

FROZEN = "0674cd898c772fc424d37e5ca221cf633d0356ce65fb6f692366a447ce76a864"
LIBRARY = "0b4447a355201c024d428b4d687632976375a89664ea9d7e5e485029d6f18c35"
BRIDGE = "087094397bc5ec61e045940b5bc1ecf79841284e33d61116d40f9b59b4e6fc18"
SLEEF = {
    "sleef.h": "99b3bfbdfc0e8e1e01e33a27e4fa718ce12d56bf3c4fdc172d590e1f47245f7e",
    "libsleef.a": "8e4c543d06fbb8505b2b2090ef2019b6ab275e99ff64373c5214943c5de84ad5",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, label):
    if not condition:
        raise ValueError(label)


def source(root, name):
    p = root / name
    require(p.is_relative_to(root) and p.resolve(strict=True) == p, "source alias")
    return p.read_bytes()


def change(raw, entry):
    """Apply ordered zero-based replacements. Both file identities must match."""
    require(digest(raw) == entry["base"], "worker base")
    lines = raw.decode().splitlines()
    result = []
    pos = 0
    for part in entry["edits"]:
        start, stop = part["start"], part["stop"]
        require(pos <= start <= stop <= len(lines), "source interval")
        result.extend(lines[pos:start])
        result.extend(part["lines"])
        pos = stop
    result.extend(lines[pos:])
    new = ("\n".join(result) + "\n").encode()
    require(digest(new) == entry["sha256"], "worker transformation")
    return new


def function_bytes(raw, name):
    nodes = [node for node in ast.parse(raw).body if getattr(node, "name", None) == name]
    require(len(nodes) == 1, f"wrong definition count for {name}")
    node = nodes[0]
    start = min([node.lineno] + [item.lineno for item in node.decorator_list])
    return b"".join(raw.splitlines(keepends=True)[start - 1 : node.end_lineno])


def verify(root, core, variant):
    """Hash every bound function including its decorators, indentation and line endings."""
    require(variant in ("D", "I"), "worker variant")
    identity = digest(json.dumps(core, sort_keys=True, separators=(",", ":")).encode())
    require(identity == FROZEN, "frozen I numerical identity")
    modules = {}
    for key, expected in core["modules"].items():
        if key == "src/topolab/p17_initial.py" and variant == "D":
            require(not (root / key).exists(), "unexpected active code")
            continue
        modules[key] = digest(source(root, key))
        require(modules[key] == expected, key)
    functions = {}
    key = "exact_functions" if variant == "I" else "inactive_exact_functions"
    for name, desc in core[key].items():
        raw = source(root, desc["parent"])
        functions[name] = digest(function_bytes(raw, name))
        require(functions[name] == desc["sha256"], name)
    return dict(identity=identity, modules=modules, functions=functions)


def stage(root, dest, variant):
    """Copy only public sources and the checkpoint schema into a brand-new worker tree."""
    require(variant in ("D", "I"), "unknown variant")
    require(root.resolve() == root and dest.resolve() == dest, "source or target alias")
    native = root / "native/p17/e5"
    recipe = json.loads(source(native, "overlay.json"))
    core = json.loads(source(native, "numerics.json"))
    require(recipe["core"] == FROZEN, "source overlay identity")
    selector = source(root, "scripts/p17_e5_selector.py")
    require(digest(selector) == core["selector"], "selector")
    dest.mkdir(mode=0o700)
    selected = {}
    for name, expected in {**recipe["immutable"], **recipe["additional"]}.items():
        raw = source(root, name)
        require(digest(raw) == expected, name)
        if name == "src/topolab/p17_initial.py" and variant == "D":
            continue
        selected[name] = raw
    for name, patch in recipe["common"].items():
        selected[name] = change(source(root, name), patch)
    if variant == "I":
        patch = recipe["active"]
        selected[patch["path"]] = change(selected[patch["path"]], patch)
    selected["src/topolab/e4_fixed.py"] = source(native, "fixed.py")
    for key, raw in selected.items():
        path = dest / key
        require(path.is_relative_to(dest) and path.resolve() == path, "worker destination")
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with path.open("xb") as stream:
            stream.write(raw)
    result = verify(dest, core, variant)
    result["sources"] = {name: digest(raw) for name, raw in selected.items()}
    return result


def compile_bridge(root, deps, destination):
    """Use the exact public A dependencies. No model files are used by the build."""
    require(destination.resolve() == destination and not destination.exists(), "bridge exists")
    for name, expected in SLEEF.items():
        require(digest(source(deps, name)) == expected, name)
    code = root / "native/p17/e5/context.c"
    require(digest(source(code.parent, code.name)) == BRIDGE, "C source")
    cmd = [
        "xcrun",
        "clang",
        "-arch",
        "arm64",
        "-std=c17",
        "-O2",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-ffp-contract=off",
        "-fno-fast-math",
        "-DE5_SLEEF",
        "-fPIC",
        "-dynamiclib",
        "-Wl,-install_name,@rpath/topolab_e5_cpu.dylib",
        "-Wl,-dead_strip,-exported_symbol,_context_cpu",
        "-isystem",
        str(deps),
        str(code),
        str(deps / "libsleef.a"),
        "-framework",
        "Accelerate",
        "-o",
        str(destination),
    ]
    subprocess.run(cmd, check=True)
    require(digest(source(destination.parent, destination.name)) == LIBRARY, "bridge identity")
    return dict(compile=cmd, library=LIBRARY, bridge=BRIDGE, sleef=SLEEF)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    parser.add_argument("dependencies", type=Path)
    opts = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    opts.dest.mkdir(mode=0o700)
    assembly = {name: stage(root, opts.dest / name, name) for name in ("D", "I")}
    lib = root / ".venv/lib/topolab_e5_context.dylib"
    assembly["native"] = compile_bridge(root, opts.dependencies, lib)
    with (opts.dest / "build.json").open("x") as out:
        json.dump(assembly, out, sort_keys=True, indent=2)
    print(FROZEN, LIBRARY)


if __name__ == "__main__":
    main()
