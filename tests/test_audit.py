import pytest

from finrisk.audit import AuditEvent, AuditStatus, JsonlAuditLog, SqliteAuditLog, audit_span


def test_sqlite_audit_log_record_and_query(tmp_path):
    log = SqliteAuditLog(tmp_path / "audit.sqlite")
    log.record(
        AuditEvent(
            action="graph.invoke",
            status=AuditStatus.SUCCEEDED,
            run_id="run-1",
            detail={"metric": "revenue"},
        )
    )
    log.record(
        AuditEvent(
            action="node.verify",
            status=AuditStatus.FAILED,
            run_id="run-2",
            detail={"error": "boom"},
        )
    )
    assert len(log.query(run_id="run-1")) == 1
    assert len(log.query(run_id="run-2", status="failed")) == 1
    assert log.query(action="node.verify")[0].status == AuditStatus.FAILED
    assert log.query(limit=1)[0].run_id == "run-1"
    log.close()


def test_jsonl_audit_log_record_and_query(tmp_path):
    log = JsonlAuditLog(tmp_path / "audit.jsonl")
    log.record(
        AuditEvent(
            action="checkpoint.saved",
            status=AuditStatus.STARTED,
            run_id="run-a",
        )
    )
    log.record(
        AuditEvent(
            action="checkpoint.saved",
            status=AuditStatus.SUCCEEDED,
            run_id="run-a",
        )
    )
    assert len(log.query(run_id="run-a", action="checkpoint.saved")) == 2
    assert len(log.query(run_id="run-b")) == 0
    log.close()


def test_audit_span_records_lifecycle(tmp_path):
    log = SqliteAuditLog.in_memory()
    with audit_span(log, run_id="run-9", action="graph.invoke", resource_id="run-9") as started:
        assert started.status == AuditStatus.STARTED
    events = log.query(run_id="run-9")
    assert [event.status for event in events] == [AuditStatus.STARTED, AuditStatus.SUCCEEDED]

    with pytest.raises(RuntimeError):
        with audit_span(log, run_id="run-9", action="graph.boom"):
            raise RuntimeError("bad")
    failed = log.query(run_id="run-9", action="graph.boom")
    assert failed[-1].status == AuditStatus.FAILED
    assert failed[-1].detail["error"] == "bad"
    log.close()
