#!/usr/bin/env bash
# Dedicated QA host only. All interfaces are created after unshare.
set -euo pipefail
umask 077
evidence=${1:?Specify an evidence directory}
mkdir -p "$evidence/http-root"
root=$(realpath "$evidence/http-root")
nft -s list ruleset > "$evidence/before.nft"
status=0
unshare --net --mount --propagation private --fork bash -euo pipefail -c '
    ip link set lo up
    server=
    cleanup() {
        if [[ -n $server ]]; then kill "$server" 2>/dev/null || true; fi
        ip netns delete r4-client 2>/dev/null || true
    }
    trap cleanup EXIT
    ip netns add r4-client
    ip link add r4-target type veth peer r4-peer
    ip link set r4-peer netns r4-client
    ip address add fd00:5b:4::1/64 dev r4-target nodad
    ip link set r4-target up
    ip netns exec r4-client ip address add fd00:5b:4::2/64 dev r4-peer nodad
    ip netns exec r4-client ip link set r4-peer up
    python3 -u -m http.server 8080 --bind fd00:5b:4::1 --directory "$1" &
    server=$!
    sleep 1
    ip netns exec r4-client curl --noproxy "*" --max-time 3 -fsS -o /dev/null \
        -w "isolated IPv6 HTTP %{http_code}\n" "http://[fd00:5b:4::1]:8080/?qa=r4"
    unshare --net python3 -c "import errno,socket; sock=socket.socket(socket.AF_INET6); sock.settimeout(2); result=sock.connect_ex((\"fd00:5b:4::1\",8080)); assert result in (errno.ENETUNREACH, errno.EADDRNOTAVAIL), result; print(\"separate namespace IPv6 unavailable\", errno.errorcode[result])"
' _ "$root" 2>&1 | tee "$evidence/ipv6.log" || status=$?
nft -s list ruleset > "$evidence/after.nft"
diff -u "$evidence/before.nft" "$evidence/after.nft" > "$evidence/rules.diff"
exit "$status"
