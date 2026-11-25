"""Policy checks shared by the fixture harness and isolated transport."""
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import datetime, timezone
from ipaddress import IPv6Address, ip_address, ip_network
import re
from time import monotonic
from typing import Protocol
from urllib.parse import urljoin, urlsplit

from site_access import Authorization, SiteAccessPolicy, authority

USER_AGENT = "GlobalLeadFixtureBot"
REDIRECTS = {301, 302, 303, 307, 308}
NAT64_PREFIXES = (ip_network("64:ff9b::/96"), ip_network("64:ff9b:1::/48"))
UNRESERVED = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")


class FetchError(Exception):
    pass


def validated_target(url):
    if len(url) > 2048 or any(ord(c) <= 32 or c == "\\" for c in url):
        raise FetchError("invalid_url")
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").rstrip(".").encode("idna").decode().lower()
        default = {"http": 80, "https": 443}.get(parts.scheme)
        if (default is None or parts.username is not None or not host or parts.fragment
                or parts.port not in (None, default)
                or any(piece in (".", "..") for piece in parts.path.split("/"))
                or re.search(r"%(?:2f|5c|2e|00|0d|0a)", parts.path, re.I)):
            raise ValueError
        try:
            literal = ip_address(host)
        except ValueError:
            if (not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,62}", host)
                    or host.endswith((".localhost", ".local", ".internal", ".home.arpa"))
                    or any(re.fullmatch(r"(?:0x[0-9a-f]+|[0-9]+)", label) for label in host.split(".")[-1:])):
                raise ValueError
        else:
            public_address(str(literal))
        return host, default
    except ValueError as error:
        raise FetchError("invalid_url") from error


def public_address(raw):
    try:
        address = ip_address(raw)
    except ValueError as error:
        raise FetchError("invalid_address") from error
    if (not address.is_global or address.is_multicast or address.is_reserved or "%" in raw
            or (isinstance(address, IPv6Address) and
                (address.is_site_local or address.ipv4_mapped is not None
                 or address.sixtofour is not None or address.teredo is not None
                 or any(address in prefix for prefix in NAT64_PREFIXES)))):
        raise FetchError("non_public_address")
    return str(address)


def robots_octets(value):
    def escaped(match):
        octet = int(match[0][1:], 16)
        return chr(octet) if octet in UNRESERVED else f"%{octet:02X}"

    if re.search(r"%(?![a-f0-9]{2})", value, re.I):
        raise FetchError("robots_ambiguous")
    normalized = re.sub(r"%[a-f0-9]{2}", escaped, value, flags=re.I)
    return "".join(c if ord(c) < 128 else "".join(f"%{b:02X}" for b in c.encode()) for c in normalized)


def robots_allowed(body, target):
    groups = []
    agents, rules = [], []
    seen_directive = False
    for raw in body.decode("utf-8-sig").splitlines():
        key, separator, value = raw.split("#", 1)[0].partition(":")
        if not separator:
            continue
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if seen_directive:
                groups.append((agents, rules))
                agents, rules, seen_directive = [], [], False
            agents.append(value.lower())
        elif agents and key in ("allow", "disallow"):
            seen_directive = True
            if value:
                rules.append((value, key == "allow"))
    groups.append((agents, rules))
    selected = [rules for agents, rules in groups if USER_AGENT.lower() in agents]
    if not selected:
        selected = [rules for agents, rules in groups if "*" in agents]
    target = robots_octets(target)
    matches = []
    for rules in selected:
        for value, allow in rules:
            if not value.startswith("/") or len(value) > 1024 or value.count("*") > 3:
                raise FetchError("robots_ambiguous")
            anchored = value.endswith("$")
            pattern = robots_octets(value[:-1] if anchored else value)
            regex = ".*".join(re.escape(piece) for piece in pattern.split("*"))
            if re.match(regex + (r"\Z" if anchored else ""), target):
                matches.append((len(re.sub(r"%[A-F0-9]{2}", "x", pattern.replace("*", ""))), allow))
    return max(matches, default=(0, True))[1]


@dataclass(frozen=True)
class Response:
    status: int
    content_type: str
    body: bytes
    location: str | None = None


class BoundConnection(Protocol):
    peer_ip: str
    tls_hostname: str | None
    tls_verified: bool

    def get(self, target: str, *, host: str, user_agent: str, max_decoded_bytes: int,
            read_timeout: float, cancelled) -> Response: ...
    def close(self) -> None: ...


class SecureWebFetcher:
    """Use only a pinned test connection and validate the actual peer before sending HTTP."""
    def __init__(self, resolver, connector, *, clock=monotonic, max_bytes=2_097_152,
                 max_total=8_388_608, min_interval=1.0, max_duration=10, max_requests=8,
                 request_scope=None, address_policy=public_address):
        self.resolver, self.connector = resolver, connector
        self.clock = clock
        self.max_bytes, self.remaining = max_bytes, max_total
        self.min_interval = min_interval
        self.max_duration = max_duration
        self.requests_left = max_requests
        self.request_scope = request_scope or (lambda _url: nullcontext())
        self.address_policy = address_policy
        self.next_page = {}
        self.robots_cache = {}
        self.policy = SiteAccessPolicy()

    def _get(self, url, deadline, cancel, *, cap):
        with self.request_scope(url):
            return self._get_admitted(url, deadline, cancel, cap=cap)

    def _get_admitted(self, url, deadline, cancel, *, cap):
        if cancel():
            raise FetchError("cancelled")
        if self.requests_left <= 0:
            raise FetchError("request_budget_exhausted")
        self.requests_left -= 1
        host, port = validated_target(url)
        try:
            addresses = frozenset(self.address_policy(ip) for ip in self.resolver(host))
        except OSError as error:
            raise FetchError("dns_failed") from error
        if not addresses:
            raise FetchError("dns_failed")
        remaining = deadline - self.clock()
        if remaining <= 0:
            raise FetchError("total_timeout")
        parts = urlsplit(url)
        tls_hostname = host if parts.scheme == "https" else None
        if cancel():
            raise FetchError("cancelled")
        try:
            pinned = sorted(addresses)[0]
            connection = self.connector(pinned, port, tls_hostname=tls_hostname,
                                        connect_timeout=min(3.0, remaining), cancelled=cancel)
        except TimeoutError as error:
            raise FetchError("connect_timeout") from error
        try:
            if self.address_policy(connection.peer_ip) != pinned:
                raise FetchError("peer_mismatch")
            if tls_hostname and (not connection.tls_verified or connection.tls_hostname != tls_hostname):
                raise FetchError("tls_unverified")
            remaining = deadline - self.clock()
            if remaining <= 0 or cancel():
                raise FetchError("cancelled" if cancel() else "total_timeout")
            target = (parts.path or "/") + ("?" + parts.query if parts.query else "")
            bound = min(cap, self.remaining)
            if bound <= 0:
                raise FetchError("body_too_large")
            try:
                response = connection.get(target, host=host, user_agent=USER_AGENT, max_decoded_bytes=bound,
                                          read_timeout=min(4.0, remaining), cancelled=cancel)
            except TimeoutError as error:
                raise FetchError("read_timeout") from error
            if self.clock() > deadline:
                raise FetchError("total_timeout")
            if len(response.body) > bound:
                raise FetchError("body_too_large")
            self.remaining -= len(response.body)
            return response
        finally:
            connection.close()

    def _robots(self, url, deadline, cancel):
        key = authority(url)
        entry = self.robots_cache.get(key)
        if entry is None or entry[0] <= self.clock():
            parts = urlsplit(url)
            response = self._get(f"{parts.scheme}://{parts.netloc}/robots.txt", deadline, cancel, cap=512000)
            if response.status in (404, 410):
                value = None
            elif response.status == 200 and response.content_type.split(";")[0].strip().lower() == "text/plain":
                value = response.body
            else:
                raise FetchError("robots_unavailable")
            entry = self.clock() + 300, value
            self.robots_cache[key] = entry
        parts = urlsplit(url)
        target = (parts.path or "/") + ("?" + parts.query if parts.query else "")
        try:
            if entry[1] is not None and not robots_allowed(entry[1], target):
                raise FetchError("robots_denied")
        except UnicodeError as error:
            raise FetchError("robots_ambiguous") from error
        return "missing" if entry[1] is None else "allowed"

    def fetch(self, url: str, approval: Authorization | None, cancel=lambda: False):
        deadline = self.clock() + self.max_duration
        chain = []
        for _ in range(4):
            host, _ = validated_target(url)
            decision = self.policy.decide(url, approval, datetime.now(timezone.utc))
            if decision.decision != "allowed":
                raise FetchError(decision.reason)
            if url in chain:
                raise FetchError("redirect_loop")
            now = self.clock()
            if self.next_page.get(host, 0) > now:
                raise FetchError("site_rate_limited")
            robots = self._robots(url, deadline, cancel)
            self.next_page[host] = self.clock() + self.min_interval
            result = self._get(url, deadline, cancel, cap=self.max_bytes)
            if result.status in REDIRECTS and result.location:
                chain.append(url)
                url = urljoin(url, result.location)
                continue
            if result.status != 200:
                raise FetchError(f"http_{result.status}")
            if result.content_type.split(";")[0].strip().lower() != "text/html":
                raise FetchError("unsupported_content_type")
            return result, url, tuple(chain), robots
        raise FetchError("redirect_limit")
