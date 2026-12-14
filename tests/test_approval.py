import time

import pytest

from agent.core.approval import ApprovalManager


def test_approval_lifecycle() -> None:
    manager = ApprovalManager()
    action = {"pid": 123}
    request = manager.create("process_stop", "Stop a test process", action=action)

    assert request.status == "pending"
    assert manager.get(request.request_id) == request
    assert manager.list_pending() == [request]

    decided = manager.decide(request.request_id, "approved", decided_by="tester")

    assert decided is not None
    assert decided.status == "approved"
    assert decided.decided_by == "tester"
    assert decided.decided_at is not None
    assert manager.list_pending() == []

    consumed = manager.consume(request.request_id, "process_stop", action)
    assert consumed.status == "consumed"
    assert consumed.consumed_at is not None


def test_approval_cannot_be_decided_twice() -> None:
    manager = ApprovalManager()
    request = manager.create("process_stop", "Stop a test process")
    manager.decide(request.request_id, "denied")

    with pytest.raises(ValueError, match="no longer pending"):
        manager.decide(request.request_id, "approved")


def test_approval_is_bound_to_exact_action() -> None:
    manager = ApprovalManager()
    request = manager.create("process_stop", "Stop PID 123", action={"pid": 123})
    manager.decide(request.request_id, "approved")

    with pytest.raises(ValueError, match="action does not match"):
        manager.consume(request.request_id, "process_stop", {"pid": 456})

    assert manager.get(request.request_id).status == "approved"


def test_approval_is_bound_to_capability() -> None:
    manager = ApprovalManager()
    request = manager.create("process_stop", "Stop PID 123", action={"pid": 123})
    manager.decide(request.request_id, "approved")

    with pytest.raises(ValueError, match="capability does not match"):
        manager.consume(request.request_id, "service_stop", {"pid": 123})


def test_approval_is_single_use() -> None:
    manager = ApprovalManager()
    action = {"pid": 123}
    request = manager.create("process_stop", "Stop PID 123", action=action)
    manager.decide(request.request_id, "approved")
    manager.consume(request.request_id, "process_stop", action)

    with pytest.raises(ValueError, match="not approved or was already consumed"):
        manager.consume(request.request_id, "process_stop", action)


def test_pending_approval_expires() -> None:
    manager = ApprovalManager()
    request = manager.create("process_stop", "Short-lived approval", ttl_seconds=1)
    time.sleep(1.05)

    assert manager.get(request.request_id).status == "expired"
    assert manager.list_pending() == []


def test_approved_operation_cannot_be_consumed_after_expiry() -> None:
    manager = ApprovalManager()
    action = {"pid": 123}
    request = manager.create(
        "process_stop", "Short-lived approval", action=action, ttl_seconds=1
    )
    manager.decide(request.request_id, "approved")
    time.sleep(1.05)

    with pytest.raises(ValueError, match="expired"):
        manager.consume(request.request_id, "process_stop", action)


def test_non_json_action_is_rejected() -> None:
    manager = ApprovalManager()
    with pytest.raises(ValueError, match="JSON values"):
        manager.create("powershell", "Invalid action", action={"object": object()})


def test_invalid_ttl_is_rejected() -> None:
    manager = ApprovalManager()
    with pytest.raises(ValueError, match="TTL"):
        manager.create("powershell", "Invalid TTL", ttl_seconds=0)
