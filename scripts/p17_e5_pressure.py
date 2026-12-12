"""Use identical pre-dispatch pressure and per-row recovery checks on both public arms."""

import ctypes
import os
import platform
import subprocess
import time
from collections import deque

import p17_e5_native as n


def samples():
    dll = ctypes.CDLL(None)
    stats = (ctypes.c_uint32 * 4)()
    count = ctypes.c_uint32(4)
    port = dll.mach_host_self()
    try:
        if (
            dll.host_statistics(port, 3, ctypes.byref(stats), ctypes.byref(count)) != 0
            or count.value != 4
        ):
            raise RuntimeError("host cpu counters")
    finally:
        if dll.mach_port_deallocate(ctypes.c_uint32.in_dll(dll, "mach_task_self_").value, port):
            raise OSError("mach_host_self release")
    pressure = ctypes.c_uint32(0)
    width = ctypes.c_size_t(4)
    rc = dll.sysctlbyname(
        b"kern.memorystatus_vm_pressure_level", ctypes.byref(pressure), ctypes.byref(width), None, 0
    )
    return dict(
        unix_ns=time.time_ns(),
        mono_ns=time.monotonic_ns(),
        load=os.getloadavg(),
        cpu=list(stats),
        pressure=None if rc else pressure.value,
    )


def host_counters():
    result = samples()
    lib = ctypes.CDLL(None)
    info = (ctypes.c_uint64 * 64)()
    count = ctypes.c_uint32(ctypes.sizeof(info) // 4)
    port = lib.mach_host_self()
    try:
        if (
            lib.host_statistics64(port, 4, ctypes.byref(info), ctypes.byref(count))
            or count.value < 32
        ):
            raise OSError("HOST_VM_INFO64")
    finally:
        if lib.mach_port_deallocate(ctypes.c_uint32.in_dll(lib, "mach_task_self_").value, port):
            raise OSError("mach_host_self release")
    result["page_size"] = os.sysconf("SC_PAGE_SIZE")
    result["vm"] = {
        k: int(info[i])
        for k, i in [
            ("pageins", 4),
            ("pageouts", 5),
            ("decompressions", 12),
            ("compressions", 13),
            ("swapins", 14),
            ("swapouts", 15),
        ]
    }
    return result


class Inadmissible(RuntimeError):
    pass


def change(a, b, key):
    v = b["vm"][key] - a["vm"][key]
    if v < 0:
        raise ValueError("nonmonotone " + key)
    return v


def span(a, b):
    delta = b["mono_ns"] - a["mono_ns"]
    if delta <= 0:
        raise ValueError("missing or reversed VM clock")
    return delta


def pressure_flags(sample, first, last):
    flags = []
    if sample["pressure"] not in (1, 2):
        flags.append("pressure")
    if sample["load"][0] >= 8:
        flags.append("load")
    if first is not None or last is not None:
        ns = span(first, last)
        for key, limit in (("swapouts", 4096), ("pageouts", 128)):
            if change(first, last, key) * 1000000000 >= ns * limit:
                flags.append(key)
    return flags


def stable(a, b):
    dt = span(a, b)
    ticks = [(y - x) % 2**32 for x, y in zip(a["cpu"], b["cpu"], strict=True)]
    return (
        len(ticks) == 4
        and sum(ticks) > 0
        and 100 * ticks[2] >= 65 * sum(ticks)
        and b["pressure"] == a["pressure"]
        and b["pressure"] in (1, 2)
        and b["load"][0] <= 7
        and b["load"][1] <= 7.5
        and 1000000000 <= dt <= 2000000000
        and change(a, b, "swapouts") <= 1500
        and change(a, b, "swapins") <= 1500
        and change(a, b, "pageouts") <= 32
    )


def watch_launch(current, first, last, record, take, pause, checkpoint, *, limit=45):
    flags = pressure_flags(current, first, last)
    check = dict(entry=current, flags=flags, ok=False, windows=[])
    total = sum(len(t["windows"]) for t in record)
    record.append(check)
    checkpoint()
    if flags:
        count = 0
        for _ in range(min(30, limit - total)):
            checkpoint()
            pause(1.0)
            measured = take()
            ok = stable(current, measured)
            check["windows"].append(dict(after=measured, stable=ok))
            current = measured
            count = count + 1 if ok else 0
            if count == 2:
                break
        else:
            raise Inadmissible("no stable host recovery inside public reservation")
    checkpoint()
    check["ok"] = True
    return check


def host():
    n.require(platform.system() == "Darwin" and platform.machine() == "arm64", "native Darwin")
    cpu = subprocess.check_output(
        ["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"], text=True, timeout=5
    ).strip()
    n.require(cpu == "Apple M2", "wrong CPU")
    return dict(cpu=cpu, os=platform.mac_ver()[0], architecture=platform.machine())


def census():
    result = subprocess.check_output(
        ["/bin/ps", "-Aww", "-o", "pid=,command="], text=True, timeout=6
    )
    return [
        int(line.split(None, 1)[0])
        for line in result.splitlines()
        if any(
            name in line
            for name in (
                "p17_exposed18_arm.py",
                "p17_q_replay.py",
                "p17_q_execute.py",
                "p17_e5_observer_controls.py",
            )
        )
    ]


def window():
    first = host_counters()
    time.sleep(4)
    last = host_counters()
    thermal = subprocess.run(
        ["/usr/bin/pmset", "-g", "therm"], capture_output=True, text=True, timeout=5
    )
    return dict(
        first=first,
        last=last,
        pressure_log=thermal.stdout,
        error=thermal.stderr,
        thermal_status=thermal.returncode,
        active=census(),
    )


def eligible(w):
    a, b = w["first"], w["last"]
    change_cpu = [(v - u) % 2**32 for u, v in zip(a["cpu"], b["cpu"], strict=True)]
    return (
        len(change_cpu) == 4
        and sum(change_cpu) > 0
        and change_cpu[2] * 100 >= 72 * sum(change_cpu)
        and span(a, b) >= 4_000_000_000
        and not w["active"]
        and a["pressure"] == b["pressure"]
        and b["pressure"] in (1, 2)
        and all(x["load"][0] <= 6 and x["load"][1] <= 7.5 for x in (a, b))
        and not w["thermal_status"]
        and not w["error"]
        and "No thermal warning" in w["pressure_log"]
        and "No performance warning" in w["pressure_log"]
    )


def valid(rows):
    if len(rows) != 4 or not all(eligible(t) for t in rows):
        return False
    first, last = rows[0]["first"], rows[-1]["last"]
    return (
        all(w["first"]["pressure"] == last["pressure"] for w in rows)
        and all(
            0 <= y["first"]["mono_ns"] - x["last"]["mono_ns"] < 1_500_000_000
            for x, y in zip(rows[:-1], rows[1:], strict=True)
        )
        and change(first, last, "pageouts") == 0
        and change(first, last, "swapouts") == 0
        and change(first, last, "swapins") <= 3000
    )


def admit(dest, signature, count):
    """No trial measurement or scientific access occurs during host qualification."""
    device = host()
    recent = deque(maxlen=4)
    n.require(dest.is_dir() and not (dest / "ready.json").exists(), "existing admission")
    for index in range(count):
        item = window()
        recent.append(item)
        rows = list(recent)
        ok = valid(rows)
        n.put(dest / f"{index:04}.json", item)
        if ok or index % 16 == 0:
            print(
                index,
                ok,
                round(item["last"]["load"][0], 2),
                item["last"]["pressure"],
                change(item["first"], item["last"], "pageouts"),
                flush=True,
            )
        if ok:
            n.put(
                dest / "ready.json",
                dict(signature=signature, host=device, windows=rows, count=index + 1),
            )
            return True
    return False


def check_admission(path, signature, stamp):
    record = n.packet(path)
    tail = record["windows"][-1]["last"]
    n.require(
        record["signature"] == signature
        and valid(record["windows"])
        and record["host"]["cpu"] == "Apple M2"
        and record["host"]["architecture"] == "arm64"
        and -1_000_000 <= stamp - tail["unix_ns"] < 30_000_000_000,
        "invalid admission",
    )
    return record
