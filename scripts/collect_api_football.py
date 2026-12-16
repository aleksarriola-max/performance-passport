"""Collect recent matches from API-Football, within the free plan's 100 requests a day.

Runs daily in GitHub Actions. Each run:
  1. checks how many requests are left today (1 request, free of quota)
  2. finds a season the plan allows for each league (only on the first run)
  3. refreshes the list of finished fixtures (1 request per league per day)
  4. downloads player statistics for finished fixtures it does not have yet,
     newest first, until the budget is spent (1 request per fixture)

Everything is saved under STORE/<league>_<season>/. In GitHub Actions that
folder lives in the build cache, so raw API data is never committed or published.

  API_FOOTBALL_KEY=... python scripts/collect_api_football.py --store live --leagues 39
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request

API = "https://v3.football.api-sports.io"
FINISHED = "FT-AET-PEN"
LEAGUES = {39: "Premier League", 140: "La Liga", 135: "Serie A", 78: "Bundesliga", 61: "Ligue 1"}


class Budget(Exception):
    pass


class Client:
    def __init__(self, key, budget):
        self.key, self.budget, self.used = key, budget, 0

    def get(self, path, **params):
        if self.used >= self.budget:
            raise Budget()
        url = f"{API}/{path}?{urllib.parse.urlencode(params)}" if params else f"{API}/{path}"
        req = urllib.request.Request(url, headers={"x-apisports-key": self.key})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = json.load(r)
        self.used += 1
        time.sleep(6.5)  # stay under the free plan's per-minute limit
        return body


def errors(body):
    e = body.get("errors")
    return e if e else None


def read(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f)


def pick_season(client, league, state):
    """The newest season the plan allows for this league."""
    if state.get("season"):
        return state["season"]
    year = dt.date.today().year
    for season in range(year, year - 6, -1):
        body = client.get("fixtures", league=league, season=season, status=FINISHED)
        if errors(body):
            print(f"  season {season}: {errors(body)}")
            continue
        if body.get("results", 0) > 0:
            state["season"] = season
            state["fixtures_body"] = body
            return season
    return None


def collect_league(client, store, league, order):
    pointer = os.path.join(store, f"_{league}.json")
    state = read(pointer, {})
    season = pick_season(client, league, state)
    if not season:
        print(f"league {league}: no season available on this plan")
        return
    folder = os.path.join(store, f"{league}_{season}")
    write(os.path.join(folder, "meta.json"), {
        "key": f"AF_{league}_{season}", "name": LEAGUES.get(league, f"League {league}"),
        "season_label": f"{season}/{str(season + 1)[2:]}", "league": league, "season": season, "order": order,
    })
    write(pointer, {"season": season})

    today = dt.date.today().isoformat()
    fx_path = os.path.join(folder, "fixtures.json")
    meta = read(os.path.join(folder, "state.json"), {})
    if "fixtures_body" in state:
        write(fx_path, state.pop("fixtures_body")["response"])
        meta["fixtures_refreshed"] = today
    elif meta.get("fixtures_refreshed") != today:
        body = client.get("fixtures", league=league, season=season, status=FINISHED)
        if not errors(body):
            write(fx_path, body["response"])
            meta["fixtures_refreshed"] = today
    write(os.path.join(folder, "state.json"), meta)

    fixtures = read(fx_path, [])
    have = {int(n.split(".")[0]) for n in os.listdir(os.path.join(folder, "players"))} \
        if os.path.isdir(os.path.join(folder, "players")) else set()
    todo = sorted((f for f in fixtures if f["fixture"]["id"] not in have),
                  key=lambda f: f["fixture"]["date"], reverse=True)
    got = 0
    for f in todo:
        fid = f["fixture"]["id"]
        body = client.get("fixtures/players", fixture=fid)
        if errors(body):
            print(f"  fixture {fid}: {errors(body)}")
            continue
        write(os.path.join(folder, "players", f"{fid}.json"), body["response"])
        got += 1
    print(f"league {league} season {season}: {len(have) + got} of {len(fixtures)} finished fixtures collected (+{got})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default="live")
    ap.add_argument("--leagues", nargs="*", type=int, default=[39])
    ap.add_argument("--reserve", type=int, default=5, help="requests to leave unused today")
    a = ap.parse_args()
    key = os.environ.get("API_FOOTBALL_KEY")
    if not key:
        print("API_FOOTBALL_KEY is not set: skipping API-Football collection.")
        return 0

    status = Client(key, 1).get("status")
    if errors(status):
        print(f"API-Football refused the key: {errors(status)}")
        return 1
    req = (status.get("response") or {}).get("requests") or {}
    plan = ((status.get("response") or {}).get("subscription") or {}).get("plan")
    left = int(req.get("limit_day", 100)) - int(req.get("current", 0)) - a.reserve
    print(f"API-Football plan {plan}: used {req.get('current')} of {req.get('limit_day')} today, "
          f"{left} requests available for this run")
    client = Client(key, max(0, left))
    for order, league in enumerate(a.leagues):
        try:
            collect_league(client, a.store, league, order)
        except Budget:
            print("daily request budget used up; the rest comes tomorrow")
            break
    print(f"used {client.used} requests")
    return 0


if __name__ == "__main__":
    sys.exit(main())
