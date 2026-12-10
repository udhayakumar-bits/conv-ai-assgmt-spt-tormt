from src.tools import results, scheduling
from src.tools.types import Status


def played(team_a, team_b, score_a, score_b, day):
    match_id = scheduling.schedule_match(
        team_a, team_b, "Delhi", day, "10:00").data["match_id"]
    results.record_score(match_id, score_a, score_b)
    return match_id


def table():
    return {t["team_name"]: t for t in results.calculate_standings().data}


def test_every_team_listed_with_zero_stats():
    standings = results.calculate_standings().data

    assert len(standings) == 7
    assert all(t["points"] == 0 and t["played"] == 0 for t in standings)


def test_win_2_draw_1_loss_0():
    played("Math Titans", "Ops Royals", 3, 1, 1)
    played("Data Capitals", "Audio Risers", 2, 2, 2)

    t = table()

    assert t["Math Titans"]["points"] == 2
    assert t["Ops Royals"]["points"] == 0
    assert t["Data Capitals"]["points"] == 1
    assert t["Audio Risers"]["points"] == 1


def test_tie_break_is_net_score_difference():
    played("Math Titans", "Ops Royals", 5, 0, 1)
    played("Data Capitals", "Audio Risers", 1, 0, 2)

    order = [t["team_name"] for t in results.calculate_standings().data]

    assert order.index("Math Titans") < order.index("Data Capitals")


def test_disputed_points_are_provisional():
    match_id = played("Math Titans", "Ops Royals", 3, 1, 1)
    results.raise_dispute(match_id, "captain", "wrong score")

    t = table()

    assert t["Math Titans"]["points"] == 2
    assert t["Math Titans"]["provisional_points"] == 2


def test_resolving_dispute_makes_points_final():
    match_id = played("Math Titans", "Ops Royals", 3, 1, 1)
    results.raise_dispute(match_id, "captain", "wrong score")
    dispute_id = results.find_open_dispute(match_id).data["dispute_id"]

    resolved = results.resolve_dispute(dispute_id, "score confirmed")

    assert resolved.status == Status.SUCCESS
    assert table()["Math Titans"]["provisional_points"] == 0


def test_only_administrator_resolves_disputes():
    match_id = played("Math Titans", "Ops Royals", 3, 1, 1)
    results.raise_dispute(match_id, "captain", "wrong score", actor_role="captain")
    dispute_id = results.find_open_dispute(match_id).data["dispute_id"]

    assert results.resolve_dispute(
        dispute_id, "ok", actor_role="captain").status == Status.FAILED


def test_cannot_record_score_twice_or_negative():
    match_id = played("Math Titans", "Ops Royals", 3, 1, 1)

    assert results.record_score(match_id, 1, 1).status == Status.FAILED
    assert results.record_score(match_id, -1, 0).status == Status.FAILED


def test_unscored_match_not_in_standings():
    scheduling.schedule_match("Math Titans", "Ops Royals", "Delhi", 1, "10:00")

    assert table()["Math Titans"]["played"] == 0
