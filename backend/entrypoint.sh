#!/bin/sh
set -e

# Keys for the encrypted patient data: created on the first start, then kept in the
# "keys" volume and reused. Don't delete them on their own: without them the
# encrypted data can't be read. (docker compose down -v removes data and keys together.)
KEYS_FILE="${KEYS_FILE:-/keys/encryption.env}"
if [ -z "$FIELD_ENCRYPTION_KEYS" ]; then
    if [ ! -f "$KEYS_FILE" ]; then
        python -c "
import secrets
from cryptography.fernet import Fernet
print('FIELD_ENCRYPTION_KEYS=' + Fernet.generate_key().decode())
print('BLIND_INDEX_KEY=' + secrets.token_urlsafe(32))
" > "$KEYS_FILE"
        chmod 600 "$KEYS_FILE"
        echo "Created new encryption keys in $KEYS_FILE"
    fi
    set -a
    . "$KEYS_FILE"
    set +a
fi

python manage.py migrate --noinput
python manage.py seed          # idempotent: skips if data already exists

# Several workers x threads: the deliberately slow patient-list endpoint holds
# one thread while it sleeps, and every other request keeps being served.
exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers "${GUNICORN_WORKERS:-2}" \
    --threads "${GUNICORN_THREADS:-4}" \
    --worker-class gthread \
    --timeout 60
