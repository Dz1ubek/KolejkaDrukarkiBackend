from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, create_password_reset_token, get_password_hash
from app.db.session import Base, get_db
from app.main import app
from app.models.user import User, UserRole


@pytest.fixture
def auth_test_setup():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()

    test_user = User(
        email="reset_me@test.com",
        username="reset_user",
        hashed_password=get_password_hash("OriginalPassword123!"),
        role=UserRole.USER.value,
        is_active=True,
    )
    db.add(test_user)
    db.commit()
    db.refresh(test_user)
    user_id = test_user.id
    db.close()

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    yield {
        "client": client,
        "user_id": user_id,
        "user_email": "reset_me@test.com",
        "original_password": "OriginalPassword123!",
    }

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def test_forgot_password_and_reset_flow(auth_test_setup):
    client = auth_test_setup["client"]
    email = auth_test_setup["user_email"]

    # 1. Request password reset
    forgot_res = client.post("/api/v1/auth/forgot-password", json={"email": email})
    assert forgot_res.status_code == 200
    data = forgot_res.json()
    assert "reset_token" in data
    token = data["reset_token"]
    assert token is not None

    # 2. Reset password using token
    new_password = "BrandNewPassword123!"
    reset_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": new_password},
    )
    assert reset_res.status_code == 200
    assert "successfully" in reset_res.json()["message"]

    # 3. Old password should fail
    old_login = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": auth_test_setup["original_password"]},
    )
    assert old_login.status_code == 401

    # 4. New password should succeed
    new_login = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": new_password},
    )
    assert new_login.status_code == 200
    assert "access_token" in new_login.json()


def test_forgot_password_nonexistent_email(auth_test_setup):
    client = auth_test_setup["client"]

    # Non-existent email returns 200 for security, with reset_token=None
    res = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})
    assert res.status_code == 200
    assert res.json()["reset_token"] is None


def test_reset_password_invalid_or_expired_token(auth_test_setup):
    client = auth_test_setup["client"]

    # Invalid token string
    res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": "invalid.jwt.token", "new_password": "NewPassword123!"},
    )
    assert res.status_code == 400
    assert "Invalid or expired" in res.json()["detail"]

    # Expired token
    expired_token = create_password_reset_token(
        email="reset_me@test.com",
        expires_delta=timedelta(seconds=-10),
    )
    res_expired = client.post(
        "/api/v1/auth/reset-password",
        json={"token": expired_token, "new_password": "NewPassword123!"},
    )
    assert res_expired.status_code == 400


def test_change_password_while_logged_in(auth_test_setup):
    client = auth_test_setup["client"]
    user_id = auth_test_setup["user_id"]
    token = create_access_token(subject=user_id)
    headers = {"Authorization": f"Bearer {token}"}

    # Wrong current password fails
    wrong_res = client.put(
        "/api/v1/users/me/password",
        headers=headers,
        json={"current_password": "WrongPassword123!", "new_password": "UpdatedPassword123!"},
    )
    assert wrong_res.status_code == 400
    assert "incorrect" in wrong_res.json()["detail"]

    # Correct current password succeeds
    correct_res = client.put(
        "/api/v1/users/me/password",
        headers=headers,
        json={
            "current_password": auth_test_setup["original_password"],
            "new_password": "UpdatedPassword123!",
        },
    )
    assert correct_res.status_code == 200

    # Unauthenticated change fails
    unauth_res = client.put(
        "/api/v1/users/me/password",
        json={"current_password": "foo", "new_password": "bar"},
    )
    assert unauth_res.status_code == 401


def test_forgot_password_hides_token_when_debug_is_false(auth_test_setup, monkeypatch):
    client = auth_test_setup["client"]
    email = auth_test_setup["user_email"]

    monkeypatch.setattr("app.core.config.settings.DEBUG", False)
    res = client.post("/api/v1/auth/forgot-password", json={"email": email})
    assert res.status_code == 200
    assert res.json()["reset_token"] is None
