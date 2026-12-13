"""Our own expected-goals (xG) model.

The open dataset has no xG, so we fit one: a logistic regression on shot
location and type, trained on every non-penalty shot in the five 2017/18
league seasons and tested on the two tournaments it never saw.

  python -m pipeline.xg --events EVENTS_DIR --out pipeline/xg_model.json

Coordinates are the dataset's 0-100 grid, attacking left to right, on a
105 x 68 m pitch.
"""
import argparse
import json
import math
import os

GOAL_W = 7.32
PENALTY_XG = 0.76  # long-run conversion of penalties; penalties are not modelled

TAG = {"goal": 101, "head": 403, "counter": 1901}


def tags(e):
    return {t["id"] for t in e.get("tags", [])}


def geometry(x, y):
    """Distance (m) and goal-mouth angle (rad) from a 0-100 grid location."""
    X = (100 - x) * 1.05
    Y = (y - 50) * 0.68
    d = math.hypot(X, Y)
    a = math.atan2(GOAL_W * X, X * X + Y * Y - (GOAL_W / 2) ** 2)
    if a < 0:
        a += math.pi
    return d, a


def features(e):
    x, y = e["positions"][0]["x"], e["positions"][0]["y"]
    d, a = geometry(x, y)
    t = tags(e)
    head = 1.0 if TAG["head"] in t else 0.0
    fk = 1.0 if e.get("subEventName") == "Free kick shot" else 0.0
    counter = 1.0 if TAG["counter"] in t else 0.0
    return [a, d, d * a, head, head * d, fk, counter]


NAMES = ["angle", "distance", "distance_x_angle", "header", "header_x_distance", "direct_free_kick", "counter_attack"]


def is_np_shot(e):
    return e.get("eventName") == "Shot" or e.get("subEventName") == "Free kick shot"


def is_penalty(e):
    return e.get("subEventName") == "Penalty"


class Model:
    def __init__(self, coef, intercept):
        self.coef, self.intercept = coef, intercept

    @classmethod
    def load(cls, path=os.path.join(os.path.dirname(__file__), "xg_model.json")):
        with open(path) as f:
            m = json.load(f)
        return cls(m["coef"], m["intercept"])

    @staticmethod
    def load_report(path=os.path.join(os.path.dirname(__file__), "xg_model.json")):
        with open(path) as f:
            r = json.load(f)["report"]
        return {k: r[k] for k in ("train_shots", "test_shots", "test_goals", "test_predicted_goals", "test_auc")}

    def xg(self, e):
        if is_penalty(e):
            return PENALTY_XG
        z = self.intercept + sum(c * f for c, f in zip(self.coef, features(e)))
        return 1.0 / (1.0 + math.exp(-z))


def _shots(path):
    with open(path) as f:
        evs = json.load(f)
    X, y = [], []
    for e in evs:
        if is_np_shot(e) and e.get("positions"):
            X.append(features(e))
            y.append(1 if TAG["goal"] in tags(e) else 0)
    return X, y


def train(events_dir, out):
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import log_loss, roc_auc_score

    train_files = ["England", "France", "Germany", "Italy", "Spain"]
    test_files = ["World_Cup", "European_Championship"]
    Xtr, ytr, Xte, yte = [], [], [], []
    for n in train_files:
        a, b = _shots(os.path.join(events_dir, f"events_{n}.json")); Xtr += a; ytr += b
    for n in test_files:
        a, b = _shots(os.path.join(events_dir, f"events_{n}.json")); Xte += a; yte += b
    Xtr, ytr, Xte, yte = map(np.array, (Xtr, ytr, Xte, yte))
    clf = LogisticRegression(max_iter=2000, C=1.0).fit(Xtr, ytr)
    p = clf.predict_proba(Xte)[:, 1]
    base = np.full_like(p, ytr.mean())
    report = {
        "train_shots": int(len(ytr)), "train_goals": int(ytr.sum()),
        "test_shots": int(len(yte)), "test_goals": int(yte.sum()),
        "test_predicted_goals": round(float(p.sum()), 1),
        "test_log_loss": round(float(log_loss(yte, p)), 4),
        "test_log_loss_baseline": round(float(log_loss(yte, base)), 4),
        "test_auc": round(float(roc_auc_score(yte, p)), 3),
        "calibration": [],
    }
    for lo, hi in [(0, .05), (.05, .1), (.1, .2), (.2, .35), (.35, 1.01)]:
        m = (p >= lo) & (p < hi)
        if m.sum():
            report["calibration"].append({"bin": f"{lo:.2f}-{min(hi,1):.2f}", "shots": int(m.sum()),
                                          "predicted": round(float(p[m].mean()), 3), "actual": round(float(yte[m].mean()), 3)})
    model = {"features": NAMES, "coef": [float(c) for c in clf.coef_[0]],
             "intercept": float(clf.intercept_[0]), "penalty_xg": PENALTY_XG, "report": report}
    with open(out, "w") as f:
        json.dump(model, f, indent=2)
    return model


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", required=True)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "xg_model.json"))
    a = ap.parse_args()
    print(json.dumps(train(a.events, a.out)["report"], indent=2))
