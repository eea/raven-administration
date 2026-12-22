#!/bin/sh
set -e

# Build the Vue frontend into the shared client-dist volume when it is empty, or
# when it was built by another version. The volume outlives the image, so without
# the version check an upgrade (`docker compose up -d --build`) kept serving the
# old client against the new API. The marker records which VERSION the files were
# built from. Check for dist/assets/ — a Vite-specific directory, not the nginx
# default index.html.
DIST=/app/client/dist
MARKER="$DIST/.raven-version"
WANT=$(cat /app/VERSION 2>/dev/null || echo unknown)
HAVE=$(cat "$MARKER" 2>/dev/null || echo none)
if [ ! -d "$DIST/assets" ] || [ "$WANT" != "$HAVE" ]; then
    echo "[raven] Building Vue frontend (dist volume: $HAVE, image: $WANT)..."
    (cd /app/client && npm run build)
    echo "$WANT" > "$MARKER"
    echo "[raven] Frontend build complete."
fi

# Apply any pending SQL migrations before serving. Every migration is
# idempotent and records itself in schema_version, so this is a no-op once the
# database is up to date. Set RAVEN_SKIP_MIGRATIONS=1 to bypass.
if [ -z "$RAVEN_SKIP_MIGRATIONS" ] && [ -n "$DB_URI" ]; then
    echo "[raven] Applying pending SQL migrations..."
    python /app/sql/apply_migrations.py || {
        echo "[raven] Migration failed — refusing to start." >&2
        exit 1
    }
fi

exec gunicorn \
    --bind 0.0.0.0:5000 \
    --workers 3 \
    --threads 2 \
    --timeout 3600 \
    app:app
