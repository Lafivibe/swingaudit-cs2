#!/usr/bin/env bash
set -euo pipefail
[[ $(id -u) == 0 ]] || exit 1
if [[ $(swapon --noheadings --show | wc -l) == 0 && ! -e /swap-round-observatory ]]; then
    cp -a /etc/fstab "/etc/fstab.before-round-$(date -u +%Y%m%dT%H%M%SZ)"
    fallocate -l 2G /swap-round-observatory
    chmod 600 /swap-round-observatory
    mkswap /swap-round-observatory
    swapon /swap-round-observatory
    printf '\n/swap-round-observatory none swap sw 0 0\n' >> /etc/fstab
fi
free -m
