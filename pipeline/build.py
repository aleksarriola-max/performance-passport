"""Build every passport for one competition-season.

Usage:
  python -m pipeline.build --data DATA_DIR --competition 43 --season 106 --out OUT_DIR

DATA_DIR holds the StatsBomb open-data layout (matches/, lineups/, events/).
The raw data is downloaded at run time and never committed (licence 1.2.1).
"""
import argparse
import json
import os
from collections import defaultdict

from . import positions as P
from . import metrics as M
from . import rating as R


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def match_result(m, team_id):
    hs, as_ = m["home_score"], m["away_score"]
    home = m["home_team"]["home_team_id"] == team_id
    if hs == as_:
        return "D"
    return "W" if (hs > as_) == home else "L"


def player_rows_for_match(data, m):
    mid = m["match_id"]
    events = load(os.path.join(data, "events", f"{mid}.json"))
    lineups = load(os.path.join(data, "lineups", f"{mid}.json"))
    ends = P.period_ends(events)
    played = P.on_pitch_minutes(events)

    rows = []
    gk_ids = set()
    for team in lineups:
        for pl in team["lineup"]:
            if not pl["positions"] or pl["player_id"] not in played:
                continue
            by_group = P.scale_groups(P.minutes_by_group(pl, ends), played[pl["player_id"]])
            if not by_group:
                continue
            if by_group.get("GK", 0) > 0:
                gk_ids.add(pl["player_id"])
            rows.append({"team": team, "pl": pl, "by_group": by_group})

    counts = M.match_counts(events, frozenset(gk_ids))
    out = []
    for r in rows:
        pl, team = r["pl"], r["team"]
        minutes = sum(r["by_group"].values())
        if minutes <= 0:
            continue
        c = counts.get(pl["player_id"], M._new())
        cards = [x["card_type"] for x in pl.get("cards", []) if x.get("period", 1) != 5]
        c = dict(c)
        c["red"] = 1.0 if any(x in M.CARD_RED for x in cards) else 0.0
        c["yellow"] = 0.0 if c["red"] else float(sum(1 for x in cards if x == "Yellow Card"))
        out.append({
            "match_id": mid,
            "player_id": pl["player_id"],
            "player": pl.get("player_nickname") or pl["player_name"],
            "player_full_name": pl["player_name"],
            "shirt": pl.get("jersey_number"),
            "team_id": team["team_id"],
            "team": team["team_name"],
            "result": match_result(m, team["team_id"]),
            "minutes": round(minutes, 1),
            "minutes_by_group": {k: round(v, 1) for k, v in r["by_group"].items()},
            "group": P.main_group(r["by_group"]),
            "second_group": P.second_group(r["by_group"]),
            "started": pl["positions"][0].get("start_reason") == "Starting XI",
            "counts": c,
        })
    return out, events


def build(data, comp, season, out_dir=None):
    matches = load(os.path.join(data, "matches", f"{comp}_{season}.json"))
    matches.sort(key=lambda m: (m["match_date"], m.get("kick_off") or ""))
    rows, key_events = [], {}
    for m in matches:
        r, ev = player_rows_for_match(data, m)
        rows.extend(r)
        key_events[m["match_id"]] = ev

    # stat values
    for r in rows:
        r["stats"] = R.stat_values(r["counts"], r["minutes"], r["group"])

    # match peer sets: same group, >= 45 minutes
    peers = defaultdict(list)
    for r in rows:
        if r["minutes"] >= R.MATCH_PEER_MIN:
            peers[r["group"]].append(r)
    baselines = {}
    for g, pr in peers.items():
        baselines[g] = {k: sorted(v for v in (x["stats"][k] for x in pr) if v is not None)
                        for k in R.STATS}

    for r in rows:
        g = r["group"]
        keys = [k for ks in R.components_for(g).values() for k in ks]
        r["stat_percentiles"] = {k: R.percentile(r["stats"][k], baselines[g][k]) for k in keys}
        r["peer_size"] = len(peers[g])
        r["components"] = R.component_percentiles(r["stat_percentiles"], g)
        r["rating"] = R.weighted(r["components"], g)

    # rating 1.1 scale: percentile of the weighted average within the peer set
    peer_w = defaultdict(list)
    for r in rows:
        if r["minutes"] >= R.MATCH_PEER_MIN and r["rating"]:
            peer_w[r["group"]].append(r["rating"]["weighted"])
    for r in rows:
        g, c = r["group"], r["counts"]
        if r["minutes"] < R.MIN_MINUTES_TO_RATE or not r["rating"]:
            r["score"] = None
        else:
            scaled = R.scaled_score(r["rating"]["weighted"], peer_w[g])
            r["rating"].update(R.finalize(scaled, g, c["yellow"], c["red"], c["goals"], c["assists"]))
            r["score"] = r["rating"]["score"]
        r["decisive"] = R.decisive(c, g)
        r["verdict"] = R.verdict(r["score"], r["decisive"], r["minutes"])
        r["short_sample"] = r["minutes"] < R.MATCH_PEER_MIN
    baselines["_weighted"] = {g: sorted(v) for g, v in peer_w.items()}

    by_match = defaultdict(list)
    for r in rows:
        by_match[r["match_id"]].append(r)
    for mid, mr in by_match.items():
        for r in mr:
            team_rows = [x for x in mr if x["team_id"] == r["team_id"]]
            r["flags"] = R.flags(r, team_rows, mr)

    result = {"matches": matches, "rows": rows, "peers": {g: len(v) for g, v in peers.items()},
              "baselines": baselines}
    if out_dir:
        write(out_dir, comp, season, result)
    return result


def write(out_dir, comp, season, res):
    base = os.path.join(out_dir, f"{comp}_{season}")
    os.makedirs(os.path.join(base, "passports"), exist_ok=True)
    slim = lambda r: {k: v for k, v in r.items()}
    with open(os.path.join(base, "matches.json"), "w") as f:
        json.dump(res["matches"], f)
    by_match = defaultdict(list)
    for r in res["rows"]:
        by_match[r["match_id"]].append(slim(r))
    for mid, mr in by_match.items():
        with open(os.path.join(base, "passports", f"{mid}.json"), "w") as f:
            json.dump(mr, f)
    with open(os.path.join(base, "baselines.json"), "w") as f:
        json.dump({"rating_version": R.RATING_VERSION, "peer_sizes": res["peers"],
                   "baselines": res["baselines"]}, f)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--competition", type=int, required=True)
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    res = build(a.data, a.competition, a.season, a.out)
    print(f"{len(res['matches'])} matches, {len(res['rows'])} player-matches, peers {res['peers']}")
