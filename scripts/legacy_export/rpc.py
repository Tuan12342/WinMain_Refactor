"""Gọi site cũ qua cửa sổ trình duyệt người dùng đã tự đăng nhập. Chỉ đọc.

Mật khẩu không đi qua đây: lệnh chạy bên trong trang đang mở, bằng phiên của trang.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
from collections.abc import Callable
from typing import Any

ALLOWED_METHODS = frozenset(
    {"search", "search_count", "read", "fields_get", "name_get", "perm_read"}
)
"""`perm_read` (ngày tạo, người tạo) được người dùng duyệt thêm ngày 2026-12-25.

Không thêm `default_get`: nó từng làm nhảy bộ đếm phiếu. Không thêm `export_data`: nó tạo dòng
`ir.model.data`."""
CONTEXT = {"lang": "vi_VN", "tz": "Asia/Ho_Chi_Minh", "active_test": False}
TIMEOUT = 300
WAIT = 10_000
"""Mili giây chờ mỗi lần: agent-browser bỏ cuộc nếu một đoạn mã chạy quá lâu."""
SLICE = 2_000_000
"""Số ký tự lấy mỗi lần: câu trả lời lớn hơn nhiều thì agent-browser không trả về được."""
ANSWER = f"""
  const late = new Promise(done => setTimeout(() => done(null), {WAIT}));
  const text = await Promise.race([window.legacyExportReply, late]);
  if (text === null) return JSON.stringify({{pending: true}});
  if (text.length <= {SLICE}) return text;
  window.legacyExportText = text;
  return JSON.stringify({{size: text.length}});
"""
ASK_SCRIPT = """(async () => {
  const session = openerp.instances.instance0.session;
  const ask = async () => {
    const reply = await fetch('/web/dataset/call_kw', {
      method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({jsonrpc: '2.0', method: 'call', id: 1, params: {
        ...%s, kwargs: {}, session_id: session.session_id, context: session.user_context}})});
    const answer = await reply.json();
    if (answer.error) {
      const data = answer.error.data || {};
      const text = data.fault_code || data.message || answer.error.message;
      return JSON.stringify({error: String(text).slice(0, 300)});
    }
    return JSON.stringify({result: answer.result});
  };
  window.legacyExportTurn = %d;
  window.legacyExportReply = ask().catch(
    error => JSON.stringify({error: String(error).slice(0, 300)}));
  __ANSWER__
})()""".replace("__ANSWER__", ANSWER)
WAIT_SCRIPT = (
    "(async () => { if (window.legacyExportTurn !== %d) "
    "return JSON.stringify({error: 'trang chưa nhận câu hỏi'});" + ANSWER + "})()"
)
"""Kiểm số lượt để không lấy nhầm câu trả lời của lần hỏi trước."""
SLICE_SCRIPT = "JSON.stringify({result: window.legacyExportText.slice(%d, %d)})"
ACCOUNT_SCRIPT = "JSON.stringify({result: openerp.instances.instance0.session.uid})"
"""Đọc biến có sẵn trong trang, không gửi gì tới site cũ."""


class MethodBlocked(Exception):
    """Lệnh nằm ngoài danh sách cho phép; chưa có gì được gửi đi."""


class LegacyError(Exception):
    """Site cũ báo lỗi, hoặc không gọi được trình duyệt."""


def run_in_page(script: str, session: str) -> str:
    program = shutil.which("agent-browser")
    if program is None:
        raise LegacyError("Không thấy lệnh agent-browser.")
    try:
        done = subprocess.run(  # noqa: S603 (chương trình cố định, nội dung đi qua stdin)
            [program, "--session", session, "eval", "--stdin"],
            input=script,
            capture_output=True,
            encoding="utf-8",
            timeout=TIMEOUT,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise LegacyError(f"agent-browser không trả lời sau {TIMEOUT} giây.") from error
    if done.returncode:
        raise LegacyError((done.stderr or done.stdout).strip()[:300])
    return done.stdout


def parse(output: str) -> dict[str, Any]:
    try:
        answer = json.loads(output)
    except json.JSONDecodeError as error:
        raise LegacyError("agent-browser không trả về gì đọc được.") from error
    # agent-browser bọc chuỗi trả về thêm một lớp JSON.
    found: dict[str, Any] = json.loads(answer) if isinstance(answer, str) else answer
    return found


class LegacySite:
    """Đường duy nhất tới site cũ. `run` nhận đoạn mã, trả chữ in ra của trình duyệt."""

    def __init__(self, run: Callable[[str], str], pause: float = 0.3) -> None:
        self.run = run
        self.pause = pause
        self.turn = time.time_ns() // 1_000_000

    def call(self, model: str, method: str, *args: Any) -> Any:
        if method not in ALLOWED_METHODS:
            raise MethodBlocked(f"{model}.{method} không nằm trong danh sách chỉ đọc.")
        params = json.dumps({"model": model, "method": method, "args": args})
        self.turn += 1
        try:
            answer = parse(self.run(ASK_SCRIPT % (params, self.turn)))
        except LegacyError:
            # File lớn: trang đã nhận đủ mà agent-browser làm rơi hồi đáp. Hỏi lại trang.
            answer = {"pending": True}
        deadline = time.monotonic() + TIMEOUT
        while "pending" in answer:
            if time.monotonic() > deadline:
                raise LegacyError(f"{model}.{method}: site cũ không trả lời sau {TIMEOUT} giây.")
            answer = parse(self.run(WAIT_SCRIPT % self.turn))
        if "size" in answer:
            answer = json.loads(self.stored_reply(answer["size"]))
        # Nghỉ giữa các lần đọc để người đang dùng site cũ không bị chậm.
        time.sleep(self.pause)
        if "error" in answer:
            raise LegacyError(f"{model}.{method}: {answer['error']}")
        return answer["result"]

    def stored_reply(self, size: int) -> str:
        """Câu trả lời lớn nằm sẵn trong trang; lấy từng khúc, không hỏi lại site cũ."""
        starts = range(0, size, SLICE)
        slices = [parse(self.run(SLICE_SCRIPT % (at, at + SLICE)))["result"] for at in starts]
        # JavaScript đếm theo UTF-16: mốc cắt có thể rơi vào giữa một emoji.
        return "".join(slices).encode("utf-16", "surrogatepass").decode("utf-16")

    def account(self) -> int:
        """Id người dùng đang đăng nhập trong cửa sổ."""
        account = parse(self.run(ACCOUNT_SCRIPT))["result"]
        if not account:
            raise LegacyError("Chưa đăng nhập site cũ trong cửa sổ trình duyệt.")
        return int(account)

    def count(self, model: str, domain: list[Any] | None = None) -> int:
        return int(self.call(model, "search_count", domain or [], CONTEXT))

    def ids(self, model: str, domain: list[Any], limit: int | bool = False) -> list[int]:
        found: list[int] = self.call(model, "search", domain, 0, limit, "id", CONTEXT)
        return found

    def read(self, model: str, ids: list[int], fields: list[str]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = self.call(model, "read", ids, fields, CONTEXT)
        return sorted(rows, key=lambda row: int(row["id"]))

    def origins(self, model: str, ids: list[int]) -> dict[int, dict[str, Any]]:
        """Ngày tạo, người tạo. `read` không trả hai cột này ở phần lớn các bảng."""
        rows = self.call(model, "perm_read", ids, CONTEXT, False)
        return {
            int(row["id"]): {
                # DB cũ lưu cả phần lẻ của giây.
                "create_date": str(row["create_date"])[:19] if row["create_date"] else False,
                "create_uid": row["create_uid"] or False,
            }
            for row in rows
        }
