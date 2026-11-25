"""Read and authenticate the pinned QA image without booting it."""
import hashlib
import json
from pathlib import Path
import struct
import sys

EXPECTED_SIZE = 259981312
EXPECTED_HASH = "406630c08b5e545fcc7209854b129d47e3af822db128c9f19336593b5a2d3fe0"


def verify(path):
    size = path.stat().st_size
    if size != EXPECTED_SIZE:
        raise ValueError(f"incomplete or unexpected image length: {size}")
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
        if digest != EXPECTED_HASH:
            raise ValueError("digest differs from the pinned Canonical signed manifest")
        file.seek(0)
        header = file.read(104)
    magic, version, backing_offset, backing_size, cluster_bits, virtual_size = struct.unpack_from(">4sIQIIQ", header)
    if magic != b"QFI\xfb" or version != 3:
        raise ValueError("expected a QCOW2 v3 image")
    incompatible = struct.unpack_from(">Q", header, 72)[0]
    if backing_offset or backing_size or incompatible & (1 << 2):
        raise ValueError("image references backing storage or external data")
    if not 0 < virtual_size <= 6 * 1024**3:
        raise ValueError("virtual size outside the 6 GiB target")
    return {
        "sha256": digest, "file_bytes": size, "virtual_bytes": virtual_size,
        "format": "qcow2-v3", "cluster_bits": cluster_bits,
        "backing_offset": backing_offset, "backing_name_bytes": backing_size, "external_data_bit": False,
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python qa-image-evidence.py PATH")
    try:
        print(json.dumps(verify(Path(sys.argv[1])), indent=2))
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from None
