from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Association, Membership, Role, User
from app.security import create_access_token, get_password_hash


def _setup_users_and_assoc(db: Session, count: int = 5) -> tuple[Association, User, list[User]]:
    org_role = Role(name="organizer", description="Organizer")
    db.add(org_role)
    assoc = Association(name="Double Elim Club")
    db.add(assoc)
    org = User(
        username="de_org",
        email="de_org@example.com",
        hashed_password=get_password_hash("Password123!"),
        is_active=True,
    )
    db.add(org)
    db.flush()
    db.add(Membership(user_id=org.id, association_id=assoc.id, role_id=org_role.id))

    players: list[User] = []
    for i in range(1, count + 1):
        u = User(
            username=f"de_p{i}",
            email=f"de_p{i}@example.com",
            hashed_password=get_password_hash("Password123!"),
            is_active=True,
        )
        db.add(u)
        players.append(u)
    db.commit()
    return assoc, org, players


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(user.id)
    return {"Authorization": f"Bearer {token}"}


def test_double_elimination_4_players_full_flow(client: TestClient, db_session: Session) -> None:
    assoc, org, players = _setup_users_and_assoc(db_session, count=4)
    org_headers = _auth_header(org)

    create_resp = client.post(
        "/tournaments",
        headers=org_headers,
        json={
            "name": "Double Elim 4P",
            "association_id": assoc.id,
            "format": "double_elimination",
            "status": "open",
        },
    )
    assert create_resp.status_code == 201
    t = create_resp.json()
    assert t["format"] == "double_elimination"
    t_id = t["id"]

    for p in players:
        r = client.post(f"/tournaments/{t_id}/participants", headers=_auth_header(p))
        assert r.status_code == 201

    start_resp = client.post(f"/tournaments/{t_id}/start", headers=org_headers)
    assert start_resp.status_code == 200
    bracket = start_resp.json()["bracket"]

    # 4 players -> 3 winners (2 semis + WB final), 2 losers (LB R1 + LB final), 1 grand final = 6
    winners_m = [m for m in bracket if m["bracket_type"] == "winners"]
    losers_m = [m for m in bracket if m["bracket_type"] == "losers"]
    gf_m = [m for m in bracket if m["bracket_type"] == "grand_final"]
    assert len(winners_m) == 3
    assert len(losers_m) == 2
    assert len(gf_m) == 1

    # Play WB Round 1 (2 semis): both losers must drop into LB Round 1
    wb_r1 = [m for m in winners_m if m["round_number"] == 1]
    assert len(wb_r1) == 2
    expected_losers: set[int] = set()
    for m in wb_r1:
        expected_losers.add(m["players"][1]["id"])
        res = client.patch(
            f"/tournaments/{t_id}/matches/{m['id']}/score",
            headers=org_headers,
            json={"score_player1": 3, "score_player2": 1},
        )
        assert res.status_code == 200

    # Verify both losers are now in LB Round 1
    bracket = client.get(f"/tournaments/{t_id}/bracket").json()
    lb_r1 = [m for m in bracket if m["bracket_type"] == "losers" and m["round_number"] == 1][0]
    lb_r1_player_ids = {lb_r1["players"][0]["id"], lb_r1["players"][1]["id"]}
    assert lb_r1_player_ids == expected_losers

    # Play WB Final -> winner to Grand Final, loser to LB Final
    wb_final = [m for m in bracket if m["bracket_type"] == "winners" and m["round_number"] == 2][0]
    wb_winner_id = wb_final["players"][0]["id"]
    wb_loser_id = wb_final["players"][1]["id"]
    res = client.patch(
        f"/tournaments/{t_id}/matches/{wb_final['id']}/score",
        headers=org_headers,
        json={"score_player1": 3, "score_player2": 0},
    )
    assert res.status_code == 200
    assert res.json()["tournament_status"] == "ongoing"

    # Play LB Round 1 -> winner advances to LB Final against wb_loser_id
    lb_r1_winner_id = lb_r1["players"][0]["id"]
    res = client.patch(
        f"/tournaments/{t_id}/matches/{lb_r1['id']}/score",
        headers=org_headers,
        json={"score_player1": 2, "score_player2": 1},
    )
    assert res.status_code == 200

    bracket = client.get(f"/tournaments/{t_id}/bracket").json()
    lb_final = [m for m in bracket if m["bracket_type"] == "losers" and m["round_number"] == 2][0]
    assert {lb_final["players"][0]["id"], lb_final["players"][1]["id"]} == {
        lb_r1_winner_id,
        wb_loser_id,
    }

    # Play LB Final -> winner advances to Grand Final
    lb_champion_id = lb_final["players"][1]["id"]
    res = client.patch(
        f"/tournaments/{t_id}/matches/{lb_final['id']}/score",
        headers=org_headers,
        json={"score_player1": 1, "score_player2": 3},
    )
    assert res.status_code == 200
    assert res.json()["tournament_status"] == "ongoing"

    # Play Grand Final -> tournament finishes and crowns winner!
    bracket = client.get(f"/tournaments/{t_id}/bracket").json()
    gf = [m for m in bracket if m["bracket_type"] == "grand_final"][0]
    assert {gf["players"][0]["id"], gf["players"][1]["id"]} == {wb_winner_id, lb_champion_id}

    res = client.patch(
        f"/tournaments/{t_id}/matches/{gf['id']}/score",
        headers=org_headers,
        json={"score_player1": 2, "score_player2": 3},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["tournament_status"] == "finished"
    assert body["tournament_winner_id"] == gf["players"][1]["id"]


def test_double_elimination_5_players_with_byes_completes_cleanly(
    client: TestClient, db_session: Session
) -> None:
    assoc, org, players = _setup_users_and_assoc(db_session, count=5)
    org_headers = _auth_header(org)

    create_resp = client.post(
        "/tournaments",
        headers=org_headers,
        json={
            "name": "Double Elim 5P BYEs",
            "association_id": assoc.id,
            "format": "double_elimination",
            "status": "open",
        },
    )
    assert create_resp.status_code == 201
    t_id = create_resp.json()["id"]

    for p in players:
        assert (
            client.post(f"/tournaments/{t_id}/participants", headers=_auth_header(p)).status_code
            == 201
        )

    assert client.post(f"/tournaments/{t_id}/start", headers=org_headers).status_code == 200

    # Iteratively play every ready pending match until tournament finishes (must never deadlock!)
    for _ in range(20):
        t_detail = client.get(f"/tournaments/{t_id}").json()
        if t_detail["status"] == "finished":
            break
        bracket = client.get(f"/tournaments/{t_id}/bracket").json()
        ready = [
            m
            for m in bracket
            if m["status"] == "pending"
            and m["players"][0]["id"] is not None
            and m["players"][1]["id"] is not None
        ]
        assert ready, f"Bracket deadlocked with no ready matches: {bracket}"
        m = ready[0]
        res = client.patch(
            f"/tournaments/{t_id}/matches/{m['id']}/score",
            headers=org_headers,
            json={"score_player1": 3, "score_player2": 1},
        )
        assert res.status_code == 200

    final_t = client.get(f"/tournaments/{t_id}").json()
    assert final_t["status"] == "finished"
    assert final_t["winner_id"] is not None
