#!/usr/bin/env sh
# Usage: sh infra/check-fetch-isolation.sh <running-approved-test-fetch-container>
# Run against a dedicated QA project only.
set -eu
container="${1:?provide the isolated fetch container ID}"
docker version --format 'server={{.Server.Version}} os={{.Server.Os}}'
docker inspect --format 'network={{.HostConfig.NetworkMode}} rootfs_readonly={{.HostConfig.ReadonlyRootfs}} privileged={{.HostConfig.Privileged}} cap_drop={{.HostConfig.CapDrop}}' "$container"
test "$(docker inspect --format '{{.HostConfig.NetworkMode}} {{.HostConfig.ReadonlyRootfs}} {{.HostConfig.Privileged}}' "$container")" = 'none true false'
docker exec -i "$container" python - <<'PY'
from pathlib import Path
import os
import socket

assert os.getuid() == 10002
assert set(name for _, name in socket.if_nameindex()) == {"lo"}
status = Path("/proc/self/status").read_text()
assert "CapEff:\t0000000000000000" in status and "NoNewPrivs:\t1" in status
assert "DATABASE_URL" not in os.environ and "CELERY_BROKER_URL" not in os.environ
routes = Path("/proc/net/route").read_text().splitlines()
assert len(routes) == 1, routes
ipv6 = Path("/proc/net/ipv6_route")
if ipv6.exists():
    assert all(row.split()[-1] == "lo" for row in ipv6.read_text().splitlines())
print("Only loopback; no IPv4/IPv6 external interface; non-root and no business credentials")
PY
