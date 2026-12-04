"""The E1 role view is derived from the historical B1 issuer after replaying this B."""

import copy
import json
import os
import sys
from pathlib import Path

import p17_exposed18_native as n
import p17_exposed18_receipts as receipts
import p17_m2_scientific_independent as r5
import p17_m2_source_verified_input as verified
import scientific_b1_history as history
from p17_y_midplane_replay_chain import verify_historical_sources

AUTHORITY = object()


class ExposedReader(r5.CheckedScientificInput):
    """Use the existing no-follow physical reader and one exclusive E1 lease."""

    def __init__(self, binding, contract, *, authority):
        n.require(authority is AUTHORITY, "replay source and B evidence to obtain a reader")
        super().__init__(binding, contract, _authority=r5._SCIENCE_AUTHORITY)

    def _reader_identity(self):
        return receipts.FORMAL_ATTEMPT

    def _reader_source_digest(self):
        return n.digest(Path(__file__).read_bytes())

    def _reader_root(self, root):
        n.require(
            str(root)
            == self._scientific_contract["acquisition"]["content_root"]
            == self._binding["verified_plan"]["content_root"]
            == self._binding["root"],
            "historical source path differs",
        )
        return root

    def _reader_lease_path(self, root):
        # These two failed historical leases stay held. R5's successor lease was released.
        for old in self._scientific_contract["retained_reader"]:
            prior = root.with_name(root.name + old["suffix"])
            r5.verify_stopped_reader(root, prior, old)
        n.require(
            not os.path.lexists(root.with_name(root.name + ".r5.cooperative-reader.lease")),
            "R5 reader unexpectedly held",
        )
        return root.with_name(
            root.name + "." + receipts.FORMAL_ATTEMPT + ".cooperative-reader.lease"
        )

    def _reader_argv(self, action, role):
        n.require(
            not self._reader_failed
            and role in self._binding["role_views"]
            and action in ("public-consumer", "reader-ack"),
            "reader action not admitted",
        )
        return r5.startup_argv(
            receipts.argv(role, "payload" if action == "public-consumer" else "ack-child"),
            self._scientific_contract["runtime"],
        )


def grant(contract, commit, role):
    n.require(role in (receipts.P, receipts.A), "no scientific grant before role admission")
    b = receipts.b_admission(contract, commit)
    n.require(
        b["source_main"] == commit
        and b["scientific_contract_sha256"] == receipts.FORMAL_CONTRACT_SHA
        and b["actual_final_verifier_exit_observed"] is True,
        "current B required before any scientific grant",
    )
    certificate = history.verify_certificate(history.PLAN, history.VERSION)
    issuer = verified.checked_acquisition_issuer(certificate)
    n.require(
        issuer is not None
        and type(certificate).__module__ == verified.B1_ISSUER_MODULE
        and type(certificate) is issuer.CheckedAcquisitionInput
        and issuer.REGISTERED_IDENTITY == verified.B1_IDENTITY,
        "historical B1 issuer required",
    )
    bound = copy.deepcopy(certificate._binding)
    verify_historical_sources(bound["verified_plan"])
    n.require(
        bound["plan_sha256"] == n.digest(n.canonical(bound["verified_plan"])) == history.PLAN
        and bound["version_id"] == n.digest(n.canonical(bound["manifest"])) == history.VERSION
        and bound["root"] == bound["verified_plan"]["content_root"]
        and bound["scope"] == r5.acquisition.FORMAL_SCOPE
        and bound["source_input_accepted"] is True
        and bound["formal_authority"] is True
        and bound["B_C_admission"] is False
        and bound["verified_plan"]["formal_authority"] is True
        and contract["acquisition"]
        == {
            "content_root": bound["root"],
            "manifest_sha256": history.VERSION,
            "version_id": history.VERSION,
            "plan_sha256": history.PLAN,
            "shared_packet_sha256": bound["shared_packet_sha256"],
        },
        "B1 grant scope, plan, physical root or version differs",
    )
    views = bound["manifest"]["role_views"]
    view = list(dict.fromkeys(views[role] + views["reference-compatibility"]))
    n.require(
        views == bound["role_views"]
        and views["reference-compatibility"] == ["uniform-scalars.json"]
        and len(view) == (542 if role == receipts.P else 1070)
        and contract["input_role_views"][role] == view,
        "role view differs from B1 and E1",
    )
    bound.update(
        role_views={role: view},
        scientific_execution_identity=r5.IDENTITY,
        scientific_contract_sha256=receipts.FORMAL_CONTRACT_SHA,
        plan_sha256=receipts.FORMAL_CONTRACT_SHA,
        scientific_permissions={
            "producer" if role == receipts.P else "auditor": True,
            "reference_compatibility": True,
        },
        scientific_public_fixture_only=False,
        independent_source_sha256=n.digest(Path(__file__).read_bytes()),
    )
    return ExposedReader(bound, contract, authority=AUTHORITY)


def acknowledge(contract, commit, role, actual):
    n.require(
        type(actual) is receipts.CheckedRoleReturn
        and actual.contract_sha256 == receipts.FORMAL_CONTRACT_SHA
        and actual.role == role
        and actual.commit == commit,
        "original same-role terminal required to release reader",
    )
    certificate = grant(contract, commit, role)
    pending = json.loads(actual.command_log)["reader_pending"]
    root = certificate._reader_root(Path(certificate._binding["root"]))
    path = certificate._reader_lease_path(root)
    n.require(
        certificate._reader_root_identity(root)
        == pending["root_identity"]
        == certificate._binding["root_identity"]
        and pending["execution_identity"] == receipts.FORMAL_ATTEMPT
        and pending["root"] == str(root)
        and pending["lease_path"] == str(path)
        and pending["version_id"] == history.VERSION
        and pending["certificate_binding_sha256"] == certificate._certificate_id
        and pending["independent_source_sha256"] == certificate._reader_source_digest()
        and pending["scope"] == certificate._reader_scope()
        and pending["role"] == role
        and pending["status"] == "PENDING_ACTUAL_OUTER_RETURN"
        and pending["consumer_pid"] in actual.proof["observed_command_pids"]
        and sys.orig_argv == certificate._reader_argv("reader-ack", role)
        and pending["consumer_orig_argv"] == certificate._reader_argv("public-consumer", role),
        "pending E1 reader, process, or role differs",
    )
    native = r5.acquisition.native
    parent = native.base.nofollow_parent(path)
    try:
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
        try:
            raw, physical = native._lease_read(parent, path.name, fd)
            n.require(
                dict(
                    json.loads(raw),
                    status="PENDING_ACTUAL_OUTER_RETURN",
                    lease_identity=physical,
                    lease_record_sha256=n.digest(raw),
                )
                == pending,
                "retained E1 lease physical identity or bytes differ",
            )
            os.unlink(path.name, dir_fd=parent)
            os.fsync(parent)
        finally:
            os.close(fd)
    finally:
        os.close(parent)
    return dict(
        lease_state="RELEASED",
        raw_sha256=actual.proof["raw_sha256"],
        reader_sha256=n.digest(n.canonical(pending)),
    )
