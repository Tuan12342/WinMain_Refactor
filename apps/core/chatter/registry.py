"""Những bảng có bình luận, theo dõi, nhật ký, file đính kèm."""

from __future__ import annotations

from collections.abc import Iterator

from django.db.models import Model

_models: dict[str, type[Model]] = {}


def register_chatter(*models: type[Model]) -> None:
    for model in models:
        if not hasattr(model._default_manager.all(), "visible_to"):
            raise ValueError(f"{model.__name__} chưa có visible_to nên chưa gắn trao đổi được")
        _models[str(model._meta.model_name)] = model


def find_chatter_model(kind: str) -> type[Model] | None:
    return _models.get(kind)


def chatter_models() -> Iterator[type[Model]]:
    yield from _models.values()
