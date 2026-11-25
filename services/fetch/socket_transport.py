"""HTTP/1.1 transport for the isolated fetch process."""

import http.client
import socket
import ssl
from ipaddress import ip_address
from select import select
from threading import BoundedSemaphore, Event, Thread
from time import monotonic

from secure_fetch import FetchError, REDIRECTS, Response, public_address


DNS_SLOTS = BoundedSemaphore(4)


def resolve(host, *, timeout=2.0, cancelled=lambda: False):
    """Bound caller wait and the number of outstanding system DNS lookups."""
    if cancelled():
        raise FetchError("cancelled")
    if timeout <= 0 or not DNS_SLOTS.acquire(blocking=False):
        raise FetchError("dns_unavailable")
    finished = Event()
    answer = []

    def lookup():
        try:
            answer.append({entry[4][0] for entry in socket.getaddrinfo(
                host, None, family=socket.AF_UNSPEC, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP
            )})
        except OSError:
            pass
        finally:
            DNS_SLOTS.release()
            finished.set()

    deadline = monotonic() + timeout
    try:
        Thread(target=lookup, daemon=True).start()
    except RuntimeError as error:
        DNS_SLOTS.release()
        raise FetchError("dns_unavailable") from error
    while True:
        if cancelled():
            raise FetchError("cancelled")
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise FetchError("dns_timeout")
        if finished.wait(min(.05, remaining)):
            if not answer:
                raise FetchError("dns_failed")
            return answer[0]


class SocketConnection:
    def __init__(self, sock, peer_ip, tls_hostname):
        self.sock = sock
        self.peer_ip = peer_ip
        self.tls_hostname = tls_hostname
        self.tls_verified = tls_hostname is not None

    def close(self):
        self.sock.close()

    def get(self, target, *, host, user_agent, max_decoded_bytes, read_timeout, cancelled=lambda: False):
        # Fixed receive deadlines also cover slow response headers and chunk framing.
        finished = Event()
        timed_out = Event()
        aborted = Event()
        deadline = monotonic() + read_timeout

        def interrupt():
            while not finished.is_set():
                if cancelled():
                    aborted.set()
                    break
                remaining = deadline - monotonic()
                if remaining <= 0:
                    timed_out.set()
                    break
                if finished.wait(min(.05, remaining)):
                    return
            if finished.is_set():
                return
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        if (not target.startswith("/") or target.startswith("//")
                or any(ord(char) <= 32 or ord(char) == 127 for char in target + host + user_agent)):
            raise FetchError("invalid_request_target")
        if ":" in host:
            host = f"[{host}]"
        request = (f"GET {target} HTTP/1.1\r\nHost: {host}\r\nUser-Agent: {user_agent}\r\n"
                   "Accept-Encoding: identity\r\nConnection: close\r\n\r\n")
        started = monotonic()
        guard = Thread(target=interrupt, daemon=True)
        guard.start()
        response = None
        try:
            if cancelled():
                raise FetchError("cancelled")
            self.sock.settimeout(read_timeout)
            self.sock.sendall(request.encode("ascii"))
            response = http.client.HTTPResponse(self.sock)
            response.begin()
            headers = response.headers
            media_type = headers.get("Content-Type", "")
            if response.status in REDIRECTS:
                locations = headers.get_all("Location", [])
                if len(locations) != 1:
                    raise FetchError("invalid_redirect")
                return Response(response.status, media_type, b"", locations[0])
            if response.status != 200:
                return Response(response.status, media_type, b"")
            content_encodings = headers.get_all("Content-Encoding", [])
            if content_encodings and [value.lower().strip() for value in content_encodings] != ["identity"]:
                raise FetchError("unsupported_content_encoding")
            if (len(headers.get_all("Content-Type", [])) != 1
                    or media_type.split(";", 1)[0].strip().lower() not in {"text/html", "text/plain"}):
                raise FetchError("unsupported_content_type")
            sizes = headers.get_all("Content-Length", [])
            encodings = headers.get_all("Transfer-Encoding", [])
            if len(sizes) > 1 or len(encodings) > 1 or (sizes and encodings):
                raise FetchError("ambiguous_response_framing")
            if encodings and encodings[0].strip().lower() != "chunked":
                raise FetchError("unsupported_transfer_encoding")
            if sizes and (not sizes[0].isascii() or not sizes[0].isdecimal()
                          or len(sizes[0]) > 12 or int(sizes[0]) > max_decoded_bytes):
                raise FetchError("body_too_large")

            body = bytearray()
            while len(body) <= max_decoded_bytes:
                chunk = response.read1(min(16384, max_decoded_bytes + 1 - len(body)))
                if not chunk:
                    break
                body.extend(chunk)
            if aborted.is_set() or cancelled():
                raise FetchError("cancelled")
            if timed_out.is_set() or monotonic() - started >= read_timeout:
                raise TimeoutError
            if len(body) > max_decoded_bytes:
                raise FetchError("body_too_large")
            if sizes and int(sizes[0]) != len(body):
                raise FetchError("incomplete_response")
            return Response(response.status, media_type, bytes(body))
        except (OSError, UnicodeError, http.client.HTTPException) as error:
            if aborted.is_set():
                raise FetchError("cancelled") from error
            if timed_out.is_set() or isinstance(error, TimeoutError):
                raise TimeoutError from error
            raise FetchError("invalid_http_response") from error
        finally:
            finished.set()
            if response is not None:
                response.close()


def connect(address, port, *, tls_hostname, connect_timeout, cancelled=lambda: False):
    """Dial a numeric address without a second resolver or ambient proxy."""
    pinned = ip_address(public_address(address))
    context = ssl.create_default_context() if tls_hostname else None
    return _connect(pinned, port, tls_hostname, connect_timeout, context, cancelled=cancelled)


def _connect(pinned, port, tls_hostname, timeout, context, *, cancelled=lambda: False):
    started = monotonic()
    family = socket.AF_INET6 if pinned.version == 6 else socket.AF_INET
    sock = socket.socket(family, socket.SOCK_STREAM, socket.IPPROTO_TCP)
    try:
        if cancelled():
            raise FetchError("cancelled")
        sock.settimeout(timeout)
        sock.connect((str(pinned), port))
        if ip_address(sock.getpeername()[0]) != pinned:
            raise FetchError("peer_mismatch")
        if tls_hostname is not None:
            if context.verify_mode != ssl.CERT_REQUIRED or not context.check_hostname:
                raise FetchError("tls_unverified")
            sock = context.wrap_socket(sock, server_hostname=tls_hostname, do_handshake_on_connect=False)
            sock.setblocking(False)
            while True:
                if cancelled():
                    raise FetchError("cancelled")
                remaining = started + timeout - monotonic()
                if remaining <= 0:
                    raise TimeoutError
                try:
                    sock.do_handshake()
                    break
                except ssl.SSLWantReadError:
                    select([sock], [], [], min(.05, remaining))
                except ssl.SSLWantWriteError:
                    select([], [sock], [], min(.05, remaining))
            if ip_address(sock.getpeername()[0]) != pinned:
                raise FetchError("peer_mismatch")
        if cancelled():
            raise FetchError("cancelled")
        return SocketConnection(sock, str(pinned), tls_hostname)
    except ssl.SSLError as error:
        sock.close()
        raise FetchError("tls_unverified") from error
    except Exception:
        sock.close()
        raise

