from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.association import MemberUserSummary

ExportFormat = Literal["json", "csv"]


class ExportedTournament(BaseModel):
    id: int
    name: str
    game: str | None
    description: str | None
    association: str
    status: str
    start_date: datetime | None
    end_date: datetime | None
    winner: MemberUserSummary | None


class ExportedMatch(BaseModel):
    id: int
    round_number: int
    round_name: str
    match_order: int
    player1: MemberUserSummary | None
    player2: MemberUserSummary | None
    score_player1: int | None
    score_player2: int | None
    winner: MemberUserSummary | None
    status: str


class TournamentExport(BaseModel):
    """Full recap of a finished tournament, as written in the JSON export."""

    exported_at: datetime
    tournament: ExportedTournament
    participants: list[MemberUserSummary]
    matches: list[ExportedMatch]
