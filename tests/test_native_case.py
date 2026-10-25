import json

import pytest
from test_admission import docx

from scripts.wordcraft_case_client import McpClient
from scripts.wordcraft_case_oracles import TEXT, docx_oracle


def test_original_work_passive_and_native_oracles_agree():
    assert docx_oracle(docx(TEXT))["paragraphs"] == TEXT.split("\n")
    with pytest.raises(AssertionError, match="original"):
        docx_oracle(docx(TEXT.replace("120", "121")))


def test_core_case_client_paginates_bounded_discovery(monkeypatch):
    client = McpClient("unused")
    calls = []

    def request(method, params):
        calls.append((method, params))
        return {"tools": [{"name": "native_call"}]} if params else {"tools": [], "nextCursor": "next"}

    monkeypatch.setattr(client, "request", request)
    assert client.tools() == [{"name": "native_call"}] and len(calls) == 2


def test_core_case_client_rejects_cursor_loop(monkeypatch):
    client = McpClient("unused")
    monkeypatch.setattr(client, "request", lambda *_: {"tools": [], "nextCursor": "same"})
    with pytest.raises(RuntimeError, match="repeated"):
        client.tools()


def test_runtime_profile_bound_to_committed_exact_release():
    from pathlib import Path

    from scripts.fetch_qualification_runtime import PROFILE

    record = json.loads((Path(__file__).parents[1] / "docs/runtime-qualification.json").read_text())
    target = record["qualification_target"]
    assert target["source_commit"] == PROFILE["commit"]
    for field in ("tag", "archive", "archive_bytes", "archive_sha256", "cli_bytes", "cli_sha256"):
        assert target[field] == PROFILE[field]
    assert record["native_qualification"].startswith("pending")
