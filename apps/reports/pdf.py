from __future__ import annotations

from mimetypes import guess_type
from typing import Any
from urllib.parse import unquote, urlsplit

from django.conf import settings
from django.template.loader import render_to_string
from PIL import ImageFile
from weasyprint import HTML
from weasyprint.urls import FatalURLFetchingError, URLFetcher, URLFetcherResponse

# Nạp WeasyPrint là nó bật cờ này cho cả tiến trình, làm web nhận cả ảnh tải lên bị cụt.
ImageFile.LOAD_TRUNCATED_IMAGES = False

STATIC_FOLDER = settings.BASE_DIR / "static"
BASE_URL = "file:///static/"
"""Gốc giả để viết đường dẫn tương đối trong template; `StaticOnlyFetcher` đổi ra file thật."""


class StaticOnlyFetcher(URLFetcher):
    """Bản in chỉ được đọc file trong `static/`: không ra mạng, không đọc file khác trên máy chủ."""

    def fetch(self, url: str, headers: Any = None) -> URLFetcherResponse:
        parts = urlsplit(url)
        path = (STATIC_FOLDER / unquote(parts.path).removeprefix("/static/")).resolve()
        if parts.scheme != "file" or parts.netloc or not path.is_relative_to(STATIC_FOLDER):
            raise ValueError(f"Bản in không được đọc {url}")
        kind = guess_type(path.name)[0] or "application/octet-stream"
        return URLFetcherResponse(url, path.read_bytes(), {"Content-Type": kind})


def render_pdf(template: str, context: dict[str, Any]) -> bytes:
    page = HTML(
        string=render_to_string(template, context),
        base_url=BASE_URL,
        url_fetcher=StaticOnlyFetcher(fail_on_errors=True),
    )
    try:
        content: bytes = page.write_pdf()
    except FatalURLFetchingError as error:
        # Lỗi này là BaseException: Django không bắt được để ghi nhật ký và hiện trang lỗi.
        raise RuntimeError("Bản in thiếu font, CSS hoặc logo") from error
    return content
