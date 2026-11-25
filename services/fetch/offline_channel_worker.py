"""Process only the bundled test site, through the same signed task contract."""
from signal import SIGINT, SIGTERM, signal
from os import environ
from threading import Event

from channel import INBOX, OUTBOX, discard_stale_temporary_files, pack, read_message, signing_keys, write_message
from contract import MAX_MESSAGE_BYTES, Task
from fetch_worker import execute_fixture
from gateway_rpc import call
from fixture_html import PAGES
from secure_fetch import FetchError, Response

HOST = "globallead-fixture.invalid"
ADDRESS = "93.184.216.34"


class BundledConnection:
    peer_ip = ADDRESS
    tls_verified = True
    tls_hostname = HOST

    def get(self, target, **_options):
        if target == "/robots.txt":
            return Response(200, "text/plain", b"User-agent: *\nAllow: /")
        return (Response(200, "text/html", PAGES[target].encode())
                if target in PAGES else Response(404, "text/html", b""))

    def close(self):
        pass


def consume(path, task_key, result_key, stopped):
    message = read_message(path, MAX_MESSAGE_BYTES)
    task = Task.verify(message, task_key)
    gateway = environ.get("FETCH_GATEWAY_SOCKET")
    if (str(task.task_id) != path.stem or
            (task.approved_host != HOST and not (gateway and environ.get("FETCH_APPROVED_PUBLIC_ENABLED") == "true"))):
        return
    # The dispatcher retains input only until settlement or lease expiry.
    marker = OUTBOX / (path.stem + ".started")
    try:
        with marker.open("xb"):
            pass
    except FileExistsError:
        return
    if gateway:
        response = call(gateway, message, peer_uid=10002)
        if response:
            write_message(OUTBOX / (path.stem + ".result"), response)
        return
    result, body = execute_fixture(
        message, task_key, result_key, resolver=lambda host: [ADDRESS] if host == HOST else [],
        connector=lambda *_args, **_kwargs: BundledConnection(),
        stopped=lambda: stopped() or not path.exists(), result_mode="approved_test",
    )
    write_message(OUTBOX / (path.stem + ".result"), pack(result, body))


def main():
    task_key, result_key = signing_keys()
    stop = Event()
    for sig in (SIGINT, SIGTERM):
        signal(sig, lambda *_args: stop.set())
    while not stop.is_set():
        for path in sorted(INBOX.glob("*.task")):
            if stop.is_set():
                break
            try:
                consume(path, task_key, result_key, stop.is_set)
            except (FetchError, OSError, ValueError):
                continue
        for pattern in ("*.started", "*.result"):
            for path in OUTBOX.glob(pattern):
                if not (INBOX / (path.stem + ".task")).exists():
                    path.unlink(missing_ok=True)
        discard_stale_temporary_files(OUTBOX)
        stop.wait(.2)


if __name__ == "__main__":
    main()
