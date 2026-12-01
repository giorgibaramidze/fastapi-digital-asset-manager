from httpx import AsyncClient

from app.core.config import settings
from app.managers.redis import RedisManager
from app.tasks.email import send_verification_email_task


def _user_payload(
    email: str = "user@example.com",
    password: str = "StrongPass123!",
    confirm_password: str | None = None,
) -> dict[str, str]:
    return {
        "email": email,
        "password": password,
        "confirm_password": confirm_password or password,
        "first_name": "Test",
        "last_name": "User",
    }


async def test_full_auth_lifecycle(
    client: AsyncClient,
    test_redis: RedisManager,
) -> None:
    email = "user@example.com"
    password = "StrongPass123!"

    reg = await client.post(
        "/api/v1/auth/register", json=_user_payload(email, password)
    )
    assert reg.status_code == 201
    assert reg.json()["is_verified"] is False
    send_verification_email_task.delay.assert_called_once()

    unverified_login = await client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
    )
    assert unverified_login.status_code == 403
    assert unverified_login.json()["error_code"] == "EMAIL_NOT_VERIFIED"

    otp_code = await test_redis._get_client().get(f"otp:code:{email}")
    assert otp_code is not None

    verify = await client.post(
        "/api/v1/auth/verify-email",
        json={"email": email, "code": otp_code},
    )
    assert verify.status_code == 200

    login = await client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
    )
    assert login.status_code == 200
    tokens = login.json()

    refreshed = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refreshed.status_code == 200
    new_tokens = refreshed.json()

    # Old refresh token must be rejected after rotation
    reuse = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert reuse.status_code == 401
    assert reuse.json()["error_code"] == "REFRESH_TOKEN_REVOKED"

    logout = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert logout.status_code == 200

    after_logout = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert after_logout.status_code == 401
    assert after_logout.json()["error_code"] == "REFRESH_TOKEN_REVOKED"


async def test_register_validation_and_duplicate_email(client: AsyncClient) -> None:
    mismatch = await client.post(
        "/api/v1/auth/register",
        json=_user_payload(confirm_password="DifferentPassword123!"),
    )
    assert mismatch.status_code == 422
    assert mismatch.json()["error_code"] == "VALIDATION_ERROR"

    first = await client.post(
        "/api/v1/auth/register", json=_user_payload("dup@example.com")
    )
    assert first.status_code == 201

    duplicate = await client.post(
        "/api/v1/auth/register",
        json=_user_payload("  DUP@Example.com "),
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error_code"] == "EMAIL_ALREADY_REGISTERED"


async def test_login_invalid_credentials(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "nobody@example.com", "password": "WrongPassword123!"},
    )
    assert resp.status_code == 401
    assert resp.json()["error_code"] == "INVALID_CREDENTIALS"


async def test_otp_resend_cooldown_and_brute_force_lockout(
    client: AsyncClient,
    test_redis: RedisManager,
) -> None:
    email = "otp@example.com"
    await client.post("/api/v1/auth/register", json=_user_payload(email))

    cooldown_hit = await client.post(
        "/api/v1/auth/resend-verification",
        json={"email": email},
    )
    assert cooldown_hit.status_code == 429
    assert cooldown_hit.json()["error_code"] == "VERIFICATION_RESEND_COOLDOWN"

    await test_redis._get_client().delete(f"otp:cooldown:{email}")
    resent = await client.post(
        "/api/v1/auth/resend-verification",
        json={"email": email},
    )
    assert resent.status_code == 200

    real_code = await test_redis._get_client().get(f"otp:code:{email}")
    wrong_code = "999999" if real_code != "999999" else "000000"

    for _ in range(settings.OTP_MAX_ATTEMPTS):
        bad = await client.post(
            "/api/v1/auth/verify-email",
            json={"email": email, "code": wrong_code},
        )
        assert bad.status_code == 400
        assert bad.json()["error_code"] == "INVALID_VERIFICATION_CODE"

    # Real code must also fail now because max failed attempts deleted the OTP
    after_lockout = await client.post(
        "/api/v1/auth/verify-email",
        json={"email": email, "code": real_code},
    )
    assert after_lockout.status_code == 400

    # Unknown email returns 200 silently to prevent account enumeration
    unknown = await client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "ghost@example.com"},
    )
    assert unknown.status_code == 200
