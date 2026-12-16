"""Stats, percentiles, the Passport Score and the verdict (spec Sections 3-4).

Everything here is deterministic rule code. No model, no randomness.
"""
from decimal import Decimal, ROUND_HALF_UP

RATING_VERSION = "1.2"

# ---------------------------------------------------------------- stats
# kind: "p90" = count per 90; "pct" = ratio needing a minimum number of
# attempts; "raw" = per-match value ranked directly.
# Each stat: (key, label, kind, numerator, denominator_or_None, min_attempts)
STATS = {
    "pass_acc": ("Pass accuracy", "pct", "passes_completed", "passes", 10),
    "prog_passes": ("Progressive passes", "p90", "progressive_passes", None, 0),
    "final_third_passes": ("Passes into final third", "p90", "final_third_passes", None, 0),
    "box_passes": ("Passes into penalty area", "p90", "penalty_area_passes", None, 0),
    "prog_carries": ("Progressive runs with the ball", "p90", "progressive_carries", None, 0),
    "dribbles": ("Dribbles completed", "p90", "dribbles_completed", None, 0),
    "final_third_carries": ("Runs into final third", "p90", "final_third_carries", None, 0),
    "xa": ("Expected assists (xA)", "p90", "xa", None, 0),
    "sca": ("Shot-creating actions", "p90", "sca", None, 0),
    "key_passes": ("Key passes", "p90", "key_passes", None, 0),
    "duel_pct": ("Duels won %", "pct", "duels_won", "duels", 5),
    "tkl_int": ("Tackles + interceptions", "p90", "tkl_int", None, 0),
    "recoveries": ("Loose balls won", "p90", "recoveries", None, 0),
    "blk_clr": ("Clearances", "p90", "blk_clr", None, 0),
    "shots": ("Shots (non-penalty)", "p90", "shots", None, 0),
    "np_xg": ("Non-penalty xG", "p90", "np_xg", None, 0),
    "goals": ("Goals", "p90", "goals", None, 0),
    "assists": ("Assists", "p90", "assists", None, 0),
    # Goal contributions: goals and assists weighted by position (GA_SPLIT),
    # counted per match, not per 90. A goal is a goal: scoring in extra time
    # should not be worth less, and a cameo should not be inflated.
    "ga_points": ("Goal contributions", "raw", "ga_points", None, 0),
    "sot_pct": ("Shots on target %", "pct", "shots_on_target", "shots", 2),
    # goalkeeper
    "save_pct": ("Save %", "pct", "gk_saves", "gk_on_target_faced", 2),
    "goals_prevented": ("Goals prevented (xG faced minus goals)", "raw", "goals_prevented", "gk_on_target_faced", 1),
    "gk_pass_acc": ("Pass accuracy", "pct", "passes_completed", "passes", 10),
    "gk_long_acc": ("Long-pass accuracy", "pct", "gk_long_completed", "gk_long_passes", 3),
        "gk_sweeper": ("Sweeper actions", "p90", "gk_sweeper", None, 0),
}

COMPONENTS = {
    "Passing": ["pass_acc", "prog_passes", "final_third_passes", "box_passes"],
    "Progression": ["prog_carries", "dribbles", "final_third_carries"],
    "Creation": ["xa", "sca", "key_passes"],
    "Defending": ["duel_pct", "tkl_int", "recoveries", "blk_clr"],
    "Finishing": ["shots", "np_xg", "sot_pct"],
    "Goals & assists": ["ga_points"],
}
GK_COMPONENTS = {
    "Shot-stopping": ["save_pct", "goals_prevented"],
    "Distribution": ["gk_pass_acc", "gk_long_acc"],
    "Sweeping": ["gk_sweeper"],
}

# Rating 1.1 weights (percent). Aleks, Dec 12 2026: goals and assists get their
# own component, weighted by position; goals moved out of Finishing so no stat
# counts twice. Finishing now measures shooting (volume, xG, accuracy).
WEIGHTS = {
    "CB": {"Passing": 20, "Progression": 10, "Creation": 5, "Defending": 55, "Finishing": 5, "Goals & assists": 5},
    "FB": {"Passing": 20, "Progression": 20, "Creation": 10, "Defending": 35, "Finishing": 5, "Goals & assists": 10},
    "DM": {"Passing": 25, "Progression": 15, "Creation": 10, "Defending": 40, "Finishing": 5, "Goals & assists": 5},
    "CM": {"Passing": 25, "Progression": 20, "Creation": 20, "Defending": 20, "Finishing": 5, "Goals & assists": 10},
    "AM": {"Passing": 20, "Progression": 15, "Creation": 25, "Defending": 10, "Finishing": 10, "Goals & assists": 20},
    "W": {"Passing": 15, "Progression": 20, "Creation": 20, "Defending": 10, "Finishing": 15, "Goals & assists": 20},
    "ST": {"Passing": 10, "Progression": 10, "Creation": 10, "Defending": 5, "Finishing": 25, "Goals & assists": 40},
    "GK": {"Shot-stopping": 65, "Distribution": 25, "Sweeping": 10},
}

# Inside "Goals & assists": how much a goal counts versus an assist, by position.
# Strikers are judged mostly on goals, midfielders mostly on assists.
GA_SPLIT = {
    "ST": {"goals": 70, "assists": 30},
    "W": {"goals": 55, "assists": 45},
    "AM": {"goals": 35, "assists": 65},
    "CM": {"goals": 30, "assists": 70},
    "DM": {"goals": 40, "assists": 60},
    "FB": {"goals": 30, "assists": 70},
    "CB": {"goals": 50, "assists": 50},
}

# Goalkeepers almost never score or assist, so they are not ranked on it:
# each goal or assist adds bonus points to the final score instead.
GK_GOAL_BONUS = 10

# Verdict bands on the 1.1 score scale (score = percentile within position group).
BANDS = {"STATEMENT GAME": 95, "EXCELLENT": 85, "SOLID": 60, "QUIET GAME": 30}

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


def stat_values(counts, minutes, group=None):
    """{stat: value or None}. None means 'not enough attempts'."""
    d = derive(counts)
    split = GA_SPLIT.get(group, {"goals": 50, "assists": 50})
    d["ga_points"] = (d["goals"] * split["goals"] + d["assists"] * split["assists"]) / 100.0
    out = {}
    for key, (_, kind, num, den, mn) in STATS.items():
        if kind == "p90":
            out[key] = d[num] * 90.0 / minutes if minutes > 0 else None
        elif kind == "pct":
            out[key] = (100.0 * d[num] / d[den]) if d[den] >= mn and d[den] > 0 else None
        else:  # raw
            out[key] = d[num] if (den is None or d[den] >= mn) else None
    return out


# ---------------------------------------------------------------- percentiles
PERFECT_FROM = 99.9  # percentile needed for a score of 100


def percentile(value, peer_values, places=0):
    """Spec 3.3: share strictly lower + half the share equal, x100, rounded."""
    vals = [v for v in peer_values if v is not None]
    if value is None or not vals:
        return None
    lower = sum(1 for v in vals if v < value)
    equal = sum(1 for v in vals if v == value)
    pct = 100.0 * (lower + 0.5 * equal) / len(vals)
    return round(pct, places) if places else round_half_up(pct)


# ---------------------------------------------------------------- score
def components_for(group):
    return GK_COMPONENTS if group == "GK" else COMPONENTS


def component_percentiles(stat_pcts, group):
    out = {}
    for comp, keys in components_for(group).items():
        vals = [stat_pcts.get(k) for k in keys if stat_pcts.get(k) is not None]
        out[comp] = round_half_up(sum(vals) / len(vals)) if vals else None
    return out


def weighted(comp_pcts, group):
    """Step 1-2: weighted average of components (decimals kept).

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
    missing = [c for c, p in comp_pcts.items() if p is None]
    return {"weighted": round(total, 4), "lines": lines, "missing_components": missing}


def finalize(scaled, group, yellow=0, red=0, goals=0, assists=0):
    """Steps 3-6 (rating 1.1): the scaled score (percentile of the weighted
    average within the position group) -> discipline -> goalkeeper bonus ->
    clamp -> round half up."""
    penalty = 10 if red else 2 * yellow
    bonus = GK_GOAL_BONUS * (goals + assists) if group == "GK" else 0
    raw = scaled - penalty + bonus
    final = round_half_up(min(100.0, max(0.0, raw)))
    # 1.2: a 100 is reserved for performances at or above the PERFECT_FROM percentile of the peer set
    # (a goalkeeper's goal/assist bonus can still reach it).
    if final == 100 and not bonus and scaled < PERFECT_FROM:
        final = 99
    return {"scaled": scaled, "penalty": penalty, "bonus": bonus, "score": final}


def scaled_score(weighted_value, peer_weighted):
    """Rating 1.1 scale: percentile of this weighted average among the match
    peer set's weighted averages (same position group, 45+ minutes)."""
    return percentile(weighted_value, peer_weighted, places=2)


# ---------------------------------------------------------------- verdict
ATTACKERS = {"W", "AM", "ST"}
DEFENDERS = {"CB", "FB", "DM"}
MIDFIELDERS = {"DM", "CM", "AM"}


def decisive(counts, group):
    """Spec 4: goal, assist, xG+xA >= 1.0, 3+ decisive defensive actions,
    or goals prevented >= 1.0 for a goalkeeper. Returns list of reasons."""
    d = derive(counts)
    why = []
    def n(x, word):
        x = int(x)
        return f"{x} {word}" + ("" if x == 1 else "s")
    if d["goals"] > 0:
        why.append(n(d["goals"], "goal"))
    if d["assists"] > 0:
        why.append(n(d["assists"], "assist"))
    if d["np_xg"] + d["xa"] >= 1.0:
        why.append(f"xG + xA of {d['np_xg'] + d['xa']:.2f}")
    if d["decisive_def"] >= 3:
        why.append(f"{int(d['decisive_def'])} decisive defensive actions")
    if group == "GK" and d["goals_prevented"] >= 1.0:
        why.append(f"{d['goals_prevented']:.2f} goals prevented")
    return why


def verdict(final_score, decisive_reasons, minutes=90):
    """Rating 1.1 bands. STATEMENT GAME needs a decisive involvement and at
    least 45 minutes (a short cameo can be excellent, not a statement)."""
    if final_score is None:
        return "NOT RATED"
    if final_score >= BANDS["STATEMENT GAME"] and decisive_reasons and minutes >= MATCH_PEER_MIN:
        return "STATEMENT GAME"
    if final_score >= BANDS["EXCELLENT"]:
        return "EXCELLENT"
    if final_score >= BANDS["SOLID"]:
        return "SOLID"
    if final_score >= BANDS["QUIET GAME"]:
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
