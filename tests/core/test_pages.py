from __future__ import annotations

import re
from pathlib import Path

import pytest
from django.conf import settings
from django.template.loader import render_to_string
from django.test import Client

from apps.accounts.models import User
from apps.core.navigation import NAV_SECTIONS

ROOT: Path = settings.BASE_DIR


def test_csp_blocks_inline_and_external_sources(client: Client, user: User) -> None:
    client.force_login(user)
    policy = client.get("/")["Content-Security-Policy"]
    assert "default-src 'self'" in policy
    assert "frame-ancestors 'none'" in policy
    assert "unsafe" not in policy
    assert "http" not in policy


@pytest.mark.django_db
def test_unknown_url_shows_vietnamese_404(client: Client) -> None:
    response = client.get("/khong-co/")
    assert response.status_code == 404
    assert "Không tìm thấy trang" in response.content.decode()


@pytest.mark.parametrize("name", ["400", "403", "403_csrf", "404", "500"])
def test_error_pages_render_without_context(name: str) -> None:
    # Django dựng trang 500 không kèm context, nên trang lỗi không được cần biến nào.
    html = render_to_string(f"{name}.html")
    assert "Về Bảng làm việc" in html
    assert 'lang="vi"' in html


def test_templates_have_no_inline_code_or_external_files() -> None:
    forbidden = re.compile(
        r"<script(?![^>]*\bsrc=)|<style|\sstyle=|\son\w+=|hx-on"
        r"|(src|href)=\"(https?:)?//"
    )
    for path in (ROOT / "templates").rglob("*.html"):
        assert not forbidden.search(path.read_text(encoding="utf-8")), path


def test_every_icon_used_exists_in_sprite() -> None:
    sprite = (ROOT / "static/img/icons.svg").read_text(encoding="utf-8")
    available = set(re.findall(r'<symbol id="([^"]+)"', sprite))
    used = {item.icon for section in NAV_SECTIONS for item in section.items}
    for path in (ROOT / "templates").rglob("*.html"):
        used |= set(re.findall(r'{% icon "([^"]+)"', path.read_text(encoding="utf-8")))
    assert used <= available
