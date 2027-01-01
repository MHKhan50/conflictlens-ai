# Example

Four fictional reports about one event: a local bulletin, a wire story that repeats it, a hospital figure that
differs, and an official denial.

```bash
python -m conflict_lens.claims_cli examples/fictional_reports.json --out out/
```

Expected: one claim, marked **disputed**, with the wire story counted as a repeat of the bulletin rather than an
independent source. `expected_brief.md` is the brief this run writes. All names and places are invented.
