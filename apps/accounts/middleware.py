from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.contrib.auth.middleware import LoginRequiredMiddleware
from django.contrib.auth.views import redirect_to_login
from django.http import HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import redirect
from django.urls import reverse
from django_htmx.http import HttpResponseClientRedirect

ViewFunc = Callable[..., HttpResponseBase]


def is_login_required(view_func: ViewFunc) -> bool:
    return getattr(view_func, "login_required", True)


class HtmxLoginRequiredMiddleware(LoginRequiredMiddleware):
    """Mọi trang đều cần đăng nhập, trừ view có @login_not_required.

    Yêu cầu HTMX không được nhận 302: trình duyệt sẽ tự đi theo và chèn trang đăng nhập
    vào giữa màn hình. HX-Redirect khiến cả trang chuyển đi.
    """

    def process_view(
        self, request: HttpRequest, view_func: ViewFunc, view_args: Any, view_kwargs: Any
    ) -> HttpResponseBase | None:
        # Xét view trước rồi mới đọc request.user: /healthz không được chạm bảng session,
        # nếu không thì mất DB sẽ thành lỗi 500.
        if not is_login_required(view_func) or request.user.is_authenticated:
            return None
        return self.handle_no_permission(request, view_func)

    def handle_no_permission(  # type: ignore[override]
        self, request: HttpRequest, view_func: ViewFunc
    ) -> HttpResponse:
        if request.htmx:  # type: ignore[attr-defined]
            current_path = request.htmx.current_url_abs_path or "/"  # type: ignore[attr-defined]
            login = redirect_to_login(current_path, self.get_login_url(view_func))
            return HttpResponseClientRedirect(login.url)
        if request.method not in {"GET", "HEAD"}:
            # Đăng nhập xong trình duyệt mở lại bằng GET; URL chỉ nhận POST sẽ báo 405.
            return redirect(self.get_login_url(view_func))
        return super().handle_no_permission(request, view_func)


class ForcePasswordChangeMiddleware:
    allowed_views = frozenset({"accounts:password_change", "accounts:logout"})

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        return self.get_response(request)

    def process_view(
        self, request: HttpRequest, view_func: ViewFunc, args: Any, kwargs: Any
    ) -> HttpResponseBase | None:
        if not is_login_required(view_func):
            return None
        user = request.user
        if not user.is_authenticated or not user.must_change_password:
            return None
        match = request.resolver_match
        if match is not None and match.view_name in self.allowed_views:
            return None
        url = reverse("accounts:password_change")
        if request.htmx:  # type: ignore[attr-defined]
            return HttpResponseClientRedirect(url)
        return redirect(url)
