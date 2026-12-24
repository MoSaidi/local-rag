from unittest.mock import Mock

import pytest

from scripts import corpus


def test_local_collection(tmp_path):
    nested = tmp_path / "Field notes"
    nested.mkdir()
    for name in ["a.MD", "b.pdf", "c.txt", "d.docx", ".secret.txt", "~$draft.docx", "x.csv"]:
        (nested / name).touch()
    (tmp_path / ".private").mkdir()
    (tmp_path / ".private" / "notes.md").touch()
    (tmp_path / "link.md").symlink_to(nested / "a.MD")
    assert corpus.documents(tmp_path) == [nested / n for n in ["a.MD", "b.pdf", "c.txt", "d.docx"]]


def test_empty_collection(tmp_path):
    with pytest.raises(SystemExit, match="No PDF"):
        corpus.documents(tmp_path)


def test_local_upload_respects_settings(tmp_path, monkeypatch):
    (tmp_path / "large.txt").write_bytes(b"12345")
    (tmp_path / "disabled.md").write_bytes(b"#")
    (tmp_path / "data.txt").write_bytes(b"abc")
    monkeypatch.setattr(corpus, "login", Mock())
    request = Mock(side_effect=[{"config": {"formats": ["txt"], "upload": 4}}, [{"id": "1"}]])
    monkeypatch.setattr(corpus, "req", request)
    monkeypatch.setattr(corpus, "build_sample", Mock(side_effect=AssertionError))
    with pytest.raises(SystemExit, match="Could not import 2"):
        corpus.ingest(corpus.documents(tmp_path))
    request.assert_called_with("POST", "documents", files={"files": ("data.txt", b"abc")})
