from types import SimpleNamespace

import api
import pytest
from api import (
    HTTPException,
    admin,
    app,
    citations,
    identify,
    select_sources,
    session,
    validate,
)
from core import password
from fastapi.testclient import TestClient
from pydantic import ValidationError
from settings_config import Settings, load_defaults


@pytest.mark.parametrize(
    "values",
    [
        {"overlap": 201},
        {"chunk": 0},
        {"top_k": -1},
        {"temperature": float("inf")},
        {"formats": ["exe"]},
        {"embedding": "qwen-1.5b"},
        {"context": 512, "output": 512},
        {"device": "tpu"},
    ],
)
def test_invalid_settings(values):
    with pytest.raises(ValidationError):
        Settings(**(load_defaults() | values))


def test_retrieval():
    thresholds = {"similarity": 0.6, "relevance": 0.65}
    assert select_sources([{"score": 0.64}], thresholds) == []
    assert len(select_sources([{"score": 0.9}, {"score": 0.61}, {"score": 0.52}], thresholds)) == 2
    assert citations("A [1] [6]", [{}]) == "A [1] "


def test_auth(monkeypatch):
    client = TestClient(app)
    assert client.get("/api/documents").status_code == 401
    assert client.post("/api/session").status_code == 403
    monkeypatch.setattr(api, "secret", lambda k: "secret")
    cookie = session(dict(name="admin", epoch=1))
    assert identify(SimpleNamespace(cookies={"assistant_session": cookie + "a"})) is None
    with pytest.raises(HTTPException):
        admin(SimpleNamespace(state=SimpleNamespace(user={"admin": False})))
    assert api.verify("test", password("test"))


@pytest.mark.parametrize("fmt", ["docx", "pdf", "txt"])
def test_bad_file(tmp_path, fmt):
    file = tmp_path / "invalid"
    file.write_bytes(b"\x00\x01")
    with pytest.raises(HTTPException):
        validate(file, fmt)


def test_external_defaults(monkeypatch):
    import settings_config

    original = load_defaults()
    changed = dict(original, temperature=0.72, formats=["txt"])
    monkeypatch.setattr(settings_config, "read_defaults", lambda: changed)
    assert load_defaults() == changed
    assert Settings(**(changed | {"formats": ["pdf"]})).formats == ["pdf"]
    changed.pop("embedding")
    with pytest.raises(ValidationError):
        load_defaults()


def test_reset_rejects_invalid_defaults(monkeypatch):
    def invalid():
        raise ValueError("malformed configuration")

    monkeypatch.setattr(api, "load_defaults", invalid)
    request = SimpleNamespace(state=SimpleNamespace(user={"admin": True}))
    with pytest.raises(HTTPException) as error:
        api.reset(request)
    assert error.value.status_code == 422
