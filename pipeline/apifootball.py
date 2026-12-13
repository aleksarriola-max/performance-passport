"""Lighter passports for recent matches, from API-Football (v3, free plan).

API-Football gives per-player match totals (minutes, passes, shots, duels,
tackles, dribbles, goals, saves...) but no event locations and no xG. So these
passports have no pitch map, and the stats it does not record are left out of
the score rather than counted as zero.

Raw API responses stay in the build cache and are never published; the site
only shows the derived passports.
"""
import json
import os
from collections import defaultdict

from .metrics import _new

GROUP = {"G": "GK", "D": "CB", "M": "CM", "F": "ST"}
LITE_GROUP_NAMES = {"GK": "goalkeeper", "CB": "defender", "CM": "midfielder", "ST": "forward"}

# Stats the API does not provide: left out of the score, not counted as zero.
UNAVAILABLE = ["prog_passes", "final_third_passes", "box_passes", "prog_carries", "final_third_carries",
               "xa", "sca", "recoveries", "blk_clr", "np_xg", "goals_prevented", "gk_long_acc", "gk_sweeper"]


def _n(v):
    try:
        return float(v) if v is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


def _accurate(passes):
    """passes.accuracy is a count of accurate passes ('31') or sometimes a percentage ('84%')."""
    total, acc = _n(passes.get("total")), passes.get("accuracy")
    if isinstance(acc, str) and acc.endswith("%"):
        return round(total * _n(acc[:-1]) / 100.0)
    return min(_n(acc), total)


def fixture_meta(fx, comp_name, season_label):
    f, lg, tm, g = fx["fixture"], fx["league"], fx["teams"], fx["goals"]
    pen = (fx.get("score") or {}).get("penalty") or {}
    return {
        "match_id": f["id"],
        "match_date": f["date"][:10],
        "kick_off": f["date"][11:16],
        "competition_stage": {"name": (lg.get("round") or "").replace("Regular Season - ", "Matchday ")},
        "matchday": None,
        "home_team": {"home_team_id": tm["home"]["id"], "home_team_name": tm["home"]["name"]},
        "away_team": {"away_team_id": tm["away"]["id"], "away_team_name": tm["away"]["name"]},
        "home_score": g["home"], "away_score": g["away"],
        "penalties": [pen["home"], pen["away"]] if pen.get("home") is not None else None,
        "stadium": {"name": ((f.get("venue") or {}).get("name") or "")},
        "competition": {"competition_name": comp_name},
        "season": {"season_name": season_label},
    }


def _result(meta, team_id):
    hs, as_ = meta["home_score"], meta["away_score"]
    if hs == as_:
        return "D"
    home = meta["home_team"]["home_team_id"] == team_id
    return "W" if (hs > as_) == home else "L"


def player_rows(fx, players_response, comp_name, season_label):
    """One fixture's /fixtures/players response -> pipeline rows."""
    meta = fixture_meta(fx, comp_name, season_label)
    rows = []
    for team in players_response:
        tid, tname = team["team"]["id"], team["team"]["name"]
        for entry in team["players"]:
            st = (entry.get("statistics") or [{}])[0]
            games = st.get("games") or {}
            minutes = _n(games.get("minutes"))
            if minutes <= 0:
                continue
            group = GROUP.get(games.get("position"), "CM")
            c = _new()
            passes, shots = st.get("passes") or {}, st.get("shots") or {}
            goals, tackles = st.get("goals") or {}, st.get("tackles") or {}
            duels, dribbles = st.get("duels") or {}, st.get("dribbles") or {}
            fouls, cards, pen = st.get("fouls") or {}, st.get("cards") or {}, st.get("penalty") or {}
            c["passes"] = _n(passes.get("total"))
            c["passes_completed"] = _accurate(passes)
            c["key_passes"] = _n(passes.get("key"))
            c["assists"] = _n(goals.get("assists"))
            c["goals"] = _n(goals.get("total"))
            c["pen_goals"] = _n(pen.get("scored"))
            c["np_goals"] = max(0.0, c["goals"] - c["pen_goals"])
            c["shots"] = max(0.0, _n(shots.get("total")) - _n(pen.get("scored")) - _n(pen.get("missed")))
            c["shots_on_target"] = min(c["shots"], max(0.0, _n(shots.get("on")) - _n(pen.get("scored"))))
            c["tackles"] = _n(tackles.get("total"))
            c["interceptions"] = _n(tackles.get("interceptions"))
            c["blocks"] = _n(tackles.get("blocks"))
            won, total = _n(duels.get("won")), _n(duels.get("total"))
            c["ground_duels_won"], c["ground_duels_lost"] = won, max(0.0, total - won)
            c["dribbles"] = _n(dribbles.get("attempts"))
            c["dribbles_completed"] = _n(dribbles.get("success"))
            c["dribbled_past"] = _n(dribbles.get("past"))
            c["fouls_committed"], c["fouls_won"] = _n(fouls.get("committed")), _n(fouls.get("drawn"))
            c["red"] = 1.0 if _n(cards.get("red")) else 0.0
            c["yellow"] = 0.0 if c["red"] else min(1.0, _n(cards.get("yellow")))
            if group == "GK":
                saves, conceded = _n(goals.get("saves")), _n(goals.get("conceded"))
                c["gk_saves"], c["gk_goals_conceded_on_target"] = saves, conceded
                c["gk_on_target_faced"] = saves + conceded
            name = (entry.get("player") or {}).get("name") or "Unknown"
            rows.append({
                "match_id": meta["match_id"], "player_id": entry["player"]["id"],
                "player": name, "player_full_name": name, "shirt": games.get("number"),
                "team_id": tid, "team": tname, "result": _result(meta, tid),
                "minutes": minutes, "minutes_by_group": {group: minutes},
                "group": group, "second_group": None, "started": not games.get("substitute", False),
                "counts": c, "unavailable": UNAVAILABLE,
            })
    return meta, rows


def load_store(store):
    """Fixtures and player responses saved by scripts/collect_api_football.py."""
    with open(os.path.join(store, "meta.json")) as f:
        info = json.load(f)
    with open(os.path.join(store, "fixtures.json")) as f:
        fixtures = {fx["fixture"]["id"]: fx for fx in json.load(f)}
    players = {}
    pdir = os.path.join(store, "players")
    if os.path.isdir(pdir):
        for name in os.listdir(pdir):
            with open(os.path.join(pdir, name)) as f:
                players[int(name.split(".")[0])] = json.load(f)
    return info, fixtures, players


def build_rows(store):
    info, fixtures, players = load_store(store)
    metas, rows = [], []
    for fid, resp in players.items():
        if fid in fixtures and resp:
            meta, r = player_rows(fixtures[fid], resp, info["name"], info["season_label"])
            metas.append(meta)
            rows.extend(r)
    metas.sort(key=lambda m: (m["match_date"], m["kick_off"]))
    return info, metas, rows
