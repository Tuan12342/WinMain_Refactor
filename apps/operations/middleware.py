from __future__ import annotations

import re
from collections.abc import Callable
from ipaddress import ip_address
from uuid import uuid4

from django.http import HttpRequest, HttpResponse

from .logs import current_request_id

NGINX_REQUEST_ID = re.compile(r"[0-9a-f]{32}")
Handler = Callable[[HttpRequest], HttpResponse]


class RequestIdMiddleware:
    """Mỗi yêu cầu có một mã, ghi vào mọi dòng log và trả về trong X-Request-ID.

    nginx cũng ghi mã này, nên từ một dòng log của nginx tìm được log của ứng dụng.
    """

    def __init__(self, get_response: Handler) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        given = request.headers.get("X-Request-ID", "")
        # Chỉ nhận đúng dạng của nginx: chuỗi lạ có thể chèn dòng giả vào log.
        request_id = given if NGINX_REQUEST_ID.fullmatch(given) else uuid4().hex
        # Không xoá lúc xong: Django ghi log mã 4xx, 5xx sau khi mọi middleware đã chạy.
        current_request_id.set(request_id)
        response = self.get_response(request)
        response["X-Request-ID"] = request_id
        return response


class RealIpMiddleware:
    """Lấy IP người dùng từ X-Real-IP do nginx đặt. Chỉ bật khi BEHIND_PROXY.

    Không có nó thì sau nginx mọi người chung một IP, ai cũng khoá được tài khoản người khác
    bằng 5 lần nhập sai. nginx luôn ghi đè header này nên trình duyệt không tự khai được.
    """

    def __init__(self, get_response: Handler) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        # Healthcheck gọi thẳng, không qua nginx, nên không có header.
        given = request.headers.get("X-Real-IP")
        if given:
            request.META["REMOTE_ADDR"] = str(ip_address(given))
        return self.get_response(request)
