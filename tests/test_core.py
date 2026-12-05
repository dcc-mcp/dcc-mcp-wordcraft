import json
import socket
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from dcc_mcp_wordcraft import NativeSession
from dcc_mcp_wordcraft import native as native_module
from dcc_mcp_wordcraft import server as server_module
from dcc_mcp_wordcraft.server import WordCraftMcpServer
from scripts.wordcraft_case_client import McpClient


class CoreClient(McpClient):
    def rpc(self, method, params):
        return self.request(method, params)

    def tool(self, suffix):
        names = [tool["name"] for tool in self.tools()]
        matches = [name for name in names if name == suffix or name.endswith("__" + suffix)]
        assert len(matches) == 1, names
        return matches[0]

    def call(self, name, arguments=None):
        return super().call(name, arguments or {})


@pytest.fixture
def fake_native(monkeypatch):
    real_session = native_module.ManagedMcpSession
    configurations = []

    def session(config):
        configurations.append(config)
        return real_session(
            replace(
                config, binary=Path(sys.executable), args=[str(Path(__file__).with_name("wordcraft_fake_native.py"))]
            )
        )

    monkeypatch.setattr(native_module, "ManagedMcpSession", session)
    return configurations


def test_core_http_skill_routing_uses_owned_persistent_headless_session(fake_native, monkeypatch, tmp_path):
    captured = []
    original = server_module.DccServerOptions.from_env

    def options(*args, **kwargs):
        configured = original(*args, **kwargs)
        captured.append(configured)
        return configured

    monkeypatch.setattr(server_module.DccServerOptions, "from_env", options)
    instance = WordCraftMcpServer(cli=sys.executable, workspace=tmp_path, registry_dir=str(tmp_path / "registry"))
    try:
        handle = instance.start(install_atexit_hook=False)
        assert captured[0].instance_type == "standalone" and captured[0].diagnostics.dcc_pid is None
        assert captured[0].gateway.port == 0 and captured[0].gateway.remote_port == 0
        assert captured[0].gateway.remote_host == "127.0.0.1"
        (config,) = fake_native
        assert config.product == "wordcraft" and list(config.args) == [
            "mcp",
            "--automation-read-root",
            str(instance.native.workspace.private),
            "--automation-write-root",
            str(instance.native.workspace.private),
        ]
        client = CoreClient(handle.mcp_url())
        initialized = client.rpc(
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "wordcraft-source-test", "version": "1"},
            },
        )
        assert initialized["serverInfo"]["name"] == "dcc-mcp-wordcraft"
        loaded = client.call("load_skill", {"skill_name": "wordcraft-core"})
        assert loaded["loaded"] and loaded["tool_count"] == 3
        tools = client.call(client.tool("native_tools"))
        assert tools["server_info"]["name"] == "wordcraft"
        assert any(row["name"] == "run_command" and not row["adapter_callable"] for row in tools["tools"])
        first = client.call(client.tool("native_call"), {"name": "inspect_document"})
        second = client.call(client.tool("native_call"), {"name": "inspect_document"})
        assert json.loads(first["native"]["content"][0]["text"])["calls"] == 1
        assert json.loads(second["native"]["content"][0]["text"])["calls"] == 2
        rejected = client.rpc(
            "tools/call",
            {
                "name": client.tool("native_call"),
                "arguments": {"name": "run_command", "arguments": {"command": "file.save"}},
            },
        )
        assert rejected.get("isError")
    finally:
        instance.stop()
    assert instance.native.state == "closed"
    with socket.socket() as probe:
        assert probe.connect_ex(("127.0.0.1", handle.port)) != 0


def test_location_hint_does_not_advertise_native_readiness(monkeypatch, tmp_path):
    def refused(_self):
        raise RuntimeError("native handshake refused")

    monkeypatch.setattr(NativeSession, "list_tools", refused)
    instance = WordCraftMcpServer(cli=sys.executable, workspace=tmp_path, registry_dir=str(tmp_path / "registry"))
    with pytest.raises(RuntimeError, match="handshake refused"):
        instance.start(install_atexit_hook=False)
    assert instance._handle is None and instance.native.state == "closed"
