#!/usr/bin/env bash
# Run on the dedicated QA host with an existing QA Compose bundle.
set -euo pipefail
umask 077

project=${QA_PROJECT:-globallead-5b-qa-r4}
[[ $project =~ ^globallead-5b-qa-r[45](-[a-z0-9]+)?$ ]]
action=${1:?Use deploy, check, scan or cleanup}
evidence=${QA_EVIDENCE_DIR:?Set QA_EVIDENCE_DIR to a project-owned directory}
mkdir -p "$evidence"
dc() { docker compose --project-name "$project" "$@"; }

case "$action" in
    deploy)
        shift
        (($#)) || { echo "Specify the QA services to start." >&2; exit 2; }
        test -z "$(docker ps -aq --filter "label=com.docker.compose.project=$project")"
        dc config --quiet
        dc up --pull never --no-build -d --wait "$@" </dev/null
        ;;
    check)
        shift
        dc logs --no-color > "$evidence/services.log"
        if (($#)); then
            dc run --rm --no-deps -T "$@" </dev/null 2>&1 | tee "$evidence/check.log"
        fi
        ;;
    scan)
        image=${2:?Specify an existing local image}
        scanner=${TRIVY_BIN:?Specify the verified Trivy executable}
        cache=${TRIVY_CACHE_DIR:?Specify the preloaded vulnerability database cache}
        archive=$(mktemp "$evidence/image.XXXXXX")
        trap 'rm -f -- "$archive"' EXIT
        docker image inspect "$image" --format '{{.Id}}' > "$evidence/image-id.txt"
        docker image save "$image" -o "$archive"
        timeout 120 unshare --net -- "$scanner" image --cache-dir "$cache" \
            --input "$archive" --scanners vuln --offline-scan --skip-db-update \
            --skip-java-db-update --disable-telemetry --parallel 1 \
            --format json --output "$evidence/trivy.json"
        ;;
    cleanup)
        dc logs --no-color > "$evidence/services.log" 2>&1 || true
        dc down -v </dev/null
        docker ps -a --filter "label=com.docker.compose.project=$project" > "$evidence/after-ps.txt"
        docker network ls --filter "label=com.docker.compose.project=$project" > "$evidence/after-networks.txt"
        docker volume ls --filter "label=com.docker.compose.project=$project" > "$evidence/after-volumes.txt"
        ;;
    *) exit 2 ;;
esac
