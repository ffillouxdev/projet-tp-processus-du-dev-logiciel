from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_register_success(client: TestClient) -> None:
    response = client.post(
        "/auth/register",
        json={
            "email": "user@example.com",
            "username": "gamer123",
            "password": "Password123!",
            "full_name": "Pro Gamer",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert "user" in data
    assert "tokens" in data
    assert data["user"]["email"] == "user@example.com"
    assert data["user"]["username"] == "gamer123"
    assert data["user"]["full_name"] == "Pro Gamer"
    assert data["user"]["is_active"] is True
    assert "hashed_password" not in data["user"]
    assert "access_token" in data["tokens"]
    assert "refresh_token" in data["tokens"]
    assert data["tokens"]["token_type"] == "bearer"


def test_register_duplicate_email(client: TestClient) -> None:
    payload = {
        "email": "duplicate@example.com",
        "username": "userone",
        "password": "Password123!",
    }
    first_res = client.post("/auth/register", json=payload)
    assert first_res.status_code == 201

    payload2 = {
        "email": "duplicate@example.com",
        "username": "usertwo",
        "password": "Password123!",
    }
    second_res = client.post("/auth/register", json=payload2)
    assert second_res.status_code == 409
    assert "email already exists" in second_res.json()["detail"].lower()


def test_register_duplicate_username(client: TestClient) -> None:
    payload = {
        "email": "user1@example.com",
        "username": "samenick",
        "password": "Password123!",
    }
    first_res = client.post("/auth/register", json=payload)
    assert first_res.status_code == 201

    payload2 = {
        "email": "user2@example.com",
        "username": "samenick",
        "password": "Password123!",
    }
    second_res = client.post("/auth/register", json=payload2)
    assert second_res.status_code == 409
    assert "username already exists" in second_res.json()["detail"].lower()


def test_register_password_validation(client: TestClient) -> None:
    # Too short
    res_short = client.post(
        "/auth/register",
        json={"email": "val@example.com", "username": "validname", "password": "123"},
    )
    assert res_short.status_code == 422

    # No numbers
    res_no_num = client.post(
        "/auth/register",
        json={"email": "val2@example.com", "username": "validname2", "password": "onlylettershere"},
    )
    assert res_no_num.status_code == 422

    # No letters
    res_no_alpha = client.post(
        "/auth/register",
        json={"email": "val3@example.com", "username": "validname3", "password": "1234567890"},
    )
    assert res_no_alpha.status_code == 422


def test_register_invalid_username_format(client: TestClient) -> None:
    res = client.post(
        "/auth/register",
        json={"email": "val@example.com", "username": "bad user name!", "password": "Password123!"},
    )
    assert res.status_code == 422


def test_login_with_email_success(client: TestClient) -> None:
    client.post(
        "/auth/register",
        json={"email": "login@example.com", "username": "loginuser", "password": "Password123!"},
    )

    response = client.post(
        "/auth/login",
        json={"identifier": "login@example.com", "password": "Password123!"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["user"]["email"] == "login@example.com"
    assert "access_token" in data["tokens"]
    assert "refresh_token" in data["tokens"]


def test_login_with_username_success(client: TestClient) -> None:
    client.post(
        "/auth/register",
        json={"email": "login2@example.com", "username": "player99", "password": "Password123!"},
    )

    response = client.post(
        "/auth/login",
        json={"identifier": "player99", "password": "Password123!"},
    )
    assert response.status_code == 200
    assert response.json()["user"]["username"] == "player99"


def test_login_invalid_password(client: TestClient) -> None:
    client.post(
        "/auth/register",
        json={"email": "login3@example.com", "username": "player100", "password": "Password123!"},
    )

    response = client.post(
        "/auth/login",
        json={"identifier": "player100", "password": "WrongPassword123!"},
    )
    assert response.status_code == 401
    assert "incorrect" in response.json()["detail"].lower()


def test_login_nonexistent_user(client: TestClient) -> None:
    response = client.post(
        "/auth/login",
        json={"identifier": "nonexistent@example.com", "password": "Password123!"},
    )
    assert response.status_code == 401


def test_login_oauth2_form_token(client: TestClient) -> None:
    client.post(
        "/auth/register",
        json={"email": "oauth@example.com", "username": "oauthuser", "password": "Password123!"},
    )

    response = client.post(
        "/auth/token",
        data={"username": "oauthuser", "password": "Password123!"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


def test_get_current_user_profile(client: TestClient) -> None:
    reg = client.post(
        "/auth/register",
        json={"email": "me@example.com", "username": "meuser", "password": "Password123!"},
    )
    token = reg.json()["tokens"]["access_token"]

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["email"] == "me@example.com"
    assert response.json()["username"] == "meuser"


def test_get_current_user_unauthorized(client: TestClient) -> None:
    # No auth header
    res_no_auth = client.get("/auth/me")
    assert res_no_auth.status_code == 401

    # Invalid token string
    res_bad_token = client.get("/auth/me", headers={"Authorization": "Bearer invalidtokenstr"})
    assert res_bad_token.status_code == 401


def test_get_current_user_rejects_refresh_token(client: TestClient) -> None:
    reg = client.post(
        "/auth/register",
        json={"email": "rf@example.com", "username": "rfuser", "password": "Password123!"},
    )
    refresh_token = reg.json()["tokens"]["refresh_token"]

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {refresh_token}"},
    )
    assert response.status_code == 401
    assert "access token required" in response.json()["detail"].lower()


def test_patch_profile(client: TestClient) -> None:
    reg = client.post(
        "/auth/register",
        json={"email": "patch@example.com", "username": "patchuser", "password": "Password123!"},
    )
    token = reg.json()["tokens"]["access_token"]

    update_res = client.patch(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"full_name": "Updated Name", "username": "newusername"},
    )
    assert update_res.status_code == 200
    data = update_res.json()
    assert data["full_name"] == "Updated Name"
    assert data["username"] == "newusername"


def test_change_password_flow(client: TestClient) -> None:
    reg = client.post(
        "/auth/register",
        json={
            "email": "chpass@example.com",
            "username": "chpassuser",
            "password": "OldPassword123!",
        },
    )
    token = reg.json()["tokens"]["access_token"]

    # Attempt with wrong current password
    fail_res = client.post(
        "/auth/change-password",
        headers={"Authorization": f"Bearer {token}"},
        json={"current_password": "WrongOldPassword123!", "new_password": "NewPassword123!"},
    )
    assert fail_res.status_code == 400

    # Successful change
    ok_res = client.post(
        "/auth/change-password",
        headers={"Authorization": f"Bearer {token}"},
        json={"current_password": "OldPassword123!", "new_password": "NewPassword123!"},
    )
    assert ok_res.status_code == 200

    # Old password no longer works
    login_old = client.post(
        "/auth/login",
        json={"identifier": "chpassuser", "password": "OldPassword123!"},
    )
    assert login_old.status_code == 401

    # New password works
    login_new = client.post(
        "/auth/login",
        json={"identifier": "chpassuser", "password": "NewPassword123!"},
    )
    assert login_new.status_code == 200


def test_get_user_full_profile_stats_and_history(
    client: TestClient,
    db_session: Session,
) -> None:
    from sqlalchemy import select

    from app.models.association import Association
    from app.models.participant import TournamentParticipant
    from app.models.tournament import Tournament
    from app.models.user import User
    from app.seed import load_demo_data

    load_demo_data(db_session)

    # Alice is organizer of Avignon Chess Club
    alice = db_session.scalar(select(User).where(User.username == "alice"))
    bob = db_session.scalar(select(User).where(User.username == "bob"))
    chess_club = db_session.scalar(
        select(Association).where(Association.name == "Avignon Chess Club")
    )
    assert alice is not None and bob is not None and chess_club is not None

    alice_login = client.post(
        "/auth/login",
        json={"identifier": "alice", "password": "Demo1234!"},
    )
    assert alice_login.status_code == 200
    alice_token = alice_login.json()["tokens"]["access_token"]
    alice_headers = {"Authorization": f"Bearer {alice_token}"}

    # Create an open tournament, register alice and bob, start it, and finish it with alice winning
    tournament = Tournament(
        name="Tournoi Profil Stats",
        association_id=chess_club.id,
        status="open",
    )
    db_session.add(tournament)
    db_session.flush()
    db_session.add(TournamentParticipant(tournament_id=tournament.id, user_id=alice.id))
    db_session.add(TournamentParticipant(tournament_id=tournament.id, user_id=bob.id))
    db_session.commit()

    start_res = client.post(f"/tournaments/{tournament.id}/start", headers=alice_headers)
    assert start_res.status_code == 200
    match_id = start_res.json()["bracket"][0]["id"]
    p1_id = start_res.json()["bracket"][0]["players"][0]["id"]

    # Score the match so alice wins
    s1, s2 = (3, 1) if p1_id == alice.id else (1, 3)
    bob_login = client.post("/auth/login", json={"identifier": "bob", "password": "Demo1234!"})
    bob_headers = {"Authorization": f"Bearer {bob_login.json()['tokens']['access_token']}"}

    client.patch(
        f"/tournaments/{tournament.id}/matches/{match_id}/score",
        json={"score_player1": s1, "score_player2": s2},
        headers=alice_headers,
    )
    client.patch(
        f"/tournaments/{tournament.id}/matches/{match_id}/score",
        json={"score_player1": s1, "score_player2": s2},
        headers=bob_headers,
    )

    profile_res = client.get("/auth/me/profile", headers=alice_headers)
    assert profile_res.status_code == 200
    data = profile_res.json()

    assert data["user"]["username"] == "alice"
    assert data["stats"]["matches_played"] == 1
    assert data["stats"]["wins"] == 1
    assert data["stats"]["win_rate"] == 100.0
    assert data["stats"]["tournaments_won"] == 1

    participated_ids = {t["id"] for t in data["participated_tournaments"]}
    organized_ids = {t["id"] for t in data["organized_tournaments"]}
    assert tournament.id in participated_ids
    assert tournament.id in organized_ids
