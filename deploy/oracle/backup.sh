#!/usr/bin/env bash
# Nightly backup: database + uploaded files, kept 14 days on the server and, if BACKUP_S3_BUCKET
# is set in .env.production, copied to that (R2/S3) bucket. Installed in cron by setup-server.sh.
#   Restore notes: see docs/hosting-oracle-free.md, "Restoring a backup".
set -euo pipefail
cd "$(dirname "$0")"
DEST=/var/backups/everfold
STAMP="$(date +%Y%m%d-%H%M)"
DC="docker compose --env-file .env.production"
PROJECT=everfold  # the "name:" in docker-compose.yml
mkdir -p "$DEST"
umask 077

$DC exec -T postgres pg_dump -U everfold -Fc everfold > "$DEST/db-$STAMP.dump"
docker run --rm -v "${PROJECT}_publicmedia:/m/public:ro" -v "${PROJECT}_privatedata:/m/private:ro" -v "$DEST:/out" \
  alpine tar czf "/out/files-$STAMP.tar.gz" -C /m public private

find "$DEST" -name 'db-*.dump' -mtime +14 -delete
find "$DEST" -name 'files-*.tar.gz' -mtime +14 -delete

get() { grep -E "^$1=" .env.production | cut -d= -f2-; }
BUCKET="$(get BACKUP_S3_BUCKET || true)"
if [[ -n "$BUCKET" ]]; then
  docker run --rm -v "$DEST:/b:ro" \
    -e AWS_ACCESS_KEY_ID="$(get BACKUP_S3_ACCESS_KEY_ID)" -e AWS_SECRET_ACCESS_KEY="$(get BACKUP_S3_SECRET_ACCESS_KEY)" \
    -e AWS_DEFAULT_REGION=auto amazon/aws-cli \
    s3 cp /b "s3://$BUCKET/" --recursive --exclude '*' --include "*-$STAMP.*" --endpoint-url "$(get BACKUP_S3_ENDPOINT_URL)" --only-show-errors
  echo "$(date) backup $STAMP done (copied to $BUCKET)"
else
  echo "$(date) backup $STAMP done (server only)"
fi
