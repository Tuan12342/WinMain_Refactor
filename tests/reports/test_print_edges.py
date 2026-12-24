"""Bản in M1 nhiều trang, và việc nạp thư viện in không được đổi cách kiểm ảnh tải lên."""

from __future__ import annotations

import re
from io import BytesIO
from pathlib import Path

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from PIL import Image
from pypdf import PdfReader

from apps.assets.images import clean_image
from apps.catalogs.models import Task
from apps.reports import pdf
from apps.workorders.models import WorkOrderTask
from tests.workorders.conftest import Plant

from .helpers import pdf_text


@pytest.mark.fr("SC-004")
def test_long_m1_repeats_header_and_counts_pages(client: Client, plant: Plant) -> None:
    order = plant.orders[0]
    task = Task.objects.create(name="Bôi trơn ổ đỡ")
    WorkOrderTask.objects.bulk_create(
        WorkOrderTask(work_order=order, task=task, description=f"Bước {number}")
        for number in range(80)
    )
    client.force_login(plant.manager)
    response = client.get(f"/reports/work-orders/{order.pk}/m1/")
    total = len(PdfReader(BytesIO(response.content)).pages)
    assert total > 1
    text = pdf_text(response)
    assert text.count("PHIẾU THỰC HIỆN BẢO TRÌ") == total
    assert re.findall(r"Tổng số trang in: (\d+)", text) == [str(total)] * total
    assert f"Trang {total}/{total}" in text
    assert "Bước 79" in text


def test_loading_print_library_keeps_truncated_images_refused() -> None:
    """Ảnh tải lên bị cụt phải bị từ chối kể cả khi tiến trình đã nạp thư viện in."""
    output = BytesIO()
    Image.new("RGB", (800, 400), "red").save(output, "JPEG")
    half = output.getvalue()[: len(output.getvalue()) // 2]
    with pytest.raises(ValidationError):
        clean_image(SimpleUploadedFile("anh.jpg", half))


def test_missing_print_file_is_an_error_not_a_broken_sheet(
    client: Client, plant: Plant, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(pdf, "STATIC_FOLDER", tmp_path)
    client.force_login(plant.manager)
    with pytest.raises(RuntimeError, match="Bản in thiếu"):
        client.get(f"/reports/work-orders/{plant.orders[0].pk}/m1/")
