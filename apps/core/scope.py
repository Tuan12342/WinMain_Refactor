from __future__ import annotations

from enum import Enum


class Scope(Enum):
    """Mọi view phải khai báo dữ liệu của nó thuộc phạm vi nào.

    `tests/assets/test_url_scope.py` đỏ khi có view chưa khai báo.
    """

    SITE = "Lọc theo Site bằng visible_to; ngoài phạm vi trả 404"
    GLOBAL = "Dữ liệu chung, không gắn tài sản; chỉ cần quyền"
