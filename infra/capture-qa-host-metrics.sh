#!/bin/sh
# Run through an already trusted SSH session. stdout is the only output sink.
set -eu
export LC_ALL=C
INTERVAL=60
COUNT=10080
i=0
while [ "$i" -lt "$COUNT" ]; do
    printf 'sample %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    awk '/^cpu / || /^procs_running /' /proc/stat
    awk '/^(MemTotal|MemAvailable|SwapTotal|SwapFree|Dirty|Writeback):/' /proc/meminfo
    for kind in cpu memory io; do
        if [ -r "/proc/pressure/$kind" ]; then
            sed "s/^/psi $kind /" "/proc/pressure/$kind"
        fi
    done
    awk '$3 == "vda" || $3 == "vdb" || $3 == "vdc" {print "diskstats", $0}' /proc/diskstats
    df -PB1 / /data /data50 | awk 'NR>1 {print "space_bytes",$6,$2,$3,$4}'
    df -Pi / /data /data50 | awk 'NR>1 {print "inode",$6,$2,$3,$4}'
    if [ "$((i % 5))" -eq 0 ]; then
        # IDs are pseudonymized. No names, commands, image tags, addresses or environment values.
        if ids=$(timeout 5 docker ps -q --no-trunc); then
            if [ -n "$ids" ]; then
                if rows=$(timeout 8 docker inspect --format '{{.Id}} {{.State.Status}} {{.RestartCount}}' $ids); then
                    printf '%s\n' "$rows" | while read -r id status restarts; do
                        tag=$(printf '%s' "$id" | sha256sum | cut -c1-16)
                        printf 'container_state %s %s %s\n' "$tag" "$status" "$restarts"
                    done
                else
                    printf 'gap container_state\n'
                fi
                if stats=$(timeout 12 docker stats --no-stream --format '{{.ID}}|{{.CPUPerc}}|{{.MemUsage}}|{{.BlockIO}}' $ids); then
                    printf '%s\n' "$stats" | while IFS='|' read -r id cpu mem block; do
                        # docker stats may truncate IDs. Map only unique prefixes.
                        full=$(printf '%s\n' "$ids" | awk -v p="$id" 'index($0,p)==1 {v=$0;n++} END {if(n==1) print v}')
                        if [ -n "$full" ]; then
                            tag=$(printf '%s' "$full" | sha256sum | cut -c1-16)
                            printf 'container_sample %s %s | %s | %s\n' "$tag" "$cpu" "$mem" "$block"
                        else
                            printf 'gap container_id_mapping\n'
                        fi
                    done
                else
                    printf 'gap container_sample\n'
                fi
            else
                printf 'container_count 0\n'
            fi
        else
            printf 'gap docker_ps\n'
        fi
    fi
    printf 'end_sample\n'
    i=$((i + 1))
    if [ "$i" -lt "$COUNT" ]; then
        sleep "$INTERVAL"
    fi
done
