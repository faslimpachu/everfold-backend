#!/usr/bin/env bash
# Creates .env.production: asks for the domain and WhatsApp keys, generates every other secret.
set -euo pipefail
cd "$(dirname "$0")"
if [[ -f .env.production ]]; then
  echo ".env.production already exists. Edit it with: nano $(pwd)/.env.production"
  exit 0
fi
read -rp "Domain for the site (e.g. everfold.in or test.everfold.in): " DOMAIN
DOMAIN="${DOMAIN#https://}"; DOMAIN="${DOMAIN#http://}"; DOMAIN="${DOMAIN%/}"
[[ "$DOMAIN" =~ ^[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ]] || { echo "That doesn't look like a domain."; exit 1; }
read -rp "Email for HTTPS certificate notices: " EMAIL
read -rp "WhatsApp Phone number ID (blank to skip): " WA_PHONE
read -rsp "WhatsApp access token (hidden, blank to skip): " WA_TOKEN; echo
read -rp "WhatsApp Business Account ID (blank to skip): " WA_WABA

gen() { openssl rand -hex 32; }
umask 077
sed -e "s|__DOMAIN__|${DOMAIN}|g" -e "s|__EMAIL__|${EMAIL}|g" \
    -e "s|__SECRET_1__|$(gen)|" -e "s|__SECRET_2__|$(gen)|" -e "s|__SECRET_3__|$(gen)|" -e "s|__SECRET_4__|$(gen)|" -e "s|__SECRET_5__|$(gen)|" \
    -e "s|__WA_PHONE_ID__|${WA_PHONE}|" -e "s|__WA_TOKEN__|${WA_TOKEN}|" -e "s|__WA_WABA_ID__|${WA_WABA}|" \
    env.production.template > .env.production
if [[ -z "$WA_TOKEN" ]]; then
  # no WhatsApp yet: nothing can deliver codes, so say so instead of failing silently at login
  sed -i -e 's|^WHATSAPP_PROVIDER=meta|WHATSAPP_PROVIDER=console|' .env.production
  echo "Note: without WhatsApp keys nobody can receive a login code. Add them later in .env.production."
fi
chmod 600 .env.production
echo "Created $(pwd)/.env.production (readable only by you). Next: ./deploy.sh"
