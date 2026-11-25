"""Bounded local message transport for the explicitly approved offline profile."""
from base64 import b64decode, b64encode
import json
import os
from pathlib import Path
from stat import S_ISREG
from time import time
from uuid import uuid4

from contract import MAX_MESSAGE_BYTES, MAX_BODY_BYTES

INBOX = Path("/run/fetch/in")
OUTBOX = Path("/run/fetch/out")
PAYLOAD_LIMIT = 4 * (MAX_MESSAGE_BYTES + MAX_BODY_BYTES) // 3 + 1024


def signing_keys():
    with open(os.environ["FETCH_CHANNEL_KEY_FILE"], "rb") as handle:
        key = handle.read(65)
    if len(key) != 64:
        raise ValueError("approved-test channel requires 64 key bytes")
    return key[:32], key[32:]


def read_message(path, maximum):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as handle:
        info = os.fstat(handle.fileno())
        if not S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("expected private regular message file")
        if info.st_size > maximum:
            raise ValueError("message too large")
        data = handle.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError("message too large")
    return data


def write_message(path, message):
    temporary = path.with_name("." + uuid4().hex)
    try:
        with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640), "wb") as handle:
            handle.write(message)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def discard_stale_temporary_files(directory):
    cutoff = time() - 60
    for path in directory.glob(".*"):
        try:
            if len(path.name) == 33 and path.lstat().st_mtime < cutoff:
                path.unlink()
        except FileNotFoundError:
            continue


def pack(signed, body):
    return json.dumps([b64encode(signed).decode(), b64encode(body).decode()]).encode()


def unpack(data):
    fields = json.loads(data)
    if (not isinstance(fields, list) or len(fields) != 2
            or not all(isinstance(field, str) for field in fields)):
        raise ValueError("invalid result message")
    signed, body = (b64decode(field, validate=True) for field in fields)
    if len(signed) > MAX_MESSAGE_BYTES or len(body) > MAX_BODY_BYTES:
        raise ValueError("result exceeds channel limits")
    return signed, body
