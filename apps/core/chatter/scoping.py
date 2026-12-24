from __future__ import annotations

from typing import Any, Self

from django.db.models import Model, Q, QuerySet

from apps.accounts.roles import VIEW_ALL_SITES


class ChatterQuerySet[M: Model](QuerySet[M]):
    def visible_to(self, user: Any) -> Self:
        """Dòng của những đối tượng mà `user` được xem, cả về quyền lẫn phạm vi Site."""
        from django.contrib.contenttypes.models import ContentType

        from .registry import chatter_models

        condition = Q()
        for model in chatter_models():
            if user.has_perm(view_permission(model)):
                manager: Any = model._default_manager
                condition |= Q(
                    content_type=ContentType.objects.get_for_model(model),
                    object_id__in=manager.all().visible_to(user).order_by().values("pk"),
                )
        # Q() rỗng nghĩa là không lọc gì, tức là cho xem hết.
        return self.filter(condition) if condition else self.none()

    def for_object(self, target: Model) -> Self:
        from django.contrib.contenttypes.models import ContentType

        return self.filter(
            content_type=ContentType.objects.get_for_model(target), object_id=target.pk
        )


class SavedFilterQuerySet[M: Model](QuerySet[M]):
    def visible_to(self, user: Any) -> Self:
        return self.filter(user=user.pk)


class ExportLogQuerySet[M: Model](QuerySet[M]):
    def visible_to(self, user: Any) -> Self:
        """Điều kiện xuất có tên tài sản, nên chỉ người thấy mọi Site mới xem của người khác."""
        if user.is_active and user.has_perm(VIEW_ALL_SITES):
            return self.all()
        return self.filter(user=user.pk)


def view_permission(model: type[Model]) -> str:
    return f"{model._meta.app_label}.view_{model._meta.model_name}"
