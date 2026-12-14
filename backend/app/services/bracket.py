import math
import random
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.match import Match
from app.models.tournament import Tournament
from app.models.user import User


def get_losers_round_name(round_number: int, total_losers_rounds: int) -> str:
    """Return a human-readable French round name for the losers bracket."""
    if round_number == total_losers_rounds:
        return "Finale perdants"
    if round_number == total_losers_rounds - 1 and total_losers_rounds >= 2:
        return "Demi-finale perdants"
    return f"Tour {round_number} perdants"


def get_round_name(round_number: int, total_rounds: int) -> str:
    """Return a human-readable French round name according to distance from the final."""
    rounds_from_final = total_rounds - round_number
    if rounds_from_final == 0:
        return "Finale"
    if rounds_from_final == 1:
        return "Demi-finales"
    if rounds_from_final == 2:
        return "Quarts de finale"
    if rounds_from_final == 3:
        return "8es de finale"
    if rounds_from_final == 4:
        return "16es de finale"
    return f"Tour {round_number}"


def generate_single_elimination_bracket(
    db: Session,
    tournament: Tournament,
    participant_users: Sequence[User],
) -> list[Match]:
    """Generate a single elimination bracket for the given tournament and participants.

    - The participants are shuffled randomly.
    - If the number of participants N is not a power of 2, the bracket is padded to the
      next power of 2 with BYEs (exempts). BYEs are spread so that a round-1 match never
      opposes two BYEs (each match gets a real player1, BYEs only fill player2 slots);
      otherwise the next-round match would wait forever for an opponent and the
      tournament could never be closed.
    - In round 1, if a real player faces a BYE (player2 is None), the real player
      is automatically declared winner and advances to round 2.
    - All future rounds' match nodes are created and connected via ``next_match_id``.
    """
    n = len(participant_users)
    if n < 2:
        raise ValueError("At least 2 participants are required to generate a bracket")

    # Determine bracket size (next power of 2 >= n)
    bracket_size = 1 << (n - 1).bit_length()
    total_rounds = int(math.log2(bracket_size))

    # Shuffle participants randomly for a fair random draw
    shuffled_participants = list(participant_users)
    random.shuffle(shuffled_participants)

    # Spread BYEs: player1 of every round-1 match is a real participant (n > bracket_size / 2),
    # remaining participants fill player2 slots and leftover slots become BYEs.
    first_round_count = bracket_size // 2
    seeds: list[User | None] = []
    for idx in range(first_round_count):
        seeds.append(shuffled_participants[idx])
        opponent_idx = first_round_count + idx
        seeds.append(shuffled_participants[opponent_idx] if opponent_idx < n else None)

    # Create match placeholders for all rounds
    matches_by_round: list[list[Match]] = []
    matches_in_current_round_count = bracket_size // 2

    for r in range(1, total_rounds + 1):
        round_matches: list[Match] = []
        r_name = get_round_name(r, total_rounds)
        for order in range(matches_in_current_round_count):
            m = Match(
                tournament_id=tournament.id,
                round_number=r,
                round_name=r_name,
                match_order=order,
                status="pending",
            )
            db.add(m)
            round_matches.append(m)
        matches_by_round.append(round_matches)
        matches_in_current_round_count //= 2

    db.flush()

    # Link each match to its next_match_id in the subsequent round
    for r_idx in range(len(matches_by_round) - 1):
        current_matches = matches_by_round[r_idx]
        next_matches = matches_by_round[r_idx + 1]
        for m_idx, current_m in enumerate(current_matches):
            parent_match = next_matches[m_idx // 2]
            current_m.next_match_id = parent_match.id

    # Populate Round 1 pairings
    round1_matches = matches_by_round[0]
    for idx, match in enumerate(round1_matches):
        p1 = seeds[idx * 2]
        p2 = seeds[idx * 2 + 1]

        match.player1_id = p1.id if p1 else None
        match.player2_id = p2.id if p2 else None

        # Handle BYE: if player2 is a BYE (None), player1 auto-qualifies
        if p1 is not None and p2 is None:
            match.winner_id = p1.id
            match.status = "completed"
            if match.next_match_id is not None:
                # Advance p1 to the next round match
                next_m = db.get(Match, match.next_match_id)
                if next_m is not None:
                    if idx % 2 == 0:
                        next_m.player1_id = p1.id
                    else:
                        next_m.player2_id = p1.id

        elif p1 is None and p2 is not None:
            # Symmetrical case if p1 was BYE
            match.winner_id = p2.id
            match.status = "completed"
            if match.next_match_id is not None:
                next_m = db.get(Match, match.next_match_id)
                if next_m is not None:
                    if idx % 2 == 0:
                        next_m.player1_id = p2.id
                    else:
                        next_m.player2_id = p2.id

    db.flush()

    # Return all generated matches ordered by round and order
    all_matches: list[Match] = []
    for r_matches in matches_by_round:
        all_matches.extend(r_matches)

    return all_matches


def _set_match_slot(target: Match, slot: int | None, match_order: int, user_id: int) -> None:
    resolved_slot = slot if slot in (1, 2) else (1 if match_order % 2 == 0 else 2)
    if resolved_slot == 1:
        target.player1_id = user_id
    else:
        target.player2_id = user_id


def _is_slot_dead_bye(db: Session, target: Match, slot: int) -> bool:
    """Return True if every feeder into ``slot`` of ``target`` has already finished with a BYE."""
    winner_feeders = db.scalars(
        select(Match).where(
            Match.next_match_id == target.id,
            Match.next_match_slot == slot,
        )
    ).all()
    loser_feeders = db.scalars(
        select(Match).where(
            Match.loser_next_match_id == target.id,
            Match.loser_next_match_slot == slot,
        )
    ).all()

    if not winner_feeders and not loser_feeders:
        return False

    for wf in winner_feeders:
        if wf.status != "completed" or wf.winner_id is not None:
            return False

    for lf in loser_feeders:
        if lf.status != "completed":
            return False
        # A completed match with both players had a real loser (not a BYE).
        if lf.player1_id is not None and lf.player2_id is not None:
            return False

    return True


def _try_auto_advance_bye(db: Session, tournament: Tournament, match: Match) -> None:
    """Auto-advance a player in a losers-bracket match if the opposite slot is a dead BYE."""
    if match.bracket_type != "losers" or match.status != "pending":
        return

    only_player_id: int | None = None
    empty_slot: int | None = None
    if match.player1_id is not None and match.player2_id is None:
        only_player_id = match.player1_id
        empty_slot = 2
    elif match.player2_id is not None and match.player1_id is None:
        only_player_id = match.player2_id
        empty_slot = 1

    if only_player_id is None or empty_slot is None:
        return

    if not _is_slot_dead_bye(db, match, empty_slot):
        return

    match.winner_id = only_player_id
    match.status = "completed"
    db.flush()
    advance_completed_match(db, tournament, match, only_player_id)


def advance_completed_match(
    db: Session,
    tournament: Tournament,
    match: Match,
    winner_id: int,
) -> bool:
    """Advance the winner (and route the loser in double elimination) after a match completes."""
    has_advanced = False

    if match.next_match_id is not None:
        next_m = db.get(Match, match.next_match_id)
        if next_m is not None:
            _set_match_slot(next_m, match.next_match_slot, match.match_order, winner_id)
            db.flush()
            _try_auto_advance_bye(db, tournament, next_m)
            has_advanced = True
    else:
        tournament.status = "finished"
        tournament.winner_id = winner_id

    if match.loser_next_match_id is not None:
        loser_id: int | None = None
        if match.player1_id is not None and match.player2_id is not None:
            loser_id = match.player2_id if winner_id == match.player1_id else match.player1_id
        if loser_id is not None:
            loser_next = db.get(Match, match.loser_next_match_id)
            if loser_next is not None:
                _set_match_slot(
                    loser_next, match.loser_next_match_slot, match.match_order, loser_id
                )
                db.flush()
                _try_auto_advance_bye(db, tournament, loser_next)

    return has_advanced


def generate_double_elimination_bracket(
    db: Session,
    tournament: Tournament,
    participant_users: Sequence[User],
) -> list[Match]:
    """Generate a double elimination bracket (Winners + Losers + Grand Final).

    For 2 participants, falls back to a single match (no losers bracket possible).
    For 3+ participants, creates:
    - Winners bracket with ``k = log2(bracket_size)`` rounds
    - Losers bracket with ``2 * (k - 1)`` rounds
    - Grand Final opposing the Winners Final champion and Losers Final champion
    """
    n = len(participant_users)
    if n < 2:
        raise ValueError("At least 2 participants are required to generate a bracket")
    if n == 2:
        return generate_single_elimination_bracket(db, tournament, participant_users)

    bracket_size = 1 << (n - 1).bit_length()
    wb_rounds = int(math.log2(bracket_size))
    lb_rounds = 2 * (wb_rounds - 1)

    shuffled_participants = list(participant_users)
    random.shuffle(shuffled_participants)

    first_round_count = bracket_size // 2
    seeds: list[User | None] = []
    for idx in range(first_round_count):
        seeds.append(shuffled_participants[idx])
        opponent_idx = first_round_count + idx
        seeds.append(shuffled_participants[opponent_idx] if opponent_idx < n else None)

    # 1. Create Winners Bracket matches
    wb_by_round: list[list[Match]] = []
    wb_count = bracket_size // 2
    for r in range(1, wb_rounds + 1):
        r_name = "Finale gagnants" if r == wb_rounds else get_round_name(r, wb_rounds)
        round_matches: list[Match] = []
        for order in range(wb_count):
            m = Match(
                tournament_id=tournament.id,
                round_number=r,
                round_name=r_name,
                match_order=order,
                bracket_type="winners",
                status="pending",
            )
            db.add(m)
            round_matches.append(m)
        wb_by_round.append(round_matches)
        wb_count //= 2

    # 2. Create Losers Bracket matches
    lb_by_round: list[list[Match]] = []
    lb_count = bracket_size // 4
    for r in range(1, lb_rounds + 1):
        r_name = get_losers_round_name(r, lb_rounds)
        round_matches = []
        for order in range(lb_count):
            m = Match(
                tournament_id=tournament.id,
                round_number=r,
                round_name=r_name,
                match_order=order,
                bracket_type="losers",
                status="pending",
            )
            db.add(m)
            round_matches.append(m)
        lb_by_round.append(round_matches)
        if r % 2 == 0:
            lb_count = max(1, lb_count // 2)

    # 3. Create Grand Final match
    grand_final = Match(
        tournament_id=tournament.id,
        round_number=wb_rounds + 1,
        round_name="Grande Finale",
        match_order=0,
        bracket_type="grand_final",
        status="pending",
    )
    db.add(grand_final)
    db.flush()

    # 4. Wire Winners Bracket next_match links
    for r_idx in range(wb_rounds - 1):
        for m_idx, current_m in enumerate(wb_by_round[r_idx]):
            current_m.next_match_id = wb_by_round[r_idx + 1][m_idx // 2].id
            current_m.next_match_slot = 1 if m_idx % 2 == 0 else 2

    wb_by_round[-1][0].next_match_id = grand_final.id
    wb_by_round[-1][0].next_match_slot = 1

    # 5. Wire WB R1 losers -> LB R1
    for m_idx, wb_m in enumerate(wb_by_round[0]):
        wb_m.loser_next_match_id = lb_by_round[0][m_idx // 2].id
        wb_m.loser_next_match_slot = 1 if m_idx % 2 == 0 else 2

    # 6. Wire Losers Bracket progression + WB drop-downs
    for lb_idx in range(1, lb_rounds):
        lb_round = lb_idx + 1
        prev_lb = lb_by_round[lb_idx - 1]
        curr_lb = lb_by_round[lb_idx]
        if lb_round % 2 == 0:
            # Drop-down round: previous LB winners -> slot 1, WB losers -> slot 2 (reversed)
            for i, prev_m in enumerate(prev_lb):
                prev_m.next_match_id = curr_lb[i].id
                prev_m.next_match_slot = 1
            wb_drop_round = wb_by_round[lb_round // 2]
            drop_count = len(wb_drop_round)
            for j, wb_m in enumerate(wb_drop_round):
                wb_m.loser_next_match_id = curr_lb[drop_count - 1 - j].id
                wb_m.loser_next_match_slot = 2
        else:
            # Consolidation round: pairs of previous LB winners
            for i, prev_m in enumerate(prev_lb):
                prev_m.next_match_id = curr_lb[i // 2].id
                prev_m.next_match_slot = 1 if i % 2 == 0 else 2

    lb_by_round[-1][0].next_match_id = grand_final.id
    lb_by_round[-1][0].next_match_slot = 2

    # 7. Populate WB Round 1 pairings and auto-advance WB BYEs
    for idx, match in enumerate(wb_by_round[0]):
        p1 = seeds[idx * 2]
        p2 = seeds[idx * 2 + 1]
        match.player1_id = p1.id if p1 else None
        match.player2_id = p2.id if p2 else None

        if p1 is not None and p2 is None:
            match.winner_id = p1.id
            match.status = "completed"
            if match.next_match_id is not None:
                next_m = db.get(Match, match.next_match_id)
                if next_m is not None:
                    _set_match_slot(next_m, match.next_match_slot, match.match_order, p1.id)

    db.flush()

    # 8. Mark any LB R1 match whose both WB R1 feeders were BYEs as completed (dead BYE)
    for lb_m in lb_by_round[0]:
        if _is_slot_dead_bye(db, lb_m, 1) and _is_slot_dead_bye(db, lb_m, 2):
            lb_m.status = "completed"

    db.flush()

    all_matches: list[Match] = []
    for r_matches in wb_by_round:
        all_matches.extend(r_matches)
    for r_matches in lb_by_round:
        all_matches.extend(r_matches)
    all_matches.append(grand_final)
    return all_matches
