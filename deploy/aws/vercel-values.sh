#!/usr/bin/env bash
# Prints the environment variables to set on the Vercel project (storefront). Contains two secrets: run it
# only when you are about to paste them into Vercel, and don't share the output.
set -euo pipefail
cd "$(dirname "$0")"
get() { grep -E "^$1=" .env.production | cut -d= -f2-; }
cat <<OUT
API_INTERNAL_URL=https://$(get API_DOMAIN)
NEXT_PUBLIC_SITE_URL=$(get SITE_URL)
NEXT_PUBLIC_ENVIRONMENT=$(get ENVIRONMENT)
NEXT_PUBLIC_COMMERCE_ENABLED=$(get COMMERCE_ENABLED)
NEXT_PUBLIC_TOUR_ENABLED=false
REVALIDATE_SECRET=$(get STOREFRONT_REVALIDATE_SECRET)
EDGE_PROXY_SECRET=$(get EDGE_PROXY_SECRET)
OUT
