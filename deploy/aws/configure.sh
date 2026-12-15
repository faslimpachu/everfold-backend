#!/usr/bin/env bash
# Creates .env.production: asks for the domains and WhatsApp keys, generates every other secret.
#   ./configure.sh             first time
#   ./configure.sh --whatsapp  re-enter only the three WhatsApp values (everything else is kept)
set -euo pipefail
cd "$(dirname "$0")"

# Pasted values often carry invisible characters (text-direction marks, spaces, line breaks): keep only what
# IDs and tokens can contain.
digits() { printf '%s' "$1" | tr -cd '0-9'; }
token() { printf '%s' "$1" | LC_ALL=C tr -cd 'A-Za-z0-9_-'; }

ask_whatsapp() {
  echo
  echo "WhatsApp details (from Meta: WhatsApp > API Setup). Leave all three blank to skip for now."
  read -rp "WhatsApp Phone number ID (digits): " WA_PHONE; WA_PHONE="$(digits "$WA_PHONE")"
  echo "WhatsApp access token: paste it (right-click in this window) and press Enter. It stays hidden."
  read -rsp "Token: " WA_TOKEN; echo; WA_TOKEN="$(token "$WA_TOKEN")"
  read -rp "WhatsApp Business Account ID (digits): " WA_WABA; WA_WABA="$(digits "$WA_WABA")"
  if [[ -n "$WA_TOKEN" ]]; then
    echo "  Token received: ${#WA_TOKEN} characters, starts with ${WA_TOKEN:0:3}…"
    [[ "$WA_TOKEN" == EAA* && ${#WA_TOKEN} -ge 100 ]] || echo "  Warning: Meta tokens usually start with EAA and are 150+ characters. Check you copied all of it."
  fi
  [[ -z "$WA_PHONE" || ${#WA_PHONE} -ge 10 ]] || echo "  Warning: the Phone number ID looks too short (${#WA_PHONE} digits)."
  [[ -z "$WA_WABA" || ${#WA_WABA} -ge 10 ]] || echo "  Warning: the Business Account ID looks too short (${#WA_WABA} digits)."
}

set_value() {  # replace KEY=... in .env.production without passing the value through sed
  KEY="$1" VALUE="$2" awk 'BEGIN{k=ENVIRON["KEY"]; v=ENVIRON["VALUE"]} index($0, k"=")==1 {print k"="v; next} {print}' \
    .env.production > .env.production.tmp && mv .env.production.tmp .env.production && chmod 600 .env.production
}

apply_whatsapp() {
  set_value WHATSAPP_PHONE_NUMBER_ID "$WA_PHONE"
  set_value WHATSAPP_ACCESS_TOKEN "$WA_TOKEN"
  set_value WHATSAPP_BUSINESS_ACCOUNT_ID "$WA_WABA"
  if [[ -n "$WA_TOKEN" && -n "$WA_PHONE" ]]; then
    set_value WHATSAPP_PROVIDER meta
    echo "WhatsApp is on: sign-in codes will be sent from your WhatsApp number."
  else
    set_value WHATSAPP_PROVIDER console
    echo "Note: without the Phone number ID and token no sign-in code can be delivered, so staff can't sign in."
    echo "      Add them later with: ./configure.sh --whatsapp"
  fi
}

if [[ "${1:-}" == "--whatsapp" ]]; then
  [[ -f .env.production ]] || { echo "No .env.production yet: run ./configure.sh first."; exit 1; }
  umask 077
  ask_whatsapp
  apply_whatsapp
  echo "Saved. Apply it with: ./deploy.sh --no-pull   (or, if already running: docker compose --env-file .env.production up -d)"
  exit 0
fi

if [[ -f .env.production ]]; then
  echo ".env.production already exists. Re-enter WhatsApp details with ./configure.sh --whatsapp, or edit it with: nano $(pwd)/.env.production"
  exit 0
fi
clean() { local d; d="$(printf '%s' "$1" | LC_ALL=C tr -cd 'A-Za-z0-9.:/-')"; d="${d#https://}"; d="${d#http://}"; echo "${d%/}"; }
valid() { [[ "$1" =~ ^[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ]] || { echo "'$1' doesn't look like a domain."; exit 1; }; }
read -rp "API domain pointing at this server (e.g. api.example.com): " API_DOMAIN; API_DOMAIN="$(clean "$API_DOMAIN")"; valid "$API_DOMAIN"
read -rp "Storefront domain on Vercel (e.g. example.com or yourproject.vercel.app): " SITE_DOMAIN; SITE_DOMAIN="$(clean "$SITE_DOMAIN")"; valid "$SITE_DOMAIN"
read -rp "Email for HTTPS certificate notices: " EMAIL; EMAIL="$(printf '%s' "$EMAIL" | LC_ALL=C tr -cd 'A-Za-z0-9@._+-')"
ask_whatsapp

gen() { openssl rand -hex 32; }
umask 077
sed -e "s|__API_DOMAIN__|${API_DOMAIN}|g" -e "s|__SITE_DOMAIN__|${SITE_DOMAIN}|g" -e "s|__EMAIL__|${EMAIL}|g" \
    -e "s|__SECRET_1__|$(gen)|" -e "s|__SECRET_2__|$(gen)|" -e "s|__SECRET_3__|$(gen)|" -e "s|__SECRET_4__|$(gen)|" -e "s|__SECRET_5__|$(gen)|" \
    -e "s|__WA_PHONE_ID__||" -e "s|__WA_TOKEN__||" -e "s|__WA_WABA_ID__||" \
    env.production.template > .env.production
chmod 600 .env.production
apply_whatsapp
echo "Created $(pwd)/.env.production (readable only by you). Next: ./deploy.sh"
echo "For Vercel you'll need REVALIDATE_SECRET and EDGE_PROXY_SECRET: ./vercel-values.sh prints them when you need them."
