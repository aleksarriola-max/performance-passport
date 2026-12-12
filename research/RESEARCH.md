# Phase 0 research: Performance Passport

Run December 12, 2026 against StatsBomb open data commit
`4b73468fc5b0f1950f9f66fada70ad3a4f9327cb` (2026-09-07). Every number below
comes from the scripts in this repository (`pipeline/`, `research/`), run on
the real World Cup 2022 data. Re-run with:

    python -m pipeline.build --data DATA_DIR --competition 43 --season 106 --out out
    python research/distribution.py out/43_106

## The table

| # | Item | Finding | Status |
|---|------|---------|--------|
| 1 | Coverage | 80 competition-seasons. World Cup 2022 (43/106): 64 matches, 32 teams, 360 data. Euro 2024 (55/282): 51 matches, 24 teams. Women's World Cup 2023 (72/107): 64 matches, 32 teams. All complete. **Correction to spec v2:** Bundesliga 2015/16 is Leverkusen's 34 matches only, not a full season. Also complete and not in the spec: World Cup 2018 (64), Euro 2020 (51), Copa America 2024 (32), AFCON 2023 (52), Women's Euros 2022 and 2025 (31 each), and several women's league seasons. Full list: `research/coverage.csv`. | OK, v1 list confirmed |
| 2 | Licence | StatsBomb Public Data User Agreement (updated 8 Sep 2023). Analysis "may be shared publicly"; the StatsBomb logo is required on any publication (1.4); no commercial exploitation of the data or analysis (1.2.2). But 1.2.1 forbids distributing, reproducing or "in any way" providing **the data** to a third party. Derived passports (scores, percentiles) read as analysis. A public database or JSON of per-event rows with coordinates (the pitch-map table) is close to redistributing the data, because anyone can download it. | **Decision needed (A)** |
| 3 | Metric definitions | Every field Section 3.5 needs exists; no shot lacks xG, no pass or carry lacks an end location. Per team per match: 535 passes, 42 progressive passes, 31 into final third, 7 into the box, 48 progressive carries, 19 shot-creating actions, 8 key passes, 17 tackles, 11 interceptions, 42 recoveries. Progressive carries run high (5-yard rule); percentiles are rank-based, so this changes little. | OK |
| 4 | Position mapping | 23 position names used in WC 2022, all mapped. Lineup files contain broken clocks for temporary "player off/on" (e.g. Messi in the final), so minutes now come from events (starting XI, substitutions, red cards) and the lineup only decides the group. Minutes include stoppage time: Messi 791, not the 690 public sites show. | OK, labelled on page |
| 5 | Peer sets | Match peer set (45+ min): GK 128, CB 299, FB 271, DM 220, CM 114, AM 63, W 226, ST 186. Season set (270+ min) computed in Phase 1. AM at 63 is the thinnest but usable. 45 and 270 are sensible. | OK |
| 6 | Rating on the real tournament | Engine and all spec tests pass (16 tests). But scores bunch: median 49, 90th percentile 67, 99th 79, max 89. With bands 85/75/60/45: **OFF DAY 41%, QUIET 39%, SOLID 18%, EXCELLENT 2.5%, one STATEMENT GAME in 64 matches.** Mbappé's hat-trick in the final scores 59, QUIET GAME. Short-sample subs top the list (Antony, 18 min, 86). | **Decisions needed (B, C, D)** |
| 7 | Gaps | No post-shot xG (confirmed). Shoot-outs are excluded, so Livaković's shoot-out against Japan does not count, and Dumfries' red card after the shoot-out does not either. No missing events in WC 2022. | OK, labelled on page |
| 8 | Pipeline limits | Whole tournament builds in 4 s; output 6.3 MB of JSON. Three tournaments fit easily in Supabase Free (500 MB). GitHub Actions is free on a public repo, 6 h per job. **But Supabase Free pauses a project after 1 week of inactivity**, so a portfolio site with a quiet week goes dark. Edge Functions: 2 s CPU per request, 150 s wall clock on Free, confirming the move to GitHub Actions. | **Decision needed (E)** |

## Note (what this means for the build)

The data is sound and the pipeline works: goals (172 with 3 own goals),
Mbappé 8, Messi 7, Giroud 4 and the cards all match the real tournament.
The spec's rules are implementable exactly as written, and the tests prove it.

Two things must change before any page shows a verdict. First, the score
scale: averaging percentiles compresses everything toward 50, so the bands
fire almost never at the top and far too often at the bottom, and the
spread differs by position (the middle 80% of goalkeeper scores runs 28–76, of centre-back scores 36–63).
Second, the formula does not let a hat-trick matter: goals are one stat out
of four in a component worth 20% for a winger.

The licence allows the passports themselves. It is unclear on the pitch
map, which needs per-event rows that anyone could download. Writing to
StatsBomb for consent costs one email and removes the doubt.

## Decisions for Aleks

**A. Licence and the pitch map.** (1) Email StatsBomb asking for written
consent to show per-event pitch maps (recommended; build the passports
meanwhile and do the pitch map last), or (2) drop per-event rows and show
only derived numbers.

**B. Score scale.** Measured shares of rated performances:

| Option | STATEMENT | EXCELLENT | SOLID | QUIET | OFF DAY | Statement games per match |
|---|---|---|---|---|---|---|
| Spec as written (85/75/60/45) | 0.1% | 2.5% | 17.9% | 38.9% | 40.7% | 0.02 |
| A: same formula, bands 75/65/50/35 | 1.1% | 11.1% | 34.4% | 37.6% | 15.8% | 0.31 |
| B: score = percentile of the weighted average within the position group, bands 95/85/60/30 | 1.9% | 12.8% | 23.8% | 28.7% | 32.9% | 0.55 |

Recommendation: **B**. It fixes the different spreads by position, and the
score then reads plainly: "81 = better than 81% of central-midfielder
performances at this World Cup." With B, Messi's final is 96 (STATEMENT),
Gonçalo Ramos's hat-trick 98 (STATEMENT), Messi v Croatia 93 (EXCELLENT).

**C. Goals.** Under every option, Mbappé's hat-trick in the final is SOLID
at best (Creation 30, Passing 58; he is classed as a winger). Choose: keep
it (the passport rates the whole game, not the goals), or give goal
contributions more weight (for example, goals and assists as their own
small component, or two or more goals/assists always qualifying as
decisive with the STATEMENT threshold lowered).

**D. Short samples.** Players with 15–44 minutes (374 passports) are
ranked on per-90 numbers and top the lists. Recommendation: keep their
passports, but exclude them from "best passports" lists and the
STATEMENT verdict.

**E. Hosting.** Supabase Free pauses after a quiet week. Recommendation:
skip the database. GitHub Actions builds the passports as static JSON and
deploys them with the site (GitHub Pages or Cloudflare Pages, both free,
no pausing). The data never changes, so nothing is lost. Alternative: keep
Supabase and add a weekly keep-alive job.

## Real worked examples (replace the illustrative ones once B and C are decided)

- Striker, OFF DAY + "Invisible in attack": Lautaro Martínez, Argentina v
  Saudi Arabia (group stage), 110 min, score 35. Components: Passing 38,
  Progression 23, Creation 30, Defending 31, Finishing 40.
- Central midfielder with "Ran the game": no central midfielder reaches
  EXCELLENT under the spec as written (that is decision B again). Best
  candidate: Mateo Kovačić, Croatia v Argentina (semi-final), 99 min, score
  71 SOLID. Components: Passing 74, Progression 92, Creation 81, Defending
  63, Finishing 33.
