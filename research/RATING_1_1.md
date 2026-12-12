# Rating 1.1 (approved December 12, 2026)

What changed from the spec's rating 1.0, and what it does on the real World
Cup 2022. Re-run: `python research/distribution.py out/43_106` after
`python -m pipeline.build ... --out out`.

## Decisions applied

- **Score scale (B).** The score is the percentile of the weighted average
  among performances in the same position group (45+ minutes). "81" means
  better than 81% of central-midfielder performances at this World Cup.
- **Bands.** STATEMENT GAME 95+ with a decisive involvement and 45+ minutes;
  EXCELLENT 85+; SOLID 60+; QUIET GAME 30+; OFF DAY below 30.
- **Goals and assists (Aleks's design).** A sixth component, "Goals &
  assists", built from one number per match: goals and assists weighted by
  position. Counted per match, not per 90, so an extra-time goal is worth
  the same and a cameo is not inflated. Goals moved out of Finishing, so no
  stat counts twice; Finishing now measures shooting (volume, xG, accuracy).

  | Position | Goal counts | Assist counts | Component weight |
  |---|---|---|---|
  | Striker | 0.70 | 0.30 | 40% |
  | Winger | 0.55 | 0.45 | 20% |
  | Attacking midfielder | 0.35 | 0.65 | 20% |
  | Central midfielder | 0.30 | 0.70 | 10% |
  | Defensive midfielder | 0.40 | 0.60 | 5% |
  | Full-back | 0.30 | 0.70 | 10% |
  | Centre-back | 0.50 | 0.50 | 5% |
  | Goalkeeper | not ranked | not ranked | +10 points per goal or assist |

  Defenders are still judged mostly on Defending (35–55%), which includes
  ball recoveries, tackles, interceptions, blocks and clearances.
- **Discipline** is applied on the visible scale after scaling: red card
  minus 10, yellow minus 2.
- **Short samples (D).** Players with 15–44 minutes keep their passport but
  cannot be a STATEMENT GAME and are left out of "best passports" lists.

Full weights:

| | Passing | Progression | Creation | Defending | Finishing | Goals & assists |
|---|---|---|---|---|---|---|
| CB | 20 | 10 | 5 | 55 | 5 | 5 |
| FB | 20 | 20 | 10 | 35 | 5 | 10 |
| DM | 25 | 15 | 10 | 40 | 5 | 5 |
| CM | 25 | 20 | 20 | 20 | 5 | 10 |
| AM | 20 | 15 | 25 | 10 | 10 | 20 |
| W | 15 | 20 | 20 | 10 | 15 | 20 |
| ST | 10 | 10 | 10 | 5 | 25 | 40 |

Goalkeepers: Shot-stopping 60, Distribution 25, Claiming 10, Sweeping 5.

## Results on World Cup 2022 (rated performances, 15+ minutes)

| STATEMENT | EXCELLENT | SOLID | QUIET | OFF DAY | Statement games per match |
|---|---|---|---|---|---|
| 2.1% | 11.9% | 23.8% | 29.0% | 33.2% | 0.62 |

Spread is now the same for every position (median 50, middle 80% about
10–89), so a verdict means the same thing for a goalkeeper and a striker.

Famous games:

| Performance | 1.0 (spec) | 1.1 |
|---|---|---|
| Mbappé, hat-trick in the final | 59 QUIET GAME | 91 EXCELLENT |
| Messi, two goals in the final | 74 SOLID | 98 STATEMENT GAME |
| Gonçalo Ramos, hat-trick v Switzerland | 78 EXCELLENT | 100 STATEMENT GAME |
| Messi v Croatia (goal, assist) | 69 SOLID | 93 EXCELLENT |
| Álvarez v Croatia (two goals) | 66 SOLID | 96 STATEMENT GAME |
| Richarlison v Serbia (two goals) | 63 SOLID | 94 EXCELLENT |
| Lautaro Martínez v Saudi Arabia (no shots on target) | 35 OFF DAY | 17 OFF DAY |

With strikers at 40%, no striker without a goal or assist reaches 85 (the
best scores 80). At 30% one did (91), and Mbappé's final stayed at 84.

## Known issues to handle in Phase 2

- **Ties at 100.** Each position's best performances round to 100, so six
  players tie at the top of the tournament list. Lists break ties on the
  weighted average; the page should show this (for example "best
  winger performance of the tournament").
- **Goalkeepers and shoot-outs.** Shoot-outs are excluded, so Emiliano
  Martínez in the final scores 8 (three goals conceded, two of them
  penalties) and his shoot-out saves do not count. The page must say
  "shoot-out not included". Whether to add a shoot-out note or bonus is a
  later decision.
- **Penalty goals are decisive.** Messi's penalty in the 2–1 defeat to Saudi
  Arabia makes that a STATEMENT GAME (95). Rule as written; review if it
  reads wrong on the page.
- **Season peer sets are small** for some groups (23 players with 270+
  minutes in Messi's group). The season page shows the size, as every
  percentile does.
