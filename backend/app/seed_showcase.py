"""Load the extended showcase dataset covering every platform feature (demo environment only).

Usage (from backend/):
    uv run python -m app.seed_showcase    # or: make db-showcase

Builds on top of ``app.seed.load_demo_data`` and creates/resets deterministic showcase
tournaments covering every user story (drafts, BYEs, full tournament, awaiting confirmation,
active dispute, and finished archive with winner and complete bracket).
"""

import argparse
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import Association, Match, Tournament, TournamentParticipant, User
from app.seed import DEMO_PASSWORD, check_environment, load_demo_data


@dataclass(frozen=True)
class ShowcaseSummary:
    tournaments: dict[str, int]


def _upsert_showcase_tournament(
    db: Session,
    *,
    association: Association,
    name: str,
    game: str,
    description: str,
    status: str,
    max_participants: int | None,
    start_date: datetime,
    end_date: datetime,
    participants: list[User],
    winner: User | None = None,
) -> Tournament:
    tournament = db.scalar(
        select(Tournament).where(
            Tournament.association_id == association.id,
            Tournament.name == name,
        )
    )
    if tournament is None:
        tournament = Tournament(name=name, association=association)
        db.add(tournament)

    tournament.game = game
    tournament.description = description
    tournament.status = status
    tournament.max_participants = max_participants
    tournament.start_date = start_date
    tournament.end_date = end_date
    tournament.winner_id = winner.id if winner is not None else None
    db.flush()

    # Reset matches & participants for this showcase tournament so re-runs are deterministic.
    db.execute(delete(Match).where(Match.tournament_id == tournament.id))
    db.execute(
        delete(TournamentParticipant).where(TournamentParticipant.tournament_id == tournament.id)
    )
    db.flush()

    for user in participants:
        db.add(TournamentParticipant(tournament_id=tournament.id, user_id=user.id))
    db.flush()

    return tournament


def _create_four_player_bracket(
    db: Session,
    tournament: Tournament,
    *,
    semi1_p1: User,
    semi1_p2: User,
    semi2_p1: User,
    semi2_p2: User,
) -> tuple[Match, Match, Match]:
    """Create a deterministic 4-player (2-round) bracket and return (semi1, semi2, final)."""
    final = Match(
        tournament_id=tournament.id,
        round_number=2,
        round_name="Finale",
        match_order=0,
        status="pending",
    )
    db.add(final)
    db.flush()

    semi1 = Match(
        tournament_id=tournament.id,
        round_number=1,
        round_name="Demi-finales",
        match_order=0,
        player1_id=semi1_p1.id,
        player2_id=semi1_p2.id,
        status="pending",
        next_match_id=final.id,
    )
    semi2 = Match(
        tournament_id=tournament.id,
        round_number=1,
        round_name="Demi-finales",
        match_order=1,
        player1_id=semi2_p1.id,
        player2_id=semi2_p2.id,
        status="pending",
        next_match_id=final.id,
    )
    db.add_all([semi1, semi2])
    db.flush()
    return semi1, semi2, final


def load_showcase_data(db: Session) -> ShowcaseSummary:
    """Load base demo data plus deterministic showcase tournaments for every user story."""
    load_demo_data(db)

    users = {u.username: u for u in db.scalars(select(User)).all()}
    associations = {a.name: a for a in db.scalars(select(Association)).all()}

    chess = associations["Avignon Chess Club"]
    esport = associations["Vaucluse eSport"]

    alice = users["alice"]
    bob = users["bob"]
    chloe = users["chloe"]
    david = users["david"]
    emma = users["emma"]

    today = datetime.now(UTC).replace(hour=14, minute=0, second=0, microsecond=0)
    created_ids: dict[str, int] = {}

    # 1. Open tournament with 5 players (non-power of 2) -> showcase BYEs (US-101, US-102, US-401)
    t_bye = _upsert_showcase_tournament(
        db,
        association=esport,
        name="Démo BYE — Tournoi Valorant (5 joueurs)",
        game="Valorant",
        description=(
            "5 inscrits (non-puissance de 2) : prêt à être lancé pour démontrer "
            "la génération automatique des BYEs au tour 2 (US-401)."
        ),
        status="open",
        max_participants=8,
        start_date=today + timedelta(days=2),
        end_date=today + timedelta(days=4),
        participants=[alice, bob, chloe, david, emma],
    )
    created_ids[t_bye.name] = t_bye.id

    # 2. Full open tournament (2/2) -> showcase error toast "Ce tournoi est complet" (US-303)
    t_full = _upsert_showcase_tournament(
        db,
        association=chess,
        name="Duel Échecs — Complet (2/2)",
        game="Échecs",
        description=(
            "Tournoi complet (2/2 places) pour tester le message d'erreur toast "
            "lors d'une tentative d'inscription (US-303)."
        ),
        status="open",
        max_participants=2,
        start_date=today + timedelta(days=5),
        end_date=today + timedelta(days=6),
        participants=[chloe, david],
    )
    created_ids[t_full.name] = t_full.id

    # 3. Ongoing tournament with a disputed final -> dispute alerts & arbitration (US-203, US-204)
    t_dispute = _upsert_showcase_tournament(
        db,
        association=esport,
        name="Démo Litige — Coupe Rocket League",
        game="Rocket League",
        description=(
            "Finale en litige (David a déclaré 3-1, Chloé a déclaré 1-3) : "
            "visible sur la page d'accueil admin et arbitrable en un clic (US-203 / US-204)."
        ),
        status="ongoing",
        max_participants=4,
        start_date=today - timedelta(days=1),
        end_date=today + timedelta(days=1),
        participants=[alice, bob, chloe, david],
    )
    semi1, semi2, final = _create_four_player_bracket(
        db,
        t_dispute,
        semi1_p1=bob,
        semi1_p2=david,
        semi2_p1=alice,
        semi2_p2=chloe,
    )
    semi1.score_player1, semi1.score_player2 = 1, 3
    semi1.winner_id, semi1.status = david.id, "completed"
    semi2.score_player1, semi2.score_player2 = 2, 3
    semi2.winner_id, semi2.status = chloe.id, "completed"

    final.player1_id, final.player2_id = david.id, chloe.id
    final.player1_reported_score_p1, final.player1_reported_score_p2 = 3, 1
    final.player2_reported_score_p1, final.player2_reported_score_p2 = 1, 3
    final.status = "disputed"
    created_ids[t_dispute.name] = t_dispute.id

    # 4. Ongoing tournament with awaiting_confirmation + pending matches (US-201..304)
    t_live = _upsert_showcase_tournament(
        db,
        association=esport,
        name="Démo Direct — Coupe EA FC",
        game="EA Sports FC 26",
        description=(
            "Demi-finale 1 en attente de confirmation (Bob a déclaré 2-1, attend Chloé) "
            "et Demi-finale 2 prête à jouer ou déclarer forfait (US-201, US-202, US-302, US-304)."
        ),
        status="ongoing",
        max_participants=4,
        start_date=today - timedelta(days=1),
        end_date=today + timedelta(days=2),
        participants=[alice, bob, chloe, david],
    )
    live_semi1, _live_semi2, _live_final = _create_four_player_bracket(
        db,
        t_live,
        semi1_p1=bob,
        semi1_p2=chloe,
        semi2_p1=alice,
        semi2_p2=david,
    )
    live_semi1.player1_reported_score_p1, live_semi1.player1_reported_score_p2 = 2, 1
    live_semi1.status = "awaiting_confirmation"
    created_ids[t_live.name] = t_live.id

    # 5. Finished tournament with complete bracket & winner -> US-204, US-301, US-402, US-404
    t_archive = _upsert_showcase_tournament(
        db,
        association=esport,
        name="Démo Archive — Master Smash Bros",
        game="Super Smash Bros. Ultimate",
        description=(
            "Tournoi terminé avec bracket complet, vainqueur couronné (David Petit) "
            "et export JSON/CSV disponible (US-204 / US-301 / US-402 / US-404)."
        ),
        status="finished",
        max_participants=4,
        start_date=today - timedelta(days=10),
        end_date=today - timedelta(days=8),
        participants=[alice, bob, chloe, david],
        winner=david,
    )
    arch_semi1, arch_semi2, arch_final = _create_four_player_bracket(
        db,
        t_archive,
        semi1_p1=david,
        semi1_p2=bob,
        semi2_p1=chloe,
        semi2_p2=alice,
    )
    arch_semi1.score_player1, arch_semi1.score_player2 = 3, 1
    arch_semi1.winner_id, arch_semi1.status = david.id, "completed"
    arch_semi2.score_player1, arch_semi2.score_player2 = 3, 2
    arch_semi2.winner_id, arch_semi2.status = chloe.id, "completed"
    arch_final.player1_id, arch_final.player2_id = david.id, chloe.id
    arch_final.score_player1, arch_final.score_player2 = 3, 1
    arch_final.winner_id, arch_final.status = david.id, "completed"
    created_ids[t_archive.name] = t_archive.id

    db.flush()
    return ShowcaseSummary(tournaments=created_ids)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m app.seed_showcase",
        description=__doc__.splitlines()[0],
    )
    parser.parse_args()
    check_environment(settings.ENVIRONMENT)

    with SessionLocal() as db, db.begin():
        summary = load_showcase_data(db)

    print("Showcase dataset loaded (base demo data + 5 showcase tournaments):")
    for name, tournament_id in summary.tournaments.items():
        print(f"  - [{tournament_id}] {name}")
    print(f"Demo accounts password: {DEMO_PASSWORD!r} (admin, alice, bob, chloe, david, emma).")


if __name__ == "__main__":
    main()
