"""Download one competition-season of StatsBomb open data into DATA_DIR.

Runs inside GitHub Actions at build time. The data is never committed
(StatsBomb Public Data User Agreement, 1.2.1).

  python scripts/fetch_open_data.py --competition 43 --season 106 --data data
"""
import argparse, json, os, subprocess, urllib.request
from concurrent.futures import ThreadPoolExecutor

REPO = "https://github.com/statsbomb/open-data.git"
RAW = "https://raw.githubusercontent.com/statsbomb/open-data/{ref}/data/{path}"


def head_commit():
    out = subprocess.check_output(["git", "ls-remote", REPO, "HEAD"], text=True)
    return out.split()[0]


def fetch(ref, path, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with urllib.request.urlopen(RAW.format(ref=ref, path=path), timeout=120) as r:
        body = r.read()
    json.loads(body)  # fail loudly on a broken file
    with open(dest, "wb") as f:
        f.write(body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--competition", type=int, required=True)
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--data", default="data")
    a = ap.parse_args()
    ref = head_commit()
    c, s = a.competition, a.season
    fetch(ref, f"matches/{c}/{s}.json", f"{a.data}/matches/{c}_{s}.json")
    ids = [m["match_id"] for m in json.load(open(f"{a.data}/matches/{c}_{s}.json"))]
    jobs = []
    for mid in ids:
        jobs.append((f"events/{mid}.json", f"{a.data}/events/{mid}.json"))
        jobs.append((f"lineups/{mid}.json", f"{a.data}/lineups/{mid}.json"))
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda j: fetch(ref, *j), jobs))
    with open(f"{a.data}/COMMIT", "w") as f:
        f.write(ref)
    print(f"{len(ids)} matches at commit {ref}")


if __name__ == "__main__":
    main()
