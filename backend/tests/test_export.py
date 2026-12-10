import csv
import io
import json
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Association, Tournament, TournamentParticipant, User
from app.seed import DEMO_PASSWORD, load_demo_data
from app.services.export import CSV_BOM, CSV_COLUMNS


def _login_headers(client: TestClient, username: str) -> dict[str, str]:
    response = client.post(
        "/auth/login",
        json={"identifier": username, "password": DEMO_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['tokens']['access_token']}"}


def _user(db: Session, username: str) -> User:
    return db.scalars(select(User).where(User.username == username)).one()


def _tournament_by_name(db: Session, name: str) -> Tournament:
    return db.scalars(select(Tournament).where(Tournament.name == name)).one()


def _play_finished_tournament(
    client: TestClient, db: Session
) -> tuple[Tournament, list[dict[str, Any]]]:
    """Create a 4-player chess tournament and let the admin validate every match."""
    headers = _login_headers(client, "admin")
    chess_club = db.scalars(
        select(Association).where(Association.name == "Avignon Chess Club")
    ).one()
    tournament = Tournament(
        name="Coupe d'hiver", game="Échecs", association_id=chess_club.id, status="open"
    )
    db.add(tournament)
    db.flush()
    for username in ("alice", "chloe", "david", "emma"):
        db.add(TournamentParticipant(tournament_id=tournament.id, user_id=_user(db, username).id))
    db.commit()

    started = client.post(f"/tournaments/{tournament.id}/start", headers=headers)
    assert started.status_code == 200, started.text
    bracket = started.json()["bracket"]
    for round_number in (1, 2):
        for match in (m for m in bracket if m["round_number"] == round_number):
            res = client.patch(
                f"/tournaments/{tournament.id}/matches/{match['id']}/score",
                json={"score_player1": 3, "score_player2": 1},
                headers=headers,
            )
            assert res.status_code == 200, res.text
    return tournament, bracket


def test_organizer_exports_finished_tournament_as_json(
    client: TestClient, db_session: Session
) -> None:
    load_demo_data(db_session)
    tournament, _ = _play_finished_tournament(client, db_session)
    headers = _login_headers(client, "alice")  # organizer of the chess club

    res = client.get(f"/tournaments/{tournament.id}/export", headers=headers)
    assert res.status_code == 200, res.text
    assert res.headers["content-type"].startswith("application/json")
    assert res.headers["content-disposition"] == (
        f'attachment; filename="tournoi-{tournament.id}-coupe-d-hiver.json"'
    )

    data = json.loads(res.content)
    assert data["exported_at"]
    meta = data["tournament"]
    assert meta["name"] == "Coupe d'hiver"
    assert meta["game"] == "Échecs"
    assert meta["association"] == "Avignon Chess Club"
    assert meta["status"] == "finished"
    assert meta["winner"]["username"]
    assert {p["username"] for p in data["participants"]} == {"alice", "chloe", "david", "emma"}

    matches = data["matches"]
    assert len(matches) == 3
    assert [(m["round_number"], m["match_order"]) for m in matches] == sorted(
        (m["round_number"], m["match_order"]) for m in matches
    )
    for match in matches:
        assert match["player1"]["username"] and match["player2"]["username"]
        assert (match["score_player1"], match["score_player2"]) == (3, 1)
        assert match["winner"]["id"] == match["player1"]["id"]
        assert match["status"] == "completed"
    final = matches[-1]
    assert final["winner"]["id"] == meta["winner"]["id"]


def test_admin_exports_finished_tournament_as_csv(client: TestClient, db_session: Session) -> None:
    load_demo_data(db_session)
    tournament, _ = _play_finished_tournament(client, db_session)
    headers = _login_headers(client, "admin")

    res = client.get(
        f"/tournaments/{tournament.id}/export", params={"format": "csv"}, headers=headers
    )
    assert res.status_code == 200, res.text
    assert res.headers["content-type"].startswith("text/csv")
    assert res.headers["content-disposition"].endswith('.csv"')

    text = res.content.decode("utf-8")
    assert text.startswith(CSV_BOM)
    rows = list(csv.DictReader(io.StringIO(text.removeprefix(CSV_BOM))))
    assert list(rows[0].keys()) == list(CSV_COLUMNS)
    assert len(rows) == 3
    winner = json.loads(
        client.get(f"/tournaments/{tournament.id}/export", headers=headers).content
    )["tournament"]["winner"]
    winner_name = winner["full_name"] or winner["username"]
    for row in rows:
        assert row["tournament_name"] == "Coupe d'hiver"
        assert row["game"] == "Échecs"
        assert row["tournament_winner"] == winner_name
        assert (row["score_player1"], row["score_player2"]) == ("3", "1")
        assert row["match_winner"] == row["player1"]
    assert rows[-1]["round_number"] == "2"
    assert rows[-1]["match_winner"] == winner_name


def test_csv_export_keeps_metadata_when_no_match_was_played(
    client: TestClient, db_session: Session
) -> None:
    load_demo_data(db_session)
    blitz = _tournament_by_name(db_session, "Blitz d'automne")  # finished, no bracket

    res = client.get(
        f"/tournaments/{blitz.id}/export",
        params={"format": "csv"},
        headers=_login_headers(client, "alice"),
    )
    assert res.status_code == 200, res.text
    rows = list(csv.DictReader(io.StringIO(res.content.decode("utf-8").removeprefix(CSV_BOM))))
    assert len(rows) == 1
    assert rows[0]["tournament_name"] == "Blitz d'automne"
    assert rows[0]["player1"] == ""


def test_export_rejects_missing_unfinished_or_unauthorized_requests(
    client: TestClient, db_session: Session
) -> None:
    load_demo_data(db_session)
    alice = _login_headers(client, "alice")
    blitz = _tournament_by_name(db_session, "Blitz d'automne")
    ongoing = _tournament_by_name(db_session, "Open rapide d'Avignon")
    draft = _tournament_by_name(db_session, "Championnat interne")
    open_tournament = _tournament_by_name(db_session, "Coupe Rocket League 2v2")

    # The tournament must exist and be finished
    assert client.get("/tournaments/999999/export", headers=alice).status_code == 404
    for tournament in (ongoing, draft):
        res = client.get(f"/tournaments/{tournament.id}/export", headers=alice)
        assert res.status_code == 409
        assert res.json()["detail"] == "Only finished tournaments can be exported"
    bob = _login_headers(client, "bob")
    assert client.get(f"/tournaments/{open_tournament.id}/export", headers=bob).status_code == 409

    # Only organizers of the association and platform administrators may export
    assert client.get(f"/tournaments/{blitz.id}/export").status_code == 401
    chloe = _login_headers(client, "chloe")  # plain member of the chess club
    assert client.get(f"/tournaments/{blitz.id}/export", headers=chloe).status_code == 403
    assert client.get(f"/tournaments/{blitz.id}/export", headers=bob).status_code == 403

    # Unknown formats are rejected
    res = client.get(f"/tournaments/{blitz.id}/export", params={"format": "xml"}, headers=alice)
    assert res.status_code == 422
