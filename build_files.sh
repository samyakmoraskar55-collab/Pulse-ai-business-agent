#!/bin/bash
echo "=== Pulse Deployment Build ==="

# Install python dependencies
echo "Installing dependencies..."
python3 -m pip install -r requirements.txt

# Run migrations
echo "Running migrations..."
python3 manage.py migrate --no-input

# Seed initial business metrics & demo data if empty
echo "Seeding data..."
python3 manage.py seed_data

# Collect static files into staticfiles_build/static
echo "Collecting static files..."
python3 manage.py collectstatic --no-input --clear

echo "=== Build Complete ==="
