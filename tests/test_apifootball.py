"""API-Football adapter and the lite export, on responses shaped like API-Football v3."""
import json
import os
import random

from pipeline import apifootball as AF
from pipeline import export as E


def fixture(fid, home, away, hs, as_, date):
    return {
        "fixture": {"id": fid, "date": f"{date}T15:00:00+00:00", "venue": {"name": "Stadium"},
                    "status": {"short": "FT"}},
        "league": {"id": 39, "name": "Premier League", "season": 2024, "round": "Regular Season - 3"},
        "teams": {"home": {"id": home, "name": f"Team {home}"}, "away": {"id": away, "name": f"Team {away}"}},
        "goals": {"home": hs, "away": as_},
        "score": {"penalty": {"home": None, "away": None}},
    }


def player(pid, pos, minutes, rnd, goals=0, assists=0, sub=False):
    return {
        "player": {"id": pid, "name": f"Player {pid}"},
        "statistics": [{
            "games": {"minutes": minutes, "number": pid % 30, "position": pos, "rating": "7.0", "substitute": sub},
            "shots": {"total": rnd.randint(0, 4), "on": rnd.randint(0, 2)},
            "goals": {"total": goals or None, "conceded": rnd.randint(0, 2) if pos == "G" else 0,
                      "assists": assists or None, "saves": rnd.randint(0, 5) if pos == "G" else None},
            "passes": {"total": rnd.randint(20, 70), "key": rnd.randint(0, 3), "accuracy": str(rnd.randint(15, 20))},
            "tackles": {"total": rnd.randint(0, 5), "blocks": rnd.randint(0, 2), "interceptions": rnd.randint(0, 3)},
            "duels": {"total": rnd.randint(4, 15), "won": rnd.randint(0, 4)},
            "dribbles": {"attempts": rnd.randint(0, 4), "success": rnd.randint(0, 2), "past": None},
            "fouls": {"drawn": 1, "committed": 1},
            "cards": {"yellow": 0, "red": 0},
            "penalty": {"won": None, "commited": None, "scored": 0, "missed": 0, "saved": None},
        }],
    }


def team(tid, base, rnd, scorer=None):
    positions = ["G"] + ["D"] * 4 + ["M"] * 4 + ["F"] * 2
    ps = [player(base + i, pos, 90, rnd, goals=1 if scorer == i else 0) for i, pos in enumerate(positions)]
    return {"team": {"id": tid, "name": f"Team {tid}"}, "players": ps}


def make_store(tmp, n=12):
    rnd = random.Random(7)
    store = os.path.join(tmp, "39_2024")
    os.makedirs(os.path.join(store, "players"))
    fixtures = []
    for i in range(n):
        fid = 1000 + i
        fixtures.append(fixture(fid, 1 + i % 4, 5 + i % 4, 1, 0, f"2024-09-{10 + i:02d}"))
        resp = [team(1 + i % 4, 100 * (1 + i % 4), rnd, scorer=10), team(5 + i % 4, 100 * (5 + i % 4), rnd)]
        with open(os.path.join(store, "players", f"{fid}.json"), "w") as f:
            json.dump(resp, f)
    with open(os.path.join(store, "fixtures.json"), "w") as f:
        json.dump(fixtures, f)
    with open(os.path.join(store, "meta.json"), "w") as f:
        json.dump({"key": "AF_39_2024", "name": "Premier League", "season_label": "2024/25",
                   "league": 39, "season": 2024, "order": 0}, f)
    return store


def test_accuracy_count_or_percentage():
    assert AF._accurate({"total": 40, "accuracy": "31"}) == 31
    assert AF._accurate({"total": 40, "accuracy": "75%"}) == 30
    assert AF._accurate({"total": 10, "accuracy": None}) == 0


def test_rows_from_one_fixture():
    rnd = random.Random(1)
    fx = fixture(1, 1, 2, 2, 1, "2024-08-17")
    resp = [team(1, 100, rnd, scorer=9), team(2, 200, rnd)]
    meta, rows = AF.player_rows(fx, resp, "Premier League", "2024/25")
    assert meta["competition_stage"]["name"] == "Matchday 3"
    assert len(rows) == 22
    gk = next(r for r in rows if r["group"] == "GK")
    assert gk["counts"]["gk_on_target_faced"] == gk["counts"]["gk_saves"] + gk["counts"]["gk_goals_conceded_on_target"]
    scorer = next(r for r in rows if r["player_id"] == 109)
    assert scorer["counts"]["goals"] == 1 and scorer["result"] == "W"


def test_lite_export_end_to_end(tmp_path):
    store = make_store(str(tmp_path))
    out = str(tmp_path / "site")
    idx = E.export_lite(store, out)
    assert idx["competition"]["kind"] == "league-lite"
    assert idx["competition"]["matches"] == 12
    assert idx["group_names"]["CB"] == "defender"
    m = json.load(open(os.path.join(out, "AF_39_2024", "match", "1000.json")))
    p = next(x for x in m["passports"] if x["group"] == "CM")
    assert p["pitch"] == []
    assert p["stat_percentiles"]["np_xg"] is None        # not recorded: left out, not zero
    assert p["stat_percentiles"]["pass_acc"] is not None
    assert 0 <= p["score"] <= 100
    assert os.path.exists(os.path.join(out, "AF_39_2024", "players_index.json"))


def test_collector_picks_newest_allowed_season_and_respects_budget(tmp_path, monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("collect", "scripts/collect_api_football.py")
    C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
    year = C.dt.date.today().year
    calls = []

    class Fake:
        used, budget = 0, 6
        def get(self, path, **p):
            if self.used >= self.budget:
                raise C.Budget()
            self.used += 1
            calls.append((path, p))
            if path == "fixtures":
                if p["season"] > year - 2:
                    return {"errors": {"plan": "Free plans do not have access to this season"}, "results": 0}
                return {"errors": [], "results": 3, "response": [
                    fixture(i, 1, 2, 1, 0, f"2024-09-1{i}") for i in range(1, 4)]}
            return {"errors": [], "response": [{"team": {"id": 1, "name": "A"}, "players": []}]}

    client = Fake()
    try:
        C.collect_league(client, str(tmp_path), 39, 0)
    except C.Budget:
        pass
    assert [c[1]["season"] for c in calls if c[0] == "fixtures"] == [year, year - 1, year - 2]
    assert client.used <= client.budget
    meta = json.load(open(tmp_path / f"39_{year - 2}" / "meta.json"))
    assert meta["key"] == f"AF_39_{year - 2}"
    assert len(os.listdir(tmp_path / f"39_{year - 2}" / "players")) == 3
