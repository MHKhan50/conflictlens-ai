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
                rows.append(
                    {
                        "location_code": "YEM" if a < 10 else "SDN",
                        "admin2_code": f"A{a}",
                        "event_type": et,
                        "events": int(rng.poisson(level + 1)),
                        "fatalities": int(rng.poisson(level)) if et == "political_violence" else 0,
                        "reference_period_start": m.strftime("%Y-%m-%dT00:00:00"),
                    }
                )
    res = cs.run(pd.DataFrame(rows), str(tmp_path), n_boot=30)
    R = res["results"]
    assert R["mean12"]["mae"] < R["zero"]["mae"]
    assert R["ridge"]["auroc_any_deaths"] > 0.6
    lo, hi = R["ridge"]["auroc_ci95"]
    assert lo <= R["ridge"]["auroc_any_deaths"] <= hi
    assert "onset" in res and res["onset"]["rows"] >= 0
    assert "auroc_ridge" in res["per_country"]["YEM"]
    assert 0 < R["ridge"]["share_of_deaths_in_top5pct_predicted"] <= 1
    cs.figure(res, str(tmp_path / "f.png"))


def test_rolling(tmp_path):
    rng = np.random.default_rng(1)
    rows = []
    for a in range(12):
        for m in pd.date_range("2018-01-01", "2024-12-01", freq="MS"):
            f = int(rng.poisson(2 if a % 2 else 0.1))
            rows.append(
                {
                    "location_code": "YEM",
                    "admin2_code": f"A{a}",
                    "event_type": "political_violence",
                    "events": f + 1,
                    "fatalities": f,
                    "reference_period_start": m.strftime("%Y-%m-%dT00:00:00"),
                }
            )
    res = cs.rolling(pd.DataFrame(rows), str(tmp_path), offsets=(0, 12), n_boot=10)
    assert len(res) == 2 and all("ridge" in v["results"] for v in res.values())
    cs.rolling_figure(res, str(tmp_path / "r.png"))
