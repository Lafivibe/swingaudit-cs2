#!/usr/bin/env bash
set -euo pipefail
[[ $(id -u) == 0 ]] || { echo 'Run as root (sudo bash).'; exit 1; }
. /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 22.04 ]] || { echo 'This installer targets Ubuntu 22.04 only.'; exit 1; }
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y ca-certificates curl nginx
if ! command -v docker >/dev/null; then
    install -m 0755 -d /etc/apt/keyrings
    curl --retry 3 --connect-timeout 20 -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
    chmod a+r /etc/apt/keyrings/docker.asc
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" > /etc/apt/sources.list.d/round-docker.list
    apt-get update
    apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
docker compose version
systemctl enable --now docker
install -d -m 0700 /etc/round-observatory
install -d -m 0755 /opt/round-observatory/releases
install -d -o 10001 -g 10001 -m 0700 /var/lib/round-observatory
if [[ ! -f /etc/round-observatory/app.env ]]; then
    install -m 0600 "$(dirname "$0")/app.env.example" /etc/round-observatory/app.env
fi
echo 'Host prepared. No firewall/security-group rules were changed.'
