import os
import subprocess
from io import BytesIO

from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from smoke import c, chat, login, req, wait

assert os.environ["COMPOSE_PROJECT_NAME"].startswith("rag-verify-")


def compose(*args):
    subprocess.run(["scripts/compose", *args], check=True)


def job(row):
    result = wait(
        lambda: req("GET", "operations/" + row["id"]),
        lambda x: x["status"] in ("failed", "done"),
        300,
    )
    assert result["status"] == "done", result
    print(result["kind"], "complete", flush=True)


def indexed(key):
    row = wait(
        lambda: req("GET", "documents/" + key), lambda x: x["status"] in ("failed", "indexed")
    )
    assert row["chunks"], row["error"]


def pdf(text):
    out = BytesIO()
    p = PdfWriter()
    page = p.add_blank_page(400, 400)
    if text:
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 20 100 Td (Solar thermal energy) Tj ET")
        page[NameObject("/Contents")] = stream
    p.write(out)
    return out.getvalue()


login()
assert c.post("/api/documents", files={"files": ("fake.pdf", b"hello")}).status_code == 400
doc = Document()
doc.add_paragraph("Strawberry fields and vanilla beans")
out = BytesIO()
doc.save(out)
files = [
    ("files", f)
    for f in [
        ("test.pdf", pdf(True)),
        ("test.docx", out.getvalue()),
        ("notes.md", "# Lemons\nThe lemon tree is yellow."),
        ("weather.txt", "Cloudy weather today in Paris"),
    ]
]
ids = [x["id"] for x in req("POST", "documents", files=files)]
for i in ids:
    indexed(i)
assert all(x["duplicate"] for x in req("POST", "documents", files=files))
empty = req("POST", "documents", files={"files": ("scan.pdf", pdf(False))})[0]["id"]
wait(lambda: req("GET", "documents/" + empty), lambda d: d["status"] == "failed")
req("POST", "documents/" + empty + "/retry")
req("DELETE", "documents/" + empty)
req("PATCH", "settings", json={"temperature": 0.42, "output": 64})
compose("restart", "ingest-worker", "rag-api")
subprocess.run(["bash", "scripts/ready.sh"], check=True)
assert req("GET", "settings")["config"]["temperature"] == 0.42
for k in ["qwen-0.5b", "bge-base"]:
    job(req("POST", "models/activate", json={"key": k}))
    assert req("GET", "system/status")["llm" if "qwen" in k else "embedding"]["key"] == k
    for i in ids:
        indexed(i)
job(req("PATCH", "settings", json={"chunk": 220}))
e = chat("Cloudy weather today in Paris")
assert ids[-1] in [s["document"] for s in e["meta"]["sources"]]
req("POST", "documents/" + ids[-1] + "/reindex")
req("DELETE", "documents/" + ids[-1])
assert ids[-1] not in [
    s["document"] for s in chat("Cloudy weather today in Paris")["meta"]["sources"]
]
job(req("POST", "settings/reset"))
print("Live model switch, dimension rebuild, deletion and reset passed")

# Simulate a lease left by an interrupted worker without timing a kill during embedding.
compose("stop", "ingest-worker")
req("POST", "documents/" + ids[0] + "/reindex")
compose(
    "exec",
    "-T",
    "pgvector",
    "psql",
    "-U",
    "postgres",
    "localrag",
    "-c",
    "update jobs set status='processing',lease=now()+interval '1 hour',token=gen_random_uuid() where status='pending';",
)
compose("start", "ingest-worker")
indexed(ids[0])


# Force a rebuild failure by temporarily moving an isolated fixture.
def move(src, dst):
    compose("exec", "-T", "ingest-worker", "mv", "/documents/" + src, "/documents/" + dst)


move(ids[0], ids[0] + ".hold")
try:
    row = req("POST", "models/activate", json={"key": "bge-base"})
    result = wait(
        lambda: req("GET", "operations/" + row["id"]),
        lambda x: x["status"] in ("failed", "done"),
        300,
    )
    assert result["status"] == "failed"
    assert req("GET", "system/status")["embedding"]["key"] == "bge-small"
    assert req("GET", "settings")["config"]["embedding"] == "bge-small"
    indexed(ids[0])
finally:
    move(ids[0] + ".hold", ids[0])
print("Interrupted job recovery and real rollback passed")
