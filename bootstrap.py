"""Create tables and the single owner account. Run once per deploy (idempotent)."""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'settings')
django.setup()
from django.core.management import call_command
from django.contrib.auth.models import User

call_command('migrate', run_syncdb=True, interactive=False)
u, p = os.environ.get('ADMIN_USER'), os.environ.get('ADMIN_PASS')
if u and p and not User.objects.exists():
    User.objects.create_superuser(u, password=p)
    print('Owner account created:', u)

from django.db import connection
if connection.vendor == 'postgresql':
    # Supabase exposes every public table through its REST API. With RLS on and no policies,
    # the publishable (anon) key can read nothing. Django connects as postgres and bypasses RLS.
    with connection.cursor() as c:
        for tbl in connection.introspection.table_names():
            c.execute(f'ALTER TABLE "{tbl}" ENABLE ROW LEVEL SECURITY')
    print('Row Level Security enabled on all tables')
