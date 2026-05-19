import uuid
import time
from fastapi import status
from fastapi.testclient import TestClient


def test_submit_score(client: TestClient, auth_headers) -> None:
    """Tests successfully submitting a score for a valid authenticated player."""
    headers = auth_headers(username="pro_gamer", email="pro@example.com")
    player_id = client.get("/players").json()[0]["id"]

    # Submit score with proper authorization
    s_res = client.post(
        "/scores",
        json={"player_id": player_id, "game_id": "tetris", "score_value": 1500.5},
        headers=headers,
    )
    assert s_res.status_code == status.HTTP_201_CREATED
    data = s_res.json()
    assert "id" in data
    assert data["player_id"] == player_id
    assert data["game_id"] == "tetris"
    assert data["score_value"] == 1500.5
    assert "submitted_at" in data


def test_submit_score_for_another_player(client: TestClient, auth_headers) -> None:
    """Tests that submitting a score for another player ID (even non-existent) fails with 403."""
    headers = auth_headers(username="pro_gamer", email="pro@example.com")
    random_uuid = str(uuid.uuid4())

    response = client.post(
        "/scores",
        json={"player_id": random_uuid, "game_id": "tetris", "score_value": 1500.0},
        headers=headers,
    )
    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert "permission" in response.json()["detail"].lower()


def test_submit_score_unauthenticated(client: TestClient) -> None:
    """Tests that submitting a score without credentials fails with 401."""
    random_uuid = str(uuid.uuid4())
    response = client.post(
        "/scores",
        json={"player_id": random_uuid, "game_id": "tetris", "score_value": 1500.0},
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_submit_score_invalid_value(client: TestClient, auth_headers) -> None:
    """Tests that submitting a negative score value fails validation with 422."""
    headers = auth_headers(username="pro_gamer", email="pro@example.com")
    player_id = client.get("/players").json()[0]["id"]

    # Negative score should fail validation
    response = client.post(
        "/scores",
        json={"player_id": player_id, "game_id": "tetris", "score_value": -10.0},
        headers=headers,
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_get_player_scores(client: TestClient, auth_headers) -> None:
    """Tests retrieving a player's full score history (public endpoint)."""
    headers = auth_headers(username="pro_gamer", email="pro@example.com")
    player_id = client.get("/players").json()[0]["id"]

    # Submit multiple scores (requires auth)
    client.post("/scores", json={"player_id": player_id, "game_id": "tetris", "score_value": 100.0}, headers=headers)
    client.post("/scores", json={"player_id": player_id, "game_id": "pacman", "score_value": 200.0}, headers=headers)

    # Retrieve (public)
    response = client.get(f"/scores/player/{player_id}")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert len(data) == 2
    assert {s["game_id"] for s in data} == {"tetris", "pacman"}


def test_get_player_scores_not_found(client: TestClient) -> None:
    """Tests retrieving scores for a non-existent player returns 404."""
    random_uuid = str(uuid.uuid4())
    response = client.get(f"/scores/player/{random_uuid}")
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_get_leaderboard_ordering_and_tiebreaker(client: TestClient, auth_headers) -> None:
    """
    Tests leaderboard ranking order:
    1. Highest score first (descending).
    2. Earliest submission first (tiebreaker).
    """
    # Create and authenticate three players
    h1 = auth_headers(username="player1", email="player1@example.com")
    p1 = client.get("/players?skip=0&limit=1").json()[0]["id"]

    h2 = auth_headers(username="player2", email="player2@example.com")
    p2 = client.get("/players?skip=1&limit=1").json()[0]["id"]

    h3 = auth_headers(username="player3", email="player3@example.com")
    p3 = client.get("/players?skip=2&limit=1").json()[0]["id"]

    # p1 submits score of 500
    client.post("/scores", json={"player_id": p1, "game_id": "pong", "score_value": 500.0}, headers=h1)
    time.sleep(0.01)  # small delay to guarantee sequence
    
    # p2 submits score of 1000 (highest)
    client.post("/scores", json={"player_id": p2, "game_id": "pong", "score_value": 1000.0}, headers=h2)
    time.sleep(0.01)
    
    # p3 submits score of 500 (tie with p1, but submitted later)
    client.post("/scores", json={"player_id": p3, "game_id": "pong", "score_value": 500.0}, headers=h3)

    # Fetch leaderboard (public)
    response = client.get("/scores/leaderboard?game_id=pong&limit=5")
    assert response.status_code == status.HTTP_200_OK
    entries = response.json()["entries"]

    assert len(entries) == 3
    # Rank 1: player2 (1000.0)
    assert entries[0]["rank"] == 1
    assert entries[0]["username"] == "player2"
    assert entries[0]["score_value"] == 1000.0

    # Rank 2: player1 (500.0) - first to achieve it
    assert entries[1]["rank"] == 2
    assert entries[1]["username"] == "player1"
    assert entries[1]["score_value"] == 500.0

    # Rank 3: player3 (500.0) - tied but later submission
    assert entries[2]["rank"] == 3
    assert entries[2]["username"] == "player3"
    assert entries[2]["score_value"] == 500.0


def test_delete_player_cascades_scores(client: TestClient, auth_headers) -> None:
    """Tests that deleting a player deletes their score history and removes them from the leaderboard."""
    headers = auth_headers(username="pro_gamer", email="pro@example.com")
    player_id = client.get("/players").json()[0]["id"]

    # Submit score
    client.post("/scores", json={"player_id": player_id, "game_id": "pacman", "score_value": 1000.0}, headers=headers)

    # Leaderboard has 1 entry
    lead_before = client.get("/scores/leaderboard?game_id=pacman").json()["entries"]
    assert len(lead_before) == 1

    # Delete player (authenticated)
    client.delete(f"/players/{player_id}", headers=headers)

    # Leaderboard should now be empty
    lead_after = client.get("/scores/leaderboard?game_id=pacman").json()["entries"]
    assert len(lead_after) == 0

    # Querying player score history should return 404 because player doesn't exist
    scores_res = client.get(f"/scores/player/{player_id}")
    assert scores_res.status_code == status.HTTP_404_NOT_FOUND


def test_get_player_rank_success(client: TestClient, auth_headers) -> None:
    """Tests successfully calculating a player's rank dynamically."""
    # Create 3 players and get their tokens
    h1 = auth_headers(username="alice", email="alice@example.com")
    p1 = client.get("/players?skip=0&limit=1").json()[0]["id"]

    h2 = auth_headers(username="bob", email="bob@example.com")
    p2 = client.get("/players?skip=1&limit=1").json()[0]["id"]

    h3 = auth_headers(username="charlie", email="charlie@example.com")
    p3 = client.get("/players?skip=2&limit=1").json()[0]["id"]

    # Submit scores (requires auth)
    client.post("/scores", json={"player_id": p1, "game_id": "doom", "score_value": 200.0}, headers=h1)
    time.sleep(0.01)
    client.post("/scores", json={"player_id": p2, "game_id": "doom", "score_value": 500.0}, headers=h2)  # 1st
    time.sleep(0.01)
    client.post("/scores", json={"player_id": p3, "game_id": "doom", "score_value": 200.0}, headers=h3)  # 3rd (tied but later)

    # Bob should be Rank 1 (public rank check)
    res_bob = client.get(f"/scores/player/{p2}/game/doom/rank")
    assert res_bob.status_code == status.HTTP_200_OK
    assert res_bob.json()["rank"] == 1

    # Alice should be Rank 2
    res_alice = client.get(f"/scores/player/{p1}/game/doom/rank")
    assert res_alice.status_code == status.HTTP_200_OK
    assert res_alice.json()["rank"] == 2

    # Charlie should be Rank 3
    res_charlie = client.get(f"/scores/player/{p3}/game/doom/rank")
    assert res_charlie.status_code == status.HTTP_200_OK
    assert res_charlie.json()["rank"] == 3


def test_get_player_rank_no_scores(client: TestClient) -> None:
    """Tests that querying rank for a player with no scores in the game returns 404."""
    p_res = client.post(
        "/players",
        json={"username": "no_scores", "email": "noscores@example.com", "password": "password123"},
    )
    p1 = p_res.json()["id"]

    response = client.get(f"/scores/player/{p1}/game/doom/rank")
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "no scores registered" in response.json()["detail"].lower()


def test_get_player_rank_player_not_found(client: TestClient) -> None:
    """Tests that querying rank for a non-existent player returns 404."""
    random_uuid = str(uuid.uuid4())
    response = client.get(f"/scores/player/{random_uuid}/game/doom/rank")
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "player with id" in response.json()["detail"].lower()
