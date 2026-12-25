"""Lệnh xuất: chỉ đọc, và đi tiếp được khi đứt giữa chừng."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from scripts.legacy_export.__main__ import main
from scripts.legacy_export.exporter import Exporter, written_ids
from scripts.legacy_export.rpc import SLICE, LegacyError, LegacySite, MethodBlocked


@pytest.mark.parametrize(
    "method",
    ["default_get", "create", "write", "unlink", "copy", "onchange_asset", "export_data",
     "button_done", "report"],
)  # fmt: skip
def test_extractor_blocks_write_methods(method: str) -> None:
    sent: list[str] = []

    def run(script: str) -> str:
        sent.append(script)
        return "{}"

    with pytest.raises(MethodBlocked):
        LegacySite(run, pause=0).call("cmms.work.order", method, [1])
    assert sent == []


class OldSite(LegacySite):
    """Trả lời như site cũ, từ các dòng để sẵn. `fail_after` lần đọc thì mất kết nối."""

    def __init__(self, rows: dict[str, list[dict[str, Any]]], fail_after: int = 10**6) -> None:
        super().__init__(lambda script: "", pause=0)
        self.rows, self.left = rows, fail_after

    def call(self, model: str, method: str, *args: Any) -> Any:
        rows = self.rows.get(model, [])
        if method == "search_count":
            return len(rows)
        if method == "search":
            found = [row["id"] for row in rows if not row.get("hidden")]
            return found[: args[2]] if args[2] else found
        if method == "perm_read":
            return [
                {"id": pk, "create_date": "2024-05-06 07:08:09.123", "create_uid": 40}
                for pk in args[0]
            ]
        if self.left == 0:
            raise LegacyError("mất kết nối")
        self.left -= 1
        return [{name: row.get(name, False) for name in ("id", "name")} for row in rows
                if row["id"] in args[0]]  # fmt: skip

    def account(self) -> int:
        return 45

    def read(self, model: str, ids: list[int], fields: list[str]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = self.call(model, "read", ids, fields)
        return rows


@pytest.fixture
def one_table(monkeypatch: pytest.MonkeyPatch) -> None:
    module = "scripts.legacy_export.exporter"
    monkeypatch.setattr(f"{module}.TABLES", {"hr.job": ["name", "__last_update"]})
    monkeypatch.setattr(f"{module}.BINARIES", [])
    monkeypatch.setattr(f"{module}.BATCH", 2)
    monkeypatch.setattr(Exporter, "columns", lambda self, model: {"name": {}})
    monkeypatch.setattr(Exporter, "not_exported", lambda self: {})


@pytest.mark.usefixtures("one_table")
def test_export_resumes_where_it_stopped(tmp_path: Path) -> None:
    rows = {"hr.job": [{"id": pk, "name": f"Việc {pk}"} for pk in range(1, 6)]}
    with pytest.raises(LegacyError):
        Exporter(OldSite(rows, fail_after=1), tmp_path, say=lambda _: None).run()
    path = tmp_path / "hr.job.jsonl"
    # Tiến trình bị giết lúc đang ghi dở một dòng.
    with path.open("a", encoding="utf-8") as file:
        file.write('{"id": 3, "na')
    Exporter(OldSite(rows), tmp_path, say=lambda _: None).run()
    assert written_ids(path) == [1, 2, 3, 4, 5]
    last = json.loads(path.read_text(encoding="utf-8").splitlines()[-1])
    assert (last["create_date"], last["create_uid"]) == ("2024-05-06 07:08:09", 40)
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["tables"]["hr.job"]["count"] == 5
    assert manifest["finished_at"]


@pytest.mark.usefixtures("one_table")
def test_trial_folder_is_not_reused_for_the_full_export(tmp_path: Path) -> None:
    Exporter(OldSite({}), tmp_path, limit=3, say=lambda _: None).run()
    with pytest.raises(LegacyError, match="khác kiểu"):
        Exporter(OldSite({}), tmp_path)


@pytest.mark.usefixtures("one_table")
def test_export_stops_when_rows_are_missing(tmp_path: Path) -> None:
    rows = {"hr.job": [{"id": 1, "name": "a"}, {"id": 2, "name": "b", "hidden": True}]}
    with pytest.raises(LegacyError, match="chỉ liệt kê 1"):
        Exporter(OldSite(rows), tmp_path, say=lambda _: None).run()


@pytest.mark.usefixtures("one_table")
def test_export_is_not_resumed_by_another_account(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = {"hr.job": [{"id": 1, "name": "a"}]}
    with pytest.raises(LegacyError):
        Exporter(OldSite(rows, fail_after=0), tmp_path, say=lambda _: None).run()
    monkeypatch.setattr(OldSite, "account", lambda self: 46)
    with pytest.raises(LegacyError, match="tài khoản khác"):
        Exporter(OldSite(rows), tmp_path, say=lambda _: None).run()


@pytest.mark.usefixtures("one_table")
def test_trial_reads_past_rows_the_account_cannot_see(tmp_path: Path) -> None:
    """Site cũ cắt trang trước rồi mới bỏ dòng không được xem: hỏi 2 dòng đầu có thể ra 0 dòng."""

    class PagesFirst(OldSite):
        def call(self, model: str, method: str, *args: Any) -> Any:
            visible = [row for row in self.rows.get(model, []) if row["id"] > 2]
            if method == "search_count":
                return len(visible)
            if method == "search" and args[2]:
                page = self.rows.get(model, [])[: args[2]]
                return [row["id"] for row in page if row in visible]
            if method == "search":
                return [row["id"] for row in visible]
            return super().call(model, method, *args)

    rows = {"hr.job": [{"id": pk, "name": "a"} for pk in range(1, 7)]}
    Exporter(PagesFirst(rows), tmp_path, limit=2, say=lambda _: None).run()
    assert written_ids(tmp_path / "hr.job.jsonl") == [3, 4]


def test_slow_and_large_reply_is_fetched_in_slices() -> None:
    reply = json.dumps({"result": "ă" * (SLICE * 2)}, ensure_ascii=False)

    asked: list[str] = []

    def run(script: str) -> str:
        if "call_kw" in script:
            raise LegacyError("agent-browser làm rơi hồi đáp")
        if "slice(" not in script and not asked:
            asked.append(script)
            return json.dumps(json.dumps({"pending": True}))
        if "slice(" not in script:
            return json.dumps(json.dumps({"size": len(reply)}))
        start, end = script.split("slice(")[1].split(")")[0].split(",")
        return json.dumps(json.dumps({"result": reply[int(start) : int(end)]}))

    assert LegacySite(run, pause=0).call("cmms.document", "read", [76]) == "ă" * (SLICE * 2)


def test_emoji_on_the_cut_survives() -> None:
    reply = json.dumps({"result": "a" * (SLICE - 13) + "😀"}, ensure_ascii=False)
    raw = reply.encode("utf-16-le")
    assert raw[SLICE * 2 - 2 : SLICE * 2 + 2].decode("utf-16-le") == "😀"

    def run(script: str) -> str:
        if "Text.slice(" not in script:
            return json.dumps(json.dumps({"size": len(raw) // 2}))
        start, end = script.split("Text.slice(")[1].split(")")[0].split(",")
        part = raw[int(start) * 2 : int(end) * 2].decode("utf-16-le", "surrogatepass")
        return json.dumps(json.dumps({"result": part}))

    assert LegacySite(run, pause=0).call("cmms.document", "read", [1]).endswith("a😀")


def test_empty_reply_is_asked_again() -> None:
    replies = ["", json.dumps(json.dumps({"result": 7}))]
    assert LegacySite(lambda _: replies.pop(0), pause=0).count("hr.job") == 7


def test_export_cannot_leave_its_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.argv", ["legacy_export", "--name", ".."])
    with pytest.raises(SystemExit):
        main()
