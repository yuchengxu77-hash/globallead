"""Independent gateway for signed and authorized web requests."""
from contextlib import contextmanager
from ipaddress import ip_address
import json
from os import environ
import ssl
from time import monotonic, sleep

from channel import pack, signing_keys
from contract import Task, result_metadata, seal
from gateway import EgressGateway
from gateway_rpc import call, serve
from offline_channel_worker import ADDRESS, HOST, BundledConnection
from secure_fetch import FetchError
from socket_transport import _connect


def socket_profile():
    # A dedicated QA network owns this single endpoint. The public transport
    # continues to reject private peers in every other profile.
    pinned = ip_address("10.219.52.3")
    tls = ssl.create_default_context(cafile="/run/qa/fixture-ca.pem")

    def address_policy(raw):
        if raw != str(pinned):
            raise FetchError("egress_denied")
        return raw

    def connect(address, port, *, tls_hostname, connect_timeout, cancelled):
        if address_policy(address) != str(pinned) or port != 443 or tls_hostname != HOST:
            raise FetchError("egress_denied")
        return _connect(pinned, port, HOST, connect_timeout, tls, cancelled=cancelled)

    return dict(address_policy=address_policy, connector=connect,
                resolver=lambda host, **_kwargs: [str(pinned)] if host == HOST else [])


def run(envelope, task_key, result_key, authority_path, transport=None):
    task = Task.verify(envelope, task_key)
    public = task.approved_host != HOST
    if public and environ.get("FETCH_APPROVED_PUBLIC_ENABLED") != "true":
        raise FetchError("egress_denied")

    def check(action, url):
        request = json.dumps({"action": action, "url": url, "envelope": envelope.decode("ascii")})
        return call(authority_path, request.encode(), peer_uid=10001, timeout=1.5)

    @contextmanager
    def reserve(_task, url):
        deadline = monotonic() + .5
        result = check("reserve", url)
        while result == b"wait" and monotonic() < deadline:
            sleep(.05)
            result = check("reserve", url)
        if result != b"yes":
            raise FetchError("request_denied")
        yield

    if public:
        transport = {}
    elif transport is None:
        transport = dict(resolver=lambda host, **_kwargs: [ADDRESS] if host == HOST else [],
                         connector=lambda *_args, **_kwargs: BundledConnection())
    gateway = EgressGateway(
        authorized=lambda _task, url: check("check", url) == b"yes",
        reserve=reserve,
        enabled=lambda: public or environ.get("FETCH_GATEWAY_APPROVED_TEST") == "true",
        **transport,
    )
    try:
        response, final, redirects, robots = gateway.fetch(envelope, task_key)
        body = response.body
        metadata = result_metadata(task, final_url=final, status_code=response.status,
                                   content_type=response.content_type, body=body,
                                   redirect_chain=redirects, decision=robots,
                                   fetch_status="approved_public" if public else "approved_test")
    except (FetchError, OSError):
        body = b""
        metadata = result_metadata(task, final_url=None, status_code=None, content_type=None,
                                   body=body, redirect_chain=[], decision="blocked",
                                   fetch_status="blocked", error_code="gateway_denied")
    return pack(seal(metadata, result_key, "fetch-result-v1"), body)


def main():
    keys = signing_keys()
    transport = socket_profile() if environ.get("FETCH_GATEWAY_QA_SOCKET") == "true" else None

    def handle(message):
        try:
            return run(message, *keys, environ["FETCH_AUTHORITY_SOCKET"], transport)
        except (FetchError, ValueError):
            return b""

    serve(environ["FETCH_GATEWAY_SOCKET"], 10002, handle)


if __name__ == "__main__":
    main()
