# Performance Passport

One passport page for every player, in every match: a score, the numbers behind it, an
interactive pitch map with replay, and a verdict stamped on the page.

Competitions: FIFA World Cup 2018, UEFA Euro 2016, and the 2017/18 Premier League, La Liga,
Serie A, Bundesliga and Ligue 1 (1,941 matches), plus recent matches collected daily from
API-Football as lighter passports.

**Live site:** https://aleksarriola-max.github.io/performance-passport/

A portfolio project by Aleks Arriola.

## How it works

1. `scripts/fetch_data.py` downloads the match data at build time (pinned to one version).
2. `pipeline/wyscout.py` turns raw match events into per-player numbers: minutes (stoppage time
   included), a position group worked out from where the player actually played, passes, runs,
   duels, shots and goalkeeping.
3. `pipeline/xg.py` is our own expected-goals model: a logistic regression on shot angle,
   distance, headers, direct free kicks and counter-attacks, trained on 42,499 league shots and
   tested on 2,788 tournament shots it never saw (AUC 0.78; 253 goals predicted, 232 scored).
4. `pipeline/rating.py` ranks every number against players in the same position, weights the
   six components by position, and stamps a verdict. Rule code only, no model.
5. `pipeline/export.py` writes static JSON per competition, including each player's key actions
   for the pitch map.
6. `web/` is the React + Vite + Tailwind site, with GSAP for the score count-up, the radar, the
   stamp and the pitch-map replay.
7. `scripts/collect_api_football.py` collects recent matches within API-Football's free plan
   (100 requests a day). Raw responses stay in the GitHub Actions cache; only derived passports
   are published. API-Football has no event locations or xG, so these passports have no pitch
   map and leave unrecorded stats out of the score.
8. `.github/workflows/build.yml` runs all of it on every push, once a day, and on demand:
   tests, download, collect, compute, build, deploy to GitHub Pages.

### Turning on API-Football

Create a free account at https://dashboard.api-football.com, copy the key (Account → My Access),
and add it to this repository as an Actions secret named `API_FOOTBALL_KEY`
(Settings → Secrets and variables → Actions). The next daily run starts collecting. Change
`AF_LEAGUES` in the workflow to choose leagues.

## The rating

The Passport Score is the percentile of a weighted average of six components among performances
in the same position at the same tournament (45+ minutes): Passing, Progression, Creation,
Defending, Finishing, and Goals & assists. Strikers are judged most on goals, midfielders on
assists, defenders on defending; goalkeepers get bonus points for a goal or assist. Weights and
bands are in `pipeline/rating.py`. A score of 100 is reserved for the top 0.1% of a position (rating 1.2), so it stays rare; the passport page shows the full arithmetic for every score.

Verdicts: statement game 95+ with a decisive moment, excellent 85+, solid 60+, quiet game 30+,
off day below 30.

## Run it

    pip install -r requirements.txt && python -m pytest -q
    python scripts/fetch_data.py --data data
    python -m pipeline.export --data data --out web/public/data        # add --live live for API-Football
    cd web && npm ci && npm run dev

To retrain the xG model, download the full events archive and run
`python -m pipeline.xg --events DIR_WITH_ALL_EVENTS_FILES`.

## Data credit

Match data: *Soccer match event dataset*, L. Pappalardo and E. Massucco (2019),
https://doi.org/10.6084/m9.figshare.c.4415000, described in Pappalardo et al., "A public data set
of spatio-temporal match events in soccer competitions", *Scientific Data* 6, 236 (2019),
https://doi.org/10.1038/s41597-019-0247-7. Licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The data was processed into
per-player statistics, scores and images for this site.
