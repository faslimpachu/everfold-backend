#!/usr/bin/env bash
# One-time preparation of a fresh AWS EC2 Ubuntu 22.04/24.04 instance. Installs Docker from Ubuntu's own
# packages, adds swap, automatic security updates and the nightly backup. Safe to run again.
#   sudo bash deploy/aws/setup-server.sh
# Ports are opened in the EC2 security group (80 and 443 from anywhere, 22 from your IP only), not here.
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run with sudo: sudo bash $0"; exit 1; }
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
RUN_USER="${SUDO_USER:-ubuntu}"

echo "== Packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get upgrade -y
apt-get install -y docker.io docker-compose-v2 git openssl curl unattended-upgrades awscli 2>/dev/null \
  || apt-get install -y docker.io docker-compose-v2 git openssl curl unattended-upgrades
systemctl enable --now docker
usermod -aG docker "$RUN_USER"

echo "== Swap (helps small instances while building and rendering PDFs)"
if ! swapon --show | grep -q /swapfile; then
  SIZE=4G; [[ "$(df --output=avail -BG / | tail -1 | tr -dc 0-9)" -lt 12 ]] && SIZE=2G
  fallocate -l "$SIZE" /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
# use swap only when memory is really short (keeps the site responsive), and keep it on after reboots
sysctl -q vm.swappiness=10
echo 'vm.swappiness=10' > /etc/sysctl.d/99-everfold.conf

echo "== Automatic security updates"
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "== Docker logs: cap their size so they never fill the disk"
mkdir -p /etc/docker
[[ -f /etc/docker/daemon.json ]] || { echo '{"log-driver":"json-file","log-opts":{"max-size":"20m","max-file":"5"}}' > /etc/docker/daemon.json; systemctl restart docker; }

echo "== Nightly backup at 02:30 server time"
mkdir -p /var/backups/everfold && chown "$RUN_USER" /var/backups/everfold
CRON_LINE="30 2 * * * $APP_DIR/backup.sh >> /var/backups/everfold/backup.log 2>&1"
# (no crontab yet, or no old line to drop, is not an error)
{ { crontab -u "$RUN_USER" -l 2>/dev/null || true; } | { grep -v '/backup.sh' || true; }; echo "$CRON_LINE"; } | crontab -u "$RUN_USER" -

chmod +x "$APP_DIR"/*.sh
echo
echo "Done. Log out and back in (so '$RUN_USER' can use Docker), then:"
echo "  cd $APP_DIR && ./configure.sh && ./deploy.sh"
