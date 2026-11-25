#!/usr/bin/env sh
# Usage: sh infra/check-fetch-gateway.sh <collector container> <gateway container>
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
sh "$here/check-fetch-isolation.sh" "${1:?collector container required}"
sh "$here/check-fetch-isolation.sh" "${2:?gateway container required}"
docker exec "$1" python -c 'import os; from gateway_rpc import call; assert call(os.environ["FETCH_GATEWAY_SOCKET"], b"unsigned", peer_uid=10002) == b""'
docker exec "$2" python -c 'import os; from gateway_rpc import call; assert call(os.environ["FETCH_AUTHORITY_SOCKET"], b"{}", peer_uid=10001) == b"no"'
