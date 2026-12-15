#!/usr/bin/env bash
# One-time preparation of a fresh Ubuntu 22.04/24.04 server (Oracle Cloud Ampere A1 or any VM).
# Installs Docker from Ubuntu's own packages, opens ports 80/443, adds swap, automatic security
# updates and the nightly backup. Safe to run again.
#   sudo bash setup-server.sh
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run with sudo: sudo bash $0"; exit 1; }
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
RUN_USER="${SUDO_USER:-ubuntu}"

echo "== Packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get upgrade -y
apt-get install -y docker.io docker-compose-v2 openssl curl unattended-upgrades iptables-persistent
systemctl enable --now docker
usermod -aG docker "$RUN_USER"

echo "== Firewall: allow web traffic (Oracle's Ubuntu image blocks everything except SSH)"
allow() {  # $1 = tcp|udp, $2 = port; insert before Oracle's catch-all REJECT rule (or append if none)
  iptables -C INPUT -p "$1" --dport "$2" -j ACCEPT 2>/dev/null && return 0
  local pos; pos="$(iptables -L INPUT --line-numbers -n | awk '$2=="REJECT"{print $1; exit}')"
  if [[ -n "$pos" ]]; then iptables -I INPUT "$pos" -p "$1" --dport "$2" -j ACCEPT; else iptables -A INPUT -p "$1" --dport "$2" -j ACCEPT; fi
}
allow tcp 80; allow tcp 443; allow udp 443
netfilter-persistent save

echo "== Swap (4 GB, helps during builds)"
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "== Automatic security updates"
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "== Nightly backup at 02:30 server time"
mkdir -p /var/backups/everfold && chown "$RUN_USER" /var/backups/everfold
CRON_LINE="30 2 * * * $APP_DIR/backup.sh >> /var/backups/everfold/backup.log 2>&1"
( crontab -u "$RUN_USER" -l 2>/dev/null | grep -v 'everfold.*backup.sh\|/backup.sh' ; echo "$CRON_LINE" ) | crontab -u "$RUN_USER" -

chmod +x "$APP_DIR"/*.sh
echo
echo "Done. Log out and back in (so '$RUN_USER' can use Docker), then:"
echo "  cd $APP_DIR && ./configure.sh && ./deploy.sh"
