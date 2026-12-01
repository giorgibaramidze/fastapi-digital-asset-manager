import io
import uuid

import pytest
from httpx import AsyncClient
from PIL import Image

from app.core.config import settings
from app.core.enums import AssetType
from app.managers.minio import MinIOManager
from app.managers.mongo import MongoManager
from app.managers.redis import RedisManager
from app.tasks.assets import delete_asset_task, upload_asset_task


def _png_bytes(width: int = 80, height: int = 60) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color="navy").save(buf, format="PNG")
    return buf.getvalue()


async def _setup_user_agency_project(
    client: AsyncClient,
    test_redis: RedisManager,
    email: str,
    agency_name: str,
    project_name: str,
) -> tuple[dict[str, str], str, str]:
    password = "StrongPass123!"
    await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "confirm_password": password},
    )
    otp = await test_redis._get_client().get(f"otp:code:{email}")
    await client.post("/api/v1/auth/verify-email", json={"email": email, "code": otp})
    login = await client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    agency = await client.post(
        "/api/v1/agencies", json={"name": agency_name}, headers=headers
    )
    agency_id = agency.json()["id"]

    project = await client.post(
        f"/api/v1/agencies/{agency_id}/projects",
        json={"name": project_name},
        headers=headers,
    )
    return headers, agency_id, project.json()["id"]


async def test_asset_upload_validation_and_limits(
    client: AsyncClient,
    test_redis: RedisManager,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers_a, _, project_id = await _setup_user_agency_project(
        client, test_redis, "up_a@example.com", "Agency Up", "Proj Up"
    )
    headers_b, _, _ = await _setup_user_agency_project(
        client, test_redis, "up_b@example.com", "Agency B", "Proj B"
    )

    ok = await client.post(
        f"/api/v1/projects/{project_id}/assets",
        data={"asset_type": "images"},
        files={"file": ("hero.png", _png_bytes(), "image/png")},
        headers=headers_a,
    )
    assert ok.status_code == 202
    body = ok.json()
    assert body["status"] == "processing"
    assert body["asset_id"] >= 1
    upload_asset_task.delay.assert_called_once()

    wrong_mime = await client.post(
        f"/api/v1/projects/{project_id}/assets",
        data={"asset_type": "images"},
        files={"file": ("notes.txt", b"hello", "text/plain")},
        headers=headers_a,
    )
    assert wrong_mime.status_code == 422
    assert wrong_mime.json()["error_code"] == "VALIDATION_ERROR"

    idor = await client.post(
        f"/api/v1/projects/{project_id}/assets",
        data={"asset_type": "images"},
        files={"file": ("hero.png", _png_bytes(), "image/png")},
        headers=headers_b,
    )
    assert idor.status_code == 404
    assert idor.json()["error_code"] == "PROJECT_NOT_FOUND"

    # Force 0-byte limit to test streaming chunk guard without allocating 50MB
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_MB", 0)
    too_large = await client.post(
        f"/api/v1/projects/{project_id}/assets",
        data={"asset_type": "images"},
        files={"file": ("huge.png", _png_bytes(), "image/png")},
        headers=headers_a,
    )
    assert too_large.status_code == 413
    assert too_large.json()["error_code"] == "ASSET_FILE_TOO_LARGE"


async def test_asset_list_download_and_delete(
    client: AsyncClient,
    test_redis: RedisManager,
    test_mongo: MongoManager,
    test_minio: MinIOManager,
) -> None:
    headers_a, agency_id, project_id = await _setup_user_agency_project(
        client, test_redis, "dl_a@example.com", "Agency DL", "Proj DL"
    )
    headers_b, _, _ = await _setup_user_agency_project(
        client, test_redis, "dl_b@example.com", "Agency Other", "Proj Other"
    )
    other_project = await client.post(
        f"/api/v1/agencies/{agency_id}/projects",
        json={"name": "Second Project"},
        headers=headers_a,
    )
    other_project_id = other_project.json()["id"]

    asset_id = 101
    prefix = f"{agency_id}/{project_id}/{asset_id}"

    try:
        formats = test_minio.insert(
            AssetType.IMAGES, prefix, _png_bytes(), "image/png"
        )
        test_mongo.insert(
            AssetType.IMAGES,
            {
                "asset_id": asset_id,
                "agency_id": agency_id,
                "project_id": project_id,
                "filename": "banner.png",
                "content_type": "image/png",
                "formats": formats,
            },
        )
        # Logo with metadata only (no MinIO object) to test format/storage error paths
        test_mongo.insert(
            AssetType.LOGOS,
            {
                "asset_id": 102,
                "agency_id": agency_id,
                "project_id": project_id,
                "filename": "logo.png",
                "content_type": "image/png",
                "formats": ["base"],
            },
        )

        by_proj = await client.get(
            f"/api/v1/projects/{project_id}/assets", headers=headers_a
        )
        assert by_proj.status_code == 200
        assert len(by_proj.json()) == 2

        by_proj_filtered = await client.get(
            f"/api/v1/projects/{project_id}/assets?asset_type=images",
            headers=headers_a,
        )
        assert by_proj_filtered.status_code == 200
        assert [a["asset_id"] for a in by_proj_filtered.json()] == [asset_id]

        by_agency = await client.get(
            f"/api/v1/agencies/{agency_id}/assets?asset_type=images",
            headers=headers_a,
        )
        assert by_agency.status_code == 200
        assert len(by_agency.json()) == 1
        assert (
            await client.get(
                f"/api/v1/agencies/{agency_id}/assets", headers=headers_b
            )
        ).status_code == 404

        dl = await client.get(
            f"/api/v1/projects/{project_id}/assets/images/{asset_id}/download?format=square",
            headers=headers_a,
        )
        assert dl.status_code == 200
        assert f"{prefix}/square" in dl.json()["download_url"]

        bad_fmt = await client.get(
            f"/api/v1/projects/{project_id}/assets/logos/102/download?format=vertical",
            headers=headers_a,
        )
        assert bad_fmt.status_code == 404
        assert bad_fmt.json()["error_code"] == "ASSET_FORMAT_NOT_AVAILABLE"

        missing_blob = await client.get(
            f"/api/v1/projects/{project_id}/assets/logos/102/download?format=base",
            headers=headers_a,
        )
        assert missing_blob.status_code == 404
        assert missing_blob.json()["error_code"] == "ASSET_NOT_FOUND"

        # Asset belongs to project_id, so querying it under other_project_id must fail
        wrong_proj = await client.get(
            f"/api/v1/projects/{other_project_id}/assets/images/{asset_id}/download",
            headers=headers_a,
        )
        assert wrong_proj.status_code == 404

        not_found_del = await client.delete(
            f"/api/v1/projects/{project_id}/assets/images/{uuid.uuid4().int % 100000}",
            headers=headers_a,
        )
        assert not_found_del.status_code == 404

        deleted = await client.delete(
            f"/api/v1/projects/{project_id}/assets/images/{asset_id}",
            headers=headers_a,
        )
        assert deleted.status_code == 202
        assert deleted.json()["status"] == "deleting"
        delete_asset_task.delay.assert_called_once_with(
            asset_type="images",
            asset_id=asset_id,
            agency_id=agency_id,
            project_id=project_id,
        )
    finally:
        test_minio.delete(AssetType.IMAGES, prefix)