"""Chạy trong service e2e: docker compose run --rm e2e pytest -m e2e"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

import pytest
from playwright.sync_api import Browser, ConsoleMessage, Page, Request, sync_playwright

AXE = Path(__file__).parent / "third_party" / "axe.min.js"
VIEWPORTS = {"desktop": (1366, 768), "mobile": (375, 812)}
# Khi khác rỗng thì bỏ qua lỗi console: axe tự chèn style nên bị CSP chặn, hoặc test cố ý cắt mạng.
_expect_errors: list[bool] = []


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
        if not _expect_errors:
            problems.append(problem)

    def check_request(request: Request) -> None:
        if not request.url.startswith((str(live_server), "data:")):
            record(f"gọi ra ngoài: {request.url}")

    def check_console(message: ConsoleMessage) -> None:
        # URL rỗng là script do test chèn vào: axe còn chèn style sau khi đã quét xong.
        if message.type == "error" and message.location["url"]:
            record(message.text)

    opened.on("console", check_console)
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
    # Hộp thoại hiện dần; chụp giữa chừng thì ảnh và độ tương phản đều sai.
    # Có hiệu ứng không bao giờ báo xong nên chỉ chờ tối đa 1 giây.
    page.evaluate(
        """() => Promise.race([
            new Promise(done => setTimeout(done, 1000)),
            Promise.allSettled(document.getAnimations().map(a => a.finished)),
        ]).then(() => null)"""
    )
    page.screenshot(path=folder / f"{name}-{viewport['width']}.png")

    _expect_errors.append(True)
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
        _expect_errors.clear()
    assert violations == []
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@contextmanager
def network_down(page: Page, pattern: str, status: int = 0) -> Iterator[None]:
    """Cắt mạng các yêu cầu khớp `pattern`, hoặc trả mã lỗi `status`.

    Trình duyệt ghi lỗi console cho chúng là đúng ý.
    """
    _expect_errors.append(True)
    page.route(pattern, lambda route: route.fulfill(status=status) if status else route.abort())
    try:
        yield
    finally:
        page.unroute(pattern)
        _expect_errors.clear()


@contextmanager
def refused_requests() -> Iterator[None]:
    """Máy chủ cố ý trả mã 4xx; trình duyệt ghi mỗi lần thành một lỗi console."""
    _expect_errors.append(True)
    try:
        yield
    finally:
        _expect_errors.clear()


def choose(page: Page, field: str, text: str, option: str, prefix: str = "id_") -> None:
    """Chọn trong ô Tom Select: gõ để tìm rồi bấm vào lựa chọn."""
    box = page.locator(f"#{prefix}{field}-ts-control")
    if page.locator(f"#{prefix}{field}[data-lookup]").count():
        # Bấm trước khi máy chủ trả lời thì danh sách bị vẽ lại sau đó, giữa lúc axe đang quét.
        with page.expect_response(lambda reply: reply.url.endswith(f"?q={quote(text)}")):
            box.fill(text)
    else:
        box.fill(text)
    options = page.locator(f"#{prefix}{field}-ts-dropdown").get_by_role("option")
    options.filter(has_text=option).first.click()
