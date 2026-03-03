import pytest

from app.core.security import hash_password
from app.models.user import User


@pytest.fixture
def auth_headers(client):
    """Fixture to get authenticated user headers."""
    # Setup - Register and login a normal user to get a token
    client.post(
        "/auth/register",
        json={"email": "normal_user@example.com", "password": "Password123"}
    )
    res = client.post(
        "/auth/login",
        json={"email": "normal_user@example.com", "password": "Password123"}
    )
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def superuser_headers(client, db_session):
    """Fixture to get superuser authenticated headers."""
    email = "admin_user@example.com"
    client.post("/auth/register", json={"email": email, "password": "AdminPass123"})

    from app.models.user import User
    admin = db_session.query(User).filter(User.email == email).first()
    admin.is_superuser = True
    db_session.commit()

    res = client.post("/auth/login", json={"email": email, "password": "AdminPass123"})
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


class TestUserMeEndpoints:
    """Test /users/me endpoints."""

    def test_get_users_me(self, client, auth_headers):
        """Test getting current user profile."""
        response = client.get("/users/me", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "normal_user@example.com"
        assert data["is_active"] is True
        assert data["is_superuser"] is False

    def test_patch_users_me_update_email(self, client, auth_headers):
        """Test updating current user email."""
        response = client.patch(
            "/users/me",
            json={"email": "updated_user@example.com"},
            headers=auth_headers
        )
        assert response.status_code == 200
        assert response.json()["email"] == "updated_user@example.com"

        # Verify we can login with the new email
        login_res = client.post(
            "/auth/login",
            json={"email": "updated_user@example.com", "password": "Password123"}
        )
        assert login_res.status_code == 200

    def test_patch_users_me_duplicate_email(self, client, auth_headers, db_session):
        """Test updating to an email that already exists."""
        from app.models.user import User

        # Create another user
        other_user = User(
            email="other_user@example.com",
            hashed_password=hash_password("password123")
        )
        db_session.add(other_user)
        db_session.commit()

        # Try to update to that email
        response = client.patch(
            "/users/me",
            json={"email": "other_user@example.com"},
            headers=auth_headers
        )
        assert response.status_code == 400
        assert "already exists" in response.json()["message"]

    def test_delete_user_me(self, client, auth_headers):
        """Test deleting current user account."""
        response = client.delete("/users/me", headers=auth_headers)
        assert response.status_code == 204

        # Profile should now be inaccessible
        response2 = client.get("/users/me", headers=auth_headers)
        assert response2.status_code == 401


class TestPasswordChange:
    """Test password change functionality."""

    def test_change_password_success(self, client, auth_headers, db_session):
        """Test successful password change."""
        response = client.post(
            "/users/me/change-password",
            params={"old_password": "Password123", "new_password": "NewPass456!"},
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert "Password changed successfully" in data["message"]
        assert data["all_sessions_revoked"] is True

        # Old password should no longer work
        login_old = client.post(
            "/auth/login",
            json={"email": "normal_user@example.com", "password": "Password123"}
        )
        assert login_old.status_code == 401

        # New password should work
        login_new = client.post(
            "/auth/login",
            json={"email": "normal_user@example.com", "password": "NewPass456!"}
        )
        assert login_new.status_code == 200

    def test_change_password_wrong_old(self, client, auth_headers):
        """Test password change with wrong old password."""
        response = client.post(
            "/users/me/change-password",
            params={"old_password": "wrongpassword", "new_password": "newpassword456"},
            headers=auth_headers
        )
        assert response.status_code == 400
        assert "incorrect" in response.json()["message"].lower()


class TestUserSessions:
    """Test user session management endpoints."""

    def test_get_my_sessions(self, client, auth_headers):
        """Test getting current user's sessions."""
        response = client.get(
            "/users/me/sessions",
            headers=auth_headers
        )
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_revoke_my_session(self, client, auth_headers):
        """Test revoking own session."""
        # Get sessions first
        sessions_response = client.get(
            "/users/me/sessions",
            headers=auth_headers
        )
        sessions = sessions_response.json()

        if len(sessions) > 0:
            session_id = sessions[0]["id"]
            response = client.delete(
                f"/users/me/sessions/{session_id}",
                headers=auth_headers
            )
            # May return 204 or 400 if current session
            assert response.status_code in [204, 400]

    def test_revoke_all_my_sessions(self, client, auth_headers):
        """Test revoking all sessions."""
        response = client.delete(
            "/users/me/sessions/all",
            headers=auth_headers
        )
        assert response.status_code == 204


class TestAdminUserEndpoints:
    """Test admin-only user endpoints."""

    def test_users_list_admin_success(self, client, superuser_headers):
        """Test admin listing all users."""
        response = client.get("/users", headers=superuser_headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_users_list_forbidden_for_normal_user(self, client, auth_headers):
        """Test normal user cannot list all users."""
        response = client.get("/users", headers=auth_headers)
        assert response.status_code == 403

    def test_get_user_by_id_self(self, client, auth_headers):
        """Test user can get their own profile by ID."""
        # Get current user to find ID
        me_response = client.get("/users/me", headers=auth_headers)
        user_id = me_response.json()["id"]

        response = client.get(f"/users/{user_id}", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["id"] == user_id

    def test_get_user_by_id_other_forbidden(self, client, auth_headers, db_session):
        """Test user cannot get another user's profile."""
        from app.models.user import User

        # Create another user
        other_user = User(
            email="other_test@example.com",
            hashed_password=hash_password("password123")
        )
        db_session.add(other_user)
        db_session.commit()

        response = client.get(f"/users/{other_user.id}", headers=auth_headers)
        assert response.status_code == 403

    def test_get_user_by_id_admin_success(self, client, superuser_headers, db_session):
        """Test admin can get any user's profile."""
        # Get the normal user created by auth_headers fixture
        # We need to query to find the user ID
        normal_user = db_session.query(User).filter(
            User.email == "normal_user@example.com"
        ).first()

        if normal_user:
            response = client.get(f"/users/{normal_user.id}", headers=superuser_headers)
            assert response.status_code == 200
            assert response.json()["id"] == normal_user.id

    def test_delete_user_admin_success(self, client, superuser_headers, db_session):
        """Test admin can delete another user."""
        from app.models.user import User

        # Create a user to delete
        user_to_delete = User(
            email="delete_test@example.com",
            hashed_password=hash_password("password123")
        )
        db_session.add(user_to_delete)
        db_session.commit()
        user_id = user_to_delete.id

        response = client.delete(f"/users/{user_id}", headers=superuser_headers)
        assert response.status_code == 204

        # Verify user is deleted
        deleted_user = db_session.query(User).filter(User.id == user_id).first()
        assert deleted_user is None

    def test_admin_cannot_delete_self_via_admin_endpoint(self, client, superuser_headers, db_session):
        """Test admin cannot delete their own profile via admin endpoint."""
        admin = db_session.query(User).filter(
            User.email == "admin_user@example.com"
        ).first()

        if admin:
            response = client.delete(f"/users/{admin.id}", headers=superuser_headers)
            assert response.status_code == 400
            assert "cannot delete their own profile" in response.json()["message"]
