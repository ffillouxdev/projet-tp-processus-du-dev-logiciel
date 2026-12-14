from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.dependencies import (
    ASSOCIATION_ADMIN_ROLES,
    build_visible_tournaments_stmt,
    can_user_view_tournament,
    get_current_active_user,
    get_optional_current_user,
    require_association_admin,
    require_tournament_admin,
)
from app.models.match import Match
from app.models.membership import Membership
from app.models.participant import TournamentParticipant
from app.models.role import Role
from app.models.tournament import Tournament
from app.models.user import User
from app.schemas.export import ExportFormat, TournamentExport
from app.schemas.match import (
    BracketMatchResponse,
    BracketPlayerResponse,
    DisputeResolveRequest,
    DisputeResponse,
    MatchForfeitRequest,
    MatchScoreResponse,
    MatchScoreUpdate,
    TournamentStartResponse,
)
from app.schemas.tournament import (
    TournamentCreate,
    TournamentDetailResponse,
    TournamentParticipantResponse,
    TournamentResponse,
    TournamentStatus,
    TournamentUpdate,
)
from app.services.bracket import (
    advance_completed_match,
    generate_double_elimination_bracket,
    generate_single_elimination_bracket,
)
from app.services.export import (
    build_tournament_export,
    export_filename,
    render_tournament_csv,
)
from app.services.websocket import tournament_connection_manager

router = APIRouter()


def _escape_like(value: str) -> str:
    """Escape LIKE wildcards so the search term is matched literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@router.post(
    "",
    response_model=TournamentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a tournament",
    description=(
        "Creates a new tournament for an association. "
        "Restricted to platform administrators or admins/organizers of the target association."
    ),
)
def create_tournament(
    tournament_in: TournamentCreate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TournamentResponse:
    association = require_association_admin(
        association_id=tournament_in.association_id,
        current_user=current_user,
        db=db,
    )

    tournament = Tournament(
        name=tournament_in.name,
        description=tournament_in.description,
        game=tournament_in.game,
        format=tournament_in.format,
        status=tournament_in.status,
        max_participants=tournament_in.max_participants,
        start_date=tournament_in.start_date,
        end_date=tournament_in.end_date,
        association_id=association.id,
    )
    db.add(tournament)
    db.commit()
    db.refresh(tournament)
    return TournamentResponse.model_validate(tournament)


@router.get(
    "",
    response_model=list[TournamentResponse],
    summary="List visible tournaments",
    description=(
        "Returns all tournaments the current user is allowed to see. "
        "Published tournaments (open, ongoing, finished) are visible to everyone; "
        "draft tournaments are only visible to members of the organizing association "
        "and platform administrators. "
        "Results can be narrowed with a case-insensitive text search on the tournament "
        "name and game, combined with a status filter."
    ),
)
def list_tournaments(
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    db: Annotated[Session, Depends(get_db)],
    association_id: Annotated[
        int | None, Query(description="Optional organizing association ID filter")
    ] = None,
    tournament_status: Annotated[
        TournamentStatus | None,
        Query(alias="status", description="Optional tournament status filter"),
    ] = None,
    search: Annotated[
        str | None,
        Query(
            max_length=150,
            description="Optional case-insensitive search on the tournament name or game",
        ),
    ] = None,
) -> list[TournamentResponse]:
    stmt = build_visible_tournaments_stmt(current_user)
    if association_id is not None:
        stmt = stmt.where(Tournament.association_id == association_id)
    if tournament_status is not None:
        stmt = stmt.where(Tournament.status == tournament_status)
    if search is not None and search.strip():
        pattern = f"%{_escape_like(search.strip())}%"
        stmt = stmt.where(
            or_(
                Tournament.name.ilike(pattern, escape="\\"),
                Tournament.game.ilike(pattern, escape="\\"),
            )
        )

    stmt = stmt.order_by(Tournament.id)
    tournaments = db.scalars(stmt).all()
    return [TournamentResponse.model_validate(t) for t in tournaments]


@router.get(
    "/{tournament_id}",
    response_model=TournamentDetailResponse,
    summary="Get a tournament by ID",
    description=(
        "Returns the details of a tournament if the user has permission to view it. "
        "Protected (draft) tournaments require membership in the organizing association "
        "or platform administrator privileges."
    ),
)
def get_tournament(
    tournament_id: int,
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TournamentDetailResponse:
    stmt = (
        select(Tournament)
        .options(
            selectinload(Tournament.association),
            selectinload(Tournament.winner),
            selectinload(Tournament.participants).selectinload(TournamentParticipant.user),
        )
        .where(Tournament.id == tournament_id)
    )
    tournament = db.scalar(stmt)
    if tournament is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tournament not found",
        )

    if not can_user_view_tournament(db, tournament, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this tournament",
        )

    return TournamentDetailResponse.model_validate(tournament)


@router.patch(
    "/{tournament_id}",
    response_model=TournamentResponse,
    summary="Update a tournament",
    description=(
        "Updates a tournament's details or status. "
        "Restricted to platform administrators or admins/organizers of the organizing association."
    ),
)
def update_tournament(
    tournament_update: TournamentUpdate,
    tournament: Annotated[Tournament, Depends(require_tournament_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> TournamentResponse:
    if tournament_update.name is not None:
        tournament.name = tournament_update.name
    if "description" in tournament_update.model_fields_set:
        tournament.description = tournament_update.description
    if "game" in tournament_update.model_fields_set:
        tournament.game = tournament_update.game
    if tournament_update.status is not None:
        tournament.status = tournament_update.status
        if tournament.status != "finished":
            # Reopening a closed tournament invalidates its winner.
            tournament.winner_id = None
    if "max_participants" in tournament_update.model_fields_set:
        tournament.max_participants = tournament_update.max_participants
    if "start_date" in tournament_update.model_fields_set:
        tournament.start_date = tournament_update.start_date
    if "end_date" in tournament_update.model_fields_set:
        tournament.end_date = tournament_update.end_date

    if (
        tournament.start_date is not None
        and tournament.end_date is not None
        and tournament.end_date < tournament.start_date
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="end_date must be greater than or equal to start_date",
        )

    db.commit()
    db.refresh(tournament)
    return TournamentResponse.model_validate(tournament)


@router.delete(
    "/{tournament_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a tournament",
    description=(
        "Deletes a tournament and its registrations. "
        "Restricted to platform administrators or admins/organizers of the organizing association."
    ),
)
def delete_tournament(
    tournament: Annotated[Tournament, Depends(require_tournament_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    db.delete(tournament)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _get_open_tournament_for_registration(
    db: Session, tournament_id: int, current_user: User
) -> Tournament:
    """Load and lock a tournament whose registrations the user may change.

    The row lock serializes concurrent registrations so max_participants cannot be exceeded.
    """
    tournament = db.scalar(
        select(Tournament).where(Tournament.id == tournament_id).with_for_update()
    )
    if tournament is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tournament not found",
        )
    if not can_user_view_tournament(db, tournament, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this tournament",
        )
    if tournament.status != "open":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tournament registrations are not open",
        )
    return tournament


@router.post(
    "/{tournament_id}/participants",
    response_model=TournamentParticipantResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Join a tournament",
    description=(
        "Registers the authenticated user in the tournament reached through its public link. "
        "Registration is only possible while the tournament is open and not full."
    ),
)
def join_tournament(
    tournament_id: int,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TournamentParticipantResponse:
    tournament = _get_open_tournament_for_registration(db, tournament_id, current_user)
    if db.get(TournamentParticipant, (tournament.id, current_user.id)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Already registered in this tournament",
        )
    if tournament.max_participants is not None:
        registered = db.scalar(
            select(func.count())
            .select_from(TournamentParticipant)
            .where(TournamentParticipant.tournament_id == tournament.id)
        )
        if (registered or 0) >= tournament.max_participants:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Tournament is full",
            )

    participant = TournamentParticipant(tournament_id=tournament.id, user_id=current_user.id)
    db.add(participant)
    db.commit()
    db.refresh(participant)
    return TournamentParticipantResponse.model_validate(participant)


@router.delete(
    "/{tournament_id}/participants/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Leave a tournament",
    description=(
        "Cancels the authenticated user's registration. "
        "Only possible while the tournament registrations are still open."
    ),
)
def leave_tournament(
    tournament_id: int,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    tournament = _get_open_tournament_for_registration(db, tournament_id, current_user)
    participant = db.get(TournamentParticipant, (tournament.id, current_user.id))
    if participant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not registered in this tournament",
        )
    db.delete(participant)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _serialize_match_to_bracket_match(match: Match) -> BracketMatchResponse:
    """Helper to convert a Match database model into a frontend-compatible BracketMatchResponse."""
    p1 = match.player1
    p2 = match.player2

    def _player_status(player: User | None) -> Literal["winner", "loser", "pending"]:
        if player is None:
            return "loser" if match.status == "completed" else "pending"
        if match.winner_id is not None:
            return "winner" if match.winner_id == player.id else "loser"
        return "pending"

    p1_resp = BracketPlayerResponse(
        id=p1.id if p1 else None,
        name=p1.full_name or p1.username if p1 else "BYE",
        score=match.score_player1,
        status=_player_status(p1),
    )
    p2_resp = BracketPlayerResponse(
        id=p2.id if p2 else None,
        name=p2.full_name or p2.username if p2 else "BYE",
        score=match.score_player2,
        status=_player_status(p2),
    )

    p1_reported = (
        (match.player1_reported_score_p1, match.player1_reported_score_p2)
        if (
            match.player1_reported_score_p1 is not None
            and match.player1_reported_score_p2 is not None
        )
        else None
    )
    p2_reported = (
        (match.player2_reported_score_p1, match.player2_reported_score_p2)
        if (
            match.player2_reported_score_p1 is not None
            and match.player2_reported_score_p2 is not None
        )
        else None
    )

    bracket_type: Literal["winners", "losers", "grand_final"]
    if match.bracket_type == "losers":
        bracket_type = "losers"
    elif match.bracket_type == "grand_final":
        bracket_type = "grand_final"
    else:
        bracket_type = "winners"
    return BracketMatchResponse(
        id=match.id,
        round=match.round_name,
        round_number=match.round_number,
        match_order=match.match_order,
        bracket_type=bracket_type,
        players=(p1_resp, p2_resp),
        winner_id=match.winner_id,
        status=match.status,
        next_match_id=match.next_match_id,
        loser_next_match_id=match.loser_next_match_id,
        player1_reported_score=p1_reported,
        player2_reported_score=p2_reported,
    )


@router.post(
    "/{tournament_id}/start",
    response_model=TournamentStartResponse,
    summary="Start a tournament and generate its bracket",
    description=(
        "Launches the tournament: verifies participants, randomly generates the initial single "
        "elimination bracket with byes if necessary, updates status to ongoing, and returns "
        "the generated bracket. Restricted to tournament organizers and platform administrators."
    ),
)
async def start_tournament(
    tournament: Annotated[Tournament, Depends(require_tournament_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> TournamentStartResponse:
    if tournament.status == "ongoing":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tournament is already ongoing",
        )
    if tournament.status == "finished":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot start a finished tournament",
        )

    # Retrieve registered participants
    stmt = (
        select(User)
        .join(TournamentParticipant, TournamentParticipant.user_id == User.id)
        .where(TournamentParticipant.tournament_id == tournament.id)
        .order_by(TournamentParticipant.registered_at)
    )
    participants = db.scalars(stmt).all()

    if len(participants) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tournament must have at least 2 participants to be started",
        )

    # Clear any previous matches if re-starting from draft
    for existing_match in tournament.matches:
        db.delete(existing_match)
    db.flush()

    # Generate the bracket according to the tournament format
    if tournament.format == "double_elimination":
        matches = generate_double_elimination_bracket(
            db=db,
            tournament=tournament,
            participant_users=participants,
        )
    else:
        matches = generate_single_elimination_bracket(
            db=db,
            tournament=tournament,
            participant_users=participants,
        )

    tournament.status = "ongoing"
    db.commit()

    # Refresh matches with relations for serialization
    refreshed_matches = db.scalars(
        select(Match)
        .options(selectinload(Match.player1), selectinload(Match.player2))
        .where(Match.tournament_id == tournament.id)
        .order_by(Match.round_number, Match.match_order)
    ).all()

    bracket = [_serialize_match_to_bracket_match(m) for m in refreshed_matches]

    await _broadcast_tournament_bracket_update(db, tournament)

    return TournamentStartResponse(
        message="Tournament started successfully and bracket generated",
        tournament_id=tournament.id,
        status=tournament.status,
        total_participants=len(participants),
        total_matches=len(matches),
        bracket=bracket,
    )


@router.get(
    "/{tournament_id}/bracket",
    response_model=list[BracketMatchResponse],
    summary="Get tournament bracket",
    description=(
        "Returns the single elimination bracket matches for the tournament, "
        "formatted for the frontend SingleEliminationBracket component. "
        "Can optionally be filtered by match status (e.g., `?status=disputed`)."
    ),
)
def get_tournament_bracket(
    tournament_id: int,
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    db: Annotated[Session, Depends(get_db)],
    match_status: Annotated[
        str | None,
        Query(alias="status", description="Filter by match status"),
    ] = None,
) -> list[BracketMatchResponse]:
    tournament = db.get(Tournament, tournament_id)
    if tournament is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tournament not found",
        )

    if not can_user_view_tournament(db, tournament, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this tournament",
        )

    stmt = (
        select(Match)
        .options(selectinload(Match.player1), selectinload(Match.player2))
        .where(Match.tournament_id == tournament.id)
    )
    if match_status is not None:
        stmt = stmt.where(func.lower(Match.status) == match_status.strip().lower())
    stmt = stmt.order_by(Match.round_number, Match.match_order)

    matches = db.scalars(stmt).all()
    return [_serialize_match_to_bracket_match(m) for m in matches]


@router.get(
    "/{tournament_id}/export",
    summary="Export the results of a finished tournament",
    description=(
        "Downloads the full recap of a finished tournament: metadata (name, game, "
        "association, dates, winner), participants and every match with its players and "
        "final scores. `format=json` (default) returns a JSON document, `format=csv` a CSV "
        "file with one row per match. Restricted to platform administrators and "
        "admins/organizers of the organizing association. "
        "Returns 404 if the tournament does not exist and 409 if it is not finished yet."
    ),
    responses={
        200: {
            "description": "The export file, sent as an attachment",
            "content": {
                "application/json": {"schema": TournamentExport.model_json_schema()},
                "text/csv": {"schema": {"type": "string"}},
            },
        },
        409: {"description": "The tournament is not finished yet"},
    },
)
def export_tournament(
    tournament: Annotated[Tournament, Depends(require_tournament_admin)],
    db: Annotated[Session, Depends(get_db)],
    export_format: Annotated[
        ExportFormat,
        Query(alias="format", description="Export file format"),
    ] = "json",
) -> Response:
    if tournament.status != "finished":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only finished tournaments can be exported",
        )

    stmt = (
        select(Tournament)
        .options(
            selectinload(Tournament.association),
            selectinload(Tournament.winner),
            selectinload(Tournament.participants).selectinload(TournamentParticipant.user),
            selectinload(Tournament.matches).selectinload(Match.player1),
            selectinload(Tournament.matches).selectinload(Match.player2),
            selectinload(Tournament.matches).selectinload(Match.winner),
        )
        .where(Tournament.id == tournament.id)
    )
    full_tournament = db.scalars(stmt).one()
    export = build_tournament_export(full_tournament)

    if export_format == "csv":
        content = render_tournament_csv(export)
        media_type = "text/csv; charset=utf-8"
    else:
        content = export.model_dump_json(indent=2)
        media_type = "application/json"

    filename = export_filename(full_tournament, export_format)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


async def _broadcast_tournament_bracket_update(db: Session, tournament: Tournament) -> None:
    """Broadcast the latest tournament state and bracket to connected WebSocket clients."""
    stmt = (
        select(Match)
        .options(selectinload(Match.player1), selectinload(Match.player2))
        .where(Match.tournament_id == tournament.id)
        .order_by(Match.round_number, Match.match_order)
    )
    matches = db.scalars(stmt).all()
    bracket = [_serialize_match_to_bracket_match(m).model_dump(mode="json") for m in matches]

    payload = {
        "type": "bracket_updated",
        "tournament_id": tournament.id,
        "status": tournament.status,
        "winner_id": tournament.winner_id,
        "bracket": bracket,
    }
    await tournament_connection_manager.broadcast_to_tournament(tournament.id, payload)


@router.websocket("/{tournament_id}/ws")
async def tournament_websocket_endpoint(
    websocket: WebSocket,
    tournament_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    tournament = db.get(Tournament, tournament_id)
    if tournament is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await tournament_connection_manager.connect(tournament_id, websocket)

    # Send initial bracket upon connection
    try:
        stmt = (
            select(Match)
            .options(selectinload(Match.player1), selectinload(Match.player2))
            .where(Match.tournament_id == tournament.id)
            .order_by(Match.round_number, Match.match_order)
        )
        matches = db.scalars(stmt).all()
        initial_bracket = [
            _serialize_match_to_bracket_match(m).model_dump(mode="json") for m in matches
        ]
        await websocket.send_json(
            {
                "type": "initial_bracket",
                "tournament_id": tournament.id,
                "status": tournament.status,
                "winner_id": tournament.winner_id,
                "bracket": initial_bracket,
            }
        )

        while True:
            # Keep connection open and handle incoming ping or messages
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        tournament_connection_manager.disconnect(tournament_id, websocket)
    except Exception:
        tournament_connection_manager.disconnect(tournament_id, websocket)


def _apply_match_result(
    tournament: Tournament,
    match: Match,
    winner_id: int,
    s1: int,
    s2: int,
    db: Session,
) -> bool:
    """Sets definitive match score and winner, advances bracket, and closes tournament on final."""
    match.score_player1 = s1
    match.score_player2 = s2
    match.winner_id = winner_id
    match.status = "completed"
    db.flush()

    return advance_completed_match(db, tournament, match, winner_id)


@router.patch(
    "/{tournament_id}/matches/{match_id}/score",
    response_model=MatchScoreResponse,
    summary="Record or update the score of a match",
    description=(
        "Records the score of a match. When recorded by a player, the result is confirmed "
        "and advances only once both players have submitted identical scores. "
        "If scores differ, the match is marked as 'disputed'. "
        "Organizers and platform administrators can directly validate/arbitrate the match."
    ),
)
async def update_match_score(
    tournament_id: int,
    match_id: int,
    score_data: MatchScoreUpdate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MatchScoreResponse:
    tournament = db.get(Tournament, tournament_id)
    if tournament is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tournament not found",
        )

    match = db.get(Match, match_id)
    if match is None or match.tournament_id != tournament.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found in this tournament",
        )

    # Permission check: must be either player1, player2, association admin/organizer, or superuser
    is_player = current_user.id in (match.player1_id, match.player2_id)
    is_admin_or_organizer = False
    if current_user.is_superuser:
        is_admin_or_organizer = True
    else:
        membership = db.scalar(
            select(Membership)
            .join(Role, Membership.role_id == Role.id)
            .where(
                Membership.user_id == current_user.id,
                Membership.association_id == tournament.association_id,
                func.lower(Role.name).in_(ASSOCIATION_ADMIN_ROLES),
            )
        )
        if membership is not None:
            is_admin_or_organizer = True

    if not (is_player or is_admin_or_organizer):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to record the score for this match",
        )

    # A closed tournament is final: its results can no longer change.
    if tournament.status != "ongoing":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Scores can only be recorded while the tournament is ongoing",
        )

    # Validation: both players must be known
    if match.player1_id is None or match.player2_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot record score for a match with pending players",
        )

    # Validation: scores must be non-negative
    if score_data.score_player1 < 0 or score_data.score_player2 < 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Scores must be greater than or equal to 0",
        )

    # Validation: no ties in single elimination
    if score_data.score_player1 == score_data.score_player2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Ties are not allowed in single elimination matches",
        )

    def _apply_completed_score(s1: int, s2: int) -> tuple[int, bool]:
        winner = match.player1_id if s1 > s2 else match.player2_id
        assert winner is not None
        has_advanced = _apply_match_result(
            tournament=tournament,
            match=match,
            winner_id=winner,
            s1=s1,
            s2=s2,
            db=db,
        )
        return winner, has_advanced

    winner_id: int | None = None
    advanced = False
    response_message = ""

    # Case 1: Direct admin / organizer arbitration or override
    if is_admin_or_organizer and not is_player:
        winner_id, advanced = _apply_completed_score(
            score_data.score_player1,
            score_data.score_player2,
        )
        response_message = "Match score validated by organizer"

    else:
        # Case 2: Reported by a player
        is_p1 = current_user.id == match.player1_id
        if is_p1:
            match.player1_reported_score_p1 = score_data.score_player1
            match.player1_reported_score_p2 = score_data.score_player2
        else:
            match.player2_reported_score_p1 = score_data.score_player1
            match.player2_reported_score_p2 = score_data.score_player2

        # Check other player's submission
        other_reported = (
            (match.player2_reported_score_p1, match.player2_reported_score_p2)
            if is_p1
            else (match.player1_reported_score_p1, match.player1_reported_score_p2)
        )

        if other_reported[0] is None or other_reported[1] is None:
            # First player submission -> awaiting confirmation from opponent
            match.status = "awaiting_confirmation"
            response_message = "Score reported, waiting for opponent confirmation"
        else:
            # Both players reported: compare submitted scores
            my_reported = (score_data.score_player1, score_data.score_player2)
            if my_reported == other_reported:
                # Consensus reached! Validate and advance
                winner_id, advanced = _apply_completed_score(
                    score_data.score_player1,
                    score_data.score_player2,
                )
                response_message = "Both players confirmed the score: match completed"
            else:
                # Discrepancy -> disputed
                match.status = "disputed"
                response_message = (
                    "Reported score conflicts with opponent submission: match marked as disputed"
                )

    db.commit()

    await _broadcast_tournament_bracket_update(db, tournament)

    refreshed_match = db.scalar(
        select(Match)
        .options(selectinload(Match.player1), selectinload(Match.player2))
        .where(Match.id == match.id)
    )
    assert refreshed_match is not None

    return MatchScoreResponse(
        message=response_message,
        match=_serialize_match_to_bracket_match(refreshed_match),
        tournament_status=tournament.status,
        tournament_winner_id=tournament.winner_id,
        winner_id=winner_id,
        advanced_to_next_match=advanced,
        status=refreshed_match.status,
    )


@router.get(
    "/{tournament_id}/disputes",
    response_model=list[DisputeResponse],
    summary="List disputed matches for a tournament",
    description=(
        "Lists every match currently marked as 'disputed' in the tournament. "
        "Restricted to tournament organizers, association administrators, and platform admins."
    ),
)
def list_tournament_disputes(
    tournament: Annotated[Tournament, Depends(require_tournament_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> list[DisputeResponse]:
    matches = db.scalars(
        select(Match)
        .options(selectinload(Match.player1), selectinload(Match.player2))
        .where(
            Match.tournament_id == tournament.id,
            Match.status == "disputed",
        )
        .order_by(Match.round_number, Match.match_order)
    ).all()

    disputes: list[DisputeResponse] = []
    for m in matches:
        p1 = m.player1
        p2 = m.player2
        p1_resp = BracketPlayerResponse(
            id=p1.id if p1 else None,
            name=p1.full_name or p1.username if p1 else "BYE",
            score=m.score_player1,
            status="pending",
        )
        p2_resp = BracketPlayerResponse(
            id=p2.id if p2 else None,
            name=p2.full_name or p2.username if p2 else "BYE",
            score=m.score_player2,
            status="pending",
        )
        p1_reported = (
            (m.player1_reported_score_p1, m.player1_reported_score_p2)
            if m.player1_reported_score_p1 is not None and m.player1_reported_score_p2 is not None
            else None
        )
        p2_reported = (
            (m.player2_reported_score_p1, m.player2_reported_score_p2)
            if m.player2_reported_score_p1 is not None and m.player2_reported_score_p2 is not None
            else None
        )
        disputes.append(
            DisputeResponse(
                match_id=m.id,
                tournament_id=tournament.id,
                round_name=m.round_name,
                round_number=m.round_number,
                match_order=m.match_order,
                player1=p1_resp,
                player2=p2_resp,
                player1_reported_score=p1_reported,
                player2_reported_score=p2_reported,
                status=m.status,
            )
        )
    return disputes


@router.post(
    "/{tournament_id}/matches/{match_id}/resolve-dispute",
    response_model=MatchScoreResponse,
    summary="Arbitrate and resolve a disputed match",
    description=(
        "Arbitrates a disputed match by validating the definitive score. "
        "Marks the match as 'completed', designates the winner, and advances them "
        "to the next bracket round. "
        "Restricted to tournament organizers, association administrators, and platform admins."
    ),
)
async def resolve_match_dispute(
    tournament_id: int,
    match_id: int,
    resolution: DisputeResolveRequest,
    _admin: Annotated[Tournament, Depends(require_tournament_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> MatchScoreResponse:
    tournament = db.get(Tournament, tournament_id)
    if tournament is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tournament not found",
        )

    match = db.get(Match, match_id)
    if match is None or match.tournament_id != tournament.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found in this tournament",
        )

    if match.player1_id is None or match.player2_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot arbitrate a match with pending players",
        )

    if resolution.score_player1 < 0 or resolution.score_player2 < 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Scores must be greater than or equal to 0",
        )

    if resolution.score_player1 == resolution.score_player2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Ties are not allowed in single elimination matches",
        )

    # Determine winner
    winner_id = (
        match.player1_id
        if resolution.score_player1 > resolution.score_player2
        else match.player2_id
    )

    assert winner_id is not None
    advanced = _apply_match_result(
        tournament=tournament,
        match=match,
        winner_id=winner_id,
        s1=resolution.score_player1,
        s2=resolution.score_player2,
        db=db,
    )

    db.commit()

    await _broadcast_tournament_bracket_update(db, tournament)

    refreshed_match = db.scalar(
        select(Match)
        .options(selectinload(Match.player1), selectinload(Match.player2))
        .where(Match.id == match.id)
    )
    assert refreshed_match is not None

    reason_msg = f" (Reason: {resolution.reason})" if resolution.reason else ""
    return MatchScoreResponse(
        message=f"Dispute resolved and match score validated by organizer{reason_msg}",
        match=_serialize_match_to_bracket_match(refreshed_match),
        tournament_status=tournament.status,
        tournament_winner_id=tournament.winner_id,
        winner_id=winner_id,
        advanced_to_next_match=advanced,
        status=refreshed_match.status,
    )


@router.post(
    "/{tournament_id}/matches/{match_id}/forfeit",
    response_model=MatchScoreResponse,
    summary="Declare a forfeit for a match",
    description=(
        "Declares a forfeit for a match. Can be called by a participating player to forfeit "
        "their own match, or by tournament organizers / platform admins to forfeit an absent "
        "participant. The opponent is automatically declared winner with a technical score "
        "of 3-0 and advances to the next round."
    ),
)
async def declare_match_forfeit(
    tournament_id: int,
    match_id: int,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[Session, Depends(get_db)],
    forfeit_data: MatchForfeitRequest | None = None,
) -> MatchScoreResponse:
    tournament = db.get(Tournament, tournament_id)
    if tournament is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tournament not found",
        )

    match = db.get(Match, match_id)
    if match is None or match.tournament_id != tournament.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found in this tournament",
        )

    # Permission check: must be either player1, player2, association admin/organizer, or superuser
    is_player = current_user.id in (match.player1_id, match.player2_id)
    is_admin_or_organizer = False
    if current_user.is_superuser:
        is_admin_or_organizer = True
    else:
        membership = db.scalar(
            select(Membership)
            .join(Role, Membership.role_id == Role.id)
            .where(
                Membership.user_id == current_user.id,
                Membership.association_id == tournament.association_id,
                func.lower(Role.name).in_(ASSOCIATION_ADMIN_ROLES),
            )
        )
        if membership is not None:
            is_admin_or_organizer = True

    if not (is_player or is_admin_or_organizer):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to declare a forfeit for this match",
        )

    # Tournament must be ongoing
    if tournament.status != "ongoing":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Forfeits can only be declared while the tournament is ongoing",
        )

    # Match must not be already completed
    if match.status == "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Match is already completed",
        )

    # Both players must be assigned
    if match.player1_id is None or match.player2_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot declare forfeit for a match with pending players",
        )

    # Determine which user is forfeiting
    forfeiting_id = forfeit_data.forfeiting_user_id if forfeit_data else None

    if forfeiting_id is None:
        if is_player:
            forfeiting_id = current_user.id
        else:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Organizers must specify forfeiting_user_id",
            )

    if forfeiting_id not in (match.player1_id, match.player2_id):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Forfeiting user is not a participant in this match",
        )

    if not is_admin_or_organizer and forfeiting_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Players can only declare their own forfeit",
        )

    # Technical score: 3-0 for opponent
    if forfeiting_id == match.player1_id:
        winner_id = match.player2_id
        s1, s2 = 0, 3
    else:
        winner_id = match.player1_id
        s1, s2 = 3, 0

    assert winner_id is not None
    advanced = _apply_match_result(
        tournament=tournament,
        match=match,
        winner_id=winner_id,
        s1=s1,
        s2=s2,
        db=db,
    )

    db.commit()

    await _broadcast_tournament_bracket_update(db, tournament)

    refreshed_match = db.scalar(
        select(Match)
        .options(selectinload(Match.player1), selectinload(Match.player2))
        .where(Match.id == match.id)
    )
    assert refreshed_match is not None

    winner_user = db.get(User, winner_id)
    winner_name = (winner_user.full_name or winner_user.username) if winner_user else "L'adversaire"

    return MatchScoreResponse(
        message=f"Forfait enregistré. {winner_name} gagne par forfait (3-0).",
        match=_serialize_match_to_bracket_match(refreshed_match),
        tournament_status=tournament.status,
        tournament_winner_id=tournament.winner_id,
        winner_id=winner_id,
        advanced_to_next_match=advanced,
        status=refreshed_match.status,
    )
