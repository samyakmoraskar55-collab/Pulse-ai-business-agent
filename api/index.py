import os
import sys
import shutil
import urllib.parse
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

django_application = get_wsgi_application()

if os.getenv('VERCEL') and (not tmp_db.exists() or tmp_db.stat().st_size == 0):
    try:
        call_command('migrate', interactive=False)
        call_command('seed_data')
    except Exception as e:
        print(f"Error during auto-migration: {e}")


class VercelWSGIMiddleware:
    """
    WSGI middleware that accurately normalizes PATH_INFO and HTTP_HOST when
    Vercel rewrites incoming requests to /api/index.py.
    """
    def __init__(self, app):
        self.app = app

    def __call__(self, environ, start_response):
        query_string = environ.get('QUERY_STRING', '')
        path_info = environ.get('PATH_INFO', '')

        # 1. Extract __path parameter passed from vercel.json rewrite rule
        if '__path' in query_string:
            qs_params = urllib.parse.parse_qs(query_string, keep_blank_values=True)
            if '__path' in qs_params:
                raw_path = qs_params.pop('__path')[0]
                environ['QUERY_STRING'] = urllib.parse.urlencode(qs_params, doseq=True)
                clean_path = '/' + raw_path.lstrip('/')
                environ['PATH_INFO'] = clean_path
                path_info = clean_path

        # 2. Check x-now-route-matches or proxy headers if path_info is generic function name
        if path_info in ('/api/index.py', '/api/index', '/api/index/', '/api.py'):
            route_matches = environ.get('HTTP_X_NOW_ROUTE_MATCHES', '')
            if route_matches:
                match_params = urllib.parse.parse_qs(route_matches)
                if '1' in match_params:
                    matched_val = urllib.parse.unquote(match_params['1'][0])
                    environ['PATH_INFO'] = '/' + matched_val.lstrip('/')
            else:
                matched_path = environ.get('HTTP_X_MATCHED_PATH') or environ.get('HTTP_X_FORWARDED_PATH')
                if matched_path and matched_path not in ('/api/index.py', '/api/index', '/api/index/'):
                    environ['PATH_INFO'] = matched_path
                else:
                    raw_uri = (
                        environ.get('REQUEST_URI') or
                        environ.get('RAW_URI') or
                        environ.get('HTTP_X_REWRITE_URL') or
                        environ.get('HTTP_X_ORIGINAL_URI')
                    )
                    if raw_uri:
                        clean_path = raw_uri.split('?')[0]
                        if clean_path not in ('/api/index.py', '/api/index', '/api/index/'):
                            environ['PATH_INFO'] = clean_path
                        else:
                            environ['PATH_INFO'] = '/'
                    else:
                        environ['PATH_INFO'] = '/'

        # 3. Ensure HTTP_HOST is always present and valid
        if 'HTTP_HOST' not in environ and 'HTTP_X_FORWARDED_HOST' in environ:
            environ['HTTP_HOST'] = environ['HTTP_X_FORWARDED_HOST']

        return self.app(environ, start_response)


app = VercelWSGIMiddleware(django_application)
handler = app
application = app
