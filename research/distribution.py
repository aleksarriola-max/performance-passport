"""Phase 0 item 6: the rating rules run against the whole tournament."""
import json, glob, sys, statistics as st
from collections import Counter, defaultdict

base = sys.argv[1]
rows = [r for f in glob.glob(f"{base}/passports/*.json") for r in json.load(open(f))]
rated = [r for r in rows if r["score"] is not None]
full = [r for r in rated if r["minutes"] >= 45]

print(f"player-matches {len(rows)}, rated (15+ min) {len(rated)}, 45+ min {len(full)}")
print("\nScore by position group (45+ min): n, median, p10, p90, mean")
for g in ["GK", "CB", "FB", "DM", "CM", "AM", "W", "ST"]:
    s = sorted(r["score"] for r in full if r["group"] == g)
    q = lambda p: s[int(p * (len(s) - 1))]
    print(f"  {g:3s} {len(s):4d}  med {st.median(s):5.1f}  p10 {q(.1):3d}  p90 {q(.9):3d}  mean {st.mean(s):5.1f}")
s = sorted(r["score"] for r in full)
print(f"  ALL {len(s):4d}  med {st.median(s):5.1f}  p90 {s[int(.9*(len(s)-1))]}  p99 {s[int(.99*(len(s)-1))]}  max {s[-1]}")

print("\nVerdict shares (rated players, 15+ min):")
vc = Counter(r["verdict"] for r in rated)
for v in ["STATEMENT GAME", "EXCELLENT", "SOLID", "QUIET GAME", "OFF DAY"]:
    print(f"  {v:15s} {vc[v]:5d}  {100*vc[v]/len(rated):5.1f}%")
nm = len({r['match_id'] for r in rows})
print(f"  statement games per match: {vc['STATEMENT GAME']/nm:.2f}")
print("  85+ but no decisive moment (-> EXCELLENT):", sum(1 for r in rated if r['score'] >= 85 and not r['decisive']))

print("\nFlag frequency:")
fc = Counter(f for r in rows for f in r["flags"])
for f, n in fc.most_common():
    print(f"  {f:22s} {n:4d}  ({n/nm:.2f} per match)")

print("\nTop 10 passports:")
mm = {m["match_id"]: m for m in json.load(open(f"{base}/matches.json"))}
for r in sorted(rated, key=lambda r: (-r["score"], -r["minutes"]))[:10]:
    m = mm[r["match_id"]]
    opp = m["away_team"]["away_team_name"] if r["team"] == m["home_team"]["home_team_name"] else m["home_team"]["home_team_name"]
    print(f"  {r['score']:3d} {r['verdict']:14s} {r['player']:24s} {r['group']:3s} {r['team']} v {opp} "
          f"({m['competition_stage']['name']}, {int(r['minutes'])} min) {'; '.join(r['decisive'])}")

print("\nCards: red", sum(r['counts']['red'] for r in rows), "yellow", sum(r['counts']['yellow'] for r in rows))
print("Short samples (15-44 min, rated vs full peer set):", sum(1 for r in rated if r['minutes'] < 45))
print("Players with a second group (30+ min):", sum(1 for r in rows if r['second_group']))
