#!/usr/bin/env bash
# Creates .env.production: asks for the domains and WhatsApp keys, generates every other secret.
#   ./configure.sh             first time
#   ./configure.sh --whatsapp  re-enter only the three WhatsApp values (everything else is kept)
#   ./configure.sh --email     connect the Hostinger mailbox that sends order emails (asks for its password, hidden)
#   ./configure.sh --razorpay  save the live Razorpay keys (hidden, checked with Razorpay first). Ordering stays as it is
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

configure_email() {
  local dc="docker compose --env-file .env.production" user host=smtp.hostinger.com port=465 pw="" try to
  user="$(grep -E '^EMAIL_REPLY_TO=' .env.production | cut -d= -f2- | tr -d "\"' ")"; user="${user:-care@everfolds.shop}"
  echo
  echo "Connecting the mailbox ${user} (${host})."
  echo "Type or paste its password (right-click pastes) and press Enter. Nothing shows while you type."
  for try in 1 2 3; do
    IFS= read -rsp "Mailbox password: " pw; echo
    pw="${pw%$'\r'}"
    if [[ -z "$pw" ]]; then echo "  Empty: please try again."; continue; fi
    # the settings file keeps the value in single quotes, so every other character is stored exactly as typed
    if [[ "$pw" == *"'"* || "$pw" == *\\* ]]; then echo "  This password contains ' or \\, which can't be stored here. Change it in Hostinger first."; return 1; fi
    echo "  Checking with Hostinger..."
    # the password goes through standard input, never on a command line
    if printf '%s' "$pw" | $dc exec -T -e MAIL_USER="$user" -e MAIL_HOST="$host" -e MAIL_PORT="$port" api python -c '
import os, smtplib, sys
pw = sys.stdin.buffer.read().decode()
try:
    with smtplib.SMTP_SSL(os.environ["MAIL_HOST"], int(os.environ["MAIL_PORT"]), timeout=20) as s:
        s.login(os.environ["MAIL_USER"], pw)
except smtplib.SMTPAuthenticationError:
    sys.exit("  Hostinger refused this password.")
except Exception as exc:
    sys.exit(f"  Could not check: {type(exc).__name__}")
'; then break; fi
    pw=""
  done
  [[ -n "$pw" ]] || { echo "Nothing was changed. Run ./configure.sh --email to try again."; return 1; }
  cp .env.production "$HOME/env.production.bak-email-$(date +%Y%m%d%H%M%S)"
  set_value EMAIL_HOST "$host"
  set_value EMAIL_PORT "$port"
  set_value EMAIL_HOST_USER "$user"
  set_value EMAIL_HOST_PASSWORD "'$pw'"
  set_value EMAIL_PROVIDER smtp
  pw=""
  echo "  Password accepted and saved. Restarting the API (about a minute)..."
  $dc up -d >/dev/null 2>&1 || { echo "Restart failed: $dc logs --tail=50 api"; return 1; }
  echo
  read -rp "Send a test email to (your personal address, or Enter to send it to ${user}): " to
  to="$(printf '%s' "${to:-$user}" | LC_ALL=C tr -cd 'A-Za-z0-9@._+-')"
  $dc run --rm --no-deps -T api python manage.py email_check --to "$to" </dev/null && echo && echo "EMAIL SETUP DONE"
}

configure_razorpay() {
  local dc="docker compose --env-file .env.production" id="" secret="" hook="" try
  echo
  echo "Live Razorpay keys. Right-click pastes. The two secrets stay hidden while you paste."
  for try in 1 2 3; do
    read -rp "Key ID (starts with rzp_live_): " id; id="$(token "$id")"
    if [[ ! "$id" =~ ^rzp_live_[A-Za-z0-9]{8,}$ ]]; then echo "  That is not a live Key ID."; id=""; continue; fi
    read -rsp "Key Secret: " secret; echo; secret="$(token "$secret")"
    if [[ -z "$secret" ]]; then echo "  Empty: please try again."; continue; fi
    echo "  Checking with Razorpay (reads only, no payment is made)..."
    # the secret goes through standard input, never on a command line
    if printf '%s\n%s' "$id" "$secret" | $dc exec -T api python -c '
import sys, requests
key_id, secret = sys.stdin.read().split("\n")
try:
    r = requests.get("https://api.razorpay.com/v1/orders", params={"count": 1}, auth=(key_id, secret), timeout=20)
except requests.RequestException as exc:
    sys.exit(f"  Could not reach Razorpay: {type(exc).__name__}")
if r.status_code != 200:
    sys.exit(f"  Razorpay refused these keys (code {r.status_code}).")
'; then break; fi
    secret=""
  done
  [[ -n "$id" && -n "$secret" ]] || { echo "Nothing was changed. Run ./configure.sh --razorpay to try again."; return 1; }
  echo "  Keys accepted."
  for try in 1 2 3; do
    read -rsp "Webhook secret (the same one you enter in Razorpay): " hook; echo; hook="$(token "$hook")"
    [[ ${#hook} -ge 24 ]] && break
    echo "  It must be at least 24 letters and digits."; hook=""
  done
  [[ -n "$hook" ]] || { echo "Nothing was changed. Run ./configure.sh --razorpay to try again."; return 1; }
  cp .env.production "$HOME/env.production.bak-razorpay-$(date +%Y%m%d%H%M%S)"
  set_value RAZORPAY_KEY_ID "$id"
  set_value RAZORPAY_KEY_SECRET "$secret"
  set_value RAZORPAY_WEBHOOK_SECRET "$hook"
  set_value PAYMENT_PROVIDER razorpay
  secret=""; hook=""
  echo "  Saved. Restarting the API (about a minute)..."
  $dc up -d >/dev/null 2>&1 || { echo "Restart failed: $dc logs --tail=50 api"; return 1; }
  echo
  echo "RAZORPAY SETUP DONE"
}

if [[ "${1:-}" == "--razorpay" ]]; then
  [[ -f .env.production ]] || { echo "No .env.production yet: run ./configure.sh first."; exit 1; }
  umask 077
  configure_razorpay
  exit $?
fi

if [[ "${1:-}" == "--email" ]]; then
  [[ -f .env.production ]] || { echo "No .env.production yet: run ./configure.sh first."; exit 1; }
  umask 077
  configure_email
  exit $?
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
