"""Export site-ready static JSON (hosting decision E: no database).

Layout written to OUT/<comp>/:
  index.json         competition, matches, best passports, peer sizes, source
  match/<id>.json    every passport in the match
  players.json       per-player form (match by match) and season passport

Data: the public soccer-logs dataset by Pappalardo et al. (2019), CC BY 4.0.
Only derived numbers and finished images are published.
"""
import argparse
import datetime as dt
import json
import os
from collections import defaultdict

from . import build as B
from . import positions as P
from .xg import Model
from . import rating as R
from .metrics import COUNT_FIELDS
from . import pitchmap as PM
from .competitions import COMPETITIONS
from . import apifootball as AF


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
        "home_score": m["home_score"], "away_score": m["away_score"], "penalties": m.get("penalties"),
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
                                            "counts": {k: 0.0 for k in COUNT_FIELDS},
                                            "unavailable": r.get("unavailable", ())})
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
        for k in a["unavailable"]:
            a["stats"][k] = None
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
        a.pop("unavailable", None)
    return agg


def _round(o):
    """Trim floats so the published JSON stays small (3 decimals is plenty)."""
    if isinstance(o, float):
        r = round(o, 3)
        return int(r) if r == int(r) else r
    if isinstance(o, dict):
        return {k: _round(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_round(v) for v in o]
    return o


def dump(obj, path):
    with open(path, "w") as f:
        json.dump(_round(obj), f, separators=(",", ":"), ensure_ascii=False)


SOURCE = {
    "provider": "Soccer match event dataset (Pappalardo et al., 2019)",
    "licence": "CC BY 4.0",
    "licence_url": "https://creativecommons.org/licenses/by/4.0/",
    "url": "https://doi.org/10.6084/m9.figshare.c.4415000",
    "paper": "https://doi.org/10.1038/s41597-019-0247-7",
}


def export(data, comp, out_dir):
    """A competition from the open event dataset (full passports with pitch maps)."""
    res = B.build(data, comp)
    model = Model.load()
    pitch = lambda r: PM.key_events(res["events"][r["match_id"]], r["player_id"], model)
    return write_competition(res, comp, out_dir, COMPETITIONS[comp]["kind"], COMPETITIONS[comp]["order"],
                             pitch, SOURCE, P.GROUP_NAMES)


def export_lite(store, out_dir):
    """Recent matches collected from API-Football (lighter passports, no pitch maps)."""
    info, metas, rows = AF.build_rows(store)
    if not rows:
        return None
    res = B.score_rows(metas, rows)
    source = {"provider": "API-Football", "url": "https://www.api-football.com/",
              "note": "Per-player match totals; no event locations or xG."}
    return write_competition(res, info["key"], out_dir, "league-lite", 100 + info.get("order", 0),
                             lambda r: [], source, AF.LITE_GROUP_NAMES)


def write_competition(res, comp, out_dir, kind, order, pitch, source_info, group_names):
    matches = {m["match_id"]: m for m in res["matches"]}
    rows = res["rows"]
    for r in rows:
        r["reason"] = reason(r)
        r["opponent"] = opponent(matches[r["match_id"]], r["team"])

    base = os.path.join(out_dir, comp)
    os.makedirs(os.path.join(base, "match"), exist_ok=True)
    by_match = defaultdict(list)
    for r in rows:
        by_match[r["match_id"]].append(r)
    for r in rows:
        r["pitch"] = pitch(r)

    m0 = res["matches"][0]
    source = dict(source_info, built=dt.date.today().isoformat(), rating_version=R.RATING_VERSION,
                  xg_model=Model.load_report())

    index_matches = []
    for m in res["matches"]:
        mr = by_match[m["match_id"]]
        eligible = [r for r in mr if r["score"] is not None and r["minutes"] >= R.MATCH_PEER_MIN]
        best = max(eligible, key=best_key) if eligible else None
        meta = match_meta(m)
        meta["best"] = card(best) if best else None
        index_matches.append(meta)
        keep = [dict({k: v for k, v in r.items() if k not in ("minutes_by_group", "shirt", "second_group")},
                     counts={k: v for k, v in r["counts"].items() if v}) for r in mr]
        out = {"source": source, "match": meta,
               "passports": sorted(keep, key=lambda r: (r["team"], not r["started"], -(r["score"] or -1)))}
        dump(out, os.path.join(base, "match", f"{m['match_id']}.json"))

    eligible = [r for r in rows if r["score"] is not None and r["minutes"] >= R.MATCH_PEER_MIN]
    best_overall = [dict(card(r), match_id=r["match_id"], opponent=r["opponent"],
                         stage=matches[r["match_id"]]["competition_stage"]["name"])
                    for r in sorted(eligible, key=best_key, reverse=True)[:12]]
    index = {
        "source": source,
        "competition": {"id": comp,
                        "name": m0["competition"]["competition_name"],
                        "season": m0["season"]["season_name"],
                        "kind": kind, "order": order,
                        "matches": len(res["matches"]),
                        "first": res["matches"][0]["match_date"],
                        "last": res["matches"][-1]["match_date"]},
        "peer_sizes": res["peers"],
        "group_names": group_names,
        "weights": R.WEIGHTS, "ga_split": R.GA_SPLIT, "bands": R.BANDS,
        "stats": {k: {"label": v[0], "kind": v[1]} for k, v in R.STATS.items()},
        "matches": index_matches,
        "best_passports": best_overall,
    }
    dump(index, os.path.join(base, "index.json"))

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
                                         "components", "season_peer_size", "qualifies")}
        p["season"]["counts"] = {k: v for k, v in s["counts"].items() if v}
    os.makedirs(os.path.join(base, "players"), exist_ok=True)
    index_players = []
    for pid, p in players.items():
        dump(p, os.path.join(base, "players", f"{pid}.json"))
        rated = [x["score"] for x in p["form"] if x["score"] is not None]
        index_players.append({"id": pid, "player": p["player"], "team": p["team"],
                              "group": p["season"]["group"], "matches": len(p["form"]),
                              "best": max(rated) if rated else None})
    dump(index_players, os.path.join(base, "players_index.json"))
    return index


def write_competitions(out_dir, indexes):
    comps = [{"id": i["competition"]["id"], "name": i["competition"]["name"],
              "season": i["competition"]["season"], "kind": i["competition"]["kind"],
              "matches": i["competition"]["matches"],
              "order": i["competition"]["order"]} for i in indexes if i]
    comps.sort(key=lambda c: c["order"])
    dump(comps, os.path.join(out_dir, "competitions.json"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--competitions", nargs="*", default=list(COMPETITIONS))
    ap.add_argument("--out", default="web/public/data")
    ap.add_argument("--live", default=None, help="folder with API-Football collections (optional)")
    a = ap.parse_args()
    indexes = []
    for comp in a.competitions:
        idx = export(a.data, comp, a.out)
        indexes.append(idx)
        print(f"exported {idx['competition']['name']} {idx['competition']['season']}: "
              f"{idx['competition']['matches']} matches")
    if a.live and os.path.isdir(a.live):
        for store in sorted(os.listdir(a.live)):
            path = os.path.join(a.live, store)
            if os.path.exists(os.path.join(path, "meta.json")):
                idx = export_lite(path, a.out)
                if idx:
                    indexes.append(idx)
                    print(f"exported {idx['competition']['name']} {idx['competition']['season']} (API-Football): "
                          f"{idx['competition']['matches']} matches")
    write_competitions(a.out, indexes)
