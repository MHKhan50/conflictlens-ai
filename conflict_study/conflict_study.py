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
Also: how concentrated deaths are (share of deaths in the top 5% of area-months), and the share of next-month deaths
that fall in the 5% of test area-months each forecast ranks highest.

Checks a reviewer would ask for:
  onset         area-months with no political-violence deaths in the previous 12 months; how often deaths follow and
                whether any forecast can rank them (persistence forecasts are all zero there by construction)
  bootstrap     95% intervals from resampling areas (clusters), for each forecast and for ridge minus each baseline
  per country   MAE and AUROC of every forecast, ridge included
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
        q = urllib.parse.urlencode(
            {"location_code": loc, "output_format": "json", "limit": limit, "offset": off, "app_identifier": APP}
        )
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
                    frames.append(df)
                    print(c, p, df.shape, flush=True)
                    break
            except Exception as e:  # noqa: BLE001
                print("failed", c, p, e, flush=True)
    raw = pd.concat(frames, ignore_index=True)
    raw.to_csv(os.path.join(out, "raw_conflict_events.csv.gz"), index=False, compression="gzip")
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


def run(raw: pd.DataFrame, out: str, n_boot: int = 500) -> dict:
    from sklearn.linear_model import Ridge

    os.makedirs(out, exist_ok=True)
    P = features(panel(raw))
    last = P.month.max()
    test = P[P.month > last - pd.DateOffset(months=12)]
    train = P[P.month <= last - pd.DateOffset(months=12)]
    X = lambda d: np.column_stack(
        [
            np.log1p(d[[f"lag{k}" for k in range(12)]].clip(lower=0)),
            np.log1p(d.ev3),  # noqa: E731
            pd.get_dummies(d.location_code).reindex(columns=sorted(P.location_code.unique()), fill_value=0),
        ]
    )
    m = Ridge(alpha=1.0).fit(X(train), np.log1p(train.target))
    preds = {
        "zero": np.zeros(len(test)),
        "last": test.lag0.to_numpy(),
        "mean3": test.mean3.to_numpy(),
        "mean12": test.mean12.to_numpy(),
        "ridge": np.expm1(m.predict(X(test))).clip(min=0),
    }
    y = test.target.to_numpy()
    any_ = (y > 0).astype(int)
    jit = 1e-9 * np.random.default_rng(0).random(len(y))  # random tie-break for the top-5% capture only
    res = {
        "countries": sorted(P.location_code.unique().tolist()),
        "areas": int(P.area.nunique()),
        "test_months": [str(test.month.min().date()), str(test.month.max().date())],
        "test_rows": int(len(test)),
        "share_area_months_with_deaths": float(any_.mean()),
        "results": {},
    }
    for k, p in preds.items():
        res["results"][k] = {
            "mae": float(np.abs(p - y).mean()),
            "auroc_any_deaths": auroc(any_, p),
            "share_of_deaths_in_top5pct_predicted": capture(y, p + jit),
        }
    allf = P.fat.sort_values(ascending=False).to_numpy()
    res["share_of_deaths_in_top5pct_area_months"] = float(
        allf[: max(1, int(0.05 * len(allf)))].sum() / max(1, allf.sum())
    )

    # onset: no deaths in the previous 12 months
    quiet = (test[[f"lag{k}" for k in range(12)]].sum(1) == 0).to_numpy()
    on = {
        "rows": int(quiet.sum()),
        "share_of_test_rows": float(quiet.mean()),
        "share_with_deaths_next_month": float(any_[quiet].mean()) if quiet.any() else None,
        "share_of_all_next_month_deaths": float(y[quiet].sum() / max(1, y.sum())),
        "auroc": {},
    }
    for k, p in preds.items():
        on["auroc"][k] = auroc(any_[quiet], p[quiet])
    res["onset"] = on

    # area-cluster bootstrap
    areas = test.area.to_numpy()
    ua, inv = np.unique(areas, return_inverse=True)
    rows_of = [np.flatnonzero(inv == i) for i in range(len(ua))]
    rng = np.random.default_rng(1)
    B = {k: {"mae": [], "auroc": []} for k in preds}
    D = {k: {"mae": [], "auroc": []} for k in preds if k != "ridge"}
    for _ in range(n_boot):
        idx = np.concatenate([rows_of[i] for i in rng.integers(0, len(ua), len(ua))])
        yy, aa = y[idx], any_[idx]
        if not 0 < aa.sum() < len(aa):
            continue
        st = {k: (np.abs(p[idx] - yy).mean(), auroc(aa, p[idx])) for k, p in preds.items()}
        for k in preds:
            B[k]["mae"].append(st[k][0])
            B[k]["auroc"].append(st[k][1])
        for k in D:
            D[k]["mae"].append(st["ridge"][0] - st[k][0])
            D[k]["auroc"].append(st["ridge"][1] - st[k][1])
    ci = lambda v: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] if len(v) else None  # noqa: E731
    for k in preds:
        res["results"][k]["mae_ci95"] = ci(B[k]["mae"])
        res["results"][k]["auroc_ci95"] = ci([v for v in B[k]["auroc"] if v is not None])
    res["ridge_minus_baseline_ci95"] = {
        k: {"mae": ci(D[k]["mae"]), "auroc": ci([v for v in D[k]["auroc"] if v is not None])} for k in D
    }
    res["bootstrap"] = {"resamples": n_boot, "unit": "area"}

    per = {}
    for c in sorted(test.location_code.unique()):
        msk = (test.location_code == c).to_numpy()
        yy = y[msk]
        per[c] = {"rows": int(msk.sum()), "share_with_deaths": float((yy > 0).mean())}
        for k, p in preds.items():
            per[c][f"mae_{k}"] = float(np.abs(p[msk] - yy).mean())
            per[c][f"auroc_{k}"] = auroc((yy > 0).astype(int), p[msk])
    res["per_country"] = per
    with open(os.path.join(out, "summary.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "per_country"}, indent=1), flush=True)
    return res


def auroc(y, s):
    from sklearn.metrics import roc_auc_score

    return float(roc_auc_score(y, s)) if 0 < y.sum() < len(y) else None


def capture(y, s, frac=0.05):
    k = max(1, int(frac * len(y)))
    return float(y[np.argsort(-s)[:k]].sum() / max(1e-9, y.sum()))


COL = ["#9e9e9e", "#1f5fbf", "#7cc47c", "#f2c12e", "#d62728"]


def figure(res: dict, path: str):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    R = res["results"]
    k = list(R)
    x = np.arange(len(k))
    c = COL[: len(k)]
    fig, ax = plt.subplots(2, 2, figsize=(12, 8.4))

    def bars(a, vals, cis, title, lo=None):
        a.bar(x, vals, color=c)
        if cis:
            err = np.clip(np.array([[v - ci[0], ci[1] - v] if ci else [0, 0] for v, ci in zip(vals, cis)]).T, 0, None)
            a.errorbar(x, vals, yerr=err, fmt="none", ecolor="black", capsize=3, lw=1)
        a.set_xticks(x, k)
        a.set_title(title, fontsize=10)
        if lo is not None:
            a.set_ylim(lo, 1)

    bars(
        ax[0, 0],
        [R[i]["mae"] for i in k],
        [R[i].get("mae_ci95") for i in k],
        "Mean absolute error, deaths next month (lower is better)",
    )
    bars(
        ax[0, 1],
        [R[i]["auroc_any_deaths"] or 0.5 for i in k],
        [R[i].get("auroc_ci95") for i in k],
        "Any deaths next month: AUROC (95% CI, areas resampled)",
        0.4,
    )
    on = res.get("onset", {}).get("auroc", {})
    bars(
        ax[1, 0],
        [on.get(i) or 0.5 for i in k],
        None,
        f"Onset: areas with no deaths in the past 12 months (AUROC)\n{res.get('onset', {}).get('share_with_deaths_next_month', 0):.1%} of these have deaths next month",
        0.4,
    )
    for a in (ax[0, 1], ax[1, 0]):
        a.axhline(0.5, color="black", lw=0.8, ls="--")
    P = res["per_country"]
    cs_ = sorted(P, key=lambda z: -P[z]["rows"])
    w = 0.18
    for j, m in enumerate(["last", "mean3", "mean12", "ridge"]):
        ax[1, 1].bar(
            np.arange(len(cs_)) + (j - 1.5) * w,
            [P[z].get(f"auroc_{m}") or 0.5 for z in cs_],
            w,
            color=COL[k.index(m)],
            label=m,
        )
    ax[1, 1].set_xticks(np.arange(len(cs_)), cs_, rotation=60, fontsize=8)
    ax[1, 1].set_ylim(0.4, 1)
    ax[1, 1].axhline(0.5, color="black", lw=0.8, ls="--")
    ax[1, 1].legend(fontsize=8, ncol=4, frameon=False, loc="upper right")
    ax[1, 1].set_title("AUROC by country (most area-months first)", fontsize=10)
    for a in ax.ravel():
        a.spines[["top", "right"]].set_visible(False)
        a.grid(axis="y", alpha=0.3)
    fig.suptitle(
        f"{res['areas']} areas in {len(res['countries'])} countries, test {res['test_months'][0]} to {res['test_months'][1]}"
    )
    fig.tight_layout()
    fig.savefig(path, dpi=160)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="conflict_study/results")
    ap.add_argument("--raw", default=None, help="use a saved raw CSV instead of downloading")
    ap.add_argument("--boot", type=int, default=500)
    ap.add_argument("--rolling", action="store_true", help="rolling-origin study over four test years")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    raw = pd.read_csv(a.raw) if a.raw else get(a.out)
    try:
        if a.rolling:
            rolling_figure(rolling(raw, a.out, n_boot=a.boot), os.path.join(a.out, "conflict_rolling.png"))
        else:
            res = run(raw, a.out, a.boot)
            figure(res, os.path.join(a.out, "conflict_forecast.png"))
    except Exception as e:  # noqa: BLE001
        print("analysis failed; raw table saved for offline analysis:", repr(e), flush=True)


def rolling(raw: pd.DataFrame, out: str, offsets=(0, 12, 24, 36), n_boot: int = 200) -> dict:
    """Rolling origin: the same study with the test year ending 0, 12, 24 and 36 months before the last month,
    each trained only on data before its own test year. Shows whether one test year was a lucky one."""
    end = pd.to_datetime(raw["reference_period_start"]).max()
    res = {}
    for off in offsets:
        cut = end - pd.DateOffset(months=off)
        sub = raw[pd.to_datetime(raw["reference_period_start"]) <= cut]
        r = run(sub, os.path.join(out, f"origin_minus_{off}"), n_boot)
        res[f"{r['test_months'][0]} to {r['test_months'][1]}"] = {
            "test_rows": r["test_rows"],
            "share_with_deaths": r["share_area_months_with_deaths"],
            "results": {
                k: {
                    m: v[m]
                    for m in (
                        "mae",
                        "mae_ci95",
                        "auroc_any_deaths",
                        "auroc_ci95",
                        "share_of_deaths_in_top5pct_predicted",
                    )
                }
                for k, v in r["results"].items()
            },
            "ridge_minus_baseline_ci95": r["ridge_minus_baseline_ci95"],
            "onset": r["onset"],
        }
    with open(os.path.join(out, "rolling_summary.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    return res


def rolling_figure(res: dict, path: str):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    win = sorted(res)
    k = list(res[win[0]]["results"])
    x = np.arange(len(win))
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.3))
    for i, m in enumerate(k):
        for a, key in ((ax[0], "auroc_any_deaths"), (ax[1], "mae")):
            v = np.array([res[w]["results"][m][key] or 0.5 for w in win])
            ci = [res[w]["results"][m].get(key.replace("_any_deaths", "") + "_ci95") for w in win]
            err = np.clip(np.array([[vv - c[0], c[1] - vv] if c else [0, 0] for vv, c in zip(v, ci)]).T, 0, None)
            a.errorbar(x + (i - 2) * 0.06, v, yerr=err, fmt="o-", color=COL[i], capsize=2, label=m)
        ax[2].plot(x, [res[w]["onset"]["auroc"][m] or 0.5 for w in win], "o-", color=COL[i], label=m)
    for a, t in zip(
        ax,
        (
            "AUROC, any deaths next month",
            "Mean absolute error (lower is better)",
            "Onset AUROC (no deaths in past 12 months)",
        ),
    ):
        a.set_xticks(x, [w.replace(" to ", "\nto ") for w in win], fontsize=8)
        a.set_title(t, fontsize=10)
        a.spines[["top", "right"]].set_visible(False)
        a.grid(axis="y", alpha=0.3)
    ax[0].axhline(0.5, color="black", lw=0.8, ls="--")
    ax[2].axhline(0.5, color="black", lw=0.8, ls="--")
    ax[0].legend(fontsize=8, frameon=False)
    fig.suptitle("Rolling origin: four test years, each model trained only on earlier months")
    fig.tight_layout()
    fig.savefig(path, dpi=160)


if __name__ == "__main__":
    main()
