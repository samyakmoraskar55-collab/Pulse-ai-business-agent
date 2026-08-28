import os
import sys
import shutil
from pathlib import Path

# Add project root directory to Python path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'pulse_project.settings')

# Copy pre-populated SQLite DB to /tmp if running in serverless / Vercel environment
tmp_db = Path('/tmp/db.sqlite3')
bundled_db = BASE_DIR / 'db.sqlite3'
if not tmp_db.exists() and bundled_db.exists():
    try:
        shutil.copy2(bundled_db, tmp_db)
    except Exception as e:
        print(f"Error copying DB to /tmp: {e}")

from django.core.wsgi import get_wsgi_application
from django.core.management import call_command

application = get_wsgi_application()

if os.getenv('VERCEL') and (not tmp_db.exists() or tmp_db.stat().st_size == 0):
    try:
        call_command('migrate', interactive=False)
        call_command('seed_data')
    except Exception as e:
        print(f"Error during auto-migration: {e}")

app = application
