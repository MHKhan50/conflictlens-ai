"""python -m conflict_lens.claims_cli reports.csv|feed.xml [--names names.txt] [--out out] [--docx]"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import claims as C


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="conflict_lens.claims_cli")
    ap.add_argument("reports", type=Path, nargs="+",
                    help="CSV/JSON of reports, saved RSS/Atom files, or folders of PDF, Word, text and image files")
    ap.add_argument("--ocr-lang", default="eng", help="Tesseract languages for scans and images, e.g. ara+urd+eng")
    ap.add_argument("--names", type=Path, help="text file of private names to mask, one per line")
    ap.add_argument("--out", type=Path, default=Path("out"))
    ap.add_argument("--docx", action="store_true")
    ap.add_argument("--page", action="store_true", help="also write a researcher's page of the cards (cards.html)")
    ap.add_argument("--ledger", type=Path, help="shared claims ledger (JSON) with SentinelAid and the other tool")
    ap.add_argument("--pdf", action="store_true", help="also write the research brief as PDF")
    a = ap.parse_args(argv)
    from .documents import read_folder

    reports = [r for p in a.reports for r in (read_folder(p, a.ocr_lang) if p.is_dir() else C.read_reports(p))]
    names = a.names.read_text(encoding="utf-8").split("\n") if a.names else None
    names = [n.strip() for n in names or [] if n.strip()]
    cs = C.cards(reports, names)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "cards.json").write_text(json.dumps(cs, indent=1, ensure_ascii=False), encoding="utf-8")
    if a.page:
        from .page import research_page

        (a.out / "cards.html").write_text(research_page(cs), encoding="utf-8")
    if a.ledger:
        from . import ledger as L

        entries = [L.entry(c["claim"], "ConflictLens", what=c.get("what", ""), where=c.get("where", ""),
                           date=(c.get("first_reported") or {}).get("date", ""), sources=c.get("sources", []),
                           links=c.get("links", []), low=(c.get("range") or [None])[0],
                           high=(c.get("range") or [None, None])[-1], confidence=c.get("confidence", ""))
                   for c in cs]
        n = L.update(a.ledger, entries)
        print(f"ledger {a.ledger}: {n['claims']} claims, {n['new']} new, {n['joined']} joined with earlier ones, "
              f"{n['disagree']} where the tools disagree")
    (a.out / "timeline.json").write_text(json.dumps(C.timeline(cs), indent=1, ensure_ascii=False), encoding="utf-8")
    edges = C.pickups(reports)
    (a.out / "sources.svg").write_text(C.graph_svg(edges, sorted({r["source"] for r in reports})), encoding="utf-8")
    (a.out / "confidence.svg").write_text(C.confidence_chart_svg(cs), encoding="utf-8")
    (a.out / "summary.txt").write_text("\n\n".join(C.summary(cs, k) for k in ("en", "ur", "ar")), encoding="utf-8")
    C.to_csv(cs, a.out / "cards.csv")
    C.archive(reports, a.out / "archive.jsonl")
    md = C.brief_md(cs)
    (a.out / "brief.md").write_text(md, encoding="utf-8")
    if a.pdf:
        C.to_pdf(md, a.out / "brief.pdf")
    if a.docx:
        C.to_docx(cs, a.out / "cards.docx")
    print(C.summary(cs))
    print(f"written to {a.out}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
