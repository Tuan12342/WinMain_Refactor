from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import HttpResponse
from django.shortcuts import redirect
from django.views.generic import UpdateView

from .forms import AuditedModelForm
from .models import GeneralSetting
from .scope import Scope


class GeneralSettingForm(AuditedModelForm):
    class Meta:
        model = GeneralSetting
        fields = ("unit_of_time", "send_mail", "generation_enabled")


class GeneralSettingView(PermissionRequiredMixin, UpdateView):  # type: ignore[type-arg]
    permission_required = "core.change_generalsetting"
    scope = Scope.GLOBAL
    form_class = GeneralSettingForm
    template_name = "core/general_settings.html"

    def get_object(self, queryset: Any = None) -> GeneralSetting:
        return GeneralSetting.current()

    def get_form_kwargs(self) -> dict[str, Any]:
        return super().get_form_kwargs() | {"user": self.request.user}

    def form_valid(self, form: Any) -> HttpResponse:
        form.save()
        messages.success(self.request, "Đã lưu cấu hình chung.")
        return redirect("core:general_settings")
