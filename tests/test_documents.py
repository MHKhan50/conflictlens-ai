import json

import pytest

from conflict_lens import documents


def test_folder_of_text_and_sidecar(tmp_path):
    (tmp_path / "bulletin.txt").write_text("Residents said 12 civilians were killed in Rivertown.")
    (tmp_path / "bulletin.txt.json").write_text(json.dumps({"source": "Local Bulletin", "date": "2026-05-14",
                                                             "url": "https://example.org/b"}))
    (tmp_path / "notes.csv").write_text("ignored")
    rows = documents.read_folder(tmp_path)
    assert rows == [{"source": "Local Bulletin", "url": "https://example.org/b", "date": "2026-05-14",
                     "text": "Residents said 12 civilians were killed in Rivertown."}]


def test_image_needs_tesseract(tmp_path, monkeypatch):
    monkeypatch.setattr(documents.shutil, "which", lambda n: None)
    with pytest.raises(RuntimeError, match="Tesseract"):
        documents.read_file(tmp_path / "scan.png")
