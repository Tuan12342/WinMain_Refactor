from __future__ import annotations

import logging
import sys

import pytest
from django.db import IntegrityError, transaction

from apps.accounts.models import User
from apps.operations.logs import RequestIdFilter, SafeFormatter, current_request_id
from tests.factories import UserFactory


def test_log_line_carries_request_id() -> None:
    current_request_id.set("f" * 32)
    record = logging.LogRecord("app", logging.INFO, __file__, 1, "xin chào", None, None)
    RequestIdFilter().filter(record)
    assert SafeFormatter("[%(request_id)s] %(message)s").format(record) == f"[{'f' * 32}] xin chào"


def test_rejected_row_is_not_copied_into_log(user: User) -> None:
    """PostgreSQL chép nguyên giá trị bị từ chối vào thông báo lỗi."""
    private_text = "ten-rieng\nhai dòng"
    UserFactory.create(username=private_text)
    try:
        with transaction.atomic():
            UserFactory.build(username=private_text).save()
    except IntegrityError:
        text = SafeFormatter().formatException(sys.exc_info())
    else:
        pytest.fail("phải trùng tên đăng nhập")
    assert "DETAIL: (đã ẩn)" in text
    assert "ten-rieng" not in text
    assert "hai dòng" not in text
    assert "IntegrityError" in text
