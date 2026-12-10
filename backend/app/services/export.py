"""Build the downloadable recap (JSON or CSV) of a finished tournament."""

import csv
import io
import re
import unicodedata
from datetime import UTC, datetime

from app.models.match import Match
from app.models.tournament import Tournament
from app.models.user import User
from app.schemas.association import MemberUserSummary
from app.schemas.export import (
    ExportedMatch,
    ExportedTournament,
    ExportFormat,
    TournamentExport,
)

CSV_COLUMNS = (
    "tournament_id",
    "tournament_name",
    "game",
    "association",
    "start_date",
    "end_date",
    "tournament_winner",
    "round_number",
    "round_name",
    "match_order",
    "player1",
    "player2",
    "score_player1",
    "score_player2",
    "match_winner",
    "match_status",
)

# A UTF-8 byte order mark lets spreadsheet software (Excel) read accented names correctly.
CSV_BOM = "﻿"


def _summary(user: User | None) -> MemberUserSummary | None:
    return MemberUserSummary.model_validate(user) if user is not None else None


def build_tournament_export(tournament: Tournament) -> TournamentExport:
    """Gather the tournament metadata, its participants and all its matches."""
    matches: list[Match] = sorted(tournament.matches, key=lambda m: (m.round_number, m.match_order))
    participants = sorted(
        (p.user for p in tournament.participants), key=lambda u: u.username.lower()
    )
    return TournamentExport(
        exported_at=datetime.now(UTC),
        tournament=ExportedTournament(
            id=tournament.id,
            name=tournament.name,
            game=tournament.game,
            description=tournament.description,
            association=tournament.association.name,
            status=tournament.status,
            start_date=tournament.start_date,
            end_date=tournament.end_date,
            winner=_summary(tournament.winner),
        ),
        participants=[MemberUserSummary.model_validate(u) for u in participants],
        matches=[
            ExportedMatch(
                id=m.id,
                round_number=m.round_number,
                round_name=m.round_name,
                match_order=m.match_order,
                player1=_summary(m.player1),
                player2=_summary(m.player2),
                score_player1=m.score_player1,
                score_player2=m.score_player2,
                winner=_summary(m.winner),
                status=m.status,
            )
            for m in matches
        ],
    )


def _display_name(user: MemberUserSummary | None, empty: str = "") -> str:
    if user is None:
        return empty
    return user.full_name or user.username


def _csv_value(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def render_tournament_csv(export: TournamentExport) -> str:
    """One row per match; tournament metadata is repeated so every row stands alone."""
    t = export.tournament
    metadata = [
        t.id,
        t.name,
        t.game,
        t.association,
        t.start_date,
        t.end_date,
        _display_name(t.winner),
    ]
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(CSV_COLUMNS)
    rows = [
        [
            m.round_number,
            m.round_name,
            m.match_order,
            # A missing player is an exemption (BYE) in single elimination.
            _display_name(m.player1, empty="BYE"),
            _display_name(m.player2, empty="BYE"),
            m.score_player1,
            m.score_player2,
            _display_name(m.winner),
            m.status,
        ]
        for m in export.matches
    ]
    if not rows:
        # Keep the tournament metadata even when no match was played.
        rows = [[None] * (len(CSV_COLUMNS) - len(metadata))]
    for row in rows:
        writer.writerow([_csv_value(v) for v in [*metadata, *row]])
    return CSV_BOM + buffer.getvalue()


def export_filename(tournament: Tournament, export_format: ExportFormat) -> str:
    """ASCII file name such as ``tournoi-12-blitz-d-automne.csv``."""
    ascii_name = (
        unicodedata.normalize("NFKD", tournament.name).encode("ascii", "ignore").decode("ascii")
    )
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")
    stem = f"tournoi-{tournament.id}-{slug}" if slug else f"tournoi-{tournament.id}"
    return f"{stem}.{export_format}"
