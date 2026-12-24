import re
import signal
from contextlib import contextmanager

from docx import Document
from pypdf import PdfReader
from tokenizers import Tokenizer

from models.manager import root


@contextmanager
def deadline():
    def expire(*args):
        raise TimeoutError("Document processing time exceeded")

    signal.signal(signal.SIGALRM, expire)
    signal.alarm(30)
    try:
        yield
    finally:
        signal.alarm(0)


def sections(path, fmt):
    if fmt == "pdf":
        reader = PdfReader(path)
        if reader.is_encrypted:
            raise ValueError("Encrypted PDF is unsupported")
        for i, page in enumerate(reader.pages, 1):
            yield (
                reader.metadata.title if reader.metadata and reader.metadata.title else "",
                i,
                page.extract_text() or "",
            )
    elif fmt == "docx":
        doc = Document(path)
        title = doc.core_properties.title or ""
        for node in doc.iter_inner_content():
            if hasattr(node, "rows"):
                yield (
                    title,
                    None,
                    "\n".join(" | ".join(c.text for c in row.cells) for row in node.rows),
                )
            else:
                if node.style and node.style.name.startswith(("Heading", "Title")):
                    title = node.text
                yield title, None, node.text
    else:
        text = path.read_text("utf-8-sig")
        if fmt == "txt":
            yield "", None, text
        else:
            for part in re.split(r"(?m)(?=^#{1,6}\s)", text):
                yield (
                    part.split("\n", 1)[0].lstrip("# ") if part.startswith("#") else "",
                    None,
                    part,
                )


def chunks(parts, tokenizer, size, overlap):
    last = None
    blocks = []

    def split():
        text = "\n".join(blocks).strip()
        if not text:
            return
        offsets = tokenizer.encode(text, add_special_tokens=False).offsets
        for i in range(0, len(offsets), size - overlap):
            part = text[offsets[i][0] : offsets[min(i + size, len(offsets)) - 1][1]].strip()
            if part:
                yield (*last, part)
            if i + size >= len(offsets):
                break

    for heading, page, text in parts:
        if last != (heading, page):
            yield from split()
            last = heading, page
            blocks = []
        blocks.append(text.replace("\x00", ""))
    yield from split()


def extract(path, fmt, cfg):
    with deadline():
        tokenizer = Tokenizer.from_file(str(root / cfg["embedding"] / "tokenizer.json"))
        result = list(chunks(sections(path, fmt), tokenizer, cfg["chunk"], cfg["overlap"]))
        if not result:
            raise ValueError("No readable text. Scanned documents require OCR before upload.")
        if len(result) > 20000:
            raise ValueError("Too many chunks. Split the document.")
        return result
