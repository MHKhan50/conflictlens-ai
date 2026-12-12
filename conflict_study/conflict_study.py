"""How predictable is next month's conflict violence, district by district?

Data: HDX HAPI conflict events (ACLED-derived monthly counts of events and fatalities per admin-2 area, by event
type) for countries with humanitarian response plans. The raw tables are saved first, so the analysis can be redone
offline. Data stay under the source's terms and are not committed.

Forecast target: fatalities from political violence in an area in month t+1. Forecasts, all using months up to t only:
  zero          predict no deaths
  last          last month's value (persistence)
  mean3 / mean12 the mean of the last 3 / 12 months
  ridge         ridge regression on log1p of the last 12 months, events in the last 3 months and the country, trained on
                months before the test year
Scored on the last 12 months available: mean absolute error, and for "any deaths next month" the AUROC of each forecast.
Also: how concentrated deaths are (share of deaths in the top 5% of area-months).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

BASE = "https://hapi.humdata.org/api/v2/"
APP = base64.b64encode(b"masmatix-research:muzammal@masmatixinnovations.co.uk").decode()
PATHS = ["coordination-context/conflict-events", "coordination-context/conflict-event"]
COUNTRIES = ("YEM", "SDN", "SYR", "AFG", "SOM", "MLI", "BFA", "NGA", "COD", "MMR", "ETH", "HTI", "PSE", "UKR")


def fetch(path, loc, limit=10000):
    rows, off = [], 0
    while True:
        q = urllib.parse.urlencode({"location_code": loc, "output_format": "json", "limit": limit, "offset": off,
                                    "app_identifier": APP})
        with urllib.request.urlopen(BASE + path + "?" + q, timeout=300) as r:
            d = json.loads(r.read()).get("data", [])
        rows += d
        if len(d) < limit:
            return pd.DataFrame(rows)
        off += limit


def get(out):
    os.makedirs(out, exist_ok=True)
    frames = []
    for c in COUNTRIES:
        for p in PATHS:
            try:
                df = fetch(p, c)
                if len(df):
                    frames.append(df); print(c, p, df.shape, flush=True); break
            except Exception as e:  # noqa: BLE001
                print("failed", c, p, e, flush=True)
    raw = pd.concat(frames, ignore_index=True)
    raw.to_csv(os.path.join(out, "raw_conflict_events.csv"), index=False)
    print("columns", list(raw.columns), flush=True)
    return raw


def panel(raw: pd.DataFrame) -> pd.DataFrame:
    d = raw.copy()
    d["month"] = pd.to_datetime(d["reference_period_start"]).dt.to_period("M").dt.to_timestamp()
    area = "admin2_code" if "admin2_code" in d and d.admin2_code.notna().any() else "admin1_code"
    d = d[d[area].notna()]
    et = d["event_type"].astype(str).str.lower()
    pv = et.str.contains("political") | et.str.contains("civilian")
    d["pv_fat"] = np.where(pv, pd.to_numeric(d["fatalities"], errors="coerce").fillna(0), 0)
    d["ev"] = pd.to_numeric(d["events"], errors="coerce").fillna(0)
    g = d.groupby(["location_code", area, "month"]).agg(fat=("pv_fat", "sum"), ev=("ev", "sum")).reset_index()
    g = g.rename(columns={area: "area"})
    # full grid of months per area
    out = []
    for (loc, a), x in g.groupby(["location_code", "area"]):
        idx = pd.date_range(x.month.min(), g[g.location_code == loc].month.max(), freq="MS")
        x = x.set_index("month").reindex(idx).fillna({"fat": 0, "ev": 0})
        x["location_code"], x["area"] = loc, a
        out.append(x.rename_axis("month").reset_index())
    return pd.concat(out, ignore_index=True)


def features(p: pd.DataFrame) -> pd.DataFrame:
    p = p.sort_values(["area", "month"]).copy()
    gb = p.groupby("area")
    p["target"] = gb.fat.shift(-1)
    for k in range(12):
        p[f"lag{k}"] = gb.fat.shift(k)
    p["ev3"] = gb.ev.transform(lambda s: s.rolling(3, min_periods=1).sum())
    p["mean3"] = p[[f"lag{k}" for k in range(3)]].mean(1)
    p["mean12"] = p[[f"lag{k}" for k in range(12)]].mean(1)
    return p.dropna(subset=["target"] + [f"lag{k}" for k in range(12)])


def run(raw: pd.DataFrame, out: str) -> dict:
    from sklearn.linear_model import Ridge
    from sklearn.metrics import roc_auc_score
    P = features(panel(raw))
    last = P.month.max()
    test = P[P.month > last - pd.DateOffset(months=12)]
    train = P[P.month <= last - pd.DateOffset(months=12)]
    X = lambda d: np.column_stack([np.log1p(d[[f"lag{k}" for k in range(12)]].clip(lower=0)), np.log1p(d.ev3),  # noqa: E731
                                   pd.get_dummies(d.location_code).reindex(columns=sorted(P.location_code.unique()), fill_value=0)])
    m = Ridge(alpha=1.0).fit(X(train), np.log1p(train.target))
    preds = {"zero": np.zeros(len(test)), "last": test.lag0.to_numpy(), "mean3": test.mean3.to_numpy(),
             "mean12": test.mean12.to_numpy(), "ridge": np.expm1(m.predict(X(test))).clip(min=0)}
    y = test.target.to_numpy(); any_ = (y > 0).astype(int)
    res = {"countries": sorted(P.location_code.unique().tolist()), "areas": int(P.area.nunique()),
           "test_months": [str(test.month.min().date()), str(test.month.max().date())], "test_rows": int(len(test)),
           "share_area_months_with_deaths": float(any_.mean()), "results": {}}
    for k, p in preds.items():
        res["results"][k] = {"mae": float(np.abs(p - y).mean()),
                             "auroc_any_deaths": float(roc_auc_score(any_, p + 1e-9 * np.random.default_rng(0).random(len(p)))) if 0 < any_.sum() < len(any_) else None}
    allf = P.fat.sort_values(ascending=False).to_numpy()
    res["share_of_deaths_in_top5pct_area_months"] = float(allf[: max(1, int(0.05 * len(allf)))].sum() / max(1, allf.sum()))
    per = {}
    for c, t in test.groupby("location_code"):
        yy = t.target.to_numpy()
        per[c] = {"rows": int(len(t)), "mae_last": float(np.abs(t.lag0 - yy).mean()), "mae_mean3": float(np.abs(t.mean3 - yy).mean()),
                  "mae_zero": float(np.abs(yy).mean())}
    res["per_country"] = per
    with open(os.path.join(out, "summary.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "per_country"}, indent=1), flush=True)
    return res


def figure(res: dict, path: str):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    R = res["results"]; k = list(R)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    ax[0].bar(k, [R[x]["mae"] for x in k], color=["#9e9e9e", "#1f5fbf", "#7cc47c", "#f2c12e", "#d62728"][:len(k)])
    ax[0].set_title("Mean absolute error, deaths next month (lower is better)")
    ax[1].bar(k, [R[x]["auroc_any_deaths"] or 0 for x in k], color=["#9e9e9e", "#1f5fbf", "#7cc47c", "#f2c12e", "#d62728"][:len(k)])
    ax[1].set_ylim(0.5, 1); ax[1].set_title("Telling areas with any deaths next month (AUROC)")
    for a in ax:
        a.spines[["top", "right"]].set_visible(False); a.grid(axis="y", alpha=0.3)
    fig.suptitle(f"{res['areas']} areas in {len(res['countries'])} countries, test {res['test_months'][0]} to {res['test_months'][1]}")
    fig.tight_layout(); fig.savefig(path, dpi=160)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="conflict_study/results")
    ap.add_argument("--raw", default=None, help="use a saved raw CSV instead of downloading"); a = ap.parse_args()
    raw = pd.read_csv(a.raw) if a.raw else get(a.out)
    try:
        res = run(raw, a.out); figure(res, os.path.join(a.out, "conflict_forecast.png"))
    except Exception as e:  # noqa: BLE001
        print("analysis failed; raw table saved for offline analysis:", repr(e), flush=True)


if __name__ == "__main__":
    main()
