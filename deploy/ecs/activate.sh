#!/usr/bin/env bash
set -euo pipefail
[[ $(id -u) == 0 ]] || { echo 'Run as root (sudo bash).'; exit 1; }
release_dir=$(cd "$(dirname "$0")/../.." && pwd -P)
[[ $release_dir == /opt/round-observatory/releases/* ]] || { echo 'Extract release under /opt/round-observatory/releases first.'; exit 1; }
export ROUND_RELEASE=$(basename "$release_dir")
[[ $ROUND_RELEASE =~ ^[a-zA-Z0-9_.-]+$ ]] || exit 1
compose=(docker compose -f "$release_dir/deploy/ecs/compose.yaml")
"${compose[@]}" config --quiet
"${compose[@]}" build --pull
previous=$(readlink -f /opt/round-observatory/current || true)
backup_dir="/opt/round-observatory/backups/$(date -u +%Y%m%dT%H%M%SZ)"
install -d -m 0700 "$backup_dir"
if [[ -f /etc/nginx/conf.d/round-observatory.conf ]]; then
    cp -a /etc/nginx/conf.d/round-observatory.conf "$backup_dir/"
fi
# Install only this project's config; preserve unrelated sites and the default site.
install -m 0644 "$release_dir/deploy/ecs/nginx-private.conf" /etc/nginx/conf.d/round-observatory.conf
if ! nginx -t; then
    if [[ -f "$backup_dir/round-observatory.conf" ]]; then
        cp -a "$backup_dir/round-observatory.conf" /etc/nginx/conf.d/round-observatory.conf
    else
        mv /etc/nginx/conf.d/round-observatory.conf "$backup_dir/invalid-new.conf"
    fi
    exit 1
fi
if ! "${compose[@]}" up -d --wait --wait-timeout 180; then
    if [[ -n $previous && -f $previous/deploy/ecs/compose.yaml ]]; then
        ROUND_RELEASE=$(basename "$previous") docker compose -f "$previous/deploy/ecs/compose.yaml" up -d --wait --wait-timeout 180
    fi
    exit 1
fi
systemctl enable --now nginx
systemctl reload nginx
curl -fsS --max-time 15 http://127.0.0.1:8080/api/health >/dev/null
ln -sfn "$release_dir" /opt/round-observatory/current
printf 'Release active: %s\nPrevious release: %s\nPrivate preview: http://127.0.0.1:8080\n' "$ROUND_RELEASE" "$previous"
