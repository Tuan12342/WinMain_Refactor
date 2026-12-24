"""Trang hỏi lại trước khi xoá một bản ghi."""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views import View


class ConfirmDeleteMixin(View):
    """Ghép trước view nền của app; view nền lo quyền và phạm vi Site."""

    noun = ""

    def find(self, pk: int) -> Any:
        raise NotImplementedError

    def remove(self, item: Any) -> None:
        """Ném ValidationError khi không xoá được."""
        raise NotImplementedError

    def back_url(self, item: Any) -> str:
        raise NotImplementedError

    def done_url(self, item: Any) -> str:
        return self.back_url(item)

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        return self.show(self.find(pk))

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        item = self.find(pk)
        name, url = str(item), self.done_url(item)
        try:
            self.remove(item)
        except ValidationError as error:
            return self.show(item, " ".join(error.messages))
        messages.success(request, f"Đã xoá {self.noun} “{name}”.")
        return redirect(url)

    def show(self, item: Any, error: str = "") -> HttpResponse:
        context = {
            "title": f"Xoá {self.noun}",
            "noun": self.noun,
            "object": item,
            "back_url": self.back_url(item),
            "error": error,
        }
        return render(self.request, "core/crud/delete.html", context, status=409 if error else 200)
