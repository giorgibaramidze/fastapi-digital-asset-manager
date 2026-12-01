from httpx import AsyncClient

from app.managers.redis import RedisManager
from app.tasks.assets import bulk_delete_assets_task


async def _auth_headers(
    client: AsyncClient,
    test_redis: RedisManager,
    email: str,
    password: str = "StrongPass123!",
) -> dict[str, str]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )
    assert reg.status_code == 201

    otp = await test_redis._get_client().get(f"otp:code:{email}")
    assert otp is not None

    verify = await client.post(
        "/api/v1/auth/verify-email",
        json={"email": email, "code": otp},
    )
    assert verify.status_code == 200

    login = await client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def test_agency_crud_and_ownership(
    client: AsyncClient,
    test_redis: RedisManager,
) -> None:
    unauth = await client.get("/api/v1/agencies")
    assert unauth.status_code == 401

    bad_token = await client.get(
        "/api/v1/agencies",
        headers={"Authorization": "Bearer invalid.jwt.token"},
    )
    assert bad_token.status_code == 401
    assert bad_token.json()["error_code"] == "INVALID_ACCESS_TOKEN"

    headers_a = await _auth_headers(client, test_redis, "owner_a@example.com")
    headers_b = await _auth_headers(client, test_redis, "owner_b@example.com")

    created = await client.post(
        "/api/v1/agencies",
        json={"name": "Studio Alpha", "description": "Creative agency"},
        headers=headers_a,
    )
    assert created.status_code == 201
    agency_a_id = created.json()["id"]

    duplicate = await client.post(
        "/api/v1/agencies",
        json={"name": "Studio Alpha"},
        headers=headers_a,
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error_code"] == "AGENCY_ALREADY_EXISTS"

    # Different owners are allowed to use the same agency name
    other_owner_same_name = await client.post(
        "/api/v1/agencies",
        json={"name": "Studio Alpha"},
        headers=headers_b,
    )
    assert other_owner_same_name.status_code == 201

    listing = await client.get("/api/v1/agencies", headers=headers_a)
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    fetched = await client.get(f"/api/v1/agencies/{agency_a_id}", headers=headers_a)
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Studio Alpha"

    # Cross-user IDOR checks must return 404
    idor_get = await client.get(f"/api/v1/agencies/{agency_a_id}", headers=headers_b)
    assert idor_get.status_code == 404
    assert idor_get.json()["error_code"] == "AGENCY_NOT_FOUND"

    idor_del = await client.delete(f"/api/v1/agencies/{agency_a_id}", headers=headers_b)
    assert idor_del.status_code == 404

    deleted = await client.delete(f"/api/v1/agencies/{agency_a_id}", headers=headers_a)
    assert deleted.status_code == 204
    bulk_delete_assets_task.delay.assert_called_once_with(agency_id=agency_a_id)

    after_del = await client.get(f"/api/v1/agencies/{agency_a_id}", headers=headers_a)
    assert after_del.status_code == 404


async def test_project_crud_idor_and_cascade_delete(
    client: AsyncClient,
    test_redis: RedisManager,
) -> None:
    headers_a = await _auth_headers(client, test_redis, "proj_a@example.com")
    headers_b = await _auth_headers(client, test_redis, "proj_b@example.com")

    a1 = (
        await client.post("/api/v1/agencies", json={"name": "Agency 1"}, headers=headers_a)
    ).json()["id"]
    a2 = (
        await client.post("/api/v1/agencies", json={"name": "Agency 2"}, headers=headers_a)
    ).json()["id"]

    p1 = await client.post(
        f"/api/v1/agencies/{a1}/projects",
        json={"name": "Rebrand", "description": "2026 launch"},
        headers=headers_a,
    )
    assert p1.status_code == 201
    p1_id = p1.json()["id"]

    dup = await client.post(
        f"/api/v1/agencies/{a1}/projects",
        json={"name": "Rebrand"},
        headers=headers_a,
    )
    assert dup.status_code == 409
    assert dup.json()["error_code"] == "PROJECT_ALREADY_EXISTS"

    # Same project name under a different agency is allowed
    p2 = await client.post(
        f"/api/v1/agencies/{a2}/projects",
        json={"name": "Rebrand"},
        headers=headers_a,
    )
    assert p2.status_code == 201
    p2_id = p2.json()["id"]

    listed = await client.get(f"/api/v1/agencies/{a1}/projects", headers=headers_a)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [p1_id]

    fetched = await client.get(f"/api/v1/projects/{p1_id}", headers=headers_a)
    assert fetched.status_code == 200

    # Cross-user IDOR checks on agency-scoped and project-scoped routes
    assert (
        await client.post(
            f"/api/v1/agencies/{a1}/projects",
            json={"name": "Hijack"},
            headers=headers_b,
        )
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/agencies/{a1}/projects", headers=headers_b)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/projects/{p1_id}", headers=headers_b)
    ).status_code == 404
    assert (
        await client.delete(f"/api/v1/projects/{p1_id}", headers=headers_b)
    ).status_code == 404

    del_proj = await client.delete(f"/api/v1/projects/{p1_id}", headers=headers_a)
    assert del_proj.status_code == 204
    bulk_delete_assets_task.delay.assert_called_once_with(
        agency_id=a1,
        project_id=p1_id,
    )

    # Deleting Agency 2 must cascade-delete Project 2 in Postgres
    del_agency = await client.delete(f"/api/v1/agencies/{a2}", headers=headers_a)
    assert del_agency.status_code == 204
    assert (
        await client.get(f"/api/v1/projects/{p2_id}", headers=headers_a)
    ).status_code == 404