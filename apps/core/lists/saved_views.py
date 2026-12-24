from __future__ import annotations

from typing import Any

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBase, QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View

from apps.core.dashboard import move, pin, unpin
from apps.core.models import SavedFilter
from apps.core.scope import Scope

from .definition import ListDefinition, find_list
from .state import ListState


class SavedFilterForm(forms.Form):
    name = forms.CharField(label="Tên bộ lọc", max_length=64)
    is_default = forms.BooleanField(label="Mở mặc định", required=False)
    params = forms.CharField(max_length=8000, required=False)
    pin = forms.ChoiceField(
        label="Bảng làm việc",
        choices=[("", "Không ghim"), *SavedFilter.Display.choices],
        required=False,
    )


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
        saved, _ = SavedFilter.objects.update_or_create(
            user=user,
            list_key=key,
            name=form.cleaned_data["name"],
            defaults={"params": dict(state.params.lists()), "is_default": is_default},
        )
        messages.success(request, f"Đã lưu bộ lọc “{saved}”.")
        # Để "Không ghim" khi ghi đè thì giữ nguyên ô đã ghim; bỏ ghim có nút riêng.
        if display := form.cleaned_data["pin"]:
            pin_or_explain(request, saved, display)
        return redirect(state.url())


def pin_or_explain(request: HttpRequest, saved: SavedFilter, display: str) -> None:
    # Đọc trạng thái trước khi ghim: ô đã ghim thì chỉ đổi cách hiện.
    success_message = (
        "Đã đổi cách hiện “{}”." if saved.is_pinned else "Đã ghim “{}” ra Bảng làm việc."
    )
    try:
        pin(saved, display)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, success_message.format(saved))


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


class SavedFilterPinView(SavedFilterView):
    """POST `action`: ghim, bỏ ghim, đổi cách hiện, đưa ô lên hoặc xuống."""

    def post(self, request: HttpRequest) -> HttpResponse:
        action, saved = request.POST.get("action"), self.saved
        if action == "unpin":
            unpin(saved)
            messages.success(request, f"Đã bỏ “{saved}” khỏi Bảng làm việc.")
        elif action in {"up", "down"}:
            move(saved, -1 if action == "up" else 1, request.user)
        else:
            pin_or_explain(request, saved, request.POST.get("display", saved.pin_display))
        if request.POST.get("from") == "list":
            # Trở lại đúng những gì đang xem, không mở bộ lọc vừa ghim.
            shown = QueryDict(request.POST.get("params", "")[:8000])
            return redirect(ListState(self.definition, request.user, shown).url())
        anchor = "" if action == "unpin" else f"#tile-{saved.pk}"
        return redirect(f"{reverse('core:home')}?edit=1{anchor}")
