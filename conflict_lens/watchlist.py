"""Next month's watchlist for humanitarian planners, from HDX HAPI conflict events.

    python -m conflict_lens.watchlist hapi_conflict_events.csv [--country SDN] [--top 20] [--out watchlist.csv]

Built on the study's findings (README, Results):
- The ranking uses the mean of the last 3 months of political-violence deaths per area. It put as many of next
  month's deaths into the top 5% as the best model did (finding 2), and anyone can check it by hand.
- The watchlist is a ranking, not a death forecast: MAE rewards predicting nothing (finding 3), so no counts are
  promised.
- New violence is barely predictable (finding 4). Areas that had no deaths for 12 months but events in the last 3
  months are listed separately as "quiet but active": the forecast is blind there, so they need field reports, not
  this list.
For planning protection and aid, not for any military use.
"""

from __future__ import annotations

import argparse
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "conflict_study"))
from conflict_study import panel  # noqa: E402


def watchlist(raw: pd.DataFrame, top: int = 20):
    p = panel(raw).sort_values(["area", "month"])
    last = p.month.max()
    hist = p[p.month > last - pd.DateOffset(months=12)]
    g = hist.groupby(["location_code", "area"])
    m3 = hist[hist.month > last - pd.DateOffset(months=3)].groupby(["location_code", "area"])
    t = pd.DataFrame({"deaths_last_3m": m3.fat.sum(), "events_last_3m": m3.ev.sum(), "deaths_last_12m": g.fat.sum()})
    t["mean3"] = t.deaths_last_3m / 3
    t = t.fillna(0).reset_index()
    ranked = t[t.mean3 > 0].sort_values(["mean3", "events_last_3m"], ascending=False).head(top)
    quiet = t[(t.deaths_last_12m == 0) & (t.events_last_3m > 0)].sort_values("events_last_3m", ascending=False)
    return ranked.assign(rank=range(1, len(ranked) + 1)), quiet, last


def main(argv=None):
    ap = argparse.ArgumentParser(prog="conflict_lens.watchlist")
    ap.add_argument("events")
    ap.add_argument("--country", help="ISO3 code, e.g. SDN")
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    raw = pd.read_csv(a.events)
    if a.country:
        raw = raw[raw.location_code == a.country.upper()]
    ranked, quiet, last = watchlist(raw, a.top)
    print(
        f"Watchlist for the month after {last:%B %Y}: top {len(ranked)} areas by the 3-month average of "
        "political-violence deaths (a ranking, not a forecast of numbers)."
    )
    print(ranked[["rank", "location_code", "area", "deaths_last_3m", "events_last_3m"]].to_string(index=False))
    print(
        f"\nQuiet but active: {len(quiet)} areas with no deaths in 12 months but events in the last 3. The "
        "forecast cannot see new violence (study finding 4); check field reports for these."
    )
    if len(quiet):
        print(quiet.head(10)[["location_code", "area", "events_last_3m"]].to_string(index=False))
    if a.out:
        ranked.to_csv(a.out, index=False)
    return ranked, quiet


if __name__ == "__main__":
    main()
