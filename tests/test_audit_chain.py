"""Audit chain, tamper detection and provenance (Week 5 Day 6)."""

from adf.audit.event_store import REQUIRED_ACTIONS, AuditStore, coverage
from adf.audit.hash_chain import AuditRecord, HashChain, verify
from adf.audit.provenance import full_chain, validate


def store(tmp_path):
    return AuditStore(tmp_path / "audit.jsonl")


def test_appended_records_form_a_valid_chain(tmp_path):
    audit = store(tmp_path)
    audit.append("approval.granted", subject="ops")
    audit.append("effect.submitted", key="k1")

    assert audit.verify() == []
    assert len(audit.load()) == 2


def test_modified_payload_is_detected(tmp_path):
    audit = store(tmp_path)
    audit.append("approval.granted", subject="ops")
    records = audit.load()
    tampered = [
        AuditRecord(
            r.index, {**r.payload, "subject": "attacker"}, r.prev_hash, r.record_hash
        )
        for r in records
    ]

    assert verify(tampered) == ["hash mismatch at index 0"]


def test_deleted_middle_record_is_detected(tmp_path):
    audit = store(tmp_path)
    for action in ("approval.granted", "effect.submitted", "verification.completed"):
        audit.append(action)
    records = audit.load()

    problems = verify([records[0], records[2]])

    assert "index gap at position 1: 2" in problems
    assert "chain break at index 2" in problems


def test_reordered_records_are_detected(tmp_path):
    audit = store(tmp_path)
    audit.append("a")
    audit.append("b")
    records = audit.load()

    assert verify([records[1], records[0]])


def test_rewriting_the_whole_chain_is_not_detected_by_hashing_alone(tmp_path):
    """Documents the limit: a privileged attacker can rebuild a consistent chain."""

    forged = HashChain()
    forged.append({"action": "approval.granted", "subject": "attacker"})

    assert verify(forged.records) == []


def test_coverage_reports_missing_actions(tmp_path):
    audit = store(tmp_path)
    audit.append("approval.granted")

    report = coverage(audit.load())

    assert report["complete"] is False
    assert "effect.submitted" in report["missing"]
    assert "approval.granted" in report["recorded"]


def test_coverage_complete_when_every_required_action_is_recorded(tmp_path):
    audit = store(tmp_path)
    for action in REQUIRED_ACTIONS:
        audit.append(action)

    assert coverage(audit.load())["complete"] is True


def test_provenance_full_chain_validates():
    report = validate(full_chain())

    assert report["complete"] is True
    assert report["missing_links"] == []


def test_provenance_reports_missing_link():
    nodes = tuple(node for node in full_chain() if node.kind != "approval")

    report = validate(nodes)

    assert "approval" in report["missing_links"]
    assert report["complete"] is False


def test_provenance_reports_dangling_parent():
    from adf.audit.provenance import ProvenanceNode

    nodes = (ProvenanceNode("goal", "g"), ProvenanceNode("task", "t", parent="ghost"))

    assert "t" in validate(nodes)["dangling_parents"]


def test_provenance_requires_digests_on_evidence_links():
    from adf.audit.provenance import ProvenanceNode

    nodes = (ProvenanceNode("artifact", "a", digest=""),)

    assert validate(nodes)["missing_digests"] == ["a"]


def test_store_persists_across_reload(tmp_path):
    audit = store(tmp_path)
    audit.append("approval.granted")
    reloaded = AuditStore(tmp_path / "audit.jsonl")

    assert len(reloaded.load()) == 1
    assert reloaded.verify() == []


def test_empty_store_verifies_clean(tmp_path):
    audit = AuditStore(tmp_path / "empty.jsonl")

    assert audit.load() == []
    assert audit.verify() == []


def test_restart_resumes_the_existing_chain_instead_of_forking_it(tmp_path):
    path = tmp_path / "audit.jsonl"
    first = AuditStore(path)
    first.append("approval.granted")

    second = AuditStore(path)  # new process
    second.append("effect.submitted")

    records = second.load()
    assert [record.index for record in records] == [0, 1]
    assert second.verify() == []
