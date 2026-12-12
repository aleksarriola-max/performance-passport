"""Position groups and minutes played, from StatsBomb lineups.

Spec Section 3.3: a player's group for a match is the group in which they
played the most minutes in that match.
"""

GROUPS = ["GK", "CB", "FB", "DM", "CM", "AM", "W", "ST"]

GROUP_NAMES = {
    "GK": "goalkeeper",
    "CB": "centre-back",
    "FB": "full-back",
    "DM": "defensive midfielder",
    "CM": "central midfielder",
    "AM": "attacking midfielder",
    "W": "winger",
    "ST": "striker",
}

# All 25 StatsBomb position names -> one of eight groups.
POSITION_TO_GROUP = {
    "Goalkeeper": "GK",
    "Right Back": "FB",
    "Left Back": "FB",
    "Right Wing Back": "FB",
    "Left Wing Back": "FB",
    "Right Center Back": "CB",
    "Center Back": "CB",
    "Left Center Back": "CB",
    "Right Defensive Midfield": "DM",
    "Center Defensive Midfield": "DM",
    "Left Defensive Midfield": "DM",
    "Right Center Midfield": "CM",
    "Center Midfield": "CM",
    "Left Center Midfield": "CM",
    "Right Midfield": "W",
    "Left Midfield": "W",
    "Right Wing": "W",
    "Left Wing": "W",
    "Right Attacking Midfield": "AM",
    "Center Attacking Midfield": "AM",
    "Left Attacking Midfield": "AM",
    "Right Center Forward": "ST",
    "Striker": "ST",
    "Center Forward": "ST",
    "Left Center Forward": "ST",
    "Secondary Striker": "ST",
}

# Clock minute at which each period starts (StatsBomb clock is cumulative).
PERIOD_START = {1: 0.0, 2: 45.0, 3: 90.0, 4: 105.0}


def clock(t):
    """'51:54' or '51:54.123' -> minutes as float."""
    parts = t.split(":")
    return int(parts[0]) + float(parts[1]) / 60.0


def period_ends(events):
    """Clock minute at which each period actually ended (includes stoppage)."""
    ends = {}
    for e in events:
        p = e["period"]
        if p in PERIOD_START:
            m = e["minute"] + e["second"] / 60.0
            ends[p] = max(ends.get(p, 0.0), m)
    return ends


def minutes_by_group(player, ends):
    """Minutes a lineup player spent in each group, summed period by period.

    Stoppage time is counted: a period runs from its start clock to the last
    event of that period. The penalty shoot-out (period 5) is never counted.
    """
    out = {}
    for pos in player["positions"]:
        group = POSITION_TO_GROUP.get(pos["position"])
        if group is None:
            raise KeyError(f"Unmapped position: {pos['position']}")
        fp = pos["from_period"]
        tp = pos["to_period"] if pos.get("to") else max(ends)
        if pos.get("start_reason") == "Player On":
            continue  # return from treatment: clock values unreliable, see on_pitch_minutes
        if pos.get("to") and (tp, clock(pos["to"])) < (fp, clock(pos["from"])):
            continue  # interval ends before it starts: broken record
        start = clock(pos["from"])
        stop = clock(pos["to"]) if pos.get("to") else None
        total = 0.0
        for p in range(fp, min(tp, 4) + 1):
            if p not in ends:
                continue
            s = start if p == fp else PERIOD_START[p]
            e = stop if (p == tp and stop is not None) else ends[p]
            total += max(0.0, e - s)
        out[group] = out.get(group, 0.0) + total
    return out


def _t(e):
    return e["period"], e["minute"] + e["second"] / 60.0


def _span(start, stop, ends):
    """Minutes between two (period, clock) points, counting each period's own length."""
    total = 0.0
    (sp, sc), (ep, ec) = start, stop
    for p in range(sp, min(ep, 4) + 1):
        if p not in ends:
            continue
        a = sc if p == sp else PERIOD_START[p]
        b = ec if p == ep else ends[p]
        total += max(0.0, b - a)
    return total


def on_pitch_minutes(events):
    """Minutes on the pitch per player, from events, not lineup clocks.

    On: Starting XI (start of period 1) or coming on as a substitute.
    Off: substituted, or sent off (red card or second yellow).
    Temporary 'Player Off'/'Player On' (treatment) is ignored: the lineup
    files carry broken clock values for some of these (e.g. the 2022 final).
    """
    ends = period_ends(events)
    if not ends:
        return {}
    last = (max(ends), ends[max(ends)])
    on, off = {}, {}
    for e in events:
        t = e["type"]["name"]
        if e["period"] == 5:
            continue
        if t == "Starting XI":
            for p in e["tactics"]["lineup"]:
                on[p["player"]["id"]] = (1, 0.0)
        elif t == "Substitution":
            off[e["player"]["id"]] = _t(e)
            on[e["substitution"]["replacement"]["id"]] = _t(e)
        else:
            for k in ("foul_committed", "bad_behaviour"):
                card = e.get(k, {}).get("card", {}).get("name")
                if card in ("Red Card", "Second Yellow") and "player" in e:
                    off[e["player"]["id"]] = _t(e)
    return {pid: _span(start, off.get(pid, last), ends) for pid, start in on.items()}


def scale_groups(by_group, total):
    """Rescale lineup-derived group minutes so they sum to event-based minutes."""
    s = sum(by_group.values())
    if s <= 0:
        return {}
    return {g: m * total / s for g, m in by_group.items() if m > 0}


def main_group(by_group):
    return max(by_group.items(), key=lambda kv: kv[1])[0]


def second_group(by_group, threshold=30.0):
    """The other group, if the player spent at least `threshold` minutes there."""
    if len(by_group) < 2:
        return None
    ranked = sorted(by_group.items(), key=lambda kv: -kv[1])
    g, m = ranked[1]
    return g if m >= threshold else None
