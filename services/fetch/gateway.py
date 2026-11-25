"""Default-deny policy boundary for a future isolated egress process."""

from contextlib import contextmanager
from datetime import datetime, timezone

from contract import Task
from secure_fetch import FetchError, SecureWebFetcher, public_address
from socket_transport import connect, resolve


class EgressGateway:
    """Accept only a signed task and require current authorization and budget admission."""

    def __init__(self, *, authorized, reserve, enabled=lambda: False, resolver=resolve,
                 connector=connect, address_policy=public_address):
        self.authorized = authorized
        self.reserve = reserve
        self.enabled = enabled
        self.resolver = resolver
        self.connector = connector
        self.address_policy = address_policy

    def fetch(self, envelope, signing_key):
        task = Task.verify(envelope, signing_key)

        def permitted(url):
            if datetime.now(timezone.utc) >= task.expires_at:
                return False
            try:
                return self.enabled() is True and self.authorized(task, url) is True
            except Exception:
                # Authority adapters can fail in their own transport or database libraries.
                return False

        # Keep the current request URL local to this call, including robots and every hop.
        current_url = task.approved_url

        @contextmanager
        def request_scope(url):
            nonlocal current_url
            current_url = url
            if not permitted(url):
                raise FetchError("egress_denied")
            with self.reserve(task, url):
                if not permitted(url):
                    raise FetchError("egress_denied")
                yield

        def cancelled():
            return not permitted(current_url)

        def lookup(host):
            return self.resolver(host, timeout=min(2.0, float(task.maximum_duration)), cancelled=cancelled)

        if not permitted(task.approved_url):
            raise FetchError("egress_denied")
        remaining = (task.expires_at - datetime.now(timezone.utc)).total_seconds()
        fetcher = SecureWebFetcher(
            lookup, self.connector, max_bytes=task.maximum_bytes, max_total=task.maximum_bytes,
            max_duration=min(task.maximum_duration, remaining), max_requests=task.maximum_requests,
            min_interval=0.0, request_scope=request_scope, address_policy=self.address_policy,
        )
        return fetcher.fetch(task.approved_url, task.authorization, cancelled)
