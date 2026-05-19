#!/bin/sh
# entrypoint.sh

# Exit immediately if a command exits with a non-zero status
set -e

echo "Waiting for PostgreSQL database to start..."
# Wait for the database port (5432) to accept connections
while ! nc -z db 5432; do
  sleep 0.5
done
echo "PostgreSQL is up and accepting connections!"

# Automatically run database migrations to keep production schema synchronized
echo "Applying database migrations..."
alembic upgrade head
echo "Migrations successfully applied!"

# Launch the FastAPI application using the Uvicorn factory worker
echo "Starting production server under Uvicorn..."
exec uvicorn app.main:create_app --host 0.0.0.0 --port 8000 --factory
