import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEBUG = os.environ.get('DEBUG', '1') == '1'
SECRET_KEY = os.environ.get('SECRET_KEY') or ('dev-only-insecure' if DEBUG else None)
if not SECRET_KEY:
    raise RuntimeError('Set SECRET_KEY when DEBUG=0')
ALLOWED_HOSTS = os.environ.get('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get('CSRF_TRUSTED_ORIGINS', '').split(',') if o]
SHOP_NAME = os.environ.get('SHOP_NAME', 'Kirana Store')
DUE_DAYS = int(os.environ.get('DUE_DAYS', '30'))

INSTALLED_APPS = ['django.contrib.auth', 'django.contrib.contenttypes', 'django.contrib.sessions',
                  'django.contrib.messages', 'kirana.KiranaConfig']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware',
              'django.contrib.sessions.middleware.SessionMiddleware',
              'django.middleware.common.CommonMiddleware',
              'django.middleware.csrf.CsrfViewMiddleware',
              'django.contrib.auth.middleware.AuthenticationMiddleware',
              'django.contrib.messages.middleware.MessageMiddleware',
              'django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF = 'urls'
WSGI_APPLICATION = 'wsgi.application'
TEMPLATES = [{'BACKEND': 'django.template.backends.django.DjangoTemplates', 'DIRS': [BASE_DIR], 'APP_DIRS': False,
              'OPTIONS': {'context_processors': ['django.template.context_processors.request',
                                                 'django.contrib.auth.context_processors.auth',
                                                 'django.contrib.messages.context_processors.messages']}}]
if os.environ.get('SUPABASE_DB_PASSWORD'):
    # Supabase Postgres. Use the Session-pooler values from Dashboard > Connect (direct host is IPv6-only).
    DATABASES = {'default': {'ENGINE': 'django.db.backends.postgresql', 'NAME': os.environ.get('SUPABASE_DB_NAME', 'postgres'),
                             'USER': os.environ.get('SUPABASE_DB_USER', 'postgres'),
                             'PASSWORD': os.environ['SUPABASE_DB_PASSWORD'],
                             'HOST': os.environ.get('SUPABASE_DB_HOST', 'db.pzcyaklifezokjzwvyhf.supabase.co'),
                             'PORT': os.environ.get('SUPABASE_DB_PORT', '5432'), 'CONN_MAX_AGE': 60,
                             'OPTIONS': {'sslmode': 'require'}}}
else:
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}
LOGIN_URL = '/login/'
USE_TZ = True
TIME_ZONE = 'Asia/Kolkata'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
if not DEBUG:
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = os.environ.get('HTTPS', '1') == '1'
