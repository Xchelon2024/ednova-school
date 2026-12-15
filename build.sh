#!/usr/bin/env bash
set -o errexit

# 1. Build the React app (output goes to frontend/dist)
npm ci --prefix frontend
npm run build --prefix frontend

# 2. Python side
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate
python manage.py ensure_superuser
