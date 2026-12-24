from __future__ import annotations

from typing import Any

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBase, QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from apps.core.models import SavedFilter
from apps.core.scope import Scope

from .definition import ListDefinition, find_list
from .state import ListState


class SavedFilterForm(forms.Form):
    name = forms.CharField(label="Tên bộ lọc", max_length=64)
    is_default = forms.BooleanField(label="Mở mặc định", required=False)
    params = forms.CharField(max_length=8000, required=False)


def open_list(key: str, user: Any) -> ListDefinition:
    definition = find_list(key)
    if definition is None:
        raise Http404
    if not definition.allows(user):
        raise PermissionDenied
    return definition


class SavedFilterCreateView(View):
    """Lưu trạng thái đang xem. Trùng tên thì ghi đè bộ lọc cũ của chính mình."""

    scope = Scope.SITE

    @transaction.atomic
    def post(self, request: HttpRequest, key: str) -> HttpResponse:
        user: Any = request.user
        definition = open_list(key, user)
        form = SavedFilterForm(request.POST)
        state = ListState(
            definition, request.user, QueryDict(request.POST.get("params", "")[:8000])
        )
        if not form.is_valid():
            messages.error(request, "Chưa lưu được bộ lọc: nhập tên, tối đa 64 ký tự.")
            return redirect(state.url())
        # Khoá theo người dùng: hai tab cùng lưu mặc định sẽ lần lượt chạy.
        get_user_model().objects.select_for_update().get(pk=user.pk)
        mine = SavedFilter.objects.visible_to(request.user).filter(list_key=key)
        is_default = form.cleaned_data["is_default"]
        if is_default:
            mine.filter(is_default=True).update(is_default=False)
        SavedFilter.objects.update_or_create(
            user=user,
            list_key=key,
            name=form.cleaned_data["name"],
            defaults={"params": dict(state.params.lists()), "is_default": is_default},
        )
        messages.success(request, f"Đã lưu bộ lọc “{form.cleaned_data['name']}”.")
        return redirect(state.url())


class SavedFilterView(View):
    """GET mở bộ lọc."""

    scope = Scope.SITE

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        self.saved = get_object_or_404(
            SavedFilter.objects.visible_to(request.user), pk=kwargs.pop("pk")
        )
        self.definition = open_list(self.saved.list_key, request.user)
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest) -> HttpResponse:
        query = ListState.from_saved(self.saved, request.user)
        return redirect(f"{self.definition.url}?{query}")


class SavedFilterDeleteView(SavedFilterView):
    def get(self, request: HttpRequest) -> HttpResponse:
        context = {
            "title": "Xoá bộ lọc",
            "noun": "bộ lọc",
            "object": self.saved,
            "back_url": self.definition.url,
        }
        return render(request, "core/crud/delete.html", context)

    def post(self, request: HttpRequest) -> HttpResponse:
        self.saved.delete()
        messages.success(request, f"Đã xoá bộ lọc “{self.saved}”.")
        return redirect(self.definition.url)
