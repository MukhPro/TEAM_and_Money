import math
import uuid

from django.db import transaction

from .models import Match, Tournament, TournamentRegistration


@transaction.atomic
def generate_single_elimination_bracket(tournament: Tournament):
    if tournament.matches.exists():
        raise ValueError("Bu turnir uchun setka allaqachon yaratilgan.")

    approved_regs = list(
        TournamentRegistration.objects.filter(
            tournament=tournament,
            status=TournamentRegistration.Status.APPROVED,
        )
        .select_related("team")
        .order_by("created_at", "id")
    )
    approved_teams = [reg.team for reg in approved_regs]

    if len(approved_teams) < 2:
        raise ValueError("Setka tuzish uchun kamida 2 ta tasdiqlangan jamoa kerak.")

    n = len(approved_teams)
    bracket_size = 1 << math.ceil(math.log2(n))
    total_rounds = int(math.log2(bracket_size))

    # Har bir raund uchun Match obyektlarini oldindan yaratamiz
    rounds_matches = {}
    for rnd in range(1, total_rounds + 1):
        match_count = bracket_size // (2**rnd)
        created = []
        for slot in range(1, match_count + 1):
            match = Match.objects.create(
                tournament=tournament,
                round_number=rnd,
                bracket_slot=slot,
            )
            created.append(match)
        rounds_matches[rnd] = created

    # Keyingi raunddagi match'ga bog'laymiz
    for rnd in range(1, total_rounds):
        for idx, match in enumerate(rounds_matches[rnd]):
            match.next_match = rounds_matches[rnd + 1][idx // 2]
            match.save(update_fields=["next_match"])

    # 1-raund slotlariga jamoalarni joylashtiramiz (BYE'larni teng taqsimlaymiz, None vs None bo'lmaydi)
    first_round = rounds_matches[1]
    first_round_count = len(first_round)
    num_byes = bracket_size - n
    bye_slots = (
        {(i * first_round_count) // num_byes for i in range(num_byes)}
        if num_byes > 0
        else set()
    )

    team_iter = iter(approved_teams)
    for idx, match in enumerate(first_round):
        if idx in bye_slots:
            team_a = next(team_iter)
            team_b = None
        else:
            team_a = next(team_iter)
            team_b = next(team_iter)

        match.team_a = team_a
        match.team_b = team_b

        # Agar bitta jamoa BYE bo'lsa, ikkinchisini avtomatik keyingi bosqichga o'tkazamiz
        if team_a and not team_b:
            match.winner = team_a
            match.status = Match.Status.FINISHED
            match.save(update_fields=["team_a", "team_b", "winner", "status"])
            _advance_winner(match, team_a)
        else:
            match.save(update_fields=["team_a", "team_b"])

    if not tournament.start_code:
        tournament.start_code = f"SQGG-{uuid.uuid4().hex[:6].upper()}"
    tournament.status = Tournament.Status.ONGOING
    tournament.save(update_fields=["status", "start_code"])
    return rounds_matches[1]


def _advance_winner(match: Match, winner_team):
    nxt = match.next_match
    if not nxt:
        return
    if match.bracket_slot % 2 == 1:
        nxt.team_a = winner_team
        nxt.save(update_fields=["team_a"])
    else:
        nxt.team_b = winner_team
        nxt.save(update_fields=["team_b"])
