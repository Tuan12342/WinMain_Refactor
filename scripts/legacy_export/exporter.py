"""Xuất từng bảng ra `*.jsonl`, đứt giữa chừng thì chạy lại là đi tiếp."""

from __future__ import annotations

import base64
import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .rpc import CONTEXT, LegacyError, LegacySite
from .tables import (
    BINARIES,
    CHECK_UNMAPPED,
    DOMAINS,
    OTHER_TABLES,
    SMALL_COLUMNS,
    TABLES,
    WHOLE_IN_TRIAL,
    WITHOUT_ORIGIN,
)

BATCH = 200


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Exporter:
    def __init__(
        self,
        site: LegacySite,
        folder: Path,
        limit: int | None = None,
        say: Callable[[str], None] = print,
    ) -> None:
        self.site, self.folder, self.limit, self.say = site, folder, limit, say
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / "manifest.json"
        self.manifest: dict[str, Any] = {"trial": limit is not None, "tables": {}, "files": {}}
        if self.path.exists():
            self.manifest = json.loads(self.path.read_text(encoding="utf-8"))
            if self.manifest["trial"] != (limit is not None):
                raise LegacyError("Thư mục này của lượt chạy khác kiểu. Chọn thư mục khác.")

    def save(self) -> None:
        text = json.dumps(self.manifest, ensure_ascii=False, indent=1)
        self.path.write_text(text, encoding="utf-8")

    def run(self) -> None:
        if "finished_at" in self.manifest:
            raise LegacyError("Thư mục này đã xuất xong. Chọn thư mục khác để xuất lại.")
        account = self.site.account()
        if self.manifest.setdefault("account", account) != account:
            raise LegacyError(
                "Đang đăng nhập bằng tài khoản khác lượt trước: hai người thấy khác nhau."
            )
        if "counts_before" not in self.manifest:
            self.manifest |= {"started_at": now(), "counts_before": self.counts()}
            self.save()
        for model in TABLES:
            self.export_table(model)
        for model, field in BINARIES:
            self.export_files(model, field)
        self.manifest["not_exported"] = self.not_exported()
        self.manifest |= {"counts_after": self.counts(), "finished_at": now()}
        self.save()

    def counts(self) -> dict[str, int]:
        return {model: self.site.count(model, DOMAINS.get(model)) for model in TABLES}

    def export_table(self, model: str) -> None:
        if model in self.manifest["tables"]:
            return
        fields = TABLES[model]
        if missing := set(fields[:-1]) - self.columns(model).keys():
            raise LegacyError(f"{model} không có cột {', '.join(sorted(missing))}.")
        path = self.folder / f"{model}.jsonl"
        ids = written_ids(path)
        limit = None if model in WHOLE_IN_TRIAL else self.limit
        domain = DOMAINS.get(model, [])
        # Lấy hết id một lần. Hỏi từng trang thì có bảng trả trang rỗng ở giữa, vì site cũ cắt trang
        # trước rồi mới bỏ các dòng tài khoản này không được xem.
        wanted = self.site.ids(model, domain)
        if len(wanted) != (count := self.site.count(model, domain)):
            raise LegacyError(
                f"{model}: site cũ báo {count} bản ghi nhưng chỉ liệt kê {len(wanted)}."
            )
        wanted = wanted[:limit]
        written = set(ids)
        waiting = [pk for pk in wanted if pk not in written]
        for start in range(0, len(waiting), BATCH):
            batch = waiting[start : start + BATCH]
            rows = self.site.read(model, batch, fields)
            if [row["id"] for row in rows] != batch:
                raise LegacyError(f"{model}: đọc thiếu bản ghi sau id {batch[0]}.")
            if model not in WITHOUT_ORIGIN:
                origins = self.site.origins(model, batch)
                rows = [row | origins[row["id"]] for row in rows]
            with path.open("a", encoding="utf-8", newline="\n") as file:
                file.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
            ids += batch
        path.touch()
        self.manifest["tables"][model] = {
            "count": len(ids),
            "min_id": min(ids, default=None),
            "max_id": max(ids, default=None),
            "exported_at": now(),
        }
        self.save()
        self.say(f"{model}: {len(ids)}")

    def export_files(self, model: str, field: str) -> None:
        """Mỗi lần một file: ảnh lớn đọc cả lô thì trình duyệt và site cũ đều nghẽn."""
        key = f"{model}.{field}"
        if key in self.manifest["files"]:
            return
        folder = self.folder / "files" / key
        folder.mkdir(parents=True, exist_ok=True)
        # `datas` là cột tính, không lọc được; bảng này chỉ có vài dòng.
        domain = [] if field == "datas" else [[field, "!=", False]]
        ids = self.site.ids(model, domain, self.limit or False)
        empty = []
        for pk in ids:
            path = folder / str(pk)
            if path.exists():
                continue
            content = self.site.read(model, [pk], [field])[0][field]
            if not content:
                empty.append(pk)
                continue
            partial = path.with_suffix(".part")
            partial.write_bytes(base64.b64decode(content))
            partial.replace(path)
        self.manifest["files"][key] = {"count": len(ids) - len(empty), "empty": empty}
        self.save()
        self.say(f"{key}: {len(ids) - len(empty)} file")

    def columns(self, model: str) -> dict[str, Any]:
        found: dict[str, Any] = self.site.call(model, "fields_get", False, CONTEXT)
        return found

    def not_exported(self) -> dict[str, int | str]:
        """Cột, bảng có dữ liệu mà không được xuất, kèm số bản ghi. Để người dùng quyết."""
        found: dict[str, int | str] = {}
        for model in CHECK_UNMAPPED:
            skipped = {*TABLES[model], *SMALL_COLUMNS, *(f for m, f in BINARIES if m == model)}
            for name, column in self.columns(model).items():
                if name in skipped or column.get("function") or column["type"] == "one2many":
                    continue
                empty = 0 if column["type"] in {"integer", "float"} else False
                domain = [[name, "!=", empty], [name, "!=", False]]
                self.count_into(found, f"{model}.{name}", model, domain)
        for model in OTHER_TABLES:
            self.count_into(found, model, model, [])
        return found

    def count_into(
        self, found: dict[str, int | str], key: str, model: str, domain: list[Any]
    ) -> None:
        try:
            count: int | str = self.site.count(model, domain)
        except LegacyError as error:
            count = str(error)
        if count:
            found[key] = count


def written_ids(path: Path) -> list[int]:
    """Id đã ghi. Dòng cuối bị cắt ngang khi đứt giữa chừng thì bỏ đi để đọc lại."""
    if not path.exists():
        return []
    data = path.read_bytes()
    whole = data[: data.rfind(b"\n") + 1]
    if whole != data:
        path.write_bytes(whole)
    return [int(json.loads(line)["id"]) for line in whole.splitlines()]
