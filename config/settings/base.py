from datetime import timedelta
from pathlib import Path

import environ
from csp.constants import NONE, SELF

env = environ.Env()

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = env.str("DJANGO_SECRET_KEY")
DEBUG = False
ALLOWED_HOSTS: list[str] = env.list("DJANGO_ALLOWED_HOSTS")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "csp",
    "django_filters",
    "django_htmx",
    "treebeard",
    "apps.core",
    "apps.accounts",
    "apps.catalogs",
    "apps.assets",
    "apps.workorders",
    "apps.repair_requests",
    "apps.meters",
    "apps.planning",
    "apps.reports",
    "apps.operations",
    "apps.inventory",
    "apps.legacy",
]

# Thứ tự có ý nghĩa: hai middleware của accounts cần request.htmx và request.user.
MIDDLEWARE = [
    "apps.operations.middleware.RequestIdMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "csp.middleware.CSPMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django_htmx.middleware.HtmxMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "apps.accounts.middleware.HtmxLoginRequiredMiddleware",
    "apps.accounts.middleware.ForcePasswordChangeMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.navigation.navigation",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": env.str("APP_DB_HOST", default="db"),
        "PORT": env.int("APP_DB_PORT", default=5432),
        "NAME": env.str("APP_DB_NAME"),
        "USER": env.str("APP_DB_USER"),
        "PASSWORD": env.str("APP_DB_PASSWORD"),
        "OPTIONS": {"connect_timeout": 3},
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = ["apps.accounts.backends.RoleBackend"]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:home"
LOGOUT_REDIRECT_URL = "accounts:login"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{name}"}
    for name in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]
LOGIN_LOCKOUT_MAX_FAILURES = 5
LOGIN_LOCKOUT_WINDOW = timedelta(minutes=15)

LANGUAGE_CODE = "vi"
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

# File người dùng tải lên. Không có MEDIA_URL: chỉ tải về được qua view kiểm quyền.
MEDIA_ROOT = env.str("DJANGO_MEDIA_ROOT", default="/data/media")
ATTACHMENT_MAX_BYTES = 20 * 1024 * 1024
# Khác rỗng thì nginx gửi file thay Django; phải khớp docker/nginx/app.conf.
X_ACCEL_PREFIX = ""

# Không cho script hay style nội tuyến. data: chỉ để hiện biểu tượng nhúng trong CSS của Tabler.
CONTENT_SECURITY_POLICY = {
    "DIRECTIVES": {
        "default-src": [SELF],
        "img-src": [SELF, "data:"],
        "object-src": [NONE],
        "base-uri": [SELF],
        "form-action": [SELF],
        "frame-ancestors": [NONE],
    }
}
X_FRAME_OPTIONS = "DENY"

# Có EMAIL_HOST và bật trong Cấu hình chung thì mới gửi.
EMAIL_HOST = env.str("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env.str("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env.str("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
# Máy chủ thư treo thì người bấm nút chỉ phải chờ chừng này giây.
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = env.str("DEFAULT_FROM_EMAIL", default="cmms@localhost")

SCHEDULER_INTERVAL = timedelta(minutes=10)

# Ghi vào image lúc dựng (scripts/deploy.sh).
APP_VERSION = env.str("APP_VERSION", default="")
# Container `backup` ghi kết quả vào đây.
BACKUP_STATUS_DIR = env.str("BACKUP_STATUS_DIR", default="/data/backup-status")
