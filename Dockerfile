FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH=/opt/venv/bin:$PATH
# Thư viện của WeasyPrint (in PDF).
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 1000 --create-home app \
    && install -d -o app -g app /data/media
WORKDIR /app

FROM base AS builder
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_NO_CACHE=1
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

FROM builder AS dev
RUN uv sync --frozen
COPY . .
USER app

FROM dev AS e2e
USER root
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/browsers
RUN playwright install --with-deps --only-shell chromium && rm -rf /var/lib/apt/lists/*
USER app

FROM base AS runtime
COPY --from=builder /opt/venv /opt/venv
COPY . .
# Giá trị giả, chỉ để nạp được settings lúc gom file tĩnh; không nằm lại trong image.
RUN DJANGO_SETTINGS_MODULE=config.settings.production DJANGO_SECRET_KEY=build-only \
    DJANGO_ALLOWED_HOSTS=localhost APP_DB_NAME=x APP_DB_USER=x APP_DB_PASSWORD=x \
    python manage.py collectstatic --noinput
# Đặt cuối để đổi phiên bản không phải dựng lại các lớp trên.
ARG APP_VERSION=
ENV APP_VERSION=$APP_VERSION
USER app
EXPOSE 8000
# Báo cáo lớn và in PDF có thể mất hơn 30 giây mặc định của gunicorn.
CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", "--timeout", "120", "--worker-tmp-dir", "/dev/shm"]
