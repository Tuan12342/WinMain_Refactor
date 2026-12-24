from __future__ import annotations

from collections.abc import Iterable

from django.core.files.storage import default_storage


def delete_files(names: Iterable[str]) -> None:
    for name in names:
        default_storage.delete(name)
