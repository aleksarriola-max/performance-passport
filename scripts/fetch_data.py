"""Download the public soccer-logs dataset (Pappalardo et al. 2019, CC BY 4.0).

Uses the GitHub mirror of the figshare collection, pinned to one commit so
every build sees the same data.

  python scripts/fetch_data.py --data data            # all seven competitions
"""
import argparse
import io
import os
import urllib.request
import zipfile

MIRROR = "https://raw.githubusercontent.com/octosport/wyscout-soccer-match-event-dataset"
COMMIT = "eda39f14e72f4ac5a4c272e995c92e59483add6b"


def get(path):
    with urllib.request.urlopen(f"{MIRROR}/{COMMIT}/raw_data/{path}", timeout=300) as r:
        return r.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--competitions", nargs="*",
                    default=["World_Cup", "European_Championship", "England", "Spain", "Italy", "Germany", "France"])
    ap.add_argument("--data", default="data")
    a = ap.parse_args()
    os.makedirs(a.data, exist_ok=True)
    for name in ("players.json", "teams.json"):
        with open(os.path.join(a.data, name), "wb") as f:
            f.write(get(name))
    for archive, prefix in (("matches.zip", "matches"), ("events.zip", "events")):
        with zipfile.ZipFile(io.BytesIO(get(archive))) as z:
            for comp in a.competitions:
                z.extract(f"{prefix}_{comp}.json", a.data)
    with open(os.path.join(a.data, "SOURCE"), "w") as f:
        f.write(f"{MIRROR} @ {COMMIT}\n")
    print(f"downloaded {', '.join(a.competitions)} to {a.data}")


if __name__ == "__main__":
    main()
