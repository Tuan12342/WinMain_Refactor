from __future__ import annotations

import csv
from typing import Any

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import redirect, render
from django.views import View

from apps.core.forms import StyledFormMixin
from apps.core.scope import Scope

from .parsing import MAX_ROWS, FileProblem, ImportTable, read_table, read_upload, save_table
from .receipts import claim, issue
from .spec import ImportSpec, find_import

ALREADY_USED = (
    "Lần xem trước này đã được nhập hoặc đã hết hạn, nên không nhập thêm. "
    "Kiểm tra danh sách trước khi tải file lên lại."
)


class UploadForm(StyledFormMixin):
    file = forms.FileField(
        label="File CSV", widget=forms.ClearableFileInput(attrs={"accept": ".csv,text/csv"})
    )


class ImportView(View):
    """Tải lên → xem trước → xác nhận.

    Máy chủ không giữ file giữa hai bước: nội dung nằm trong form xác nhận và được kiểm lại từ đầu.
    """

    scope = Scope.SITE
    spec: ImportSpec

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        spec = find_import(kwargs.pop("key"))
        if spec is None:
            raise Http404
        if not request.user.has_perm(spec.permission):
            raise PermissionDenied
        self.spec = spec
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest) -> HttpResponseBase:
        if "template" in request.GET:
            return self.template_file()
        return self.show(UploadForm())

    def post(self, request: HttpRequest) -> HttpResponse:
        confirmed = "content" in request.POST
        form = UploadForm() if confirmed else UploadForm(request.POST, request.FILES)
        if not confirmed and not form.is_valid():
            return self.show(form)
        try:
            text = request.POST["content"] if confirmed else read_upload(form.cleaned_data["file"])
            table = read_table(self.spec, text, request.user)
        except FileProblem as problem:
            return self.show(form, problem=str(problem))
        if confirmed and not table.error_count:
            with transaction.atomic():
                if not claim(request.user, request.POST.get("token", "")):
                    return self.show(form, problem=ALREADY_USED)
                saved = save_table(table, self.spec)
                if not saved:
                    # Không ghi được gì thì trả lại mã, để người dùng xác nhận lại được.
                    transaction.set_rollback(True)
            if saved:
                messages.success(request, f"Đã nhập {len(table.rows)} {self.spec.title}.")
                return redirect(self.spec.back_url)
        return self.show(form, table=table, content=text)

    def show(
        self,
        form: UploadForm,
        *,
        table: ImportTable | None = None,
        content: str = "",
        problem: str = "",
    ) -> HttpResponse:
        context = {
            "spec": self.spec,
            "form": form,
            "columns": self.columns(),
            "table": table,
            "content": content,
            "token": issue(self.request.user) if table and not table.error_count else "",
            "problem": problem,
            "max_rows": MAX_ROWS,
            "back_url": self.spec.back_url,
        }
        return render(self.request, "core/imports/import.html", context)

    def columns(self) -> list[tuple[str, bool]]:
        return [(label, self.spec.requires(name)) for name, label in self.spec.columns().items()]

    def template_file(self) -> HttpResponse:
        response = HttpResponse("\ufeff", content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="mau-{self.spec.key}.csv"'
        csv.writer(response).writerow(self.spec.columns().values())
        return response
