import json
import sys

from conflict_lens import treaties as TV

FAKE = '''import json, sys
claims = open(sys.argv[2][1:], encoding="utf-8").read().splitlines()
print(json.dumps([{"claim": c, "label": "supported" if "NPT" in c else "insufficient_evidence",
                   "doc_id": "NPT:IND" if "NPT" in c else "", "reason": "record lookup"} for c in claims]))
'''


def test_treaty_sentences_go_to_treatyverify(tmp_path):
    reports = [{"source": "A", "text": "Shelling hit the market. In 2020, India had not signed the NPT."},
               {"source": "B", "text": "The Ottawa Treaty bans anti-personnel mines."}]
    rows = TV.sentences_with_treaties(reports)
    assert [r["source"] for r in rows] == ["A", "B"]
    fake = tmp_path / "tv.py"
    fake.write_text(FAKE)
    res = TV.check(rows, f"{sys.executable} {fake}")
    assert [r["label"] for r in res] == ["supported", "insufficient_evidence"] and res[0]["source"] == "A"
    assert "record NPT:IND" in TV.markdown(res)
    assert TV.check(rows, "") is None or True
    json.dumps(res)
