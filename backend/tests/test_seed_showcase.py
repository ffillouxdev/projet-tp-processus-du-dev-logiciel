from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Match, Tournament
from app.seed_showcase import load_showcase_data


def test_load_showcase_data_creates_all_scenarios(db_session: Session) -> None:
    summary = load_showcase_data(db_session)
    db_session.commit()

    assert len(summary.tournaments) == 5

    # 1. Open BYE tournament with 5 participants
    bye_t = db_session.get(
        Tournament, summary.tournaments["Démo BYE — Tournoi Valorant (5 joueurs)"]
    )
    assert bye_t is not None
    assert bye_t.status == "open"
    assert len(bye_t.participants) == 5

    # 2. Full open tournament (2/2)
    full_t = db_session.get(Tournament, summary.tournaments["Duel Échecs — Complet (2/2)"])
    assert full_t is not None
    assert full_t.status == "open"
    assert full_t.max_participants == 2
    assert len(full_t.participants) == 2

    # 3. Ongoing tournament with a disputed final
    dispute_t = db_session.get(Tournament, summary.tournaments["Démo Litige — Coupe Rocket League"])
    assert dispute_t is not None
    assert dispute_t.status == "ongoing"
    dispute_matches = db_session.scalars(
        select(Match).where(Match.tournament_id == dispute_t.id)
    ).all()
    assert len(dispute_matches) == 3
    disputed = [m for m in dispute_matches if m.status == "disputed"]
    assert len(disputed) == 1
    assert disputed[0].round_name == "Finale"
    assert disputed[0].player1_reported_score_p1 == 3
    assert disputed[0].player2_reported_score_p1 == 1

    # 4. Ongoing tournament with awaiting_confirmation + pending matches
    live_t = db_session.get(Tournament, summary.tournaments["Démo Direct — Coupe EA FC"])
    assert live_t is not None
    assert live_t.status == "ongoing"
    live_matches = db_session.scalars(select(Match).where(Match.tournament_id == live_t.id)).all()
    assert len(live_matches) == 3
    assert any(m.status == "awaiting_confirmation" for m in live_matches)
    assert any(m.status == "pending" and m.round_number == 1 for m in live_matches)

    # 5. Finished archive tournament with winner and all matches completed
    archive_t = db_session.get(Tournament, summary.tournaments["Démo Archive — Master Smash Bros"])
    assert archive_t is not None
    assert archive_t.status == "finished"
    assert archive_t.winner_id is not None
    archive_matches = db_session.scalars(
        select(Match).where(Match.tournament_id == archive_t.id)
    ).all()
    assert len(archive_matches) == 3
    assert all(m.status == "completed" for m in archive_matches)


def test_load_showcase_data_is_idempotent(db_session: Session) -> None:
    first = load_showcase_data(db_session)
    db_session.commit()
    tournaments_after_first = db_session.scalar(select(func.count()).select_from(Tournament))
    matches_after_first = db_session.scalar(select(func.count()).select_from(Match))

    second = load_showcase_data(db_session)
    db_session.commit()
    tournaments_after_second = db_session.scalar(select(func.count()).select_from(Tournament))
    matches_after_second = db_session.scalar(select(func.count()).select_from(Match))

    assert first.tournaments == second.tournaments
    assert tournaments_after_first == tournaments_after_second
    assert matches_after_first == matches_after_second
