from __future__ import annotations

import mimetypes
from collections.abc import Iterable
from typing import Any
from urllib.parse import quote

from django.conf import settings
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404, HttpResponse, HttpResponseBase
from django.utils.http import content_disposition_header


def send_file(file: Any, content_type: str, *, download_as: str = "") -> HttpResponseBase:
    """Gửi file người dùng tải lên. View phải kiểm quyền trước khi gọi.

    Có nginx đứng trước thì nginx đọc file từ đĩa, không giữ một luồng của web tới khi tải xong.
    """
    if not file.storage.exists(file.name):
        raise Http404
    response: HttpResponseBase
    if settings.X_ACCEL_PREFIX:
        response = HttpResponse(content_type=content_type)
        response["X-Accel-Redirect"] = quote(settings.X_ACCEL_PREFIX + file.name)
    else:
        response = FileResponse(file.open("rb"), content_type=content_type)
    if download_as:
        response["Content-Disposition"] = content_disposition_header(True, download_as)
    return response


def send_image(file: Any) -> HttpResponseBase:
    """Ảnh hiện thẳng trong trang: kiểu lấy từ tên file, trình duyệt không giữ bản cũ."""
    kind = mimetypes.guess_type(str(file.name))[0] or "application/octet-stream"
    response = send_file(file, kind)
    response["Cache-Control"] = "private, max-age=0"
    return response


def delete_files(names: Iterable[str]) -> None:
    for name in names:
        default_storage.delete(name)
