"""Per player-match counts from StatsBomb events (spec Section 3.5).

Coordinates: 120 x 80 grid; every location is recorded as if the acting
team attacks left to right, so the opponent goal is at (120, 40).
"""
import math
from collections import defaultdict

GOAL = (120.0, 40.0)
SET_PIECES = {"Corner", "Free Kick", "Throw-in", "Goal Kick", "Kick Off"}
TACKLE_WON = {"Won", "Success In Play", "Success Out", "Success"}
ON_TARGET = {"Goal", "Saved", "Saved To Post"}
CARD_RED = {"Red Card", "Second Yellow"}

COUNT_FIELDS = [
    "passes", "passes_completed", "progressive_passes", "final_third_passes",
    "penalty_area_passes", "key_passes", "assists", "xa", "sca",
    "carries", "progressive_carries", "final_third_carries", "penalty_area_carries",
    "dribbles", "dribbles_completed",
    "tackles", "tackles_won", "interceptions", "blocks", "clearances", "recoveries",
    "ground_duels_won", "ground_duels_lost", "aerials_won", "aerials_lost",
    "dribbled_past", "decisive_def",
    "shots", "shots_on_target", "np_xg", "goals", "np_goals", "pen_goals", "own_goals",
    "fouls_committed", "fouls_won", "yellow", "red", "errors",
    # goalkeeper
    "gk_on_target_faced", "gk_saves", "gk_goals_conceded_on_target", "gk_xg_on_target_faced",
    "gk_long_passes", "gk_long_completed", "gk_claims", "gk_sweeper",
]


def dist_to_goal(loc):
    return math.hypot(GOAL[0] - loc[0], GOAL[1] - loc[1])


def in_opp_box(loc):
    return loc[0] >= 102 and 18 <= loc[1] <= 62


def in_own_box(loc):
    return loc[0] <= 18 and 18 <= loc[1] <= 62


def is_progressive(start, end, min_gain):
    if start[0] < 48:
        return False
    if in_opp_box(end) and not in_opp_box(start):
        return True
    return dist_to_goal(start) - dist_to_goal(end) >= min_gain


def _new():
    return {k: 0.0 for k in COUNT_FIELDS}


def match_counts(events, gk_ids=frozenset()):
    """Return {player_id: counts} for one match. Shoot-out (period 5) ignored.

    gk_ids: player ids who played in goal this match (for goalkeeper passes).
    """
    ev = [e for e in events if e["period"] != 5]
    by_id = {e["id"]: e for e in ev}
    c = defaultdict(_new)
    pass_of_shot = {}

    for e in ev:
        t = e["type"]["name"]
        pid = e.get("player", {}).get("id")
        if pid is None:
            continue
        r = c[pid]
        loc = e.get("location")

        if t == "Pass":
            p = e["pass"]
            ptype = p.get("type", {}).get("name")
            complete = "outcome" not in p
            r["passes"] += 1
            if complete:
                r["passes_completed"] += 1
            if p.get("shot_assist") or p.get("goal_assist"):
                r["key_passes"] += 1
            if p.get("goal_assist"):
                r["assists"] += 1
            if p.get("aerial_won"):
                r["aerials_won"] += 1
            end = p.get("end_location")
            if complete and ptype not in SET_PIECES and loc and end:
                if is_progressive(loc, end, 10):
                    r["progressive_passes"] += 1
                if loc[0] < 80 <= end[0]:
                    r["final_third_passes"] += 1
                if in_opp_box(end) and not in_opp_box(loc):
                    r["penalty_area_passes"] += 1
            if pid in gk_ids and ptype not in {"Throw-in"}:
                if p.get("length", 0) >= 40:
                    r["gk_long_passes"] += 1
                    if complete:
                        r["gk_long_completed"] += 1

        elif t == "Carry":
            end = e["carry"].get("end_location")
            r["carries"] += 1
            if loc and end:
                if is_progressive(loc, end, 5):
                    r["progressive_carries"] += 1
                if loc[0] < 80 <= end[0]:
                    r["final_third_carries"] += 1
                if in_opp_box(end) and not in_opp_box(loc):
                    r["penalty_area_carries"] += 1

        elif t == "Dribble":
            r["dribbles"] += 1
            if e["dribble"].get("outcome", {}).get("name") == "Complete":
                r["dribbles_completed"] += 1
                r["ground_duels_won"] += 1
            else:
                r["ground_duels_lost"] += 1

        elif t == "Dribbled Past":
            r["dribbled_past"] += 1
            r["ground_duels_lost"] += 1

        elif t == "Duel":
            d = e["duel"]
            dtype = d.get("type", {}).get("name")
            if dtype == "Aerial Lost":
                r["aerials_lost"] += 1
            elif dtype == "Tackle":
                r["tackles"] += 1
                if d.get("outcome", {}).get("name") in TACKLE_WON:
                    r["tackles_won"] += 1
                    r["ground_duels_won"] += 1
                    if loc and in_own_box(loc):
                        r["decisive_def"] += 1
                else:
                    r["ground_duels_lost"] += 1

        elif t == "Interception":
            r["interceptions"] += 1
            if loc and in_own_box(loc):
                r["decisive_def"] += 1

        elif t == "Block":
            r["blocks"] += 1
            rel = [by_id.get(x) for x in e.get("related_events", [])]
            if any(x and x["type"]["name"] == "Shot" for x in rel):
                r["decisive_def"] += 1

        elif t == "Clearance":
            r["clearances"] += 1
            if e["clearance"].get("aerial_won"):
                r["aerials_won"] += 1

        elif t == "Miscontrol":
            if e.get("miscontrol", {}).get("aerial_won"):
                r["aerials_won"] += 1

        elif t == "Ball Recovery":
            if not e.get("ball_recovery", {}).get("recovery_failure"):
                r["recoveries"] += 1

        elif t == "Shot":
            s = e["shot"]
            pen = s.get("type", {}).get("name") == "Penalty"
            out = s.get("outcome", {}).get("name")
            goal = out == "Goal"
            if s.get("aerial_won"):
                r["aerials_won"] += 1
            if goal:
                r["goals"] += 1
                r["pen_goals" if pen else "np_goals"] += 1
            if not pen:
                r["shots"] += 1
                r["np_xg"] += s.get("statsbomb_xg", 0.0)
                if out in ON_TARGET:
                    r["shots_on_target"] += 1
            kp = s.get("key_pass_id")
            if kp and kp in by_id:
                pass_of_shot[e["id"]] = kp
                passer = by_id[kp].get("player", {}).get("id")
                if passer is not None:
                    c[passer]["xa"] += s.get("statsbomb_xg", 0.0)

        elif t == "Foul Committed":
            r["fouls_committed"] += 1

        elif t == "Foul Won":
            r["fouls_won"] += 1

        elif t == "Error":
            r["errors"] += 1

        elif t == "Own Goal Against":
            r["own_goals"] += 1

        elif t == "Goal Keeper":
            g = e["goalkeeper"]
            gtype = g.get("type", {}).get("name")
            if gtype in {"Collected", "Punch"}:
                r["gk_claims"] += 1
            elif gtype == "Keeper Sweeper":
                r["gk_sweeper"] += 1

    _shot_creating_actions(ev, c)
    _keeper_shot_stopping(ev, by_id, c)
    return dict(c)


def _qualifies_sca(e):
    t = e["type"]["name"]
    if t == "Pass":
        return "outcome" not in e["pass"]
    if t == "Dribble":
        return e["dribble"].get("outcome", {}).get("name") == "Complete"
    return t in {"Foul Won", "Shot"}


def _shot_creating_actions(ev, c):
    """Two last qualifying on-ball actions by the shooting team, same possession."""
    for i, e in enumerate(ev):
        if e["type"]["name"] != "Shot":
            continue
        if e["shot"].get("type", {}).get("name") == "Penalty":
            continue
        team, poss, found = e["team"]["id"], e["possession"], 0
        j = i - 1
        while j >= 0 and found < 2:
            x = ev[j]
            if x["possession"] != poss:
                break
            if x["team"]["id"] == team and _qualifies_sca(x) and "player" in x:
                c[x["player"]["id"]]["sca"] += 1
                found += 1
            j -= 1


GK_GOAL = {"Goal Conceded", "Penalty Conceded"}
GK_SAVE = {"Shot Saved", "Penalty Saved", "Save", "Shot Saved to Post", "Smother"}


def _keeper_shot_stopping(ev, by_id, c):
    """Credit each on-target shot to the keeper whose Goal Keeper event links to it."""
    seen = set()
    for e in ev:
        if e["type"]["name"] != "Goal Keeper" or "player" not in e:
            continue
        gtype = e["goalkeeper"].get("type", {}).get("name")
        if gtype not in GK_GOAL | GK_SAVE:
            continue
        shot = next((by_id[x] for x in e.get("related_events", [])
                     if x in by_id and by_id[x]["type"]["name"] == "Shot"), None)
        if shot is None or shot["id"] in seen:
            continue
        out = shot["shot"].get("outcome", {}).get("name")
        if out not in ON_TARGET:
            continue
        seen.add(shot["id"])
        r = c[e["player"]["id"]]
        r["gk_on_target_faced"] += 1
        r["gk_xg_on_target_faced"] += shot["shot"].get("statsbomb_xg", 0.0)
        if out == "Goal":
            r["gk_goals_conceded_on_target"] += 1
        else:
            r["gk_saves"] += 1
