"""Pitch maps as finished images (decision A, Dec 12 2026).

The event coordinates are used only inside this build step to draw a
picture. They are never written to JSON or served to the browser, so the
site publishes analysis (an image), not the data (StatsBomb agreement 1.2.1).
Every image carries the StatsBomb logo (1.4).
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Arc, Circle, Rectangle  # noqa: E402
from PIL import Image  # noqa: E402

from .metrics import SET_PIECES, TACKLE_WON, ON_TARGET, is_progressive, in_opp_box  # noqa: E402

BG = "#0d1f14"
LINE = "#5d7a66"
PASS = "#7cc4ff"
CARRY = "#c9a7ff"
SHOT = "#ffd166"
GOAL = "#ff6b6b"
DEF_OK = "#6ee7a8"
DEF_BAD = "#9aa5a0"

LOGO = os.path.join(os.path.dirname(__file__), "..", "web", "public", "brand", "statsbomb-logo.png")


def key_events(events, player_id):
    """The player's key events, in match order. In memory only."""
    out = []
    for e in events:
        if e["period"] == 5 or e.get("player", {}).get("id") != player_id:
            continue
        t, loc = e["type"]["name"], e.get("location")
        if not loc:
            continue
        if t == "Pass":
            p = e["pass"]
            end = p.get("end_location")
            complete = "outcome" not in p
            key = bool(p.get("shot_assist") or p.get("goal_assist"))
            prog = (complete and p.get("type", {}).get("name") not in SET_PIECES
                    and end and is_progressive(loc, end, 10))
            if end and (key or prog):
                out.append({"kind": "key_pass" if key else "prog_pass", "a": loc, "b": end,
                            "assist": bool(p.get("goal_assist"))})
        elif t == "Carry":
            end = e["carry"].get("end_location")
            if end and is_progressive(loc, end, 5):
                out.append({"kind": "carry", "a": loc, "b": end})
        elif t == "Shot":
            s = e["shot"]
            out.append({"kind": "shot", "a": loc, "xg": s.get("statsbomb_xg", 0.0),
                        "goal": s.get("outcome", {}).get("name") == "Goal",
                        "on": s.get("outcome", {}).get("name") in ON_TARGET})
        elif t == "Duel" and e["duel"].get("type", {}).get("name") == "Tackle":
            won = e["duel"].get("outcome", {}).get("name") in TACKLE_WON
            out.append({"kind": "def_ok" if won else "def_bad", "a": loc})
        elif t in ("Interception", "Block", "Clearance"):
            out.append({"kind": "def_ok", "a": loc})
        elif t == "Ball Recovery" and not e.get("ball_recovery", {}).get("recovery_failure"):
            out.append({"kind": "def_ok", "a": loc})
        elif t == "Dribble":
            ok = e["dribble"].get("outcome", {}).get("name") == "Complete"
            out.append({"kind": "dribble_ok" if ok else "def_bad", "a": loc})
    return out


def _pitch(ax):
    ax.set_xlim(-2, 122)
    ax.set_ylim(82, -2)  # StatsBomb y runs top to bottom
    ax.set_aspect("equal")
    ax.axis("off")
    kw = dict(fill=False, edgecolor=LINE, linewidth=1)
    ax.add_patch(Rectangle((0, 0), 120, 80, **kw))
    ax.plot([60, 60], [0, 80], color=LINE, linewidth=1)
    ax.add_patch(Circle((60, 40), 10, **kw))
    for x0, w in ((0, 18), (102, 18)):
        ax.add_patch(Rectangle((x0, 18), w, 44, **kw))
    for x0, w in ((0, 6), (114, 6)):
        ax.add_patch(Rectangle((x0, 30), w, 20, **kw))
    ax.add_patch(Arc((12, 40), 20, 20, theta1=-53, theta2=53, edgecolor=LINE, linewidth=1))
    ax.add_patch(Arc((108, 40), 20, 20, theta1=127, theta2=233, edgecolor=LINE, linewidth=1))
    ax.annotate("", xy=(70, 84.5), xytext=(50, 84.5), annotation_clip=False,
                arrowprops=dict(arrowstyle="->", color=LINE, lw=1))


def render(evts, path, title=""):
    fig = plt.figure(figsize=(6.4, 4.6), dpi=100, facecolor=BG)
    ax = fig.add_axes([0.02, 0.1, 0.96, 0.82])
    _pitch(ax)
    for ev in evts:
        k, (x, y) = ev["kind"], ev["a"][:2]
        if k in ("prog_pass", "key_pass"):
            bx, by = ev["b"][:2]
            ax.annotate("", xy=(bx, by), xytext=(x, y),
                        arrowprops=dict(arrowstyle="-|>", color=PASS,
                                        lw=1.8 if k == "key_pass" else 1.0,
                                        alpha=1 if k == "key_pass" else .7, mutation_scale=8))
        elif k == "carry":
            bx, by = ev["b"][:2]
            ax.annotate("", xy=(bx, by), xytext=(x, y),
                        arrowprops=dict(arrowstyle="-|>", color=CARRY, lw=1, ls="--",
                                        alpha=.8, mutation_scale=8))
        elif k == "shot":
            r = 0.8 + 6 * ev["xg"] ** 0.5
            ax.add_patch(Circle((x, y), r, facecolor=GOAL if ev["goal"] else "none",
                                edgecolor=GOAL if ev["goal"] else SHOT, linewidth=1.6, zorder=5))
        elif k in ("def_ok", "dribble_ok"):
            ax.plot(x, y, marker="o" if k == "def_ok" else "D", ms=4, color=DEF_OK, alpha=.9, zorder=4)
        elif k == "def_bad":
            ax.plot(x, y, marker="x", ms=4.5, color=DEF_BAD, alpha=.9, zorder=4)
    fig.text(0.03, 0.95, title, color="#e8efe9", fontsize=10, va="top", family="DejaVu Sans")
    fig.text(0.03, 0.035, "Arrows: progressive / key passes (solid), carries (dashed).  "
             "Circles: shots, size = xG, filled = goal.  Dots: defensive actions won, x: lost.",
             color="#a8b8ad", fontsize=6.2, family="DejaVu Sans")
    _logo(fig)
    tmp = path + ".png"
    fig.savefig(tmp, facecolor=BG)
    plt.close(fig)
    Image.open(tmp).convert("RGB").save(path, "WEBP", quality=82, method=4)
    os.remove(tmp)


_logo_img = None


def _logo(fig):
    """StatsBomb logo on a light chip (the official file is for light backgrounds)."""
    global _logo_img
    if _logo_img is None:
        im = Image.open(LOGO).convert("RGBA")
        h = 120
        im = im.resize((int(im.width * h / im.height), h), Image.LANCZOS)
        chip = Image.new("RGBA", (im.width + 40, h + 30), (255, 255, 255, 235))
        chip.alpha_composite(im, (20, 15))
        _logo_img = chip
    w = 0.2
    ax = fig.add_axes([0.98 - w, 0.905, w, w * _logo_img.height / _logo_img.width * 6.4 / 4.6])
    ax.imshow(_logo_img)
    ax.axis("off")
