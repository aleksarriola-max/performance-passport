# Performance Passport

One animated passport page for every player, in every match, from real StatsBomb event data.

**Status: Phase 0 (research) complete, awaiting approval.** See `research/RESEARCH.md`.

- `pipeline/` - ingest, minutes and positions, metrics (spec 3.5), percentiles, rating and verdict engine (spec 3.4, 4)
- `tests/` - the spec's worked examples and edge cases (`python -m pytest`)
- `research/` - the Phase 0 report and scripts

Data: StatsBomb Open Data (github.com/statsbomb/open-data), used under the StatsBomb Public Data User Agreement.
The raw data is downloaded at build time and is never committed to this repository.
