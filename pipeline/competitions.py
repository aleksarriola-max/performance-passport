"""Competitions in the public soccer-logs dataset (Pappalardo et al. 2019, CC BY 4.0)."""

COMPETITIONS = {
    "World_Cup": {"name": "FIFA World Cup", "season": "2018", "kind": "tournament", "order": 1,
                  "stages": {4165363: "Group Stage", 4165364: "Round of 16", 4165365: "Quarter-finals",
                             4165366: "Semi-finals", 4165367: "3rd Place Final", 4165368: "Final"}},
    "European_Championship": {"name": "UEFA Euro", "season": "2016", "kind": "tournament", "order": 2,
                              "stages": {4165470: "Group Stage", 4165471: "Round of 16", 4165472: "Quarter-finals",
                                         4165473: "Semi-finals", 4165474: "Final"}},
    "England": {"name": "Premier League", "season": "2017/18", "kind": "league", "order": 3},
    "Spain": {"name": "La Liga", "season": "2017/18", "kind": "league", "order": 4},
    "Italy": {"name": "Serie A", "season": "2017/18", "kind": "league", "order": 5},
    "Germany": {"name": "Bundesliga", "season": "2017/18", "kind": "league", "order": 6},
    "France": {"name": "Ligue 1", "season": "2017/18", "kind": "league", "order": 7},
}


def stage(comp, match):
    c = COMPETITIONS[comp]
    if c["kind"] == "league":
        return f"Matchday {match['gameweek']}"
    return c["stages"].get(match["roundId"], "Group Stage")
