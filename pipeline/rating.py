"""Stats, percentiles, the Passport Score and the verdict (spec Sections 3-4).

Everything here is deterministic rule code. No model, no randomness.
"""
from decimal import Decimal, ROUND_HALF_UP

RATING_VERSION = "1.0"

# ---------------------------------------------------------------- stats
# kind: "p90" = count per 90; "pct" = ratio needing a minimum number of
# attempts; "raw" = per-match value ranked directly.
# Each stat: (key, label, kind, numerator, denominator_or_None, min_attempts)
STATS = {
    "pass_acc": ("Pass accuracy", "pct", "passes_completed", "passes", 10),
    "prog_passes": ("Progressive passes", "p90", "progressive_passes", None, 0),
    "final_third_passes": ("Passes into final third", "p90", "final_third_passes", None, 0),
    "box_passes": ("Passes into penalty area", "p90", "penalty_area_passes", None, 0),
    "prog_carries": ("Progressive carries", "p90", "progressive_carries", None, 0),
    "dribbles": ("Dribbles completed", "p90", "dribbles_completed", None, 0),
    "final_third_carries": ("Carries into final third", "p90", "final_third_carries", None, 0),
    "xa": ("Expected assists (xA)", "p90", "xa", None, 0),
    "sca": ("Shot-creating actions", "p90", "sca", None, 0),
    "key_passes": ("Key passes", "p90", "key_passes", None, 0),
    "duel_pct": ("Duels won %", "pct", "duels_won", "duels", 5),
    "tkl_int": ("Tackles + interceptions", "p90", "tkl_int", None, 0),
    "recoveries": ("Ball recoveries", "p90", "recoveries", None, 0),
    "blk_clr": ("Blocks + clearances", "p90", "blk_clr", None, 0),
    "shots": ("Shots (non-penalty)", "p90", "shots", None, 0),
    "np_xg": ("Non-penalty xG", "p90", "np_xg", None, 0),
    "goals": ("Goals", "p90", "goals", None, 0),
    "sot_pct": ("Shots on target %", "pct", "shots_on_target", "shots", 2),
    # goalkeeper
    "save_pct": ("Save %", "pct", "gk_saves", "gk_on_target_faced", 2),
    "goals_prevented": ("Goals prevented (shot xG)", "raw", "goals_prevented", "gk_on_target_faced", 1),
    "gk_pass_acc": ("Pass accuracy", "pct", "passes_completed", "passes", 10),
    "gk_long_acc": ("Long-pass accuracy", "pct", "gk_long_completed", "gk_long_passes", 3),
    "gk_claims": ("High claims + punches", "p90", "gk_claims", None, 0),
    "gk_sweeper": ("Sweeper actions", "p90", "gk_sweeper", None, 0),
}

COMPONENTS = {
    "Passing": ["pass_acc", "prog_passes", "final_third_passes", "box_passes"],
    "Progression": ["prog_carries", "dribbles", "final_third_carries"],
    "Creation": ["xa", "sca", "key_passes"],
    "Defending": ["duel_pct", "tkl_int", "recoveries", "blk_clr"],
    "Finishing": ["shots", "np_xg", "goals", "sot_pct"],
}
GK_COMPONENTS = {
    "Shot-stopping": ["save_pct", "goals_prevented"],
    "Distribution": ["gk_pass_acc", "gk_long_acc"],
    "Claiming": ["gk_claims"],
    "Sweeping": ["gk_sweeper"],
}

# Spec Section 3.4 weights table (percent).
WEIGHTS = {
    "CB": {"Passing": 20, "Progression": 10, "Creation": 5, "Defending": 55, "Finishing": 10},
    "FB": {"Passing": 25, "Progression": 20, "Creation": 10, "Defending": 35, "Finishing": 10},
    "DM": {"Passing": 30, "Progression": 15, "Creation": 10, "Defending": 35, "Finishing": 10},
    "CM": {"Passing": 30, "Progression": 20, "Creation": 20, "Defending": 20, "Finishing": 10},
    "AM": {"Passing": 25, "Progression": 20, "Creation": 30, "Defending": 10, "Finishing": 15},
    "W": {"Passing": 20, "Progression": 25, "Creation": 25, "Defending": 10, "Finishing": 20},
    "ST": {"Passing": 15, "Progression": 15, "Creation": 20, "Defending": 5, "Finishing": 45},
    "GK": {"Shot-stopping": 60, "Distribution": 25, "Claiming": 10, "Sweeping": 5},
}

MIN_MINUTES_TO_RATE = 15
MATCH_PEER_MIN = 45
SEASON_PEER_MIN = 270


def round_half_up(x):
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def derive(counts):
    """Add the combined counts the stats need."""
    d = dict(counts)
    d["duels_won"] = d["ground_duels_won"] + d["aerials_won"]
    d["duels"] = d["duels_won"] + d["ground_duels_lost"] + d["aerials_lost"]
    d["tkl_int"] = d["tackles"] + d["interceptions"]
    d["blk_clr"] = d["blocks"] + d["clearances"]
    d["goals_prevented"] = d["gk_xg_on_target_faced"] - d["gk_goals_conceded_on_target"]
    return d


def stat_values(counts, minutes):
    """{stat: value or None}. None means 'not enough attempts'."""
    d = derive(counts)
    out = {}
    for key, (_, kind, num, den, mn) in STATS.items():
        if kind == "p90":
            out[key] = d[num] * 90.0 / minutes if minutes > 0 else None
        elif kind == "pct":
            out[key] = (100.0 * d[num] / d[den]) if d[den] >= mn and d[den] > 0 else None
        else:  # raw
            out[key] = d[num] if d[den] >= mn else None
    return out


# ---------------------------------------------------------------- percentiles
def percentile(value, peer_values):
    """Spec 3.3: share strictly lower + half the share equal, x100, rounded."""
    vals = [v for v in peer_values if v is not None]
    if value is None or not vals:
        return None
    lower = sum(1 for v in vals if v < value)
    equal = sum(1 for v in vals if v == value)
    return round_half_up(100.0 * (lower + 0.5 * equal) / len(vals))


# ---------------------------------------------------------------- score
def components_for(group):
    return GK_COMPONENTS if group == "GK" else COMPONENTS


def component_percentiles(stat_pcts, group):
    out = {}
    for comp, keys in components_for(group).items():
        vals = [stat_pcts.get(k) for k in keys if stat_pcts.get(k) is not None]
        out[comp] = round_half_up(sum(vals) / len(vals)) if vals else None
    return out


def score(comp_pcts, group, yellow=0, red=0):
    """Returns dict with raw weighted average, penalty, final score and arithmetic.

    Order (spec 3.4): weighted average with decimals -> discipline -> clamp -> round.
    A missing component's weight is shared out pro rata.
    """
    w = WEIGHTS[group]
    present = {c: p for c, p in comp_pcts.items() if p is not None}
    if not present:
        return None
    wsum = sum(w[c] for c in present)
    lines, total = [], 0.0
    for c, p in present.items():
        eff = w[c] / wsum
        contrib = p * eff
        total += contrib
        lines.append({"component": c, "percentile": p, "weight": w[c],
                      "effective_weight": round(eff * 100, 2), "contribution": round(contrib, 2)})
    penalty = 10 if red else 2 * yellow
    final = round_half_up(min(100.0, max(0.0, total - penalty)))
    missing = [c for c, p in comp_pcts.items() if p is None]
    return {"weighted": round(total, 4), "penalty": penalty, "score": final,
            "lines": lines, "missing_components": missing}


# ---------------------------------------------------------------- verdict
ATTACKERS = {"W", "AM", "ST"}
DEFENDERS = {"CB", "FB", "DM"}
MIDFIELDERS = {"DM", "CM", "AM"}


def decisive(counts, group):
    """Spec 4: goal, assist, xG+xA >= 1.0, 3+ decisive defensive actions,
    or goals prevented >= 1.0 for a goalkeeper. Returns list of reasons."""
    d = derive(counts)
    why = []
    if d["goals"] > 0:
        why.append(f"{int(d['goals'])} goal(s)")
    if d["assists"] > 0:
        why.append(f"{int(d['assists'])} assist(s)")
    if d["np_xg"] + d["xa"] >= 1.0:
        why.append(f"xG + xA of {d['np_xg'] + d['xa']:.2f}")
    if d["decisive_def"] >= 3:
        why.append(f"{int(d['decisive_def'])} decisive defensive actions")
    if group == "GK" and d["goals_prevented"] >= 1.0:
        why.append(f"{d['goals_prevented']:.2f} goals prevented")
    return why


def verdict(final_score, decisive_reasons):
    if final_score is None:
        return "NOT RATED"
    if final_score >= 85 and decisive_reasons:
        return "STATEMENT GAME"
    if final_score >= 75:
        return "EXCELLENT"
    if final_score >= 60:
        return "SOLID"
    if final_score >= 45:
        return "QUIET GAME"
    return "OFF DAY"


def flags(row, team_rows, match_rows):
    """Spec 4 flags. row/team_rows/match_rows carry: minutes, group, score,
    counts, result ('W','D','L')."""
    out = []
    if row["minutes"] < MATCH_PEER_MIN or row.get("score") is None:
        return out
    d = derive(row["counts"])
    g = row["group"]
    scored = sorted((r["score"] for r in team_rows
                     if r.get("score") is not None and r["minutes"] >= MATCH_PEER_MIN), reverse=True)
    if (scored and row["score"] == scored[0] and row["result"] in ("W", "D")
            and (len(scored) < 2 or scored[0] - scored[1] >= 10)):
        out.append("Carried the team")
    if g in ATTACKERS and d["shots_on_target"] == 0 and d["key_passes"] == 0:
        out.append("Invisible in attack")
    if g in DEFENDERS and d["duels"] >= 5 and d["duels_won"] / d["duels"] >= 0.9:
        out.append("Defensive rock")
    if g in MIDFIELDERS:
        mine = d["progressive_passes"] + d["progressive_carries"]
        best = max(r["counts"]["progressive_passes"] + r["counts"]["progressive_carries"]
                   for r in match_rows)
        others = [r for r in match_rows if r is not row]
        if mine > 0 and mine == best and all(
                r["counts"]["progressive_passes"] + r["counts"]["progressive_carries"] < mine
                for r in others):
            out.append("Ran the game")
    return out
