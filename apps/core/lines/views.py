"""Sửa dòng con tại chỗ. Mọi thao tác trả lại nguyên bảng dòng con để HTMX thay.

App dùng khung này viết một view kế thừa `LineOwnerView` để tìm bản ghi chính, kiểm quyền và giữ
khoá, rồi ghép với `LineListActions` và `LineActions`.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import render
from django.views import View

from apps.core.chatter.services import log_event

from .editing import describe, filled_form, make_form
from .section import LinePanel, LineSection

STALE_LINE = "Dòng này vừa được người khác sửa. Bảng dưới đây là dữ liệu mới, hãy sửa lại."
GONE_LINE = "Dòng này vừa bị xoá ở phiên khác."


class LineOwnerView(View):
    sections: Mapping[str, LineSection]
    owner: Any
    user: Any

    def find_section(self, key: str) -> LineSection:
        if key not in self.sections:
            raise Http404
        return self.sections[key]

    def make_panel(self, key: str, **options: Any) -> LinePanel:
        raise NotImplementedError

    def lock(self, key: str) -> None:
        """Giữ khoá bản ghi chính, đọc lại nó; ném ValidationError khi phần này đang khoá."""
        raise NotImplementedError

    def show(self, key: str, **options: Any) -> HttpResponse:
        context = {"panel": self.make_panel(key, **options), "swapped": True}
        return render(self.request, "core/lines/table.html", context)

    def log(self, section: LineSection, old: str, new: str) -> None:
        log_event(self.owner, section.key, section.title, old, new, self.user)


class LineListActions(LineOwnerView):
    """GET: bảng dòng con, `?edit=new` hoặc `?edit=<id>` thì mở form. POST: thêm dòng."""

    def get(self, request: HttpRequest, section: str) -> HttpResponse:
        found = self.find_section(section)
        wanted = request.GET.get("edit", "")
        if not wanted:
            return self.show(section)
        instance = None
        if wanted != "new":
            if not (wanted.isascii() and wanted.isdigit() and len(wanted) < 19):
                raise Http404
            instance = getattr(self.owner, section).filter(pk=wanted).first()
            if instance is None:
                return self.show(section, problem=GONE_LINE)
        if not self.make_panel(section).can_edit:
            return self.show(section)
        return self.show(section, form=make_form(found, self.user, instance))

    def post(self, request: HttpRequest, section: str) -> HttpResponse:
        found = self.find_section(section)
        if "fill" in request.POST:
            return self.show(section, form=filled_form(found, self.user, None, request.POST))
        form = make_form(found, self.user, None, request.POST)
        try:
            with transaction.atomic():
                self.lock(section)
                if not self.make_panel(section).can_edit:
                    raise PermissionDenied
                setattr(form.instance, getattr(self.owner, section).field.name, self.owner)
                if not form.is_valid():
                    return self.show(section, form=form)
                self.log(found, "", describe(found, form.save()))
        except ValidationError as error:
            return self.show(section, problem=" ".join(error.messages))
        return self.show(section)


class LineActions(LineOwnerView):
    """POST: sửa dòng; `action=delete` thì xoá dòng."""

    http_method_names = ["post"]

    def post(self, request: HttpRequest, section: str, line: int) -> HttpResponse:
        found = self.find_section(section)
        deleting = request.POST.get("action") == "delete"
        try:
            with transaction.atomic():
                self.lock(section)
                panel = self.make_panel(section)
                if not (panel.can_delete if deleting else panel.can_edit):
                    raise PermissionDenied
                item = getattr(self.owner, section).filter(pk=line).first()
                if item is None:
                    raise ValidationError(GONE_LINE)
                old = describe(found, item)
                if deleting:
                    item.delete()
                    self.log(found, old, "Đã xoá")
                    return self.show(section)
                if request.POST.get("line_version") != item.updated_at.isoformat():
                    raise ValidationError(STALE_LINE)
                if "fill" in request.POST:
                    form = filled_form(found, self.user, item, request.POST)
                    return self.show(section, form=form)
                form = make_form(found, self.user, item, request.POST)
                if not form.is_valid():
                    return self.show(section, form=form)
                new = describe(found, form.save())
                if new != old:
                    self.log(found, old, new)
        except ValidationError as error:
            return self.show(section, problem=" ".join(error.messages))
        return self.show(section)
