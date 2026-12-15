#!/usr/bin/env bash
# Creates .env.production: asks for the domains and WhatsApp keys, generates every other secret.
set -euo pipefail
cd "$(dirname "$0")"
if [[ -f .env.production ]]; then
  echo ".env.production already exists. Edit it with: nano $(pwd)/.env.production"
  exit 0
fi
clean() { local d="${1#https://}"; d="${d#http://}"; echo "${d%/}"; }
valid() { [[ "$1" =~ ^[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ]] || { echo "'$1' doesn't look like a domain."; exit 1; }; }
read -rp "API domain pointing at this server (e.g. api.example.com): " API_DOMAIN; API_DOMAIN="$(clean "$API_DOMAIN")"; valid "$API_DOMAIN"
read -rp "Storefront domain on Vercel (e.g. example.com or yourproject.vercel.app): " SITE_DOMAIN; SITE_DOMAIN="$(clean "$SITE_DOMAIN")"; valid "$SITE_DOMAIN"
read -rp "Email for HTTPS certificate notices: " EMAIL
read -rp "WhatsApp Phone number ID (blank to skip): " WA_PHONE
read -rsp "WhatsApp access token (hidden, blank to skip): " WA_TOKEN; echo
read -rp "WhatsApp Business Account ID (blank to skip): " WA_WABA

gen() { openssl rand -hex 32; }
umask 077
sed -e "s|__API_DOMAIN__|${API_DOMAIN}|g" -e "s|__SITE_DOMAIN__|${SITE_DOMAIN}|g" -e "s|__EMAIL__|${EMAIL}|g" \
    -e "s|__SECRET_1__|$(gen)|" -e "s|__SECRET_2__|$(gen)|" -e "s|__SECRET_3__|$(gen)|" -e "s|__SECRET_4__|$(gen)|" -e "s|__SECRET_5__|$(gen)|" \
    -e "s|__WA_PHONE_ID__|${WA_PHONE}|" -e "s|__WA_TOKEN__|${WA_TOKEN}|" -e "s|__WA_WABA_ID__|${WA_WABA}|" \
    env.production.template > .env.production
if [[ -z "$WA_TOKEN" ]]; then
  sed -i -e 's|^WHATSAPP_PROVIDER=meta|WHATSAPP_PROVIDER=console|' .env.production
  echo "Note: without WhatsApp keys no sign-in code can be delivered, so staff can't sign in. Add them later in .env.production."
fi
chmod 600 .env.production
echo "Created $(pwd)/.env.production (readable only by you). Next: ./deploy.sh"
echo "For Vercel you'll need REVALIDATE_SECRET and EDGE_PROXY_SECRET: ./vercel-values.sh prints them when you need them."
