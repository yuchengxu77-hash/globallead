"""Integrity-protected, short-lived request and result messages."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import hmac
import json
from urllib.parse import urlsplit
from uuid import UUID

from secure_fetch import FetchError, validated_target
from site_access import Authorization, POLICY_VERSION, SiteAccessPolicy

MAX_MESSAGE_BYTES = 16 * 1024
MAX_BODY_BYTES = 2 * 1024 * 1024


def seal(payload, key, purpose):
    if len(key) < 32:
        raise ValueError("signing key is too short")
    content = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")
    signature = hmac.digest(key, purpose.encode("ascii") + b"\0" + content, "sha256")
    return signature.hex().encode("ascii") + b"\n" + content


def authenticate(message, key, purpose, *, limit=MAX_MESSAGE_BYTES):
    if len(key) < 32 or not 65 < len(message) <= limit:
        raise FetchError("invalid_envelope")
    signature, delimiter, content = message.partition(b"\n")
    expected = hmac.digest(key, purpose.encode("ascii") + b"\0" + content, "sha256").hex().encode("ascii")
    if not delimiter or not hmac.compare_digest(signature, expected):
        raise FetchError("invalid_signature")
    try:
        payload = json.loads(content)
    except (UnicodeError, ValueError, RecursionError) as error:
        raise FetchError("invalid_envelope") from error
    if not isinstance(payload, dict):
        raise FetchError("invalid_envelope")
    return payload


def timestamp(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError
    return stamp


@dataclass(frozen=True)
class Task:
    task_id: UUID
    organization_id: UUID
    candidate_id: UUID
    authorization_id: UUID
    approved_url: str
    approved_host: str
    authorization: Authorization
    maximum_bytes: int
    maximum_duration: int
    maximum_requests: int
    expires_at: datetime

    @classmethod
    def verify(cls, message, key, *, now=None):
        data = authenticate(message, key, "fetch-task-v1")
        now = now or datetime.now(timezone.utc)
        try:
            if data["policy_version"] != POLICY_VERSION or type(data["maximum_pages"]) is not int or data["maximum_pages"] != 1:
                raise ValueError
            expires_at = timestamp(data["expires_at"])
            approval_expires_at = timestamp(data["approval_expires_at"])
            if not now < expires_at <= min(now + timedelta(minutes=5), approval_expires_at):
                raise ValueError
            limit, duration = data["maximum_bytes"], data["maximum_duration"]
            requests = data.get("maximum_requests", 4)
            if type(requests) is not int or not 1 <= requests <= 4:
                raise ValueError
            if type(limit) is not int or not 1 <= limit <= MAX_BODY_BYTES:
                raise ValueError
            if type(duration) is not int or not 1 <= duration <= 10:
                raise ValueError
            url = data["approved_url"]
            if not isinstance(url, str):
                raise ValueError
            host, _ = validated_target(url)
            if host != data["approved_host"]:
                raise ValueError
            paths = data["allowed_paths"]
            if not isinstance(paths, list) or not 1 <= len(paths) <= 15:
                raise ValueError
            if any(not isinstance(path, str) or not path.startswith("/") or len(path) > 2048 for path in paths):
                raise ValueError
            basis, approver = data["authorization_basis"], data["approved_by"]
            if not all(isinstance(value, str) and 1 <= len(value.strip()) <= 200 for value in (basis, approver)):
                raise ValueError
            parts = urlsplit(url)
            approval = Authorization(f"{parts.scheme}://{parts.netloc}", frozenset(paths), basis,
                                     approver, timestamp(data["approved_at"]), approval_expires_at)
            if SiteAccessPolicy().decide(url, approval, now).decision != "allowed":
                raise ValueError
            return cls(*(UUID(data[field]) for field in ("task_id", "organization_id", "candidate_id",
                                                        "authorization_id")),
                       url, host, approval, limit, duration, requests, expires_at)
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError) as error:
            raise FetchError("invalid_task") from error


def result_metadata(task, *, final_url, status_code, content_type, body, redirect_chain, decision,
                    fetch_status, error_code=None, now=None):
    now = now or datetime.now(timezone.utc)
    if len(body) > task.maximum_bytes:
        raise FetchError("body_too_large")
    return {
        "task_id": str(task.task_id),
        "organization_id": str(task.organization_id),
        "candidate_id": str(task.candidate_id),
        "authorization_id": str(task.authorization_id),
        "requested_url": task.approved_url,
        "final_url": final_url,
        "status_code": status_code,
        "content_type": content_type,
        "content_length": len(body),
        "content_hash": sha256(body).hexdigest(),
        "fetched_at": now.isoformat(),
        "redirect_chain": list(redirect_chain),
        "security_decision": decision,
        "fetch_status": fetch_status,
        "error_code": error_code,
    }


def verify_result(message, body, key, task):
    result = authenticate(message, key, "fetch-result-v1")
    if (result.get("task_id") != str(task.task_id)
            or result.get("organization_id") != str(task.organization_id)
            or result.get("candidate_id") != str(task.candidate_id)
            or result.get("authorization_id") != str(task.authorization_id)
            or result.get("requested_url") != task.approved_url
            or len(body) > task.maximum_bytes
            or result.get("content_length") != len(body)
            or result.get("content_hash") != sha256(body).hexdigest()):
        raise FetchError("result_mismatch")
    state = result.get("fetch_status")
    if state in {"fixture", "approved_test", "approved_public"}:
        try:
            finished = timestamp(result["fetched_at"])
            final_url = result["final_url"]
            redirects = result["redirect_chain"]
            if not isinstance(redirects, list) or len(redirects) > 3:
                raise ValueError
            for url in [*redirects, final_url]:
                if validated_target(url)[0] != task.approved_host:
                    raise ValueError
                if SiteAccessPolicy().decide(url, task.authorization, finished).decision != "allowed":
                    raise ValueError
            if (not body or finished >= task.expires_at or result.get("status_code") != 200
                    or result["content_type"].split(";", 1)[0].strip().lower() != "text/html"):
                raise ValueError
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            raise FetchError("result_mismatch") from error
    elif state not in {"blocked", "failed"} or body or result.get("final_url") is not None:
        raise FetchError("result_mismatch")
    return result

