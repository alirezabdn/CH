from pathlib import Path
import os
import load_env
BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.environ.get('DJANGO_DEBUG', '1') == '1'
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'development-only-change-before-deployment')
if not DEBUG and (not SECRET_KEY or SECRET_KEY == 'development-only-change-before-deployment'):
    from django.core.exceptions import ImproperlyConfigured
    raise ImproperlyConfigured('Set a unique DJANGO_SECRET_KEY before production deployment.')
ALLOWED_HOSTS = os.environ.get('DJANGO_ALLOWED_HOSTS', '*' if DEBUG else '').split(',')
INSTALLED_APPS = ['django.contrib.admin','django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django.contrib.messages','django.contrib.staticfiles','core','payments']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware','django.contrib.sessions.middleware.SessionMiddleware','django.middleware.common.CommonMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware','core.middleware.PrivatePagesMiddleware','django.contrib.messages.middleware.MessageMiddleware','django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF = 'config.urls'
TEMPLATES = [{'BACKEND':'django.template.backends.django.DjangoTemplates','DIRS':[BASE_DIR/'core'/'templates'],'APP_DIRS':True,'OPTIONS':{'context_processors':['django.template.context_processors.request','django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages','core.reminders.reminder_context']}}]
WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'
# PostgreSQL is the only runtime database. An old SQLite file is never opened.
from django.core.exceptions import ImproperlyConfigured
if os.environ.get('RASCHECK_DB_ENGINE', 'postgres') != 'postgres':
    raise ImproperlyConfigured('RasCheck requires PostgreSQL; SQLite is not supported at runtime.')
DATABASES = {'default': {
    'ENGINE': 'django.db.backends.postgresql',
    'NAME': os.environ.get('POSTGRES_DB', 'rascheck'),
    'USER': os.environ.get('POSTGRES_USER', 'rascheck'),
    'PASSWORD': os.environ.get('POSTGRES_PASSWORD', ''),
    'HOST': os.environ.get('POSTGRES_HOST', '127.0.0.1'),
    'PORT': os.environ.get('POSTGRES_PORT', '5432'),
    'CONN_MAX_AGE': 60,
}}
LANGUAGE_CODE = 'fa-ir'
TIME_ZONE = 'Asia/Tehran'
USE_I18N = True
USE_TZ = True
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR/'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
# DEMO ONLY: never enable in production; no SMS provider is configured.
DEMO_OTP = DEBUG and os.environ.get('RAS_CHECK_DEMO_OTP') == '1'
# Dotted class path; empty means delivery is disabled. No provider is bundled.
RAS_CHECK_SMS_BACKEND = os.environ.get('RAS_CHECK_SMS_BACKEND', '')
SESSION_COOKIE_AGE = 30 * 24 * 60 * 60
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_SAMESITE = 'Lax'
LOGIN_URL = '/login/'


# Experimental: exclusively Zarinpal sandbox; disabled unless explicitly enabled.
RASCHECK_SANDBOX_PAYMENTS_ENABLED = os.environ.get("RASCHECK_SANDBOX_PAYMENTS_ENABLED", "0") == "1"
RASCHECK_SANDBOX_MERCHANT_ID = os.environ.get("RASCHECK_SANDBOX_MERCHANT_ID", "")
RASCHECK_PAYMENT_CALLBACK_ORIGIN = os.environ.get("RASCHECK_PAYMENT_CALLBACK_ORIGIN", "")
