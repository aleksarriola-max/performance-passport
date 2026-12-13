"""Download the public soccer-logs dataset (Pappalardo et al. 2019, CC BY 4.0).

Uses the GitHub mirror of the figshare collection, pinned to one commit so
every build sees the same data.

  python scripts/fetch_data.py --competition World_Cup --data data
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
    ap.add_argument("--competition", default="World_Cup")
    ap.add_argument("--data", default="data")
    a = ap.parse_args()
    os.makedirs(a.data, exist_ok=True)
    for name in ("players.json", "teams.json"):
        with open(os.path.join(a.data, name), "wb") as f:
            f.write(get(name))
    for archive, member in (("matches.zip", f"matches_{a.competition}.json"),
                            ("events.zip", f"events_{a.competition}.json")):
        with zipfile.ZipFile(io.BytesIO(get(archive))) as z:
            z.extract(member, a.data)
    with open(os.path.join(a.data, "SOURCE"), "w") as f:
        f.write(f"{MIRROR} @ {COMMIT}\n")
    print(f"downloaded {a.competition} to {a.data}")


if __name__ == "__main__":
    main()
