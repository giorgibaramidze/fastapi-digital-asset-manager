import base64
import os
from unittest.mock import MagicMock

os.environ.setdefault("SECRET_KEY", "test_secret_key_at_least_32_chars_long")

import pytest

from app.core.enums import AssetType
from app.managers.email import email_manager
from app.managers.minio import minio_manager
from app.managers.mongo import mongo_manager
from app.tasks.assets import (
    bulk_delete_assets_task,
    delete_asset_task,
    upload_asset_task,
)
from app.tasks.email import send_verification_email_task


def test_upload_asset_task_stores_in_minio_then_mongo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw = b"fake-image-bytes"
    b64 = base64.b64encode(raw).decode("ascii")

    mock_minio = MagicMock(return_value=["base", "square"])
    mock_mongo = MagicMock(side_effect=lambda asset_type, document: document)
    monkeypatch.setattr(minio_manager, "insert", mock_minio)
    monkeypatch.setattr(mongo_manager, "insert", mock_mongo)

    result = upload_asset_task(
        asset_type="images",
        asset_id=7,
        agency_id="agency-1",
        project_id="project-1",
        filename="banner.png",
        content_type="image/png",
        file_b64=b64,
    )

    mock_minio.assert_called_once_with(
        asset_type=AssetType.IMAGES,
        object_prefix="agency-1/project-1/7",
        data=raw,
        content_type="image/png",
    )
    assert result["asset_id"] == 7
    assert result["formats"] == ["base", "square"]


def test_delete_asset_task_deletes_mongo_and_minio(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(mongo_manager, "delete", MagicMock(return_value=True))
    monkeypatch.setattr(minio_manager, "delete", MagicMock(return_value=5))

    result = delete_asset_task(
        asset_type="images",
        asset_id=7,
        agency_id="agency-1",
        project_id="project-1",
    )

    assert result == {
        "asset_id": 7,
        "mongo_deleted": True,
        "minio_objects_deleted": 5,
    }


def test_bulk_delete_assets_task_handles_project_and_agency_scopes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_mongo_del = MagicMock(return_value=2)
    mock_minio_del = MagicMock(return_value=3)
    monkeypatch.setattr(mongo_manager, "delete_many", mock_mongo_del)
    monkeypatch.setattr(minio_manager, "delete", mock_minio_del)

    # 4 asset types * 2 docs = 8, 4 asset types * 3 objects = 12
    project_res = bulk_delete_assets_task(agency_id="ag-1", project_id="pr-1")
    assert project_res == {"mongo_docs_deleted": 8, "minio_objects_deleted": 12}

    agency_res = bulk_delete_assets_task(agency_id="ag-1")
    assert agency_res == {"mongo_docs_deleted": 8, "minio_objects_deleted": 12}


def test_send_verification_email_task_calls_email_manager(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_send = MagicMock()
    monkeypatch.setattr(email_manager, "send_verification_otp", mock_send)

    send_verification_email_task(to_email="user@example.com", code="482910")

    mock_send.assert_called_once()
    assert mock_send.call_args.kwargs["to_email"] == "user@example.com"
    assert mock_send.call_args.kwargs["code"] == "482910"