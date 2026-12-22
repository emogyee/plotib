
from pathlib import Path
import os

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _mountinfo_contains_mountpoint(mountinfo, path):
    expected_mountpoint = os.path.normpath(os.path.abspath(os.fspath(path)))
    for line in mountinfo.splitlines():
        fields = line.split()
        if len(fields) < 5:
            continue

        mountpoint = (
            fields[4]
            .replace(r'\040', ' ')
            .replace(r'\011', '\t')
            .replace(r'\012', '\n')
            .replace(r'\134', '\\')
        )
        if os.path.normpath(mountpoint) == expected_mountpoint:
            return True
    return False


def _is_mountpoint(path):
    try:
        if path.is_mount():
            return True
    except OSError:
        pass

    try:
        mountinfo = Path('/proc/self/mountinfo').read_text(encoding='utf-8')
    except OSError:
        return False

    return _mountinfo_contains_mountpoint(mountinfo, path)


def _validate_render_media_root(media_root, render_media_mount):
    if not _is_mountpoint(render_media_mount):
        raise ImproperlyConfigured(
            "Render's persistent media disk must be mounted at /var/data."
        )
    try:
        Path(media_root).resolve().relative_to(render_media_mount.resolve())
    except ValueError as error:
        raise ImproperlyConfigured(
            "Set MEDIA_ROOT inside Render's persistent disk at /var/data."
        ) from error


def _debug_enabled(debug_value, render_external_hostname):
    default_value = "false" if render_external_hostname else "true"
    value = debug_value if debug_value is not None else default_value
    debug_enabled = value.strip().lower() in {"true", "1", "yes", "on"}
    if render_external_hostname and debug_enabled:
        raise ImproperlyConfigured("DEBUG must be false on Render.")
    return debug_enabled


def _validate_render_database(database, render_external_hostname):
    if (
        render_external_hostname
        and database["ENGINE"] != "django.db.backends.postgresql"
    ):
        raise ImproperlyConfigured(
            "Render must use the persistent PostgreSQL database configured by DATABASE_URL."
        )


# Security
RENDER_EXTERNAL_HOSTNAME = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
DEBUG = _debug_enabled(os.environ.get("DEBUG"), RENDER_EXTERNAL_HOSTNAME)
SECRET_KEY = os.environ.get("SECRET_KEY")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("Set SECRET_KEY in the production environment.")
    SECRET_KEY = "django-insecure-local-development-key-only"

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
    if host.strip()
]

if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]
if RENDER_EXTERNAL_HOSTNAME:
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_EXTERNAL_HOSTNAME}")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = not DEBUG
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False


# Applications
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'accounts',
    'videos',
    'social',
    'notifications',
    'control_panel',
]


# Middleware
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'config.middleware.BrandedDebug404Middleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]


ROOT_URLCONF = 'config.urls'


# Templates
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'notifications.context_processors.unread_notification_count',
            ],
        },
    },
]


WSGI_APPLICATION = 'config.wsgi.application'


# Database
DATABASE_URL = os.environ.get("DATABASE_URL")
if DATABASE_URL:
    DATABASES = {
        "default": dj_database_url.config(
            conn_max_age=600,
            conn_health_checks=True,
            ssl_require=not DEBUG,
        )
    }
elif DEBUG and not RENDER_EXTERNAL_HOSTNAME:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }
else:
    raise ImproperlyConfigured("Set DATABASE_URL to a persistent production database.")

_validate_render_database(DATABASES["default"], RENDER_EXTERNAL_HOSTNAME)


# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# Authentication
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'home'
LOGOUT_REDIRECT_URL = 'login'


# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True


# Static files
STATIC_URL = '/static/'

STATICFILES_DIRS = [BASE_DIR / 'static']

STATIC_ROOT = BASE_DIR / 'staticfiles'

STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage',
    },
}
# Media files
MEDIA_URL = '/media/'
DEFAULT_MEDIA_ROOT = (
    Path('/var/data/media')
    if RENDER_EXTERNAL_HOSTNAME
    else BASE_DIR / 'media'
)
MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", str(DEFAULT_MEDIA_ROOT)))

if RENDER_EXTERNAL_HOSTNAME:
    render_media_mount = Path("/var/data")
    _validate_render_media_root(MEDIA_ROOT, render_media_mount)


# Email
if DEBUG:
    MAILERS = {
        'default': {
            'BACKEND': 'django.core.mail.backends.console.EmailBackend',
        },
    }
else:
    MAILERS = {
        'default': {
            'BACKEND': 'django.core.mail.backends.smtp.EmailBackend',
            'OPTIONS': {
                'host': os.environ.get("EMAIL_HOST", "localhost"),
                'port': int(os.environ.get("EMAIL_PORT", "587")),
                'username': os.environ.get("EMAIL_HOST_USER") or None,
                'password': os.environ.get("EMAIL_HOST_PASSWORD") or None,
                'use_tls': os.environ.get("EMAIL_USE_TLS", "true").lower() in {
                    "true", "1", "yes", "on"
                },
                'use_ssl': os.environ.get("EMAIL_USE_SSL", "false").lower() in {
                    "true", "1", "yes", "on"
                },
            },
        },
    }
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "webmaster@localhost")


# Default primary key
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
