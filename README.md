# Performance Passport

One animated passport page for every player, in every match, from real StatsBomb event data.

**Live site:** https://aleksarriola-max.github.io/performance-passport/

**Status:** v1.0, FIFA World Cup 2022. Match centre, player passport, compare and season passport pages. Rating version 1.1.

## How it works

1. `scripts/fetch_open_data.py` downloads one competition from StatsBomb open data at build time.
   The raw data is never committed (StatsBomb Public Data User Agreement, 1.2.1).
2. `pipeline/` computes every player-match: minutes and position group, metrics (spec 3.5),
   percentiles against position peers, the Passport Score and the verdict. Rule code only.
3. `pipeline/export.py` writes static JSON the site reads. No database, nothing to pause.
4. `web/` is the React + Vite + Tailwind site (GSAP for the score count-up, radar draw and verdict stamp).
   Pitch maps are drawn as images at build time; no event coordinates are published.
5. `.github/workflows/build.yml` runs all of it: tests, download, compute, build, deploy to GitHub Pages.

## Rating 1.1

Score = percentile of a weighted average of six components among performances in the same
position group at the same competition (45+ minutes). Weights, bands and the goals-and-assists
rules by position: `research/RATING_1_1.md`. Every weight is in `pipeline/rating.py`.

## Run it

    pip install -r requirements.txt && python -m pytest -q
    python scripts/fetch_open_data.py --competition 43 --season 106 --data data
    python -m pipeline.export --data data --competition 43 --season 106 --out web/public/data --commit "$(cat data/COMMIT)"
    cd web && npm ci && npm run dev

## Data

StatsBomb Open Data (github.com/statsbomb/open-data), used under the StatsBomb Public Data User Agreement.
Analysis published here must carry the StatsBomb logo (from the StatsBomb media pack).
