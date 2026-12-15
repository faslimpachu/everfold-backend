# Django API / Celery worker image. Build context: repository root.
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    REPO_ROOT=/srv

RUN apt-get update \
 && apt-get install -y --no-install-recommends libjpeg62-turbo libwebp7 liblcms2-2 curl \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 10001 app

WORKDIR /srv/apps/api
COPY apps/api/requirements.txt ./
RUN pip install -r requirements.txt

# Shared assets used by the production renderer (identical to the browser preview)
COPY assets/fonts /srv/assets/fonts
COPY packages/design-core/src /srv/packages/design-core/src
COPY apps/api /srv/apps/api

RUN mkdir -p /data/private /data/public-media && chown -R app:app /data /srv/apps/api
USER app

RUN DJANGO_SECRET_KEY=build ENVIRONMENT=development python manage.py collectstatic --noinput

# Hosts such as Render and Railway choose the port through $PORT; Docker Compose uses 8000.
# Worker count: WEB_CONCURRENCY (gunicorn reads it), default 2 (~60 MB each at idle, measured).
# Workers restart after ~500 requests to release memory from large photo uploads.
ENV PORT=8000 WEB_CONCURRENCY=2
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD curl -fsS "http://127.0.0.1:${PORT}/api/v1/health/" || exit 1
CMD ["sh", "-c", "exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT} --timeout 120 --graceful-timeout 30 --max-requests 500 --max-requests-jitter 50 --worker-tmp-dir /dev/shm --access-logfile -"]
