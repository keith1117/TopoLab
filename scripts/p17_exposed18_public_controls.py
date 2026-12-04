"""Two finite public process controls for the real native observer."""

import json
import os
import time
from pathlib import Path

import p17_exposed18_native as native

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / ".venv/bin/python"
MARKER = b"PUBLIC_FIRST_WRITE_ERROR\n"
BLOCKS = 70
BLOCK_BYTES = 65536
CONTROL_EXIT = 23
DENIAL_EXIT = 77
KINDS = ("output-overrun", "group-denied")
IDENTIFY = """
import json, os, time
identity = dict(pid=os.getpid(), ppid=os.getppid(), pgid=os.getpgrp(), sid=os.getsid(0),
                uid=os.getuid(), euid=os.geteuid())
print(json.dumps(identity), flush=True)
"""
WRITE = f"""
os.write(2, {MARKER!r})
for _ in range({BLOCKS}):
    remaining = memoryview(b'q' * {BLOCK_BYTES})
    while remaining:
        remaining = remaining[os.write(2, remaining):]
time.sleep(5)
raise SystemExit(7)
"""
DENIAL = """
import errno, json, os, signal, sys
target = int(sys.argv[1])
result = dict(pid=os.getpid(), ppid=os.getppid(), pgid=os.getpgrp(), sid=os.getsid(0),
              uid=os.getuid(), euid=os.geteuid(), target_pgid=target, signal=int(signal.SIGKILL))
if target <= 1 or target in (result['pid'], result['pgid'], result['ppid']):
    raise ValueError("invalid group fixture target")
try:
    os.killpg(target, signal.SIGKILL)
except OSError as error:
    result.update(operation='killpg', outcome='error', error_type=type(error).__name__,
                  errno=error.errno, description=str(error))
    print(json.dumps(result), flush=True)
    raise SystemExit(77 if error.errno == errno.EPERM else 78)
result.update(operation='killpg', outcome='sent')
print(json.dumps(result), flush=True)
raise SystemExit(79)
"""


def denial_profile(checkout):
    # The scientific arm uses the same target-self signal rule. This fixture
    # needs the interpreter and standard library, no data or writable files.
    runtime = [
        checkout / ".venv",
        "/Library/Frameworks/Python.framework/Versions/3.12",
        "/System",
        "/usr/lib",
        "/usr/share",
        "/Library/Apple",
        "/private/var/db/dyld",
        "/private/var/db/timezone",
        "/dev",
    ]
    paths = "\n".join(f"(subpath {json.dumps(str(p))})" for p in runtime)
    return (
        '(version 1)\n(deny default)\n(import "dyld-support.sb")\n'
        "(allow mach-bootstrap syscall*)\n(allow signal (target self))\n"
        "(allow sysctl-read)\n(allow process-exec)\n(allow file-read-metadata)\n"
        "(allow mach-lookup)\n(allow file-read* file-map-executable\n" + paths + ")\n"
    ).encode("ascii")


def subject_argv(executable, kind):
    if kind not in KINDS:
        raise ValueError("unknown public process control")
    program = IDENTIFY + (WRITE if kind == "output-overrun" else "time.sleep(10)\n")
    return [str(executable), "-I", "-B", "-c", program]


def denial_argv(executable, policy, pgid):
    return [
        "/usr/bin/sandbox-exec",
        "-f",
        str(policy),
        str(executable),
        "-I",
        "-B",
        "-c",
        DENIAL,
        str(pgid),
    ]


def observe_control(lane, kind, context):
    """Return the stopped control's actual native status to its own caller."""
    if kind not in KINDS:
        raise ValueError("unregistered process control")
    subject = lane / kind / "subject"
    subject.mkdir(mode=0o700)
    deadline = context["deadline_monotonic"]
    kwargs = {}
    if kind == "group-denied":
        helper = lane / kind / "restricted"
        helper.mkdir(mode=0o700)
        policy = helper / "role.sb"
        native.write_new(policy, denial_profile(ROOT))

        def check_group(pgid):
            # The native caller holds this unreaped, freshly isolated child.
            # Never signal a parent's group, a sampled descendant or an external PID.
            if pgid <= 1 or pgid == os.getpgrp() or pgid != os.getpgid(pgid):
                raise ValueError("group is not the held fixture child's private group")
            helper_result = native.observe(
                denial_argv(EXE, policy, pgid),
                cwd=ROOT,
                env=dict(os.environ),
                directory=helper,
                deadline=deadline,
                family=True,
                max_members=1,
            )
            return {
                "target_pgid": pgid,
                "policy_sha256": native.digest(native.read(policy)),
                "helper_wait_status": helper_result["wait_status"],
                "helper_exit_sha256": native.digest(native.read(helper / "exit.json")),
                "helper_stdout_sha256": native.digest(native.read(helper / "stdout")),
            }

        kwargs["on_stop_group_check"] = check_group
        local_deadline = min(time.monotonic() + 1.0, deadline)
    else:
        local_deadline = deadline
    native.put(
        subject / "scope.json",
        {
            "kind": kind,
            "commit": context["commit"],
            "contract_sha256": context["contract_sha256"],
            "deadline_monotonic": local_deadline,
        },
    )
    record = native.observe(
        subject_argv(EXE, kind),
        cwd=ROOT,
        env=dict(os.environ),
        directory=subject,
        deadline=local_deadline,
        family=True,
        max_members=1,
        **kwargs,
    )
    return {
        "status": "STOPPED_PUBLIC_SUBJECT"
        if record["interruption"]
        else "PUBLIC_SUBJECT_COMPLETED",
        "stage": context["stage"],
        "kind": kind,
        "commit": context["commit"],
        "contract_sha256": context["contract_sha256"],
        "subject_original_sha256": native.digest(native.read(subject / "exit.json")),
    }


if __name__ == "__main__":
    raise SystemExit("invoke the registered public lane")
