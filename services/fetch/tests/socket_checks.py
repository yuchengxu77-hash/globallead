import os
import socket
import ssl
import subprocess
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread, Timer
from time import sleep
import unittest
from uuid import uuid4
from unittest.mock import patch

from channel import pack, read_message, unpack, write_message
from contract import Task, result_metadata, seal, verify_result
from fetch_worker import execute_fixture
from gateway import EgressGateway
from secure_fetch import FetchError, Response
from site_access import POLICY_VERSION
from socket_transport import _connect, connect, resolve


def command(*args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class ChannelTests(unittest.TestCase):
    def test_regular_message_round_trip_and_limits(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.result"
            write_message(path, pack(b"signature", b"fixture body"))
            self.assertEqual(unpack(read_message(path, 1024)), (b"signature", b"fixture body"))
            with self.assertRaisesRegex(ValueError, "message too large"):
                read_message(path, 5)
            alias = path.with_name("linked.result")
            alias.hardlink_to(path)
            with self.assertRaisesRegex(ValueError, "regular message file"):
                read_message(alias, 1024)


@contextmanager
def serve(reply, tls=None, *, send_delay=0):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(5)
        requests = []

        def respond():
            try:
                with listener.accept()[0] as incoming:
                    incoming.settimeout(3)
                    remote = tls.wrap_socket(incoming, server_side=True) if tls else incoming
                    with remote:
                        request = bytes()
                        while not request.endswith(b"\r\n\r\n"):
                            chunk = remote.recv(4096)
                            if not chunk:
                                return
                            request += chunk
                        requests.append(request)
                        sleep(send_delay)
                        remote.sendall(reply)
            except OSError:
                pass

        worker = Thread(target=respond, daemon=True)
        worker.start()
        try:
            yield listener.getsockname()[1], requests
        finally:
            worker.join(6)


class TransportTests(unittest.TestCase):
    def test_dns_deadline_does_not_wait_for_system_resolver(self):
        release = Event()

        def pending(*_args, **_kwargs):
            release.wait(2)
            return []

        with patch("socket_transport.socket.getaddrinfo", side_effect=pending):
            try:
                with self.assertRaisesRegex(FetchError, "dns_timeout"):
                    resolve("site.example", timeout=.05)
            finally:
                release.set()

    def test_dns_cancellation_stops_waiting(self):
        cancelled = Event()
        release = Event()
        timer = Timer(.05, cancelled.set)

        def pending(*_args, **_kwargs):
            release.wait(2)
            return []

        with patch("socket_transport.socket.getaddrinfo", side_effect=pending):
            timer.start()
            try:
                with self.assertRaisesRegex(FetchError, "cancelled"):
                    resolve("site.example", cancelled=cancelled.is_set)
            finally:
                timer.cancel()
                release.set()

    def test_stalled_tls_handshake_can_be_cancelled(self):
        stopped = Event()
        timer = Timer(.1, stopped.set)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            timer.start()
            try:
                with self.assertRaisesRegex(FetchError, "cancelled"):
                    _connect(ip_address("127.0.0.1"), listener.getsockname()[1], "site.example",
                             2, ssl.create_default_context(), cancelled=stopped.is_set)
            finally:
                timer.cancel()

    @classmethod
    def setUpClass(cls):
        temporary = TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        cls.cert = directory / "site.pem"
        cls.key = directory / "site.key"
        cls.expired = directory / "expired.pem"
        csr = directory / "site.csr"
        ext = directory / "extensions"
        ext.write_text("subjectAltName=DNS:site.example\n")
        command("openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes",
                "-out", str(csr), "-keyout", str(cls.key), "-subj", "/CN=site.example")
        for path, days in ((cls.cert, "1"), (cls.expired, "0")):
            command("openssl", "x509", "-req", "-in", str(csr), "-signkey", str(cls.key), "-days", days,
                    "-extfile", str(ext), "-out", str(path))
        sleep(1.1)

    def get(self, port, *, tls_hostname=None, context=None, limit=32, timeout=2):
        pinned = ip_address("127.0.0.1")
        with patch.dict(os.environ, {"HTTPS_PROXY": "http://127.0.0.1:1"}):
            connection = _connect(pinned, port, tls_hostname, timeout, context)
            try:
                self.assertEqual(connection.peer_ip, str(pinned))
                return connection.get("/", host="site.example", user_agent="test",
                                      max_decoded_bytes=limit, read_timeout=timeout)
            finally:
                connection.close()

    def server_tls(self, certificate):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(certificate, self.key)
        return context

    def test_tls_socket_hostname_peer_and_sni(self):
        tls = self.server_tls(self.cert)
        names = []
        tls.sni_callback = lambda _socket, name, _context: names.append(name)
        trusted = ssl.create_default_context(cafile=str(self.cert))
        reply = b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: 2\r\n\r\nOK"
        with serve(reply, tls) as (port, requests):
            self.assertEqual(self.get(port, tls_hostname="site.example", context=trusted).body, b"OK")
        self.assertEqual(names, ["site.example"])
        self.assertIn(b"\r\nHost: site.example\r\n", requests[0])

    def test_invalid_certificates(self):
        for cert, trust, name in ((self.cert, None, "site.example"),
                                  (self.cert, self.cert, "other.example"),
                                  (self.expired, self.expired, "site.example")):
            with self.subTest(trust=trust, hostname=name), serve(b"", self.server_tls(cert)) as (port, requests):
                context = ssl.create_default_context(cafile=str(trust) if trust else None)
                with self.assertRaisesRegex(FetchError, "tls_unverified"):
                    self.get(port, tls_hostname=name, context=context)
                self.assertEqual(requests, [])

    def test_sni_rejection(self):
        tls = self.server_tls(self.cert)
        tls.sni_callback = lambda *_args: ssl.ALERT_DESCRIPTION_UNRECOGNIZED_NAME
        with serve(b"", tls) as (port, requests):
            with self.assertRaisesRegex(FetchError, "tls_unverified"):
                self.get(port, tls_hostname="site.example", context=ssl.create_default_context(cafile=str(self.cert)))
            self.assertEqual(requests, [])

    def test_streamed_bodies_and_limits(self):
        prefix = b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n"
        for suffix in (b"\r\nOK", b"Transfer-Encoding: chunked\r\n\r\n2\r\nOK\r\n0\r\n\r\n"):
            with serve(prefix + suffix) as (port, _):
                self.assertEqual(self.get(port).body, b"OK")
        for suffix, failure in [(b"\r\n" + b"x" * 33, "body_too_large"),
                                (b"Content-Length: 10\r\n\r\nOK", "incomplete_response"),
                                (b"Content-Encoding: gzip\r\n\r\nabc", "unsupported_content_encoding")]:
            with serve(prefix + suffix) as (port, _), self.assertRaisesRegex(FetchError, failure):
                self.get(port)
        with serve(prefix + b"\r\nOK", send_delay=.2) as (port, _), self.assertRaises(TimeoutError):
            self.get(port, timeout=.1)

    def test_public_connector_rejects_local_target_before_socket(self):
        with patch("socket_transport.socket.socket", side_effect=AssertionError("should never dial")):
            for address in ("127.0.0.1", "::1", "10.0.0.1", "169.254.169.254"):
                with self.subTest(address=address), self.assertRaisesRegex(FetchError, "non_public_address"):
                    connect(address, 443, tls_hostname="site.example", connect_timeout=1)

    def test_active_download_can_be_cancelled(self):
        stop = Event()
        reply = b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\nOK"
        with serve(reply, send_delay=.4) as (port, _):
            connection = _connect(ip_address("127.0.0.1"), port, None, 2, None)
            timer = Timer(.1, stop.set)
            timer.start()
            try:
                with self.assertRaisesRegex(FetchError, "cancelled"):
                    connection.get("/", host="site.example", user_agent="test", max_decoded_bytes=32,
                                   read_timeout=2, cancelled=stop.is_set)
            finally:
                timer.cancel()
                connection.close()


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.key = bytes(range(32))
        self.params = {
            **{key: str(uuid4()) for key in ("task_id", "organization_id", "candidate_id", "authorization_id")},
            "approved_url": "https://site.example/products", "approved_host": "site.example",
            "allowed_paths": ["/products"], "policy_version": POLICY_VERSION, "maximum_pages": 1,
            "maximum_bytes": 64, "maximum_duration": 5, "authorization_basis": "qa",
            "approved_by": "qa", "approved_at": (self.now - timedelta(minutes=1)).isoformat(),
            "approval_expires_at": (self.now + timedelta(hours=1)).isoformat(),
            "expires_at": (self.now + timedelta(seconds=30)).isoformat(),
        }

    def test_task_integrity_scope_and_expiry(self):
        message = seal(self.params, self.key, "fetch-task-v1")
        task = Task.verify(message, self.key, now=self.now)
        self.assertEqual(str(task.organization_id), self.params["organization_id"])
        with self.assertRaisesRegex(FetchError, "invalid_signature"):
            Task.verify(message.replace(b"products", b"other"), self.key, now=self.now)
        with self.assertRaisesRegex(FetchError, "invalid_task"):
            Task.verify(message, self.key, now=self.now + timedelta(minutes=1))
        for field, value in (("allowed_paths", ["/other"]), ("approved_host", "other.example"), ("maximum_pages", True)):
            changed = seal({**self.params, field: value}, self.key, "fetch-task-v1")
            with self.subTest(field=field), self.assertRaisesRegex(FetchError, "invalid_task"):
                Task.verify(changed, self.key, now=self.now)

    def test_gateway_disabled_without_explicit_enable(self):
        message = seal(self.params, self.key, "fetch-task-v1")
        reserve = lambda *_args: self.fail("disabled gateway reserved a request")
        gateway = EgressGateway(authorized=lambda *_args: True, reserve=reserve)
        with self.assertRaisesRegex(FetchError, "egress_denied"):
            gateway.fetch(message, self.key)
        unavailable = EgressGateway(
            authorized=self.unavailable_authority, reserve=reserve, enabled=lambda: True,
        )
        with self.assertRaisesRegex(FetchError, "egress_denied"):
            unavailable.fetch(message, self.key)

    @staticmethod
    def unavailable_authority(*_args):
        raise ConnectionError("QA authority unavailable")

    def test_gateway_rechecks_authority_after_robots(self):
        active = True
        admissions = []
        requests = []

        class Connection:
            peer_ip = "93.184.216.34"
            tls_verified = True
            tls_hostname = "site.example"

            def get(self, target, **_options):
                nonlocal active
                requests.append(target)
                active = False
                return Response(404, "text/plain", b"")

            def close(self):
                pass

        @contextmanager
        def reserve(_task, url):
            admissions.append(url)
            yield

        gateway = EgressGateway(
            authorized=lambda _task, _url: active, reserve=reserve, enabled=lambda: True,
            resolver=lambda _host, **_kwargs: [Connection.peer_ip], connector=lambda *_a, **_kw: Connection(),
        )
        with self.assertRaisesRegex(FetchError, "egress_denied"):
            gateway.fetch(seal(self.params, self.key, "fetch-task-v1"), self.key)
        self.assertEqual(requests, ["/robots.txt"])
        self.assertEqual(admissions, ["https://site.example/robots.txt"])

    def test_results_bind_body_scope_and_purpose(self):
        task = Task.verify(seal(self.params, self.key, "fetch-task-v1"), self.key, now=self.now)
        body = b"<p>OK</p>"
        result = result_metadata(task, final_url=task.approved_url, status_code=200, content_type="text/html",
                                 body=body, redirect_chain=[], decision="qa", fetch_status="fixture")
        message = seal(result, self.key, "fetch-result-v1")
        self.assertEqual(verify_result(message, body, self.key, task)["fetch_status"], "fixture")
        with self.assertRaisesRegex(FetchError, "result_mismatch"):
            verify_result(message, b"<p>NO</p>", self.key, task)
        with self.assertRaisesRegex(FetchError, "invalid_signature"):
            Task.verify(message, self.key, now=self.now)


    def test_verified_fixture_dispatch_and_stop(self):
        class FixtureConnection:
            peer_ip = "93.184.216.34"
            tls_verified = True
            tls_hostname = "site.example"

            def get(self, target, **_options):
                if target == "/robots.txt":
                    return Response(200, "text/plain", b"User-agent: *\nAllow: /")
                return Response(200, "text/html", b"<p>Fixture</p>")

            def close(self):
                pass

        message = seal(self.params, self.key, "fetch-task-v1")
        result_key = b"z" * 32
        task = Task.verify(message, self.key)
        resolver = lambda _host: [FixtureConnection.peer_ip]
        connector = lambda *_args, **_kwargs: FixtureConnection()
        result, body = execute_fixture(message, self.key, result_key, resolver=resolver,
                                       connector=connector, stopped=lambda: False)
        self.assertEqual(verify_result(result, body, result_key, task)["fetch_status"], "fixture")
        self.assertEqual(body, b"<p>Fixture</p>")
        result, body = execute_fixture(message, self.key, result_key, resolver=resolver,
                                       connector=connector, stopped=lambda: True)
        self.assertEqual(verify_result(result, body, result_key, task)["error_code"], "cancelled")
        self.assertEqual(body, b"")


if __name__ == "__main__":
    unittest.main(verbosity=2)

