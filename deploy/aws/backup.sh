#!/usr/bin/env bash
# Nightly backup: database + uploaded files, kept 14 days on the server and, if BACKUP_S3_BUCKET is set in
# .env.production, copied to that S3 bucket using the instance's IAM role. Installed in cron by setup-server.sh.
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

BUCKET="$(grep -E '^BACKUP_S3_BUCKET=' .env.production | cut -d= -f2- || true)"
if [[ -n "$BUCKET" ]]; then
  docker run --rm --network host -v "$DEST:/b:ro" amazon/aws-cli \
    s3 cp /b "s3://$BUCKET/" --recursive --exclude '*' --include "*-$STAMP.*" --only-show-errors
  echo "$(date) backup $STAMP done (copied to s3://$BUCKET)"
else
  echo "$(date) backup $STAMP done (server only)"
fi
