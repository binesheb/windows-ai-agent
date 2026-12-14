from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe
from threading import Lock
from typing import Any


DEFAULT_APPROVAL_TTL_SECONDS = 300
MAX_APPROVAL_TTL_SECONDS = 900


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _action_digest(action: dict[str, Any] | None) -> str:
    """Hash a JSON-compatible action using stable canonical serialization."""
    try:
        encoded = json.dumps(
            action or {},
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError("Approval action must contain only finite JSON values") from exc
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class ApprovalRequest:
    request_id: str
    capability: str
    reason: str
    created_at: str
    expires_at: str
    action_digest: str
    status: str = "pending"
    caller: str = "local_token"
    action: dict[str, Any] | None = None
    decided_at: str | None = None
    decided_by: str | None = None
    consumed_at: str | None = None


class ApprovalManager:
    """Thread-safe, expiring, action-bound, single-use approval queue.

    This component records and consumes approvals; it never executes operations.
    Callers must consume immediately before dispatching the exact approved action.
    """

    def __init__(self, *, default_ttl_seconds: int = DEFAULT_APPROVAL_TTL_SECONDS) -> None:
        if not 1 <= default_ttl_seconds <= MAX_APPROVAL_TTL_SECONDS:
            raise ValueError("Approval TTL must be between 1 and 900 seconds")
        self._default_ttl_seconds = default_ttl_seconds
        self._requests: dict[str, ApprovalRequest] = {}
        self._lock = Lock()

    def create(
        self,
        capability: str,
        reason: str,
        *,
        caller: str = "local_token",
        action: dict[str, Any] | None = None,
        ttl_seconds: int | None = None,
    ) -> ApprovalRequest:
        ttl = self._default_ttl_seconds if ttl_seconds is None else ttl_seconds
        if not isinstance(ttl, int) or not 1 <= ttl <= MAX_APPROVAL_TTL_SECONDS:
            raise ValueError("Approval TTL must be between 1 and 900 seconds")
        action_copy = dict(action or {})
        now = _utcnow()
        request = ApprovalRequest(
            request_id=f"apr_{token_urlsafe(18)}",
            capability=capability,
            reason=reason,
            created_at=now.isoformat(),
            expires_at=(now + timedelta(seconds=ttl)).isoformat(),
            action_digest=_action_digest(action_copy),
            caller=caller,
            action=action_copy,
        )
        with self._lock:
            self._requests[request.request_id] = request
        return request

    @staticmethod
    def _is_expired(request: ApprovalRequest, now: datetime | None = None) -> bool:
        expiry = datetime.fromisoformat(request.expires_at)
        return (now or _utcnow()) >= expiry

    def get(self, request_id: str) -> ApprovalRequest | None:
        with self._lock:
            current = self._requests.get(request_id)
            if current is None:
                return None
            if current.status in {"pending", "approved"} and self._is_expired(current):
                current = replace(current, status="expired")
                self._requests[request_id] = current
            return current

    def list_pending(self) -> list[ApprovalRequest]:
        with self._lock:
            now = _utcnow()
            result: list[ApprovalRequest] = []
            for request_id, current in self._requests.items():
                if current.status == "pending" and self._is_expired(current, now):
                    self._requests[request_id] = replace(current, status="expired")
                elif current.status == "pending":
                    result.append(current)
            return result

    def decide(
        self,
        request_id: str,
        decision: str,
        decided_by: str = "local_user",
    ) -> ApprovalRequest | None:
        if decision not in {"approved", "denied"}:
            raise ValueError("Decision must be 'approved' or 'denied'")

        with self._lock:
            current = self._requests.get(request_id)
            if current is None:
                return None
            if current.status != "pending":
                raise ValueError("Approval request is no longer pending")
            if self._is_expired(current):
                expired = replace(current, status="expired")
                self._requests[request_id] = expired
                raise ValueError("Approval request has expired")

            updated = replace(
                current,
                status=decision,
                decided_at=_utcnow().isoformat(),
                decided_by=decided_by,
            )
            self._requests[request_id] = updated
            return updated

    def consume(
        self,
        request_id: str,
        capability: str,
        action: dict[str, Any] | None,
    ) -> ApprovalRequest:
        """Atomically validate and consume an approval for one exact operation."""
        digest = _action_digest(action)
        with self._lock:
            current = self._requests.get(request_id)
            if current is None:
                raise ValueError("Approval request was not found")
            if current.status != "approved":
                raise ValueError("Approval request is not approved or was already consumed")
            if self._is_expired(current):
                self._requests[request_id] = replace(current, status="expired")
                raise ValueError("Approval request has expired")
            if current.capability != capability:
                raise ValueError("Approved capability does not match requested operation")
            if current.action_digest != digest:
                raise ValueError("Approved action does not match requested operation")

            consumed = replace(
                current,
                status="consumed",
                consumed_at=_utcnow().isoformat(),
            )
            self._requests[request_id] = consumed
            return consumed
