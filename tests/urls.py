"""Liệt kê mọi URL của ứng dụng, để test không bỏ sót trang mới."""

from __future__ import annotations

from collections.abc import Iterator

from django.urls import get_resolver, reverse
from django.urls.resolvers import URLPattern, URLResolver

SAMPLE_ARGS = {
    "slug": "jobs",
    "pk": 1,
    "key": "work-orders",
    "lookup": "assets",
    "kind": "workorder",
    "section": "tasks",
    "line": 1,
    "tab": "parts",
    "slot": 1,
    "rule_kind": "time",
    "report": "m3",
}


def all_patterns() -> Iterator[tuple[str, URLPattern]]:
    for resolver in get_resolver().url_patterns:
        assert isinstance(resolver, URLResolver)
        for pattern in resolver.url_patterns:
            assert isinstance(pattern, URLPattern)
            yield f"{resolver.namespace}:{pattern.name}", pattern


PATTERNS = dict(all_patterns())


def all_view_names() -> list[str]:
    return list(PATTERNS)


def url_params(name: str) -> set[str]:
    return set(PATTERNS[name].pattern.converters)


def sample_url(name: str) -> str:
    return reverse(name, kwargs={key: SAMPLE_ARGS[key] for key in url_params(name)})
