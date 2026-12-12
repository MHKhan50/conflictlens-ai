import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "conflict_study"))
import conflict_study as cs  # noqa: E402


def test_run(tmp_path):
    rng = np.random.default_rng(0)
    rows = []
    months = pd.date_range("2020-01-01", "2024-12-01", freq="MS")
    for a in range(20):
        level = rng.gamma(1.0, 3.0) if a % 2 else 0.2
        for m in months:
            for et in ("political_violence", "demonstration"):
                rows.append({"location_code": "YEM" if a < 10 else "SDN", "admin2_code": f"A{a}", "event_type": et,
                             "events": int(rng.poisson(level + 1)), "fatalities": int(rng.poisson(level)) if et == "political_violence" else 0,
                             "reference_period_start": m.strftime("%Y-%m-%dT00:00:00")})
    res = cs.run(pd.DataFrame(rows), str(tmp_path))
    R = res["results"]
    assert R["mean12"]["mae"] < R["zero"]["mae"]
    assert R["ridge"]["auroc_any_deaths"] > 0.6
    cs.figure(res, str(tmp_path / "f.png"))
