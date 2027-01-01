import json
from pathlib import Path

from conflict_lens import claims_cli

EX = Path(__file__).resolve().parents[1] / "examples"


def test_example_runs_and_is_disputed(tmp_path):
    claims_cli.main([str(EX / "fictional_reports.json"), "--out", str(tmp_path)])
    cards = json.loads((tmp_path / "cards.json").read_text())
    assert len(cards) == 1 and cards[0]["confidence"] == "disputed"
