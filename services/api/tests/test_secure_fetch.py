import gzip
from datetime import datetime, timedelta, timezone

import pytest

from secure_fetch import FetchError, Response, SecureWebFetcher, robots_allowed
from site_access import Authorization, SiteAccessPolicy

URL = "https://business.test/"
IP = "93.184.216.34"


def grant(*paths, stopped=False, expired=False):
    now = datetime.now(timezone.utc)
    return Authorization(URL, frozenset(paths or ("/",)), "test license", "reviewer", now - timedelta(days=1),
                         now + timedelta(hours=-1 if expired else 1), stopped)


class Transport:
    def __init__(self, responses=None, *, peer=IP, tls=True, fail=None):
        self.responses = responses or {}
        self.peer_ip = peer
        self.tls_hostname = "business.test"
        self.tls_verified = tls
        self.fail = fail
        self.connects, self.requests = [], []

    def connect(self, address, port, **options):
        self.connects.append((address, port, options))
        if self.fail == "connect":
            raise TimeoutError
        return self

    def get(self, target, **options):
        self.requests.append((target, options))
        if self.fail == "read":
            raise TimeoutError
        if target == "/robots.txt":
            return self.responses.get(target, Response(404, "text/plain", b""))
        return self.responses.get(target, Response(200, "text/html", b"<p>Test</p>"))

    def close(self):
        pass


@pytest.mark.parametrize("url", [
    "http://localhost/", "http://127.0.0.1/", "http://[::1]/", "http://10.1.2.3/",
    "http://169.254.169.254/", "http://[fc00::1]/", "http://2130706433/", "http://127.1/",
    "http://0x7f000001/", "file:///etc/hosts", "http://user:secret@business.test/",
    "https://business.test:1234/", "https://business.test/%2e%2e/private",
])
def test_unsafe_urls_stop_before_dns(url):
    def forbidden(host):
        pytest.fail("DNS may not run for blocked URLs")
    transport = Transport()
    with pytest.raises(FetchError):
        SecureWebFetcher(forbidden, transport.connect).fetch(url, grant())
    assert not transport.connects


def test_cancellation_during_dns_prevents_the_next_tcp_connection():
    transport = Transport()
    revoked = False

    def resolve_then_revoke(_host):
        nonlocal revoked
        revoked = True
        return [IP]

    with pytest.raises(FetchError, match="cancelled"):
        SecureWebFetcher(resolve_then_revoke, transport.connect).fetch(URL, grant(), cancel=lambda: revoked)
    assert not transport.connects


@pytest.mark.parametrize(("addresses", "peer", "tls", "error"), [
    ([IP, "10.0.0.1"], IP, True, "non_public_address"),
    (["::1"], IP, True, "non_public_address"),
    ([IP], "10.0.0.1", True, "non_public_address"),
    ([IP], "1.1.1.1", True, "peer_mismatch"),
    ([IP, "1.1.1.1"], IP, True, "peer_mismatch"),
    (["64:ff9b::a9fe:a9fe"], IP, True, "non_public_address"),
    ([IP], IP, False, "tls_unverified"),
    ([], IP, True, "dns_failed"),
])
def test_dns_peer_and_tls_gate(addresses, peer, tls, error):
    transport = Transport(peer=peer, tls=tls)
    with pytest.raises(FetchError, match=error):
        SecureWebFetcher(lambda host: addresses, transport.connect).fetch(URL, grant())
    assert not transport.requests


def test_bound_transport_preserves_host_sni_and_ignores_proxy(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:1234")
    transport = Transport()
    response, final, chain, robots = SecureWebFetcher(lambda host: [IP], transport.connect).fetch(URL, grant())
    assert response.status == 200 and final == URL and not chain and robots == "missing"
    assert all(address == IP and port == 443 and opts["tls_hostname"] == "business.test"
               for address, port, opts in transport.connects)
    assert all(opts["host"] == "business.test" and "cookie" not in opts for _, opts in transport.requests)


def test_robots_longest_tie_and_unreachable():
    body = b"User-agent: *\nDisallow: /\nUser-agent: GlobalLeadFixtureBot\nDisallow: /x\nAllow: /x/y$\n"
    assert robots_allowed(body, "/x/y")
    assert not robots_allowed(body, "/%78/other")
    assert not robots_allowed(body, "/x/y?query=1")
    assert robots_allowed(b"User-agent: *\nDisallow: /x\nAllow: /x\n", "/x")
    blocked = Transport({"/robots.txt": Response(200, "text/plain", b"User-agent: *\nDisallow: /")})
    with pytest.raises(FetchError, match="robots_denied"):
        SecureWebFetcher(lambda host: [IP], blocked.connect).fetch(URL, grant())
    assert [target for target, _ in blocked.requests] == ["/robots.txt"]
    unavailable = Transport({"/robots.txt": Response(500, "text/plain", b"")})
    with pytest.raises(FetchError, match="robots_unavailable"):
        SecureWebFetcher(lambda host: [IP], unavailable.connect).fetch(URL, grant())


@pytest.mark.parametrize(("status", "kind", "body", "error"), [
    (429, "text/html", b"", "http_429"), (403, "text/html", b"", "http_403"),
    (404, "text/html", b"", "http_404"), (500, "text/html", b"", "http_500"),
    (200, "application/json", b"{}", "unsupported_content_type"),
    (200, "text/html", b"x" * 100, "body_too_large"),
    (200, "text/html", gzip.decompress(gzip.compress(b"x" * 200)), "body_too_large"),
])
def test_response_limits_and_error_codes(status, kind, body, error):
    transport = Transport({"/": Response(status, kind, body)})
    with pytest.raises(FetchError, match=error):
        SecureWebFetcher(lambda host: [IP], transport.connect, max_bytes=64).fetch(URL, grant())
    assert len(transport.requests) == 2


@pytest.mark.parametrize(("fail", "error"), [("connect", "connect_timeout"), ("read", "read_timeout")])
def test_transport_timeout(fail, error):
    transport = Transport(fail=fail)
    with pytest.raises(FetchError, match=error):
        SecureWebFetcher(lambda host: [IP], transport.connect).fetch(URL, grant())


@pytest.mark.parametrize(("location", "error"), [
    ("http://127.0.0.1/", "non_public_address"),
    ("https://unapproved.test/", "outside_approved_scope"),
    ("/", "redirect_loop"),
])
def test_redirect_rechecked(location, error):
    transport = Transport({"/": Response(302, "text/html", b"", location)})
    with pytest.raises(FetchError, match=error):
        SecureWebFetcher(lambda host: [IP], transport.connect, min_interval=0).fetch(URL, grant())
    assert [target for target, _ in transport.requests] == ["/robots.txt", "/"]


def test_redirect_dns_change_stops_before_second_page():
    transport = Transport({"/": Response(302, "text/html", b"", "/next")})
    sequence = iter(([IP], [IP], [IP, "10.0.0.1"]))
    with pytest.raises(FetchError, match="non_public_address"):
        SecureWebFetcher(lambda host: next(sequence), transport.connect, min_interval=0).fetch(
            URL, grant("/", "/next"))
    assert [target for target, _ in transport.requests] == ["/robots.txt", "/"]


def test_policy_independent_of_identity_review_and_throttle():
    transport = Transport()
    fetcher = SecureWebFetcher(lambda host: [IP], transport.connect)
    assert SiteAccessPolicy().decide(URL, grant(expired=True), datetime.now(timezone.utc)).decision == "expired"
    for approval, code in ((None, "missing_authorization"), (grant(stopped=True), "site_stopped")):
        with pytest.raises(FetchError, match=code):
            fetcher.fetch(URL, approval)
    with pytest.raises(FetchError, match="cancelled"):
        fetcher.fetch(URL, grant(), cancel=lambda: True)
    assert not transport.connects
    fetcher.fetch(URL, grant())
    with pytest.raises(FetchError, match="site_rate_limited"):
        fetcher.fetch(URL, grant())
