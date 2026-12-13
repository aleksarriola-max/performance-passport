"""Pitch maps as finished images.

A player's key actions in one match, drawn at build time on a 105 x 68 m
pitch, attacking left to right.
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Arc, Circle, Rectangle  # noqa: E402
from PIL import Image  # noqa: E402

from . import wyscout as W  # noqa: E402

BG = "#0d1f14"
LINE = "#5d7a66"
PASS = "#7cc4ff"
CARRY = "#c9a7ff"
SHOT = "#ffd166"
GOAL = "#ff6b6b"
DEF_OK = "#6ee7a8"
DEF_BAD = "#9aa5a0"
L, H = 105.0, 68.0


def _m(p):
    return (p[0] * L / 100.0, p[1] * H / 100.0)


def key_events(events, player_id, model):
    """The player's key actions, in match order."""
    out = []
    for e in events:
        if e["playerId"] != player_id or e["matchPeriod"] not in W.PERIOD_START:
            continue
        t, sub, tg = e["eventName"], e["subEventName"], W.tags(e)
        a, b = W.start(e), W.end(e)
        if not a:
            continue
        if t == "Pass" and b:
            key = W.T_KEY in tg or W.T_ASSIST in tg
            prog = W.T_ACCURATE in tg and W.progressive(a, b, 10)
            if key or prog:
                out.append({"kind": "key_pass" if key else "prog_pass", "a": _m(a), "b": _m(b)})
        elif t == "Others on the ball" and sub == "Acceleration" and b and W.progressive(a, b, 5):
            out.append({"kind": "carry", "a": _m(a), "b": _m(b)})
        elif t == "Shot" or sub == "Free kick shot":
            out.append({"kind": "shot", "a": _m(a), "xg": model.xg(e), "goal": W.T_GOAL in tg})
        elif t == "Duel" and sub in ("Ground defending duel", "Ground loose ball duel", "Air duel"):
            if W.T_WON in tg:
                out.append({"kind": "def_ok", "a": _m(a)})
            elif W.T_LOST in tg:
                out.append({"kind": "def_bad", "a": _m(a)})
        elif t == "Duel" and sub == "Ground attacking duel":
            if W.T_WON in tg:
                out.append({"kind": "dribble_ok", "a": _m(a)})
            elif W.T_LOST in tg:
                out.append({"kind": "def_bad", "a": _m(a)})
        elif W.T_INTERCEPT in tg or (t == "Others on the ball" and sub == "Clearance"):
            out.append({"kind": "def_ok", "a": _m(a)})
    return out


def _pitch(ax):
    ax.set_xlim(-2, L + 2)
    ax.set_ylim(H + 2, -2)
    ax.set_aspect("equal")
    ax.axis("off")
    kw = dict(fill=False, edgecolor=LINE, linewidth=1)
    ax.add_patch(Rectangle((0, 0), L, H, **kw))
    ax.plot([L / 2, L / 2], [0, H], color=LINE, linewidth=1)
    ax.add_patch(Circle((L / 2, H / 2), 9.15, **kw))
    for x0 in (0, L - 16.5):
        ax.add_patch(Rectangle((x0, H / 2 - 20.16), 16.5, 40.32, **kw))
    for x0 in (0, L - 5.5):
        ax.add_patch(Rectangle((x0, H / 2 - 9.16), 5.5, 18.32, **kw))
    ax.add_patch(Arc((11, H / 2), 18.3, 18.3, theta1=-53, theta2=53, edgecolor=LINE, linewidth=1))
    ax.add_patch(Arc((L - 11, H / 2), 18.3, 18.3, theta1=127, theta2=233, edgecolor=LINE, linewidth=1))
    ax.annotate("", xy=(L / 2 + 9, H + 3.2), xytext=(L / 2 - 9, H + 3.2), annotation_clip=False,
                arrowprops=dict(arrowstyle="->", color=LINE, lw=1))


def render(evts, path, title=""):
    fig = plt.figure(figsize=(6.4, 4.6), dpi=100, facecolor=BG)
    ax = fig.add_axes([0.02, 0.1, 0.96, 0.8])
    _pitch(ax)
    for ev in evts:
        k, (x, y) = ev["kind"], ev["a"]
        if k in ("prog_pass", "key_pass"):
            bx, by = ev["b"]
            ax.annotate("", xy=(bx, by), xytext=(x, y),
                        arrowprops=dict(arrowstyle="-|>", color=PASS, lw=1.8 if k == "key_pass" else 1.0,
                                        alpha=1 if k == "key_pass" else .7, mutation_scale=8))
        elif k == "carry":
            bx, by = ev["b"]
            ax.annotate("", xy=(bx, by), xytext=(x, y),
                        arrowprops=dict(arrowstyle="-|>", color=CARRY, lw=1, ls="--", alpha=.8, mutation_scale=8))
        elif k == "shot":
            r = 0.7 + 5.2 * ev["xg"] ** 0.5
            ax.add_patch(Circle((x, y), r, facecolor=GOAL if ev["goal"] else "none",
                                edgecolor=GOAL if ev["goal"] else SHOT, linewidth=1.6, zorder=5))
        elif k in ("def_ok", "dribble_ok"):
            ax.plot(x, y, marker="o" if k == "def_ok" else "D", ms=4, color=DEF_OK, alpha=.9, zorder=4)
        elif k == "def_bad":
            ax.plot(x, y, marker="x", ms=4.5, color=DEF_BAD, alpha=.9, zorder=4)
    fig.text(0.03, 0.95, title, color="#e8efe9", fontsize=10, va="top", family="DejaVu Sans")
    fig.text(0.03, 0.035, "Arrows: progressive / key passes (solid), runs with the ball (dashed).  "
             "Circles: shots, size = xG, filled = goal.  Dots: duels and defensive actions won, x: lost.",
             color="#a8b8ad", fontsize=6.0, family="DejaVu Sans")
    tmp = path + ".png"
    fig.savefig(tmp, facecolor=BG)
    plt.close(fig)
    Image.open(tmp).convert("RGB").save(path, "WEBP", quality=82, method=4)
    os.remove(tmp)
