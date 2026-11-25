"""Execute a verified task without sharing business data or provider credentials."""

from datetime import datetime, timezone
from signal import SIGINT, SIGTERM, signal
from threading import Event

from contract import Task, result_metadata, seal
from secure_fetch import FetchError, SecureWebFetcher


def execute_fixture(message, task_key, result_key, *, resolver, connector, stopped, result_mode="fixture"):
    task = Task.verify(message, task_key)

    def cancelled():
        return stopped() or datetime.now(timezone.utc) >= task.expires_at

    duration = min(task.maximum_duration, (task.expires_at - datetime.now(timezone.utc)).total_seconds())
    fetcher = SecureWebFetcher(resolver, connector, max_bytes=task.maximum_bytes,
                               max_total=task.maximum_bytes, max_duration=duration,
                               max_requests=task.maximum_requests)
    try:
        if cancelled():
            raise FetchError("cancelled")
        response, final_url, redirects, robots = fetcher.fetch(task.approved_url, task.authorization, cancelled)
        if cancelled():
            raise FetchError("cancelled")
        body = response.body
        result = result_metadata(task, final_url=final_url, status_code=response.status,
                                 content_type=response.content_type, body=body, redirect_chain=redirects,
                                 decision=robots, fetch_status=result_mode)
    except (FetchError, OSError) as error:
        reason = str(error) if isinstance(error, FetchError) else "connection_failed"
        status = "blocked" if reason in {"cancelled", "robots_denied", "outside_approved_scope",
                                         "authorization_expired", "site_stopped", "non_public_address"} else "failed"
        body = b""
        result = result_metadata(task, final_url=None, status_code=None, content_type=None, body=body,
                                 redirect_chain=[], decision=status, fetch_status=status, error_code=reason)
    return seal(result, result_key, "fetch-result-v1"), body


def main():
    stop = Event()
    for sig in (SIGINT, SIGTERM):
        signal(sig, lambda *_args: stop.set())
    print("fetch worker ready (offline)", flush=True)
    stop.wait()


if __name__ == "__main__":
    main()

