"""Spec Section 4.1-4.3: the worked examples and edge cases must pass before any page shows a score."""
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


# ---------------------------------------------------------------- 4.1 / 4.2
def test_worked_example_1_central_midfielder():
    comps = {"Passing": 91, "Progression": 88, "Creation": 84, "Defending": 79, "Finishing": 30}
    s = R.score(comps, "CM")
    assert s["weighted"] == pytest.approx(80.5)
    assert s["score"] == 81  # round half up, not Python's banker's rounding
    c = counts(progressive_passes=9, progressive_carries=7, key_passes=2, xa=0.31)
    assert R.verdict(s["score"], R.decisive(c, "CM")) == "EXCELLENT"
    me = row("CM", c, 81)
    other = row("W", counts(progressive_passes=5, progressive_carries=6), 60, team="B")
    assert "Ran the game" in R.flags(me, [me], [me, other])


def test_worked_example_2_striker():
    comps = {"Passing": 28, "Progression": 35, "Creation": 22, "Defending": 40, "Finishing": 38}
    s = R.score(comps, "ST")
    assert s["weighted"] == pytest.approx(32.95)
    assert s["score"] == 33
    c = counts(shots=2, shots_on_target=0, np_xg=0.18, key_passes=0, passes=14)
    assert R.verdict(s["score"], R.decisive(c, "ST")) == "OFF DAY"
    me = row("ST", c, 33, result="L")
    assert "Invisible in attack" in R.flags(me, [me], [me])


# ---------------------------------------------------------------- 4.3 edge cases
def _comps_for(target, group="CB"):
    # every component at the same percentile gives exactly that weighted score
    return {k: target for k in R.WEIGHTS[group]}


def test_high_score_without_decisive_is_excellent():
    s = R.score(_comps_for(87), "CB")
    c = counts(decisive_def=2)
    assert s["score"] == 87
    assert R.verdict(s["score"], R.decisive(c, "CB")) == "EXCELLENT"


def test_high_score_with_three_decisive_actions_is_statement():
    c = counts(decisive_def=3)
    why = R.decisive(c, "CB")
    assert why == ["3 decisive defensive actions"]
    assert R.verdict(87, why) == "STATEMENT GAME"


def test_red_card_penalty_and_rounding():
    comps = {"Passing": 64.4, "Progression": 64.4, "Creation": 64.4, "Defending": 64.4, "Finishing": 64.4}
    s = R.score(comps, "W", red=1)
    assert s["penalty"] == 10
    assert s["score"] == 54
    assert R.verdict(s["score"], []) == "QUIET GAME"


def test_second_yellow_counts_as_red_only():
    s = R.score(_comps_for(70, "W"), "W", yellow=0, red=1)
    assert s["penalty"] == 10


def test_floor_at_zero():
    s = R.score(_comps_for(6, "W"), "W", red=1)
    assert s["score"] == 0


def test_short_sample_not_rated():
    assert R.verdict(None, []) == "NOT RATED"
    assert R.MIN_MINUTES_TO_RATE == 15


def test_missing_stat_is_left_out_of_component():
    # central midfielder with zero shots: shots on target % cannot be computed
    v = R.stat_values(counts(passes=40, passes_completed=36), 90)
    assert v["sot_pct"] is None
    pct = {"shots": 20, "np_xg": 20, "goals": 40, "sot_pct": None}
    comp = R.component_percentiles(pct, "CM")
    assert comp["Finishing"] == round((20 + 20 + 40) / 3)


def test_missing_component_weight_shared_pro_rata():
    comps = {"Shot-stopping": None, "Distribution": 80, "Claiming": 50, "Sweeping": 50}
    s = R.score(comps, "GK")
    # 80*25/40 + 50*10/40 + 50*5/40 = 50 + 12.5 + 6.25
    assert s["weighted"] == pytest.approx(68.75)
    assert s["missing_components"] == ["Shot-stopping"]


# ---------------------------------------------------------------- percentile method
def test_percentile_midrank_ties():
    peers = [0, 0, 0, 1, 2]
    assert R.percentile(0, peers) == 30   # (0 + 0.5*3)/5
    assert R.percentile(2, peers) == 90   # (4 + 0.5)/5
    assert R.percentile(None, peers) is None


def test_round_half_up():
    assert R.round_half_up(80.5) == 81
    assert R.round_half_up(32.95) == 33
    assert R.round_half_up(54.4) == 54


def test_weights_sum_to_100():
    for g, w in R.WEIGHTS.items():
        assert sum(w.values()) == 100, g
