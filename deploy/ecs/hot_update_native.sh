#!/usr/bin/env bash
# Atomic native systemd hot-update for 2 GiB Alibaba Cloud ECS (preserves app.env & visitor DBs).
set -euo pipefail

[[ $(id -u) == 0 ]] || { echo 'Run as root (sudo bash).'; exit 1; }

release_dir=$(cd "$(dirname "$0")/../.." && pwd -P)
[[ $release_dir == /opt/round-observatory/releases/* ]] || {
    echo 'Extract release archive under /opt/round-observatory/releases/<release> first.'
    exit 1
}

previous=$(readlink -f /opt/round-observatory/current || true)
chown -R root:round-observatory "$release_dir"
chmod -R g+rX "$release_dir"
if [[ -f "$release_dir/data/completeness-report.json" ]]; then
    chown round-observatory:round-observatory "$release_dir/data/completeness-report.json"
    chmod 640 "$release_dir/data/completeness-report.json"
fi

rollback() {
    echo "Hot-update failed for $release_dir; rolling back to ${previous:-none}" >&2
    if [[ -n "$previous" && -d "$previous" ]]; then
        ln -sfn "$previous" /opt/round-observatory/current
        systemctl restart round-observatory || true
    fi
    exit 1
}

ln -sfn "$release_dir" /opt/round-observatory/current

if ! systemctl restart round-observatory; then
    rollback
fi

healthy=0
for _ in $(seq 1 15); do
    if curl -fsS --max-time 5 http://127.0.0.1:8080/api/health >/dev/null 2>&1; then
        healthy=1
        break
    fi
    sleep 1
done

if [[ $healthy -ne 1 ]]; then
    rollback
fi

# Retain the latest 5 releases to avoid filling 2 GiB ECS disk
ls -1dt /opt/round-observatory/releases/ecs-* 2>/dev/null | tail -n +6 | while read -r old_dir; do
    if [[ -n "$old_dir" && "$old_dir" != "$release_dir" && "$old_dir" != "$previous" ]]; then
        rm -rf "$old_dir"
    fi
done

echo "ECS hot-update active: $(basename "$release_dir") (previous: ${previous:-none})"
