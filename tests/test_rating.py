"""Rating 1.1 rules. The spec's worked examples and edge cases, adapted to the
1.1 scale (score = percentile of the weighted average within the position group)."""
import pytest

from pipeline import rating as R
from pipeline.metrics import _new


def counts(**kw):
    c = _new()
    c.update({k: float(v) for k, v in kw.items()})
    return c


def row(group, cnt, score, minutes=90, result="W", team="A"):
    return {"group": group, "counts": cnt, "score": score, "minutes": minutes,
            "result": result, "team_id": team}


# ---------------------------------------------------------------- weighted average
def test_weighted_average_central_midfielder():
    comps = {"Passing": 91, "Progression": 88, "Creation": 84, "Defending": 79,
             "Finishing": 30, "Goals & assists": 47}
    w = R.weighted(comps, "CM")
    # 91*.25 + 88*.20 + 84*.20 + 79*.20 + 30*.05 + 47*.10
    assert w["weighted"] == pytest.approx(22.75 + 17.6 + 16.8 + 15.8 + 1.5 + 4.7)


def test_weights_sum_to_100():
    for g, w in R.WEIGHTS.items():
        assert sum(w.values()) == 100, g


def test_strikers_weighted_most_on_goals_midfielders_on_assists():
    assert R.WEIGHTS["ST"]["Goals & assists"] == max(w.get("Goals & assists", 0) for w in R.WEIGHTS.values())
    assert R.GA_SPLIT["ST"]["goals"] > R.GA_SPLIT["ST"]["assists"]
    for g in ("CM", "AM"):
        assert R.GA_SPLIT[g]["assists"] > R.GA_SPLIT[g]["goals"]
    assert "Goals & assists" not in R.WEIGHTS["GK"]


def test_goal_contributions_are_per_match_and_position_weighted():
    v = R.stat_values(counts(goals=3), 141, "ST")
    assert v["ga_points"] == pytest.approx(2.1)        # 3 x 0.70, not stretched per 90
    v = R.stat_values(counts(assists=1), 90, "CM")
    assert v["ga_points"] == pytest.approx(0.7)
    v = R.stat_values(counts(goals=1), 90, "CM")
    assert v["ga_points"] == pytest.approx(0.3)


def test_goals_no_longer_counted_in_finishing():
    assert "goals" not in R.COMPONENTS["Finishing"]


# ---------------------------------------------------------------- finalize
def test_round_half_up_after_scaling():
    assert R.finalize(80.5, "CM")["score"] == 81


def test_red_card_costs_ten_points_on_visible_scale():
    f = R.finalize(64.4, "W", red=1)
    assert f["penalty"] == 10 and f["score"] == 54


def test_second_yellow_counts_as_red_only():
    assert R.finalize(70, "W", yellow=0, red=1)["penalty"] == 10
    assert R.finalize(70, "W", yellow=1)["penalty"] == 2


def test_floor_and_cap():
    assert R.finalize(6, "W", red=1)["score"] == 0
    assert R.finalize(95, "GK", goals=1)["score"] == 100


def test_hundred_needs_top_tenth_of_a_percent():
    assert R.finalize(99.95, "ST")["score"] == 100
    assert R.finalize(99.6, "ST")["score"] == 99
    assert R.finalize(95, "GK", goals=1)["score"] == 100


def test_goalkeeper_bonus_for_goal_or_assist():
    f = R.finalize(60, "GK", goals=1, assists=1)
    assert f["bonus"] == 20 and f["score"] == 80
    assert R.finalize(60, "CB", goals=1)["bonus"] == 0  # outfield players are ranked, not bonused


def test_goalkeeper_goal_is_decisive():
    assert R.decisive(counts(goals=1), "GK") == ["1 goal"]


# ---------------------------------------------------------------- verdicts
def test_bands():
    assert R.verdict(96, ["1 goal"]) == "STATEMENT GAME"
    assert R.verdict(96, []) == "EXCELLENT"
    assert R.verdict(85, []) == "EXCELLENT"
    assert R.verdict(84, []) == "SOLID"
    assert R.verdict(60, []) == "SOLID"
    assert R.verdict(59, []) == "QUIET GAME"
    assert R.verdict(30, []) == "QUIET GAME"
    assert R.verdict(29, []) == "OFF DAY"
    assert R.verdict(None, []) == "NOT RATED"


def test_short_sample_cannot_be_statement():
    assert R.verdict(99, ["2 goals"], minutes=34) == "EXCELLENT"
    assert R.verdict(99, ["2 goals"], minutes=45) == "STATEMENT GAME"


def test_three_decisive_defensive_actions():
    assert R.decisive(counts(decisive_def=3), "CB") == ["3 decisive defensive actions"]
    assert R.decisive(counts(decisive_def=2), "CB") == []


# ---------------------------------------------------------------- missing data
def test_missing_stat_is_left_out_of_component():
    v = R.stat_values(counts(passes=40, passes_completed=36), 90, "CM")
    assert v["sot_pct"] is None
    comp = R.component_percentiles({"shots": 20, "np_xg": 20, "sot_pct": None}, "CM")
    assert comp["Finishing"] == 20


def test_missing_component_weight_shared_pro_rata():
    w = R.weighted({"Shot-stopping": None, "Distribution": 80, "Sweeping": 50}, "GK")
    assert w["weighted"] == pytest.approx(80 * 25 / 35 + 50 * 10 / 35)
    assert w["missing_components"] == ["Shot-stopping"]


# ---------------------------------------------------------------- flags
def test_ran_the_game_flag():
    me = row("CM", counts(progressive_passes=9, progressive_carries=7), 81)
    other = row("W", counts(progressive_passes=5, progressive_carries=6), 60, team="B")
    assert "Ran the game" in R.flags(me, [me], [me, other])


def test_invisible_in_attack_uses_shots_on_target():
    me = row("ST", counts(shots=2, shots_on_target=0, key_passes=0), 33, result="L")
    assert "Invisible in attack" in R.flags(me, [me], [me])


# ---------------------------------------------------------------- percentile method
def test_percentile_midrank_ties():
    peers = [0, 0, 0, 1, 2]
    assert R.percentile(0, peers) == 30
    assert R.percentile(2, peers) == 90
    assert R.percentile(None, peers) is None
