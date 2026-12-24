import pytest
import worker
from docx import Document
from parse import chunks, sections
from pypdf import PdfWriter
from tokenizers import Tokenizer, models, pre_tokenizers


@pytest.mark.parametrize(
    "text,first,second",
    [
        ("one two three four five", "one two three", "three four five"),
        ("Café  déjà vu à Paris", "Café  déjà vu", "vu à Paris"),
    ],
)
def test_overlap(text, first, second):
    t = Tokenizer(models.WordLevel({"x": 0}, unk_token="x"))
    t.pre_tokenizer = pre_tokenizers.Whitespace()
    result = list(chunks([("Intro", 1, text), ("Empty", 2, "")], t, 3, 1))
    assert result == [("Intro", 1, first), ("Intro", 1, second)]


def test_headings(tmp_path):
    file = tmp_path / "sample"
    file.write_text("# Heading\nA body\n## Next\nNew content")
    assert [h for h, p, t in sections(file, "md") if t] == ["Heading", "Next"]
    assert next(sections(file, "txt"))[2] == file.read_text()
    doc = Document()
    doc.add_heading("Important", 1)
    doc.add_paragraph("A paragraph")
    doc.save(file)
    assert list(sections(file, "docx"))[-1] == ("Important", None, "A paragraph")


def test_empty_pdf(tmp_path):
    path = tmp_path / "empty.pdf"
    pdf = PdfWriter()
    pdf.add_blank_page(width=100, height=100)
    pdf.write(path)
    assert not next(sections(path, "pdf"))[2]


def test_rollback(monkeypatch):
    from contextlib import nullcontext
    from unittest.mock import MagicMock

    calls = []
    monkeypatch.setattr(worker, "db", lambda: nullcontext(MagicMock()))
    monkeypatch.setattr(worker, "installed", lambda *a: True)

    def control(k, cfg):
        calls.append(cfg[k])
        if cfg[k] == "qwen-0.5b":
            raise RuntimeError("Bad model")

    monkeypatch.setattr(worker, "control", control)
    old = dict(llm="qwen-1.5b", embedding="bge-small", context=2048, chunk=250, overlap=25)
    with pytest.raises(RuntimeError):
        worker.activate({"payload": dict(old, llm="qwen-0.5b")}, old)
    assert calls == ["qwen-0.5b", "qwen-1.5b"]


@pytest.mark.parametrize("attempt,status", [(1, "pending"), (3, "failed")])
def test_retry(monkeypatch, attempt, status):
    from unittest.mock import MagicMock

    conn = MagicMock()
    monkeypatch.setattr(worker, "db", lambda: conn)

    def fail(*args):
        raise OSError()

    monkeypatch.setattr(worker, "process", fail)
    worker.run(
        dict(kind="index", attempts=attempt, id="job", document="d", generation=2, token="x")
    )
    assert conn.__enter__().execute.call_args.args[1][0] == status


def test_control_fails_fast_on_rejected_model(monkeypatch, tmp_path):
    monkeypatch.setattr(worker, "Path", lambda *parts: tmp_path.joinpath(*parts[1:]))
    rejected = {"key": "bge-base", "ready": False, "failed": "Missing bge-base/onnx/model.onnx"}
    monkeypatch.setattr(worker, "server", lambda kind: rejected)
    monkeypatch.setattr(worker.time, "sleep", lambda s: pytest.fail("waited for readiness"))
    with pytest.raises(ValueError, match="Missing bge-base"):
        worker.control("embedding", {"embedding": "bge-base"})
    assert (tmp_path / "embedding").read_text() == '{"key": "bge-base"}'
