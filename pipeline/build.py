"""Build every passport for one competition.

Usage:
  python -m pipeline.build --data DATA_DIR --competition World_Cup --out OUT_DIR

DATA_DIR holds the public soccer-logs dataset (Pappalardo et al. 2019,
CC BY 4.0): matches_<comp>.json, events_<comp>.json, players.json, teams.json.
"""
import argparse
import json
import os
from collections import defaultdict

from . import rating as R
from . import wyscout as W
from .xg import Model


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_source(data, comp):
    matches = load(os.path.join(data, f"matches_{comp}.json"))
    events = load(os.path.join(data, f"events_{comp}.json"))
    players = {p["wyId"]: p for p in load(os.path.join(data, "players.json"))}
    teams = {t["wyId"]: t for t in load(os.path.join(data, "teams.json"))}
    by_match = defaultdict(list)
    for e in events:
        by_match[e["matchId"]].append(e)
    return matches, by_match, players, teams


def build(data, comp, out_dir=None):
    matches, events, players, teams = load_source(data, comp)
    model = Model.load()
    metas, rows = [], []
    for m in matches:
        meta, r = W.match_rows(m, events[m["wyId"]], players, teams, model, comp)
        metas.append(meta)
        rows.extend(r)
    metas.sort(key=lambda m: (m["match_date"], m["kick_off"]))
    res = score_rows(metas, rows)
    res["events"] = events
    if out_dir:
        write(out_dir, comp, res)
    return res


def score_rows(matches, rows):
    """Percentiles, Passport Score, verdict and flags for every row (rating 1.1)."""
    for r in rows:
        r["stats"] = R.stat_values(r["counts"], r["minutes"], r["group"])
        for k in r.get("unavailable", ()):   # stats this source does not record
            r["stats"][k] = None

    peers = defaultdict(list)
    for r in rows:
        if r["minutes"] >= R.MATCH_PEER_MIN:
            peers[r["group"]].append(r)
    baselines = {g: {k: sorted(v for v in (x["stats"][k] for x in pr) if v is not None) for k in R.STATS}
                 for g, pr in peers.items()}

    for r in rows:
        g = r["group"]
        keys = [k for ks in R.components_for(g).values() for k in ks]
        r["stat_percentiles"] = {k: R.percentile(r["stats"][k], baselines[g][k]) for k in keys}
        r["peer_size"] = len(peers[g])
        r["components"] = R.component_percentiles(r["stat_percentiles"], g)
        r["rating"] = R.weighted(r["components"], g)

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
    for mr in by_match.values():
        for r in mr:
            r["flags"] = R.flags(r, [x for x in mr if x["team_id"] == r["team_id"]], mr)

    return {"matches": matches, "rows": rows, "peers": {g: len(v) for g, v in peers.items()},
            "baselines": baselines}


def write(out_dir, comp, res):
    base = os.path.join(out_dir, comp)
    os.makedirs(os.path.join(base, "passports"), exist_ok=True)
    by_match = defaultdict(list)
    for r in res["rows"]:
        by_match[r["match_id"]].append(r)
    for mid, mr in by_match.items():
        with open(os.path.join(base, "passports", f"{mid}.json"), "w") as f:
            json.dump(mr, f)
    with open(os.path.join(base, "matches.json"), "w") as f:
        json.dump(res["matches"], f)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--competition", default="World_Cup")
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    res = build(a.data, a.competition, a.out)
    print(f"{len(res['matches'])} matches, {len(res['rows'])} player-matches, peers {res['peers']}")
