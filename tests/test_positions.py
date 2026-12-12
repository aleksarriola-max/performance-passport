from pipeline import positions as P


def ev(t, period, minute, second=0, **extra):
    e = {"type": {"name": t}, "period": period, "minute": minute, "second": second}
    e.update(extra)
    return e


def test_every_statsbomb_position_maps():
    assert set(P.POSITION_TO_GROUP.values()) == set(P.GROUPS)


def test_on_pitch_minutes_with_sub_red_and_stoppage():
    events = [
        ev("Starting XI", 1, 0, tactics={"lineup": [{"player": {"id": 1}}, {"player": {"id": 2}}]}),
        ev("Pass", 1, 47, 0),                 # first half ends at 47:00
        ev("Pass", 2, 45, 0),
        ev("Substitution", 2, 60, 0, player={"id": 1}, substitution={"replacement": {"id": 3}}),
        ev("Foul Committed", 2, 80, 0, player={"id": 2}, foul_committed={"card": {"name": "Red Card"}}),
        ev("Pass", 2, 95, 0),                 # second half ends at 95:00
    ]
    m = P.on_pitch_minutes(events)
    assert m[1] == 47 + 15          # whole first half incl. stoppage, then 45->60
    assert m[2] == 47 + 35          # sent off at 80
    assert m[3] == 35               # on at 60, to 95


def test_shootout_ignored():
    events = [
        ev("Starting XI", 1, 0, tactics={"lineup": [{"player": {"id": 1}}]}),
        ev("Pass", 1, 45), ev("Pass", 2, 90), ev("Pass", 3, 105), ev("Pass", 4, 120),
        ev("Shot", 5, 121),
    ]
    assert P.on_pitch_minutes(events)[1] == 120
