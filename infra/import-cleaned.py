"""Stream a reviewed DCE CSV export into tenant-scoped GlobalLead import APIs."""
import argparse
from base64 import b64encode
import csv
import getpass
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener
from uuid import NAMESPACE_URL, uuid5


MAX_BYTES = 4_000_000
MAX_ROWS = 10_000
COMPANY_MAPPING = {
    "name": "display_name", "domain": "domain", "country": "country_code",
    "industry": "industry", "notes": "description",
}


def encode_row(row):
    buffer = io.StringIO(newline="")
    csv.writer(buffer, lineterminator="\r\n").writerow(row)
    return buffer.getvalue()


def shards(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        columns = next(reader, [])
        if not columns or not all(columns) or len(set(columns)) != len(columns):
            raise ValueError("Missing or duplicate CSV header")
        header = encode_row(columns)
        header_size = len(header.encode())
        parts = [header]
        size = header_size
        start = 2
        for row_number, row in enumerate(reader, 2):
            if len(row) != len(columns):
                raise ValueError(f"Invalid CSV column count at logical row {row_number}")
            line = encode_row(row)
            length = len(line.encode())
            if length + header_size > MAX_BYTES:
                raise ValueError(f"CSV row {row_number} exceeds the shard size")
            if size + length > MAX_BYTES or len(parts) > MAX_ROWS:
                yield start, row_number - 1, "".join(parts)
                start, parts, size = row_number, [header], header_size
            parts.append(line)
            size += length
        if len(parts) == 1:
            raise ValueError("CSV contains no records")
        yield start, row_number, "".join(parts)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, url):
        return None


def call(client, base, endpoint, payload=None, *, retry=False):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
    request = Request(base + "/api/v1" + endpoint, data=data, headers={
        "Content-Type": "application/json", "X-Globallead-Request": "1",
    })
    for attempt in range(10 if retry else 1):
        try:
            with client.open(request, timeout=90) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code not in {429, 502, 503, 504} or not retry or attempt == 9:
                raise RuntimeError(f"{endpoint} returned HTTP {error.code}") from None
        except (TimeoutError, URLError):
            if not retry or attempt == 9:
                raise RuntimeError(f"{endpoint} connection failed") from None
        time.sleep(min(15, 2 ** attempt))


def import_file(args):
    base = args.url.rstrip("/")
    url = urlsplit(base)
    if (not url.hostname or url.username or url.password or url.path or url.query or url.fragment
            or (url.scheme != "https" and (url.scheme != "http" or url.hostname not in
                                           {"localhost", "127.0.0.1", "::1"}))):
        raise ValueError("Provide an HTTPS origin or local loopback origin")
    client = build_opener(NoRedirect(), HTTPCookieProcessor())
    if args.gateway_user:
        if ":" in args.gateway_user:
            raise ValueError("Gateway username cannot contain a colon")
        gateway_password = os.environ.get("GLOBALLEAD_GATEWAY_PASSWORD") or getpass.getpass("Gateway password: ")
        credentials = b64encode(f"{args.gateway_user}:{gateway_password}".encode()).decode("ascii")
        # All requests use the checked origin and redirects are disabled.
        client.addheaders.append(("Authorization", "Basic " + credentials))
    password = os.environ.get("GLOBALLEAD_IMPORT_PASSWORD") or getpass.getpass()
    call(client, base, "/auth/login", {"email": args.email, "password": password})
    catalog = args.kind != "trade_records"
    route = "/catalog/imports" if catalog else "/trade/imports"
    for first, last, content in shards(args.path):
        sha = hashlib.sha256(content.encode()).hexdigest()
        options = {"mapping": COMPANY_MAPPING if args.kind == "companies" else {},
                   "kind": args.kind, "source_namespace": args.namespace} if catalog else {
            "source_namespace": args.namespace, "format": "cleaning_engine", "require_review": True,
            "hs_code": args.hs_code, "hs_version": args.hs_version, "direction": args.direction,
        }
        label = f"{args.namespace}/{args.path.name}:{first}-{last}"
        identity = json.dumps([args.scope, label, sha, options], sort_keys=True)
        body = {**options, "request_id": str(uuid5(NAMESPACE_URL, identity)), "source_label": label,
                "source_type": args.scope, "usage_authorized": True, "content": content}
        preview = call(client, base, route + "/preview", body, retry=True)
        if catalog and any("error" in row for row in preview["rows"]):
            raise ValueError(f"Catalog preview failed for shard at row {first}")
        result = call(client, base, route, body, retry=True) if args.submit else {"status": "preview"}
        print(json.dumps({"rows": [first, last], "sha256": sha, "request_id": body["request_id"],
                          "status": result["status"], "id": result.get("id")}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("companies", "contacts", "products", "trade_records"))
    parser.add_argument("path", type=Path)
    parser.add_argument("--url", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--gateway-user", help="Optional HTTP Basic authentication user for a QA gate")
    parser.add_argument("--namespace", required=True)
    parser.add_argument("--scope", choices=("synthetic", "authorized_dataset"), required=True)
    parser.add_argument("--confirm-use", action="store_true", required=True)
    parser.add_argument("--submit", action="store_true", help="Queue shards for manual review")
    parser.add_argument("--hs-code")
    parser.add_argument("--hs-version")
    parser.add_argument("--direction", choices=("import", "export"))
    args = parser.parse_args()
    if args.kind == "trade_records" and not all((args.hs_code, args.hs_version, args.direction)):
        parser.error("Trade exports require verified HS code, version and direction for the entire file")
    try:
        import_file(args)
    except (ValueError, csv.Error, OSError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
