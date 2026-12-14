#!/bin/sh
set -eu

path=${1:-/var/lib/securechat-lite}
disk_warn=${2:-85}
memory_min=${3:-384}

case "$disk_warn" in ''|*[!0-9]*) exit 2 ;; esac
case "$memory_min" in ''|*[!0-9]*) exit 2 ;; esac
[ "$disk_warn" -ge 1 ] && [ "$disk_warn" -le 100 ] || exit 2

used=$(LC_ALL=C df -P -- "$path" | awk 'NR == 2 { gsub(/%/, "", $5); print $5 }')
available=$(awk '/^MemAvailable:/ { print int($2 / 1024); exit }' /proc/meminfo)
case "$used" in ''|*[!0-9]*) exit 2 ;; esac
case "$available" in ''|*[!0-9]*) exit 2 ;; esac

if [ "$used" -ge "$disk_warn" ] || [ "$available" -lt "$memory_min" ]; then
    printf '<4>SecureChat resource alert: disk used %s%%, RAM available %s MiB\n' "$used" "$available" >&2
    exit 1
fi
printf 'SecureChat resource check: disk used %s%%, RAM available %s MiB\n' "$used" "$available"
