"""File only metadata returned to the actual platform caller; never launch an experiment."""

import hashlib
import json
import re
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import p17_exposed18_native as n  # noqa: E402
import p17_exposed18_receipts as proof  # noqa: E402


def main():
    role, action, key, payload = sys.argv[1:]
    n.require(
        role in proof.ROLES
        and action in ("run", "verify", "reserve", "ack", "gate")
        and (role != proof.B or action in ("run", "verify", "gate"))
        and (role != proof.P or action not in ("verify", "gate"))
        and (
            key in ("start", "terminal", "exception")
            or (action == "gate" and key == "decision")
            or re.fullmatch(r"[0-9]{4}-(intent|returned)", key)
        ),
        "unregistered journal slot",
    )
    d = proof.OUTPUT / "journal" / (role + "-" + action)
    value = json.loads(payload)
    if key == "start":
        if role == proof.B and action == "run":
            proof.OUTPUT.mkdir(mode=0o700)
            (proof.OUTPUT / "journal").mkdir(mode=0o700)
        d.mkdir(mode=0o700)
    elif key == "terminal":
        count = value["count"]
        n.require(type(count) is int and 1 <= count <= 4096, "invalid terminal journal size")
        h = hashlib.sha256(n.read(d / "start.json"))
        for i in range(count):
            h.update(n.read(d / f"{i:04}-intent.json"))
            h.update(n.read(d / f"{i:04}-returned.json"))
        value["sha256"] = h.hexdigest()
    n.put(d / (key + ".json"), value)


if __name__ == "__main__":
    main()
