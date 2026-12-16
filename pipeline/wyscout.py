"""Adapter for the public Wyscout soccer-logs dataset (Pappalardo et al. 2019, CC BY 4.0).

Turns the dataset's matches and events into the pipeline's per player-match
rows: minutes, position group, and the counts in metrics.COUNT_FIELDS.

Grid: 0-100 on both axes, the acting team attacking left to right, on a
105 x 68 m pitch. Distances below are in metres.
"""
import codecs
import math
from collections import defaultdict

from . import xg as XG
from .competitions import COMPETITIONS, stage as stage_name
from .metrics import COUNT_FIELDS

T_GOAL, T_OWN_GOAL, T_ASSIST, T_KEY = 101, 102, 301, 302
T_LOST, T_NEUTRAL, T_WON = 701, 702, 703
T_INTERCEPT, T_CLEARANCE = 1401, 1501
T_ACCURATE, T_INACCURATE = 1801, 1802
T_RED, T_YELLOW, T_SECOND_YELLOW = 1701, 1702, 1703

PERIODS = ["1H", "2H", "E1", "E2"]
PERIOD_START = {"1H": 0, "2H": 45, "E1": 90, "E2": 105}
SET_PIECES = {"Corner", "Free Kick", "Free kick cross", "Throw in", "Goal kick", "Penalty", "Free kick shot"}



def fix(s):
    """The dataset double-escapes non-ASCII names ('Kant\\u00e9')."""
    if s and "\\u" in s:
        return codecs.decode(s, "unicode_escape")
    return s


def tags(e):
    return {t["id"] for t in e.get("tags", [])}


def start(e):
    p = e.get("positions") or []
    return (p[0]["x"], p[0]["y"]) if p else None


def end(e):
    p = e.get("positions") or []
    return (p[1]["x"], p[1]["y"]) if len(p) > 1 else None


def metres_to_goal(p):
    return math.hypot((100 - p[0]) * 1.05, (p[1] - 50) * 0.68)


def in_opp_box(p):
    return p[0] >= 84.3 and abs(p[1] - 50) * 0.68 <= 20.16


def in_own_box(p):
    return p[0] <= 15.7 and abs(p[1] - 50) * 0.68 <= 20.16


def progressive(a, b, gain):
    if a[0] < 40:
        return False
    if in_opp_box(b) and not in_opp_box(a):
        return True
    return metres_to_goal(a) - metres_to_goal(b) >= gain


def pass_length(a, b):
    return math.hypot((b[0] - a[0]) * 1.05, (b[1] - a[1]) * 0.68)


# ---------------------------------------------------------------- match shape
def normalise_match(m, teams, comp="World_Cup"):
    """Wyscout match -> the shape the exporter expects."""
    side = {t["side"]: t for t in m["teamsData"].values()}
    h, a = side["home"], side["away"]
    et = m["duration"] != "Regular"
    hs = h["scoreET"] if et else h["score"]
    as_ = a["scoreET"] if et else a["score"]
    return {
        "match_id": m["wyId"],
        "match_date": m["dateutc"][:10],
        "kick_off": m["dateutc"][11:16],
        "competition_stage": {"name": stage_name(comp, m)},
        "matchday": m.get("gameweek") or None,
        "home_team": {"home_team_id": h["teamId"], "home_team_name": fix(teams[h["teamId"]]["name"])},
        "away_team": {"away_team_id": a["teamId"], "away_team_name": fix(teams[a["teamId"]]["name"])},
        "home_score": hs, "away_score": as_,
        "penalties": [h["scoreP"], a["scoreP"]] if m["duration"] == "Penalties" else None,
        "stadium": {"name": fix(m.get("venue") or "")},
        "competition": {"competition_name": COMPETITIONS[comp]["name"]},
        "season": {"season_name": COMPETITIONS[comp]["season"]},
    }


def period_lengths(events):
    out = {}
    for e in events:
        p = e["matchPeriod"]
        if p in PERIOD_START:
            out[p] = max(out.get(p, 0.0), e["eventSec"] / 60.0)
    return out


def clock_to_elapsed(minute, lengths):
    """A clock minute (e.g. a substitution at 71') -> (period, minutes into it)."""
    for p in reversed(PERIODS):
        if p in lengths and minute >= PERIOD_START[p]:
            return p, min(minute - PERIOD_START[p], lengths[p])
    return "1H", 0.0


def span(a, b, lengths):
    """Minutes between two (period, offset) points, stoppage time included."""
    total, inside = 0.0, False
    for p in PERIODS:
        if p not in lengths:
            continue
        s = a[1] if p == a[0] else 0.0
        if p == a[0]:
            inside = True
        if not inside:
            continue
        e = b[1] if p == b[0] else lengths[p]
        total += max(0.0, e - s)
        if p == b[0]:
            break
    return total


def assign_group(role, xs, ys):
    """Eight position groups from the broad role and where the player actually was.

    Thresholds were checked against well-known players at the 2018 World Cup
    (e.g. Varane and Umtiti centre-backs, Pavard and Trippier full-backs,
    Brozovic a defensive midfielder, Perisic and Hazard wide).
      side  = distance of the average position from the centre line (0-50)
      width = average distance of each action from the centre line
    """
    if role == "GK":
        return "GK"
    if not xs:
        return {"DF": "CB", "MD": "CM", "FW": "ST"}.get(role, "CM")
    mx = sum(xs) / len(xs)
    side = abs(sum(ys) / len(ys) - 50)
    width = sum(abs(y - 50) for y in ys) / len(ys)
    if role == "DF":
        return "FB" if side >= 28 else "CB"
    if role == "FW":
        return "W" if width >= 26 else "ST"
    if width >= 28:
        return "W"
    if mx < 44:
        return "DM"
    if mx > 58:
        return "AM"
    return "CM"


# ---------------------------------------------------------------- counts
def _new():
    return {k: 0.0 for k in COUNT_FIELDS}


def match_rows(m, events, players, teams, model, comp="World_Cup"):
    """All player-match rows for one match."""
    meta = normalise_match(m, teams, comp)
    lengths = period_lengths(events)
    last = (max(lengths, key=PERIODS.index), lengths[max(lengths, key=PERIODS.index)])
    ev = [e for e in events if e["matchPeriod"] in PERIOD_START]
    ev.sort(key=lambda e: (PERIODS.index(e["matchPeriod"]), e["eventSec"]))

    c = defaultdict(_new)
    pos = defaultdict(lambda: ([], []))
    shot_xg = {}

    for e in events:  # penalty shoot-out (period "P"): kept apart from the match
        if e["matchPeriod"] != "P":
            continue
        tg = tags(e)
        if e["eventName"] == "Free Kick" and e["subEventName"] == "Penalty":
            c[e["playerId"]]["so_taken"] += 1
            if 101 in tg:
                c[e["playerId"]]["so_scored"] += 1
        elif e["eventName"] == "Save attempt":
            c[e["playerId"]]["so_faced"] += 1
            if 101 not in tg:
                c[e["playerId"]]["so_saved"] += 1

    for i, e in enumerate(ev):
        pid, t, sub = e["playerId"], e["eventName"], e["subEventName"]
        if not pid:
            continue
        r = c[pid]
        tg = tags(e)
        a, b = start(e), end(e)
        if a and t not in ("Save attempt", "Goalkeeper leaving line"):
            pos[pid][0].append(a[0]); pos[pid][1].append(a[1])

        if T_INTERCEPT in tg:
            r["interceptions"] += 1
            if a and in_own_box(a):
                r["decisive_def"] += 1
        if T_OWN_GOAL in tg:
            r["own_goals"] += 1

        if t == "Pass" or (t == "Free Kick" and sub not in ("Free kick shot", "Penalty")):
            r["passes"] += 1
            ok = T_ACCURATE in tg
            if ok:
                r["passes_completed"] += 1
            if T_KEY in tg or T_ASSIST in tg:
                r["key_passes"] += 1
            if T_ASSIST in tg:
                r["assists"] += 1
            if ok and t == "Pass" and a and b:
                if progressive(a, b, 10):
                    r["progressive_passes"] += 1
                if a[0] < 66.7 <= b[0]:
                    r["final_third_passes"] += 1
                if in_opp_box(b) and not in_opp_box(a):
                    r["penalty_area_passes"] += 1
            if a and b and pass_length(a, b) >= 40:
                r["gk_long_passes"] += 1
                if ok:
                    r["gk_long_completed"] += 1

        elif t == "Others on the ball" and sub == "Acceleration":
            r["carries"] += 1
            if a and b:
                if progressive(a, b, 5):
                    r["progressive_carries"] += 1
                if a[0] < 66.7 <= b[0]:
                    r["final_third_carries"] += 1
                if in_opp_box(b) and not in_opp_box(a):
                    r["penalty_area_carries"] += 1

        elif t == "Others on the ball" and sub == "Clearance":
            r["clearances"] += 1

        elif t == "Duel":
            won, lost = T_WON in tg, T_LOST in tg
            if sub == "Air duel":
                r["aerials_won" if won else "aerials_lost"] += 1 if (won or lost) else 0
            elif sub == "Ground attacking duel":
                r["dribbles"] += 1
                if won:
                    r["dribbles_completed"] += 1; r["ground_duels_won"] += 1
                elif lost:
                    r["ground_duels_lost"] += 1
            elif sub == "Ground defending duel":
                r["tackles"] += 1
                if won:
                    r["tackles_won"] += 1; r["ground_duels_won"] += 1
                    if a and in_own_box(a):
                        r["decisive_def"] += 1
                elif lost:
                    r["ground_duels_lost"] += 1; r["dribbled_past"] += 1
            elif sub == "Ground loose ball duel":
                if won:
                    r["recoveries"] += 1; r["ground_duels_won"] += 1
                elif lost:
                    r["ground_duels_lost"] += 1

        elif t == "Shot" or sub in ("Free kick shot", "Penalty"):
            pen = sub == "Penalty"
            x = model.xg(e)
            shot_xg[e["id"]] = x
            goal = T_GOAL in tg
            if goal:
                r["goals"] += 1
                r["pen_goals" if pen else "np_goals"] += 1
            if not pen:
                r["shots"] += 1
                r["np_xg"] += x
                if T_ACCURATE in tg:
                    r["shots_on_target"] += 1
            _credit_build_up(ev, i, c, x)

        elif t == "Foul":
            r["fouls_committed"] += 1
            if T_SECOND_YELLOW in tg or T_RED in tg:
                r["red"] = 1.0
            elif T_YELLOW in tg:
                r["yellow"] += 1

        elif t == "Save attempt":
            on_target = T_GOAL in tg or T_ACCURATE in tg
            if on_target:
                shot = _previous_shot(ev, i, e["teamId"])
                r["gk_on_target_faced"] += 1
                r["gk_xg_on_target_faced"] += shot_xg.get(shot["id"], 0.0) if shot else 0.0
                if T_GOAL in tg:
                    r["gk_goals_conceded_on_target"] += 1
                else:
                    r["gk_saves"] += 1

        elif t == "Goalkeeper leaving line":
            r["gk_sweeper"] += 1

    # cards: the match sheet is the source of truth (minute strings, '0' = none)
    rows = []
    for tm in m["teamsData"].values():
        f = tm.get("formation") or {}
        subs = f.get("substitutions")
        subs = [x for x in subs if isinstance(x, dict)] if isinstance(subs, list) else []
        subs_in = {x["playerIn"]: x["minute"] for x in subs}
        subs_out = {x["playerOut"]: x["minute"] for x in subs}
        lineup = f.get("lineup") if isinstance(f.get("lineup"), list) else []
        bench = f.get("bench") if isinstance(f.get("bench"), list) else []
        for slot, started in ((lineup, True), (bench, False)):
            for p in slot:
                pid = p["playerId"]
                if not started and pid not in subs_in:
                    continue
                on = ("1H", 0.0) if started else clock_to_elapsed(subs_in[pid], lengths)
                off = last
                if pid in subs_out:
                    off = clock_to_elapsed(subs_out[pid], lengths)
                if p.get("redCards", "0") != "0":
                    off = min(off, clock_to_elapsed(int(p["redCards"]), lengths), key=lambda x: (PERIODS.index(x[0]), x[1]))
                minutes = span(on, off, lengths)
                if minutes <= 0:
                    continue
                info = players.get(pid, {})
                role = (info.get("role") or {}).get("code2", "MD")
                group = assign_group(role, *pos[pid])
                cnt = dict(c[pid])
                if p.get("redCards", "0") != "0":
                    cnt["red"], cnt["yellow"] = 1.0, 0.0
                elif p.get("yellowCards", "0") != "0":
                    cnt["yellow"] = max(cnt["yellow"], 1.0)
                if group == "GK":
                    pass
                else:
                    cnt["gk_long_passes"] = cnt["gk_long_completed"] = 0.0
                name = fix(info.get("shortName") or str(pid))
                full = " ".join(x for x in (fix(info.get("firstName", "")), fix(info.get("lastName", ""))) if x).strip()
                rows.append({
                    "match_id": m["wyId"], "player_id": pid, "player": _display(info) or name,
                    "player_full_name": full or name, "shirt": None,
                    "team_id": tm["teamId"], "team": fix(teams[tm["teamId"]]["name"]),
                    "result": _result(meta, tm["teamId"]),
                    "minutes": round(minutes, 1), "minutes_by_group": {group: round(minutes, 1)},
                    "group": group, "second_group": None, "started": started, "counts": cnt,
                })
    return meta, rows


def _result(meta, team_id):
    hs, as_ = meta["home_score"], meta["away_score"]
    if hs == as_:
        return "D"
    home = meta["home_team"]["home_team_id"] == team_id
    return "W" if (hs > as_) == home else "L"


def _display(info):
    """'Kylian Mbappé' from shortName 'K. Mbappé'; 'Cristiano Ronaldo' stays as is."""
    short = fix(info.get("shortName", "")) or ""
    first = fix(info.get("firstName", "")) or ""
    if ". " in short and first:
        return f"{first.split(' ')[0]} {short.split('. ', 1)[1]}"
    return short or None


def _previous_shot(ev, i, keeper_team):
    for j in range(i - 1, max(-1, i - 6), -1):
        x = ev[j]
        if (x["eventName"] == "Shot" or x["subEventName"] in ("Free kick shot", "Penalty")) and x["teamId"] != keeper_team:
            return x
    return None


def _credit_build_up(ev, i, c, shot_xg):
    """xA: the last completed pass by a teammate before the shot.
    Shot-creating actions: the two last completed passes or won dribbles by the
    shooting team before the shot, stopping when the opponent has the ball."""
    shot = ev[i]
    team = shot["teamId"]
    found, xa_given = 0, False
    for j in range(i - 1, max(-1, i - 25), -1):
        x = ev[j]
        if x["matchPeriod"] != shot["matchPeriod"]:
            break
        if x["teamId"] != team:
            if x["eventName"] in ("Pass", "Shot", "Free Kick", "Others on the ball", "Save attempt"):
                break
            continue
        tg = tags(x)
        qualifies = ((x["eventName"] == "Pass" and T_ACCURATE in tg) or
                     (x["subEventName"] == "Ground attacking duel" and T_WON in tg) or
                     (x["eventName"] == "Shot"))
        if not qualifies or not x["playerId"]:
            continue
        if x["eventName"] == "Pass" and not xa_given and x["playerId"] != shot["playerId"]:
            c[x["playerId"]]["xa"] += shot_xg
            xa_given = True
        if found < 2:
            c[x["playerId"]]["sca"] += 1
            found += 1
        if found >= 2 and xa_given:
            break
