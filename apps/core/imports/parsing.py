from __future__ import annotations

import csv
import io
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from django import forms
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from .spec import ImportSpec, match_fields

MAX_BYTES = 1024 * 1024
MAX_ROWS = 1000
DATE_FORMATS = ["%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d"]
DATETIME_FORMATS = [f"{day} %H:%M" for day in DATE_FORMATS] + DATE_FORMATS
TRUE_WORDS = {"có", "1", "true", "x", "yes"}
FALSE_WORDS = {"không", "0", "false", "no"}


class FileProblem(Exception):
    """File không đọc được; thông báo hiện thẳng cho người dùng."""


@dataclass
class ImportRow:
    number: int
    """Số thứ tự dòng dữ liệu, dòng ngay dưới tiêu đề là 1."""
    values: list[str]
    errors: list[str] = field(default_factory=list)
    form: Any = None


@dataclass
class ImportTable:
    headers: list[str]
    rows: list[ImportRow]

    @property
    def error_count(self) -> int:
        return sum(1 for row in self.rows if row.errors)


def read_upload(upload: Any) -> str:
    # Xét dung lượng trước khi đọc, để file lớn không chiếm hết bộ nhớ.
    if upload.size > MAX_BYTES:
        raise FileProblem("File quá 1 MB. Tách thành nhiều file nhỏ hơn.")
    try:
        return str(upload.read().decode("utf-8-sig"))
    except UnicodeDecodeError as error:
        raise FileProblem("File không phải UTF-8. Trong Excel, lưu dạng “CSV UTF-8”.") from error


def read_table(spec: ImportSpec, text: str, user: Any) -> ImportTable:
    """Đọc và kiểm mọi dòng, chưa ghi gì."""
    lines = read_lines(text)
    if len(lines) < 2:
        raise FileProblem("File cần một dòng tiêu đề và ít nhất một dòng dữ liệu.")
    if len(lines) - 1 > MAX_ROWS:
        raise FileProblem(f"File có hơn {MAX_ROWS} dòng. Tách thành nhiều file nhỏ hơn.")
    headers = [header.strip() for header in lines[0]]
    names = match_headers(spec, headers)
    resolvers: dict[str, dict[str, set[Any]]] = {}
    blank = spec.form_class(user=user)
    rows = []
    for number, line in enumerate(lines[1:], start=1):
        values = [value.strip() for value in line]
        row = ImportRow(number, values + [""] * (len(headers) - len(values)))
        if len(values) > len(headers):
            row.errors.append("Dòng có nhiều ô hơn dòng tiêu đề.")
        else:
            check_row(blank, row, names, resolvers)
        rows.append(row)
    return ImportTable(headers, rows)


def read_lines(text: str) -> list[list[str]]:
    if "\0" in text:
        raise FileProblem("File chứa ký tự không hợp lệ, có thể không phải CSV.")
    header = text.partition("\n")[0]
    delimiter = max(",;\t", key=header.count)
    try:
        lines = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True))
    except csv.Error as error:
        raise FileProblem("Không đọc được file: dấu ngoặc kép không khớp.") from error
    return [line for line in lines if any(value.strip() for value in line)]


def match_headers(spec: ImportSpec, headers: list[str]) -> list[str]:
    columns = spec.columns()
    known = {label.casefold(): name for name, label in columns.items()}
    if unknown := [header for header in headers if header.casefold() not in known]:
        raise FileProblem(f"Không có cột: {', '.join(unknown)}.")
    names = [known[header.casefold()] for header in headers]
    if len(set(names)) < len(names):
        raise FileProblem("Có hai cột trùng tên.")
    if missing := [
        label for name, label in columns.items() if spec.requires(name) and name not in names
    ]:
        raise FileProblem(f"Thiếu cột bắt buộc: {', '.join(missing)}.")
    return names


def check_row(blank: Any, row: ImportRow, names: list[str], resolvers: Any) -> None:
    data: dict[str, Any] = {}
    for name, form_field in blank.fields.items():
        # Cột không có trong file, hoặc ô trống, thì dùng giá trị mặc định của form.
        initial = blank.get_initial_for_field(form_field, name)
        if initial is not None and initial is not False:
            data[name] = initial
    for name, text in zip(names, row.values, strict=True):
        if not text:
            continue
        form_field = blank.fields[name]
        try:
            data[name] = convert(form_field, text, resolvers.setdefault(name, {}))
        except ValidationError as error:
            row.errors += [f"{form_field.label}: {message}" for message in error.messages]
    form = type(blank)(data, user=blank.user)
    for form_field in form.fields.values():
        if isinstance(form_field, forms.DateTimeField):
            form_field.input_formats = DATETIME_FORMATS
        elif isinstance(form_field, forms.DateField):
            form_field.input_formats = DATE_FORMATS
    for name, errors in form.errors.items():
        label = "" if name == "__all__" else f"{form.fields[name].label}: "
        reported = any(message.startswith(label) for message in row.errors) if label else False
        if not reported:
            row.errors += [f"{label}{message}" for message in errors]
    row.form = form


def convert(form_field: Any, text: str, resolver: dict[str, set[Any]]) -> Any:
    """Đổi chữ trong ô thành giá trị mà ô nhập tương ứng gửi lên."""
    if isinstance(form_field, forms.BooleanField):
        word = text.casefold()
        if word not in TRUE_WORDS | FALSE_WORDS:
            raise ValidationError("ghi Có hoặc Không.")
        return "on" if word in TRUE_WORDS else ""
    if isinstance(form_field, forms.ModelChoiceField):
        return find_record(form_field, text, resolver)
    if isinstance(form_field, forms.ChoiceField):
        choices: Any = form_field.choices
        for value, label in choices:
            if text.casefold() in {str(value).casefold(), str(label).casefold()}:
                return value
        raise ValidationError(f"không có lựa chọn “{text}”.")
    return text


def find_record(form_field: Any, text: str, resolver: dict[str, set[Any]]) -> Any:
    names = match_fields(form_field)
    if not resolver:
        found: dict[str, set[Any]] = defaultdict(set)
        for pk, *values in form_field.queryset.order_by().values_list("pk", *names):
            for name, value in zip(names, values, strict=True):
                if value not in (None, ""):
                    found[f"{name}:{str(value).casefold()}"].add(pk)
        resolver.update(found or {"": set()})
    for name in names:
        matches = resolver.get(f"{name}:{text.casefold()}", set())
        if len(matches) > 1:
            raise ValidationError(f"có {len(matches)} mục tên hoặc mã “{text}”, không rõ mục nào.")
        if matches:
            return next(iter(matches))
    raise ValidationError(f"không tìm thấy “{text}”.")


def save_table(table: ImportTable, spec: ImportSpec) -> bool:
    """Ghi tất cả hoặc không ghi gì. Trả False và ghi lỗi vào dòng nếu có dòng không lưu được."""
    try:
        with transaction.atomic():
            spec.prepare([row.form for row in table.rows])
            for row in table.rows:
                save_row(row)
    except ValidationError:
        return False
    return True


def save_row(row: ImportRow) -> None:
    try:
        # Lúc xem trước chưa có dòng nào trong DB nên chưa thấy hai dòng của file trùng nhau.
        row.form.validate_unique()
        if row.form.errors:
            raise ValidationError([m for errors in row.form.errors.values() for m in errors])
        row.form.save()
    except ValidationError as error:
        row.errors += error.messages
        raise
    except IntegrityError as error:
        row.errors.append("Trùng với dòng khác hoặc với dữ liệu đã có.")
        raise ValidationError(row.errors) from error
