#!/usr/bin/env bash
# Exit on error
set -o errexit

echo "=== Pulse Render Build ==="

# Install dependencies
pip install -r requirements.txt

# Apply database migrations
python manage.py migrate --no-input

# Seed demo data if database is fresh
python manage.py seed_data

# Collect static files with WhiteNoise
python manage.py collectstatic --no-input

echo "=== Build Complete ==="
