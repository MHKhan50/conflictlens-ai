import pandas as pd

from conflict_lens.watchlist import main, watchlist


def raw():
    rows = []
    months = pd.date_range("2025-01-01", "2026-11-01", freq="MS")
    for m in months:
        recent = m >= pd.Timestamp("2026-09-01")
        for area, fat, ev in (("A", 10, 5), ("B", 2, 2), ("C", 0, 0), ("D", 30 if not recent else 0, 3)):
            rows.append(
                {
                    "location_code": "SDN",
                    "admin2_code": area,
                    "reference_period_start": m.date().isoformat(),
                    "event_type": "political_violence",
                    "events": ev,
                    "fatalities": fat,
                }
            )
        rows.append(
            {
                "location_code": "SDN",
                "admin2_code": "Q",
                "reference_period_start": m.date().isoformat(),
                "event_type": "political_violence",
                "events": 4 if recent else 0,
                "fatalities": 0,
            }
        )
    return pd.DataFrame(rows)


def test_ranking_uses_the_last_three_months():
    ranked, _, last = watchlist(raw())
    assert last == pd.Timestamp("2026-11-01")
    assert list(ranked.area) == ["A", "B"]  # D was violent before, quiet for 3 months
    assert ranked.iloc[0].deaths_last_3m == 30


def test_quiet_but_active_areas_are_listed_apart():
    _, quiet, _ = watchlist(raw())
    assert list(quiet.area) == ["Q"]


def test_cli(tmp_path, capsys):
    f = tmp_path / "e.csv"
    raw().to_csv(f, index=False)
    main([str(f), "--country", "sdn", "--top", "5", "--out", str(tmp_path / "w.csv")])
    out = capsys.readouterr().out
    assert "a ranking, not a forecast" in out and "Quiet but active: 1" in out
