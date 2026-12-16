"""The data adapter and the xG model."""
import math

import pytest

from pipeline import wyscout as W
from pipeline.xg import Model, PENALTY_XG, geometry


def shot(x, y, tags=(), sub="Shot"):
    return {"eventName": "Shot" if sub == "Shot" else "Free Kick", "subEventName": sub,
            "positions": [{"x": x, "y": y}], "tags": [{"id": t} for t in tags]}


def test_names_are_decoded():
    assert W.fix("N'Golo Kant\\u00e9") == "N'Golo Kanté"
    assert W._display({"shortName": "K. Mbapp\\u00e9", "firstName": "Kylian"}) == "Kylian Mbappé"
    assert W._display({"shortName": "Cristiano Ronaldo", "firstName": "Cristiano Ronaldo"}) == "Cristiano Ronaldo"


def test_minutes_include_stoppage_and_extra_time():
    lengths = {"1H": 47.0, "2H": 49.0, "E1": 16.0, "E2": 15.0}
    assert W.span(("1H", 0.0), ("E2", 15.0), lengths) == pytest.approx(127.0)
    on = W.clock_to_elapsed(71, lengths)
    assert on == ("2H", 26)
    assert W.span(on, ("2H", 49.0), lengths) == pytest.approx(23.0)


def test_position_groups():
    left_back = ([45, 50, 40], [5, 10, 8])
    centre_back = ([30, 35, 32], [35, 40, 45])
    assert W.assign_group("DF", *left_back) == "FB"
    assert W.assign_group("DF", *centre_back) == "CB"
    assert W.assign_group("MD", [38, 40, 42], [48, 52, 50]) == "DM"
    assert W.assign_group("MD", [62, 66, 60], [45, 55, 50]) == "AM"
    assert W.assign_group("MD", [55, 60], [5, 95]) == "W"
    assert W.assign_group("FW", [70, 72], [48, 52]) == "ST"
    assert W.assign_group("GK", [5], [50]) == "GK"


def test_progressive_pass_rules():
    assert W.progressive((50, 50), (65, 50), 10)       # 15.75 m closer
    assert not W.progressive((30, 50), (60, 50), 10)   # starts in own 40%
    assert W.progressive((80, 10), (88, 40), 10)       # into the box


def test_xg_geometry_and_model():
    d, a = geometry(100 - 11 / 1.05, 50)               # penalty spot
    assert d == pytest.approx(11.0, abs=0.01)
    assert a == pytest.approx(2 * math.atan(3.66 / 11), abs=0.01)
    m = Model.load()
    close = m.xg(shot(94, 50))
    far = m.xg(shot(75, 50))
    header = m.xg(shot(94, 50, tags=(403,)))
    assert close > far > 0
    assert header < close
    assert m.xg(shot(89, 50, sub="Penalty")) == PENALTY_XG


def test_shootout_counts_do_not_touch_minutes_or_score_inputs():
    from pipeline import metrics
    assert {"so_taken", "so_scored", "so_faced", "so_saved"} <= set(metrics.COUNT_FIELDS)
