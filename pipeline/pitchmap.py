"""Key actions for the pitch map, in a compact form the site draws and replays.

Each action is a list: [kind, minute, x1, y1, x2, y2, xg]
  kind: "kp" key pass, "pp" progressive pass, "run" progressive run with the ball,
        "shot", "goal", "won" duel or defensive action won, "lost" lost,
        "drb" dribble won
  coordinates: the dataset's 0-100 grid, attacking left to right
  x2, y2 and xg are null when they do not apply
The data is CC BY 4.0, so publishing these points with the credit is allowed.
"""
from . import wyscout as W


def _minute(e):
    return round(W.PERIOD_START[e["matchPeriod"]] + e["eventSec"] / 60.0, 1)


def key_events(events, player_id, model):
    out = []
    for e in events:
        if e["playerId"] != player_id or e["matchPeriod"] not in W.PERIOD_START:
            continue
        t, sub, tg = e["eventName"], e["subEventName"], W.tags(e)
        a, b = W.start(e), W.end(e)
        if not a:
            continue
        mn = _minute(e)
        if t == "Pass" and b:
            if W.T_KEY in tg or W.T_ASSIST in tg:
                out.append(["kp", mn, a[0], a[1], b[0], b[1], None])
            elif W.T_ACCURATE in tg and W.progressive(a, b, 10):
                out.append(["pp", mn, a[0], a[1], b[0], b[1], None])
        elif t == "Others on the ball" and sub == "Acceleration" and b and W.progressive(a, b, 5):
            out.append(["run", mn, a[0], a[1], b[0], b[1], None])
        elif t == "Shot" or sub in ("Free kick shot", "Penalty"):
            out.append(["goal" if W.T_GOAL in tg else "shot", mn, a[0], a[1], None, None, round(model.xg(e), 3)])
        elif t == "Duel" and sub == "Ground attacking duel":
            if W.T_WON in tg:
                out.append(["drb", mn, a[0], a[1], None, None, None])
            elif W.T_LOST in tg:
                out.append(["lost", mn, a[0], a[1], None, None, None])
        elif t == "Duel":
            if W.T_WON in tg:
                out.append(["won", mn, a[0], a[1], None, None, None])
            elif W.T_LOST in tg:
                out.append(["lost", mn, a[0], a[1], None, None, None])
        elif W.T_INTERCEPT in tg or (t == "Others on the ball" and sub == "Clearance"):
            out.append(["won", mn, a[0], a[1], None, None, None])
    return out
