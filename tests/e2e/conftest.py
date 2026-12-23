"""Chạy trong service e2e: docker compose run --rm e2e pytest -m e2e"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Request, sync_playwright

AXE = Path(__file__).parent / "third_party" / "axe.min.js"
VIEWPORTS = {"desktop": (1366, 768), "mobile": (375, 812)}
# axe tự chèn style nên bị CSP chặn; lỗi đó không phải của trang.
_axe_running: list[bool] = []


@pytest.fixture(scope="session")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        instance = playwright.chromium.launch()
        yield instance
        instance.close()


@pytest.fixture(params=VIEWPORTS)
def page(request: pytest.FixtureRequest, browser: Browser, live_server: object) -> Iterator[Page]:
    """Trang mới ở từng bề ngang. Cuối test: không lỗi console (gồm CSP), không gọi ra ngoài."""
    width, height = VIEWPORTS[request.param]
    context = browser.new_context(
        base_url=str(live_server), locale="vi-VN", viewport={"width": width, "height": height}
    )
    opened = context.new_page()
    problems: list[str] = []

    def record(problem: str) -> None:
        if not _axe_running:
            problems.append(problem)

    def check_request(request: Request) -> None:
        if not request.url.startswith((str(live_server), "data:")):
            record(f"gọi ra ngoài: {request.url}")

    opened.on("console", lambda message: record(message.text) if message.type == "error" else None)
    opened.on("pageerror", lambda error: record(str(error)))
    opened.on("request", check_request)
    yield opened
    context.close()
    assert problems == []


def assert_page_ok(page: Page, name: str) -> None:
    """axe không có lỗi serious/critical, không cuộn ngang; lưu ảnh để xem lại."""
    viewport = page.viewport_size
    assert viewport is not None
    folder = Path("test-results")
    folder.mkdir(exist_ok=True)
    page.screenshot(path=folder / f"{name}-{viewport['width']}.png")

    _axe_running.append(True)
    try:
        page.evaluate(AXE.read_text(encoding="utf-8"))
        violations = page.evaluate(
            """async () => (await axe.run()).violations
                .filter(v => ["serious", "critical"].includes(v.impact))
                .map(v => `${v.id}: ${v.nodes.map(n => n.html).join(" | ")}`)"""
        )
        # Cảnh báo CSP tới bất đồng bộ; đợi mốc này để chắc chắn đã nhận hết phần của axe.
        with page.expect_console_message(lambda message: message.text == "axe-done"):
            page.evaluate("console.error('axe-done')")
    finally:
        _axe_running.clear()
    assert violations == []
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
