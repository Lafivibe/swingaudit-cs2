#!/usr/bin/env bash
set -euo pipefail
[[ $(id -u) == 0 ]] || exit 1
release_dir=$(cd "$(dirname "$0")/../.." && pwd -P)
[[ $release_dir == /opt/round-observatory/releases/* ]] || exit 1
export DEBIAN_FRONTEND=noninteractive
apt-get install -y python3-venv nginx
id round-observatory >/dev/null 2>&1 || useradd --system --home /var/lib/round-observatory --shell /usr/sbin/nologin round-observatory
install -d -m 0700 /etc/round-observatory
install -d -m 0700 -o round-observatory -g round-observatory /var/lib/round-observatory
python3 -m venv /opt/round-observatory/venv
/opt/round-observatory/venv/bin/pip install --retries 2 --timeout 30 -i https://mirrors.aliyun.com/pypi/simple/ -r "$release_dir/backend/requirements-lock.txt"
chown round-observatory:round-observatory "$release_dir/data/completeness-report.json"
if [[ ! -f /etc/round-observatory/app.env ]]; then
    install -m 0600 "$release_dir/deploy/ecs/app.env.example" /etc/round-observatory/app.env
fi
backup_dir="/opt/round-observatory/backups/$(date -u +%Y%m%dT%H%M%SZ)"
install -d -m 0700 "$backup_dir"
[[ ! -e /opt/round-observatory/current ]] || readlink -f /opt/round-observatory/current > "$backup_dir/previous-release.txt"
[[ ! -f /etc/systemd/system/round-observatory.service ]] || cp -a /etc/systemd/system/round-observatory.service "$backup_dir/"
[[ ! -f /etc/nginx/conf.d/round-observatory.conf ]] || cp -a /etc/nginx/conf.d/round-observatory.conf "$backup_dir/"
ln -sfn "$release_dir" /opt/round-observatory/current
install -m 0644 "$release_dir/deploy/ecs/round-observatory.service" /etc/systemd/system/round-observatory.service
install -m 0644 "$release_dir/deploy/ecs/nginx-private.conf" /etc/nginx/conf.d/round-observatory.conf
nginx -t
systemctl daemon-reload
systemctl enable --now round-observatory nginx
systemctl reload nginx
echo 'Native services installed; HTTP health check required.'
