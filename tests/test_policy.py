import json
import sys

import pytest
from test_admission import docx

from dcc_mcp_wordcraft import native as module
from dcc_mcp_wordcraft.native import NativeOutcomeUnknown, NativeSession, SessionConfig


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "require_publication_support", lambda: None)
    instance = NativeSession(SessionConfig(cli=sys.executable, workspace=tmp_path))
    instance._text = "Original"
    yield instance
    instance.close()


@pytest.mark.parametrize(
    "name,args",
    [
        ("execute", {"command": "text.insert", "params": {"text": "x"}}),
        ("batch", {}),
        ("click", {"x": 1}),
        ("new_document", {"template": "sample"}),
        ("open_document", {"path": "unsafe.html"}),
        ("open_document", {"path": "x.docx", "password": "forbidden"}),
        ("save_document", {}),
        ("save_document", {"path": "../x.docx"}),
        ("save_document", {"path": "x.html"}),
        ("type_text", {"text": "x", "paragraphs": False}),
        ("render_page", {"page": 0, "scale": 1}),
        ("render_page", {"page": True, "scale": 1}),
        ("render_page", {"page": 1, "scale": 10}),
        ("inspect_document", {"extra": True}),
        ("get_text", {"query": "x"}),
    ],
)
def test_unreviewed_calls_rejected_before_native(session, monkeypatch, name, args):
    monkeypatch.setattr(session.session, "call", lambda *_: pytest.fail("must not reach native"))
    with pytest.raises((ValueError, FileNotFoundError)):
        session.call(name, args)


def test_typed_once_into_blank_document(session, monkeypatch):
    monkeypatch.setattr(session.session, "call", lambda *_: {"isError": False, "content": []})
    session.call("new_document", {"template": "blank"})
    session.call("type_text", {"text": "Original\nSecond", "paragraphs": True})
    assert session._text == "Original\nSecond"
    with pytest.raises(ValueError, match="types once"):
        session.call("type_text", {"text": "replacement", "paragraphs": True})


def test_completed_native_error_retained_and_partial_mutation_revokes(session, monkeypatch):
    error = {"isError": True, "content": [{"type": "text", "text": "partial insert failed"}]}
    session._text = ""
    monkeypatch.setattr(session.session, "call", lambda *_: error)
    result = session.call("type_text", {"text": "Original", "paragraphs": True})
    assert result["native"] == error and not result["ok"] and session.state == "indeterminate"


def test_read_error_is_not_a_mutation(session, monkeypatch):
    monkeypatch.setattr(session.session, "call", lambda *_: {"isError": True, "content": []})
    assert not session.call("get_text")["ok"]
    assert session.state == "new"


def test_saved_snapshot_is_admitted_and_published_as_exact_bytes(session, monkeypatch):
    data = docx("Original")
    seen = []
    monkeypatch.setattr(session.session, "call", lambda *args: seen.append(args) or {"isError": False, "content": []})
    monkeypatch.setattr(session.workspace, "read_private", lambda *_args, **_kwargs: data)
    published = []
    monkeypatch.setattr(
        session.workspace, "publish_snapshot", lambda name, value: published.append((name, value)) or {"path": name}
    )
    result = session.call("save_document", {"path": "new.docx"})
    assert result["admission"]["text"] == "Original" and published == [("new.docx", data)]
    assert seen[0][1]["path"] == str(session.workspace.path("new.docx"))


def test_invalid_output_revokes_without_publication_or_replay(session, monkeypatch):
    seen = []
    monkeypatch.setattr(session.session, "call", lambda *args: seen.append(args) or {"isError": False, "content": []})
    monkeypatch.setattr(session.workspace, "read_private", lambda *_args, **_kwargs: docx("Changed"))
    monkeypatch.setattr(session.workspace, "publish_snapshot", lambda *_: pytest.fail("unadmitted bytes"))
    with pytest.raises(NativeOutcomeUnknown, match="do not replay"):
        session.call("save_document", {"path": "new.docx"})
    assert len(seen) == 1 and session.state == "indeterminate"


def test_staged_bytes_must_stay_exact_before_open(session, monkeypatch):
    session._staged["in.docx"] = docx("Original")
    monkeypatch.setattr(session.workspace, "read_private", lambda *_args, **_kwargs: docx("Changed"))
    monkeypatch.setattr(session.session, "call", lambda *_: pytest.fail("changed snapshot"))
    with pytest.raises(ValueError, match="changed"):
        session.call("open_document", {"path": "in.docx"})


def test_same_name_output_rejected_before_sdk(session, monkeypatch):
    (session.workspace.root / "exists.docx").write_bytes(b"reserved")
    monkeypatch.setattr(session.session, "call", lambda *_: pytest.fail("must not overwrite"))
    with pytest.raises(FileExistsError):
        session.call("save_document", {"path": "exists.docx"})


def test_finite_bounded_json(session):
    with pytest.raises(ValueError):
        session._prepare("type_text", {"text": float("nan")})
    assert len(json.dumps(session._prepare("render_page", {"page": 1, "scale": 1})).encode()) < 8192
