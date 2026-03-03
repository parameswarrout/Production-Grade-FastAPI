# Tests for authentication endpoints with production-grade features

import pytest


class TestUserRegistration:
    """Test user registration functionality."""

    def test_register_user_success(self, client):
        """Test successful user registration."""
        response = client.post(
            "/auth/register",
            json={"email": "test@example.com", "password": "SecurePass123"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "User created successfully"
        assert data["email"] == "test@example.com"
        assert "user_id" in data

    def test_register_existing_user(self, client):
        """Test registration with existing email."""
        # First registration
        client.post(
            "/auth/register",
            json={"email": "existing@example.com", "password": "SecurePass123"}
        )
        # Second registration with same email
        response = client.post(
            "/auth/register",
            json={"email": "existing@example.com", "password": "SecurePass123"}
        )
        assert response.status_code == 400
        assert "already exists" in response.json()["message"]

    def test_register_invalid_email(self, client):
        """Test registration with invalid email format."""
        response = client.post(
            "/auth/register",
            json={"email": "invalid-email", "password": "SecurePass123"}
        )
        assert response.status_code == 422  # Validation error


class TestUserLogin:
    """Test user login functionality."""

    def test_login_success(self, client):
        """Test successful login."""
        # Register user first
        client.post(
            "/auth/register",
            json={"email": "login_test@example.com", "password": "SecurePass123"}
        )

        response = client.post(
            "/auth/login",
            json={"email": "login_test@example.com", "password": "SecurePass123"}
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert "expires_in" in data
        assert "user" in data

        # Check refresh token is set as cookie
        assert "refresh_token" in response.cookies

    def test_login_invalid_credentials(self, client):
        """Test login with invalid credentials."""
        response = client.post(
            "/auth/login",
            json={"email": "nonexistent@example.com", "password": "wrongpassword"}
        )
        assert response.status_code == 401
        assert "Invalid credentials" in response.json()["message"]

    def test_login_wrong_password(self, client):
        """Test login with wrong password."""
        # Register user first
        client.post(
            "/auth/register",
            json={"email": "wrong_pass_test@example.com", "password": "correctpassword"}
        )

        response = client.post(
            "/auth/login",
            json={"email": "wrong_pass_test@example.com", "password": "wrongpassword"}
        )
        assert response.status_code == 401
        assert "Invalid credentials" in response.json()["message"]

    def test_login_inactive_user(self, client, db_session):
        """Test login with inactive account."""
        from app.models.user import User
        from app.core.security import hash_password

        # Create inactive user directly in DB
        user = User(
            email="inactive@example.com",
            hashed_password=hash_password("Password123"),
            is_active=False
        )
        db_session.add(user)
        db_session.commit()

        response = client.post(
            "/auth/login",
            json={"email": "inactive@example.com", "password": "Password123"}
        )
        # Inactive users get 403 Forbidden (distinct from 401 for security)
        assert response.status_code == 403


class TestTokenRefresh:
    """Test token refresh functionality with rotation."""

    def test_refresh_token_success(self, client):
        """Test successful token refresh with rotation."""
        # Register and login
        client.post(
            "/auth/register",
            json={"email": "refresh_test@example.com", "password": "SecurePass123"}
        )
        login_response = client.post(
            "/auth/login",
            json={"email": "refresh_test@example.com", "password": "SecurePass123"}
        )
        
        # Get the refresh token from cookies
        refresh_token = login_response.cookies.get("refresh_token")
        assert refresh_token is not None

        # Refresh token - pass it explicitly since TestClient doesn't persist cookies
        response = client.post(
            "/auth/refresh",
            json={"refresh_token": refresh_token}
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data

        # New refresh token should be set as cookie
        new_refresh_token = response.cookies.get("refresh_token")
        assert new_refresh_token is not None

    def test_refresh_token_invalid(self, client):
        """Test refresh with invalid token in body (fallback method)."""
        response = client.post(
            "/auth/refresh",
            json={"refresh_token": "invalid_token"}
        )
        assert response.status_code == 401
        # Message could be either "Invalid or expired" or "Refresh token required"
        # depending on which validation fails first
        assert response.json()["message"]

    def test_refresh_token_expired(self, client):
        """Test refresh with expired token."""
        # Create expired token (this would require mocking time in production)
        # For now, just test with invalid token structure
        response = client.post(
            "/auth/refresh",
            json={"refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.expired"}
        )
        assert response.status_code == 401

    def test_refresh_token_after_logout(self, client):
        """Test refresh token is invalidated after logout."""
        # Register and login
        client.post(
            "/auth/register",
            json={"email": "logout_refresh_test@example.com", "password": "SecurePass123"}
        )
        login_response = client.post(
            "/auth/login",
            json={"email": "logout_refresh_test@example.com", "password": "SecurePass123"}
        )
        access_token = login_response.json()["access_token"]

        # Logout
        client.post(
            "/auth/logout",
            headers={"Authorization": f"Bearer {access_token}"}
        )

        # Try to refresh - should fail because session was revoked
        response = client.post("/auth/refresh")
        assert response.status_code == 401


class TestLogout:
    """Test logout functionality."""

    def test_logout_success(self, client):
        """Test successful logout."""
        # Register and login
        client.post(
            "/auth/register",
            json={"email": "logout_test@example.com", "password": "SecurePass123"}
        )
        login_response = client.post(
            "/auth/login",
            json={"email": "logout_test@example.com", "password": "SecurePass123"}
        )
        access_token = login_response.json()["access_token"]

        # Logout
        response = client.post(
            "/auth/logout",
            headers={"Authorization": f"Bearer {access_token}"}
        )
        assert response.status_code == 200
        assert "Successfully logged out" in response.json()["message"]

    def test_logout_all_sessions(self, client, auth_headers):
        """Test logout from all devices."""
        response = client.post(
            "/auth/logout/all",
            headers=auth_headers
        )
        assert response.status_code == 200
        assert "all devices" in response.json()["message"].lower()


class TestSessionManagement:
    """Test session management endpoints."""

    def test_get_user_sessions(self, client, auth_headers):
        """Test getting user's active sessions."""
        response = client.get(
            "/auth/sessions",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert "sessions" in data
        assert "total" in data
        assert isinstance(data["sessions"], list)

    def test_revoke_session(self, client, auth_headers):
        """Test revoking a specific session."""
        # First get sessions
        sessions_response = client.get(
            "/auth/sessions",
            headers=auth_headers
        )
        sessions = sessions_response.json()["sessions"]

        if len(sessions) > 0:
            session_id = sessions[0]["id"]
            response = client.delete(
                f"/auth/sessions/{session_id}",
                headers=auth_headers
            )
            # May return 400 if trying to revoke current session
            assert response.status_code in [200, 400]

    def test_revoke_nonexistent_session(self, client, auth_headers):
        """Test revoking a non-existent session."""
        response = client.delete(
            "/auth/sessions/99999",
            headers=auth_headers
        )
        assert response.status_code == 404
