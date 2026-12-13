"""Export site-ready static JSON (hosting decision E: no database).

Layout written to OUT/<comp>_<season>/:
  index.json         competition, matches, best passports, peer sizes, source
  match/<id>.json    every passport in the match
  players.json       per-player form (match by match) and season passport

Licence note: only derived numbers are exported (scores, percentiles,
per-match counts). No per-event rows or coordinates until StatsBomb confirms
the pitch map is allowed (decision A).
"""
import argparse
import datetime as dt
import json
import os
from collections import defaultdict

from . import build as B
from . import positions as P
from . import rating as R
from .metrics import COUNT_FIELDS
from . import pitchmap as PM
from multiprocessing import Pool


def reason(r):
    """One-sentence reason from fixed templates (spec 8.2). States only numbers."""
    c, v = r["counts"], r["verdict"]
    if v == "NOT RATED":
        return f"Played {int(r['minutes'])} minutes: not enough to rate."
    lines = r["rating"]["lines"]
    best = max(lines, key=lambda l: l["percentile"])
    worst = min(lines, key=lambda l: l["percentile"])
    bits = []
    if c["goals"] or c["assists"]:
        ga = []
        if c["goals"]:
            ga.append(f"{int(c['goals'])} goal{'s' if c['goals'] != 1 else ''}")
        if c["assists"]:
            ga.append(f"{int(c['assists'])} assist{'s' if c['assists'] != 1 else ''}")
        bits.append(" and ".join(ga) + ".")
    bits.append(f"Best: {best['component']} ({best['percentile']}th percentile).")
    if v in ("QUIET GAME", "OFF DAY", "SOLID") and worst["percentile"] < 40:
        bits.append(f"Weakest: {worst['component']} ({worst['percentile']}th).")
    if r["rating"].get("penalty"):
        bits.append(f"Card: minus {r['rating']['penalty']}.")
    if r["rating"].get("bonus"):
        bits.append(f"Goalkeeper bonus: plus {r['rating']['bonus']}.")
    if r["short_sample"]:
        bits.append(f"Short sample: {int(r['minutes'])} minutes.")
    return " ".join(bits)


def card(r):
    return {k: r[k] for k in ("player_id", "player", "shirt", "team", "team_id", "group",
                              "minutes", "started", "score", "verdict", "flags", "short_sample")}


def opponent(m, team):
    h, a = m["home_team"]["home_team_name"], m["away_team"]["away_team_name"]
    return a if team == h else h


def match_meta(m):
    return {
        "match_id": m["match_id"], "date": m["match_date"], "kick_off": m.get("kick_off"),
        "stage": m["competition_stage"]["name"],
        "home": m["home_team"]["home_team_name"], "away": m["away_team"]["away_team_name"],
        "home_score": m["home_score"], "away_score": m["away_score"],
        "stadium": (m.get("stadium") or {}).get("name"),
    }


def best_key(r):
    return (r["score"], r["rating"]["weighted"] if r["rating"] else 0)


def season_passports(rows):
    """Season peer set (spec 3.3): tournament per-90 numbers, players with 270+ minutes."""
    agg = {}
    for r in rows:
        a = agg.setdefault(r["player_id"], {"player": r["player"], "team": r["team"],
                                            "minutes": 0.0, "by_group": defaultdict(float),
                                            "counts": {k: 0.0 for k in COUNT_FIELDS}})
        a["minutes"] += r["minutes"]
        for g, m in r["minutes_by_group"].items():
            a["by_group"][g] += m
        for k in COUNT_FIELDS:
            a["counts"][k] += r["counts"].get(k, 0.0)
    for a in agg.values():
        a["group"] = P.main_group(a["by_group"])
        a["stats"] = R.stat_values(a["counts"], a["minutes"], a["group"])
        # season goal contributions are per 90 over the tournament
        a["stats"]["ga_points"] = a["stats"]["ga_points"] * 90.0 / a["minutes"]
    peers = defaultdict(list)
    for a in agg.values():
        if a["minutes"] >= R.SEASON_PEER_MIN:
            peers[a["group"]].append(a)
    for pid, a in agg.items():
        g = a["group"]
        keys = [k for ks in R.components_for(g).values() for k in ks]
        if peers[g]:
            a["stat_percentiles"] = {k: R.percentile(a["stats"][k], [x["stats"][k] for x in peers[g]]) for k in keys}
            a["components"] = R.component_percentiles(a["stat_percentiles"], g)
        else:
            a["stat_percentiles"], a["components"] = {}, {}
        a["season_peer_size"] = len(peers[g])
        a["qualifies"] = a["minutes"] >= R.SEASON_PEER_MIN
        a["by_group"] = dict(a["by_group"])
    return agg


def _render_match(job):
    data, mid, items, pitch_dir = job
    events = B.load(os.path.join(data, "events", f"{mid}.json"))
    for pid, title in items:
        PM.render(PM.key_events(events, pid), os.path.join(pitch_dir, f"{mid}_{pid}.webp"), title)
    return mid


def render_pitch_maps(data, rows, matches, base, workers=2):
    pitch_dir = os.path.join(base, "pitch")
    os.makedirs(pitch_dir, exist_ok=True)
    jobs = defaultdict(list)
    for r in rows:
        m = matches[r["match_id"]]
        title = f"{r['player']} · {r['team']} v {r['opponent']} · {m['competition_stage']['name']}"
        jobs[r["match_id"]].append((r["player_id"], title))
        r["pitch_map"] = f"pitch/{r['match_id']}_{r['player_id']}.webp"
    with Pool(workers) as pool:
        list(pool.imap_unordered(_render_match, [(data, mid, it, pitch_dir) for mid, it in jobs.items()]))


def export(data, comp, season, out_dir, commit="unknown", pitch=True):
    res = B.build(data, comp, season)
    matches = {m["match_id"]: m for m in res["matches"]}
    rows = res["rows"]
    for r in rows:
        r["reason"] = reason(r)
        r["opponent"] = opponent(matches[r["match_id"]], r["team"])

    base = os.path.join(out_dir, f"{comp}_{season}")
    os.makedirs(os.path.join(base, "match"), exist_ok=True)
    by_match = defaultdict(list)
    for r in rows:
        by_match[r["match_id"]].append(r)
    for r in rows:
        r["pitch_map"] = f"pitch/{r['match_id']}_{r['player_id']}.webp"
    if pitch:
        render_pitch_maps(data, rows, matches, base)

    m0 = res["matches"][0]
    source = {"provider": "StatsBomb Open Data", "repository": "github.com/statsbomb/open-data",
              "commit": commit, "ingested": dt.date.today().isoformat(),
              "rating_version": R.RATING_VERSION}

    index_matches = []
    for m in res["matches"]:
        mr = by_match[m["match_id"]]
        eligible = [r for r in mr if r["score"] is not None and r["minutes"] >= R.MATCH_PEER_MIN]
        best = max(eligible, key=best_key) if eligible else None
        meta = match_meta(m)
        meta["best"] = card(best) if best else None
        index_matches.append(meta)
        out = {"source": source, "match": meta,
               "passports": sorted(mr, key=lambda r: (r["team"], not r["started"], -(r["score"] or -1)))}
        with open(os.path.join(base, "match", f"{m['match_id']}.json"), "w") as f:
            json.dump(out, f, separators=(",", ":"))

    eligible = [r for r in rows if r["score"] is not None and r["minutes"] >= R.MATCH_PEER_MIN]
    best_overall = [dict(card(r), match_id=r["match_id"], opponent=r["opponent"],
                         stage=matches[r["match_id"]]["competition_stage"]["name"])
                    for r in sorted(eligible, key=best_key, reverse=True)[:12]]
    index = {
        "source": source,
        "competition": {"id": comp, "season_id": season,
                        "name": m0["competition"]["competition_name"],
                        "season": m0["season"]["season_name"],
                        "matches": len(res["matches"]),
                        "first": res["matches"][0]["match_date"],
                        "last": res["matches"][-1]["match_date"]},
        "peer_sizes": res["peers"],
        "group_names": P.GROUP_NAMES,
        "weights": R.WEIGHTS, "ga_split": R.GA_SPLIT, "bands": R.BANDS,
        "stats": {k: {"label": v[0], "kind": v[1]} for k, v in R.STATS.items()},
        "matches": index_matches,
        "best_passports": best_overall,
    }
    with open(os.path.join(base, "index.json"), "w") as f:
        json.dump(index, f, separators=(",", ":"))

    season_p = season_passports(rows)
    players = {}
    for r in sorted(rows, key=lambda r: matches[r["match_id"]]["match_date"]):
        p = players.setdefault(r["player_id"], {"player": r["player"], "team": r["team"], "form": []})
        p["form"].append({"match_id": r["match_id"], "date": matches[r["match_id"]]["match_date"],
                          "opponent": r["opponent"], "minutes": r["minutes"], "group": r["group"],
                          "score": r["score"], "verdict": r["verdict"],
                          "stage": matches[r["match_id"]]["competition_stage"]["name"]})
    comp_sum = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["score"] is not None:
            for c, v in r["components"].items():
                if v is not None:
                    comp_sum[r["player_id"]][c].append(v)
    for pid, p in players.items():
        p["avg_components"] = {c: round(sum(v) / len(v)) for c, v in comp_sum[pid].items()}
        s = season_p[pid]
        p["season"] = {k: s[k] for k in ("minutes", "group", "stats", "stat_percentiles",
                                         "components", "season_peer_size", "qualifies", "counts")}
    with open(os.path.join(base, "players.json"), "w") as f:
        json.dump({"source": source, "players": players}, f, separators=(",", ":"))
    return index


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--competition", type=int, required=True)
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--out", default="web/public/data")
    ap.add_argument("--commit", default=os.environ.get("OPEN_DATA_COMMIT", "unknown"))
    ap.add_argument("--no-pitch", action="store_true", help="skip pitch map images")
    a = ap.parse_args()
    idx = export(a.data, a.competition, a.season, a.out, a.commit, pitch=not a.no_pitch)
    print(f"exported {idx['competition']['name']} {idx['competition']['season']}: "
          f"{idx['competition']['matches']} matches -> {a.out}")
