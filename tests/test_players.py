import uuid
from fastapi import status
from fastapi.testclient import TestClient


def test_create_player(client: TestClient) -> None:
    """Tests successfully creating a player with valid data and a password."""
    response = client.post(
        "/players",
        json={"username": "gamer123", "email": "gamer123@example.com", "password": "password123"},
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert "id" in data
    assert data["username"] == "gamer123"
    assert data["email"] == "gamer123@example.com"
    assert "password" not in data  # Ensure plaintext password is never serialized in response
    assert "hashed_password" not in data
    assert "created_at" in data


def test_create_player_duplicate_username(client: TestClient) -> None:
    """Tests that creating a player with a duplicate username fails with 409."""
    client.post(
        "/players",
        json={"username": "gamer123", "email": "gamer123@example.com", "password": "password123"},
    )
    response = client.post(
        "/players",
        json={"username": "gamer123", "email": "different@example.com", "password": "password123"},
    )
    assert response.status_code == status.HTTP_409_CONFLICT
    assert "username" in response.json()["detail"].lower()


def test_create_player_duplicate_email(client: TestClient) -> None:
    """Tests that creating a player with a duplicate email fails with 409."""
    client.post(
        "/players",
        json={"username": "gamer123", "email": "gamer123@example.com", "password": "password123"},
    )
    response = client.post(
        "/players",
        json={"username": "different", "email": "gamer123@example.com", "password": "password123"},
    )
    assert response.status_code == status.HTTP_409_CONFLICT
    assert "email" in response.json()["detail"].lower()


def test_create_player_invalid_email(client: TestClient) -> None:
    """Tests that creating a player with an invalid email format fails with 422."""
    response = client.post(
        "/players",
        json={"username": "gamer123", "email": "not-an-email", "password": "password123"},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_get_player_by_id(client: TestClient) -> None:
    """Tests retrieving a player profile by its UUID."""
    create_res = client.post(
        "/players",
        json={"username": "gamer123", "email": "gamer123@example.com", "password": "password123"},
    )
    player_id = create_res.json()["id"]

    get_res = client.get(f"/players/{player_id}")
    assert get_res.status_code == status.HTTP_200_OK
    assert get_res.json()["username"] == "gamer123"


def test_get_player_not_found(client: TestClient) -> None:
    """Tests retrieving a non-existent player ID returns 404."""
    random_uuid = str(uuid.uuid4())
    response = client.get(f"/players/{random_uuid}")
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_list_players(client: TestClient) -> None:
    """Tests paginated retrieval of player profiles."""
    client.post("/players", json={"username": "player1", "email": "player1@example.com", "password": "password123"})
    client.post("/players", json={"username": "player2", "email": "player2@example.com", "password": "password123"})

    response = client.get("/players?skip=0&limit=10")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert len(data) == 2
    assert data[0]["username"] == "player1"
    assert data[1]["username"] == "player2"


def test_update_player_patch(client: TestClient, auth_headers) -> None:
    """Tests updating selective fields of a player profile using PATCH with auth."""
    # Obtain auth headers (automatically registers the user first)
    headers = auth_headers(username="gamer123", email="gamer123@example.com")
    
    # Retrieve user ID
    player_id = client.get("/players").json()[0]["id"]

    # Patch email and password
    response = client.patch(
        f"/players/{player_id}",
        json={"email": "newemail@example.com", "password": "new_secure_password"},
        headers=headers,
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["username"] == "gamer123"
    assert response.json()["email"] == "newemail@example.com"

    # Verify that the new credentials work for login
    login_res = client.post("/auth/login", data={"username": "gamer123", "password": "new_secure_password"})
    assert login_res.status_code == status.HTTP_200_OK
    assert "access_token" in login_res.json()


def test_update_player_conflict(client: TestClient, auth_headers) -> None:
    """Tests that patching a player to a duplicate username/email fails with 409."""
    # Register player 1
    client.post("/players", json={"username": "player1", "email": "player1@example.com", "password": "password123"})
    
    # Register player 2 and get auth headers
    headers = auth_headers(username="player2", email="player2@example.com")
    p2_id = client.get("/players?skip=1&limit=1").json()[0]["id"]

    # Try to rename p2 to player1's username
    response = client.patch(
        f"/players/{p2_id}",
        json={"username": "player1"},
        headers=headers,
    )
    assert response.status_code == status.HTTP_409_CONFLICT


def test_update_player_forbidden(client: TestClient, auth_headers) -> None:
    """Tests that editing someone else's profile returns 403 Forbidden."""
    # Register player 1
    p1_res = client.post(
        "/players",
        json={"username": "player1", "email": "player1@example.com", "password": "password123"},
    )
    p1_id = p1_res.json()["id"]

    # Register player 2 and authenticate
    headers = auth_headers(username="player2", email="player2@example.com")

    # Try to update player 1 using player 2's token
    response = client.patch(
        f"/players/{p1_id}",
        json={"username": "malicious_rename"},
        headers=headers,
    )
    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert "permission" in response.json()["detail"].lower()


def test_delete_player(client: TestClient, auth_headers) -> None:
    """Tests deleting a player profile with proper auth headers."""
    headers = auth_headers(username="gamer123", email="gamer123@example.com")
    player_id = client.get("/players").json()[0]["id"]

    # Delete
    delete_res = client.delete(f"/players/{player_id}", headers=headers)
    assert delete_res.status_code == status.HTTP_204_NO_CONTENT

    # Retrieve should now fail
    get_res = client.get(f"/players/{player_id}")
    assert get_res.status_code == status.HTTP_404_NOT_FOUND


def test_delete_player_forbidden(client: TestClient, auth_headers) -> None:
    """Tests that deleting someone else's profile returns 403 Forbidden."""
    # Register player 1
    p1_res = client.post(
        "/players",
        json={"username": "player1", "email": "player1@example.com", "password": "password123"},
    )
    p1_id = p1_res.json()["id"]

    # Register player 2 and authenticate
    headers = auth_headers(username="player2", email="player2@example.com")

    # Try to delete player 1 using player 2's token
    response = client.delete(f"/players/{p1_id}", headers=headers)
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_login_success(client: TestClient) -> None:
    """Tests successful authentication and token retrieval."""
    client.post(
        "/players",
        json={"username": "auth_test", "email": "auth@example.com", "password": "secure_password_123"},
    )

    # Login using email
    res_email = client.post("/auth/login", data={"username": "auth@example.com", "password": "secure_password_123"})
    assert res_email.status_code == status.HTTP_200_OK
    assert res_email.json()["token_type"] == "bearer"
    assert "access_token" in res_email.json()

    # Login using username
    res_username = client.post("/auth/login", data={"username": "auth_test", "password": "secure_password_123"})
    assert res_username.status_code == status.HTTP_200_OK
    assert res_username.json()["token_type"] == "bearer"
    assert "access_token" in res_username.json()


def test_login_invalid_password(client: TestClient) -> None:
    """Tests authentication failure due to incorrect password."""
    client.post(
        "/players",
        json={"username": "auth_test", "email": "auth@example.com", "password": "secure_password_123"},
    )
    response = client.post("/auth/login", data={"username": "auth_test", "password": "wrong_password"})
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "incorrect" in response.json()["detail"].lower()


def test_login_user_not_found(client: TestClient) -> None:
    """Tests authentication failure for non-existent users."""
    response = client.post("/auth/login", data={"username": "ghost_player", "password": "some_password"})
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
