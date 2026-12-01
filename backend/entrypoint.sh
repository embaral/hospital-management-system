#!/bin/sh
set -e

python manage.py migrate --noinput
python manage.py seed          # idempotent: skips if data already exists
python manage.py collectstatic --noinput -v 0

# Several workers x threads: the deliberately slow patient-list endpoint holds
# one thread while it sleeps, and every other request keeps being served.
exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers "${GUNICORN_WORKERS:-2}" \
    --threads "${GUNICORN_THREADS:-4}" \
    --worker-class gthread \
    --timeout 60
