#!/bin/sh

# Exit immediately if a command exits with a non-zero status
set -e

echo "Starting Entrypoint Script..."

# Ensure database directory exists
if [ -n "$DATABASE_DIR" ]; then
    echo "Creating database directory: $DATABASE_DIR"
    mkdir -p "$DATABASE_DIR"
fi

# Run database migrations
echo "Applying database migrations..."
python manage.py migrate --noinput

# Run server using Gunicorn
echo "Starting Gunicorn server on port $PORT..."
exec gunicorn agentic_ai_webapp.wsgi:application --bind 0.0.0.0:"$PORT"
