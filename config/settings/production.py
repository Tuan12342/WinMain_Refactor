from .base import *
from .base import ALLOWED_HOSTS, MIDDLEWARE, env

# Phục vụ file tĩnh đã gom. Khi phát triển, runserver tự làm việc này.
MIDDLEWARE.insert(
    MIDDLEWARE.index("django.middleware.security.SecurityMiddleware") + 1,
    "whitenoise.middleware.WhiteNoiseMiddleware",
)

# Chỉ compose.prod.yaml bật: ở đó web không mở cổng, chỉ nginx gọi vào được.
if env.bool("BEHIND_PROXY", default=False):
    MIDDLEWARE.insert(0, "apps.operations.middleware.RealIpMiddleware")
    X_ACCEL_PREFIX = "/protected-media/"

# Healthcheck của Docker gọi thẳng 127.0.0.1 bên trong container.
if "127.0.0.1" not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append("127.0.0.1")

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

HTTPS = env.bool("DJANGO_HTTPS", default=False)
SESSION_COOKIE_SECURE = HTTPS
CSRF_COOKIE_SECURE = HTTPS
SECURE_SSL_REDIRECT = HTTPS
SECURE_REDIRECT_EXEMPT = [r"^healthz$"]
SECURE_HSTS_SECONDS = 3600 if HTTPS else 0
# HSTS chỉ áp cho đúng tên miền này: không quyết định thay cho các trang khác cùng tên miền.
SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])
if HTTPS:
    # nginx đứng trước phải tự đặt header này, không chuyển nguyên từ trình duyệt.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"request_id": {"()": "apps.operations.logs.RequestIdFilter"}},
    "formatters": {
        "line": {
            "()": "apps.operations.logs.SafeFormatter",
            "format": "%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s",
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "filters": ["request_id"],
            "formatter": "line",
        }
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    # Bỏ handler riêng của Django: nó chỉ in khi DEBUG hoặc gửi email kèm nội dung form.
    "loggers": {
        "django": {"handlers": [], "level": "INFO"},
        # Ghi từng bước dựng PDF ở mức INFO.
        "weasyprint": {"level": "WARNING"},
        "fontTools": {"level": "WARNING"},
    },
}
