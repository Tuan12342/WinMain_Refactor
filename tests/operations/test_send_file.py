from __future__ import annotations

from typing import Any

import pytest
from django.core.files.base import ContentFile
from django.test import Client

from apps.core.models import Attachment
from tests.scoping import TwoSites, make_two_sites, root_of


@pytest.fixture
def sites(db: None) -> TwoSites:
    return make_two_sites()


def attach(sites: TwoSites) -> Attachment:
    return Attachment.objects.create(
        target=root_of(sites.site_a),
        file=ContentFile(b"noi dung", name="x.pdf"),
        name='Biên bản "số 1".pdf',
        size=8,
        uploaded_by=sites.user_a,
    )


def test_nginx_sends_the_file_after_permission_check(
    client: Client, sites: TwoSites, settings: Any
) -> None:
    settings.X_ACCEL_PREFIX = "/protected-media/"
    attachment = attach(sites)
    client.force_login(sites.user_a)
    response = client.get(f"/attachments/{attachment.pk}/")
    assert response["X-Accel-Redirect"] == f"/protected-media/{attachment.file.name}"
    assert response["Content-Disposition"].startswith("attachment;")
    assert response["Content-Type"] == "application/octet-stream"
    assert response.content == b""


def test_other_site_gets_no_redirect(client: Client, sites: TwoSites, settings: Any) -> None:
    settings.X_ACCEL_PREFIX = "/protected-media/"
    attachment = attach(sites)
    client.force_login(sites.user_b)
    response = client.get(f"/attachments/{attachment.pk}/")
    assert response.status_code == 404
    assert "X-Accel-Redirect" not in response


@pytest.mark.parametrize("prefix", ["", "/protected-media/"])
def test_file_lost_from_disk_is_404(
    client: Client, sites: TwoSites, settings: Any, prefix: str
) -> None:
    settings.X_ACCEL_PREFIX = prefix
    attachment = attach(sites)
    attachment.file.storage.delete(str(attachment.file.name))
    client.force_login(sites.user_a)
    assert client.get(f"/attachments/{attachment.pk}/").status_code == 404
