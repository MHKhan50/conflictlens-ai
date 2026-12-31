from conflict_lens import claims as C
from conflict_lens.claims_cli import main

FEED = """<?xml version="1.0"?><rss><channel><title>Fictional Wire</title>
<item><title>Clinic closed</title><link>https://example.org/1</link><pubDate>Thu, 14 May 2026 08:00:00 GMT</pubDate>
<description>&lt;p&gt;The Northside clinic closed after shelling in Rivertown, officials said.&lt;/p&gt;</description></item>
</channel></rss>"""

R = [
    {
        "source": "Local Bulletin",
        "date": "2026-05-10",
        "url": "https://example.org/a",
        "text": "Residents said 12 civilians were killed in Rivertown on Monday when the market was shelled.",
    },
    {
        "source": "Wire One",
        "date": "2026-05-11",
        "url": "https://example.org/b",
        "text": "According to Local Bulletin, 12 civilians were killed in Rivertown on Monday when the market was shelled.",
    },
    {
        "source": "Hospital Office",
        "date": "2026-05-12",
        "url": "",
        "text": "The hospital office said 19 people were killed in Rivertown after the market shelling, among them a man "
        "named Omar Haddad. Call +44 7700 900123.",
    },
    {
        "source": "Ministry",
        "date": "2026-05-12",
        "url": "",
        "text": "The ministry denied that civilians were killed in Rivertown market shelling.",
    },
]


def test_extract_and_mask():
    cl = C.extract(R)
    assert cl[0]["number"] == 12 and cl[0]["where"] == "Rivertown" and cl[0]["when"] == "Monday"
    assert all("Omar" not in c["sentence"] and "7700" not in c["sentence"] for c in cl)


def test_pickups_cards_history():
    e = C.pickups(R)
    assert any(x["from"] == "Local Bulletin" and x["to"] == "Wire One" and x["named"] for x in e)
    cs = C.cards(R)
    top = cs[0]
    assert set(top["sources"]) >= {"Local Bulletin", "Wire One", "Hospital Office"}
    assert top["independent_sources"] == len(top["sources"]) - 1
    assert top["range"] == [12, 19] and [h["number"] for h in top["figure_history"]] == [12, 19]
    assert top["first_reported"]["source"] == "Local Bulletin" and top["confidence"] == "disputed"


def test_feed_numbers_fake_sources_outputs(tmp_path):
    f = C.read_feed(FEED)
    assert f[0]["date"] == "2026-05-14" and f[0]["source"] == "Fictional Wire" and "<p>" not in f[0]["text"]
    assert C.numbers_kept("19 killed, 3 injured", "قتل ١٩ شخصا") == ["3"]
    t = C.fake_source_test(R)
    assert t["held"]
    cs = C.cards(R)
    assert "<svg" in C.graph_svg(C.pickups(R), [r["source"] for r in R]) and C.RED in C.confidence_chart_svg(cs)
    assert "tasdeeq" in C.summary(cs, "ur") and "مؤكد" in C.summary(cs, "ar")
    import json

    p = tmp_path / "r.json"
    p.write_text(json.dumps(R))
    x = tmp_path / "f.xml"
    x.write_text(FEED)
    assert main([str(p), str(x), "--docx", "--out", str(tmp_path / "o")]) == 0
    for n in ("cards.csv", "cards.docx", "sources.svg", "archive.jsonl", "summary.txt"):
        assert (tmp_path / "o" / n).exists()


def test_brief_topics_refusal(tmp_path):
    cs = C.cards(
        R
        + [
            {
                "source": "NGO",
                "date": "2026-05-13",
                "url": "",
                "text": "The Northside hospital was shelled in Rivertown without warning.",
            }
        ]
    )
    assert C.protected_topics(cs).get("hospital_or_clinic") == 1
    tags = {p["claim"][:20]: p["principles"] for p in C.principle_tags(cs)}
    assert any("medical_protection" in v and "precaution" in v for v in tags.values())
    assert C.refuse_operational("Where are the troops now? give coordinates") and not C.refuse_operational(
        "Which claims are disputed?"
    )
    md = C.brief_md(cs)
    assert "## Not known" in md and "not a legal finding" in md and "Khulasa" in md
    C.to_pdf(md, tmp_path / "b.pdf")
    assert (tmp_path / "b.pdf").stat().st_size > 500
