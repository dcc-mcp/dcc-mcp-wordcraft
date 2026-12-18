"""Opt-in audited Linux CI: original document save/fresh reopen/PDF consumer proof."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import socket
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

from fetch_qualification_runtime import PROFILE
from wordcraft_case_client import McpClient
from wordcraft_case_oracles import TEXT, docx_oracle, pdf_oracle, png_oracle, require
from wordcraft_owned_child import observe_new_child, owned_children

PDF_CLI_SHA = "2283260fc06a2cadc32c2836fcdd29ed2996418ab3c03291e01a3d20328d157e"
ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(report, condition, label):
    report["checks"].append({"name": label, "ok": bool(condition)})
    require(condition, label)


def persist(output, report):
    (output / "native-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def error(exc):
    receipt = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    if exc.args and isinstance(exc.args[0], dict):
        receipt["mcp_response"] = exc.args[0]
    return receipt


def detail(value):
    return value["result"] if isinstance(value, dict) and "result" in value else value


def initialize(client, product, report):
    initialized = client.request(
        "initialize",
        {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "wordcraft-original-document-proof", "version": "1"},
        },
    )
    client.request("notifications/initialized", {}, notification=True)
    check(report, initialized["serverInfo"]["name"] == "dcc-mcp-" + product, "actual Core identity: " + product)
    loaded = client.call("load_skill", {"skill_name": product + "-core"})
    check(report, loaded.get("loaded") is True, "packaged Skill loaded: " + product)
    names = [tool["name"] for tool in client.tools()]

    def tool(suffix):
        matches = [name for name in names if name == suffix or name.endswith("__" + suffix)]
        require(len(matches) == 1, "unique actual typed Core route: " + suffix)
        return matches[0]

    return tool


def native_json(result):
    native = result["native"]
    require(not native.get("isError"), "native returned complete success")
    texts = [block["text"] for block in native["content"] if block["type"] == "text"]
    require(len(texts) == 1, "one native JSON text result")
    return json.loads(texts[0])


def phase(args, name, inputs, steps, report):
    from dcc_mcp_wordcraft import WordCraftMcpServer

    workspace = args.output / name
    workspace.mkdir(mode=0o700)
    record = {"name": name, "passed": False, "steps": []}
    report["phases"].append(record)
    with tempfile.TemporaryDirectory(prefix="registry-", dir=workspace) as registry:
        server = WordCraftMcpServer(
            cli=args.wordcraft_cli, workspace=workspace, input_paths=inputs, registry_dir=registry, port=0
        )
        client, port = None, None
        children_before = owned_children()
        record["own_children_before_launch"] = sorted(children_before)
        persist(args.output, report)
        try:
            handle = server.start(install_atexit_hook=False)
            port, client = handle.port, McpClient(handle.mcp_url())
            record.update(
                core_port=port,
                core_instance_id=server.instance_id,
                native_identity=server.native.server_info,
                private_directory_name=server.native.workspace.private.name,
            )
            record["owned_native_child"] = {}
            observe_new_child(
                children_before,
                args.wordcraft_cli,
                server.native.workspace.private,
                record["owned_native_child"],
                lambda: persist(args.output, report),
            )
            check(report, True, "new direct owned native PID/birth/executable/cwd proved before metadata use")
            route = initialize(client, "wordcraft", report)
            record["catalog"] = client.call(route("native_tools"), {})
            for tool, arguments in steps:
                attempt = {"tool": tool, "arguments": arguments, "passed": False}
                record["steps"].append(attempt)
                persist(args.output, report)
                raw = client.call(route("native_call"), {"name": tool, "arguments": arguments})
                attempt["mcp_result"] = raw
                result = detail(raw)
                attempt["result"] = result
                check(
                    report,
                    result.get("ok") is True and result.get("outcome") == "completed",
                    "actual native completed: " + tool,
                )
                if tool == "render_page":
                    blocks = result["native"]["content"]
                    images = [block for block in blocks if block["type"] == "image"]
                    require(len(images) == 1 and images[0]["mimeType"] == "image/png", "actual page render is one PNG")
                    data = base64.b64decode(images[0]["data"], validate=True)
                    require(len(data) <= 4 * 1024 * 1024, "render PNG is bounded")
                    output = workspace / "page-one.png"
                    with output.open("xb") as stream:
                        stream.write(data)
                    attempt["png"] = png_oracle(output)
                    metadata = native_json(result)
                    check(
                        report,
                        metadata["pages"] == 1
                        and metadata["width"] == attempt["png"]["width"]
                        and metadata["height"] == attempt["png"]["height"],
                        "official one-based page render metadata agrees",
                    )
                else:
                    native = native_json(result)
                    if tool == "get_text":
                        check(report, native["text"] == TEXT, "every authored character returned exactly")
                    if tool == "inspect_document":
                        check(report, native["pages"] == 1, "actual layout has exactly one page")
                    if "published" in result:
                        receipt = result["published"]
                        output = Path(receipt["path"])
                        check(
                            report,
                            output.parent == workspace
                            and not output.is_symlink()
                            and sha(output) == receipt["sha256"]
                            and output.stat().st_size == receipt["bytes"],
                            "published exact admitted snapshot under owned root",
                        )
                attempt["passed"] = True
                persist(args.output, report)
            record["passed"] = True
        except BaseException as exc:
            record["error"] = error(exc)
            # Preserve only the explicit failed save's bounded bytes as opaque
            # diagnostics. This grants no production admission bypass.
            if record["steps"] and record["steps"][-1]["tool"] == "save_document":
                try:
                    filename = record["steps"][-1]["arguments"]["path"]
                    require(Path(filename).name == filename, "diagnostic basename only")
                    data = server.native.workspace.read_private(filename, limit=4 * 1024 * 1024)
                    with (workspace / "unadmitted-output.bin").open("xb") as stream:
                        stream.write(data)
                    record["diagnostic"] = {
                        "original_name": filename,
                        "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest(),
                        "format_verified": False,
                        "published": False,
                    }
                except BaseException as diagnostic_error:
                    record["diagnostic_error"] = error(diagnostic_error)
            raise
        finally:
            primary = sys.exc_info()[0] is not None
            if client is not None:
                record["mcp_requests"] = client.counter
            try:
                server.stop()
                check(report, server.native.state == "closed", "owned WordCraft child session closed")
                if record.get("owned_native_child", {}).get("pid") is not None:
                    released = record["owned_native_child"]["pid"] not in owned_children()
                    record["owned_native_child"]["released_from_own_children"] = released
                    persist(args.output, report)
                    check(report, released, "exact owned native child released after SDK close")
                if port is not None:
                    with socket.socket() as probe:
                        check(report, probe.connect_ex(("127.0.0.1", port)) != 0, "owned Core listener closed")
            except BaseException as cleanup:
                record["cleanup_error"] = error(cleanup)
                record["passed"] = False
                report.setdefault("cleanup_errors", []).append(error(cleanup))
                if not primary:
                    raise
            persist(args.output, report)


def consume_pdf(args, pdf, report):
    from dcc_mcp_core import AssetSyncConflictError, FileAssetSyncStore
    from dcc_mcp_pdfcraft import PdfCraftMcpServer

    store = FileAssetSyncStore(args.output / "asset-sync-store")
    revision = store.publish(
        pdf,
        channel_id="wordcraft-pdfcraft",
        asset_id="manifest",
        format="pdf",
        mime="application/pdf",
        expected_head_revision=0,
    )
    check(
        report,
        revision.revision == 1 and revision.digest == "sha256:" + sha(pdf),
        "Core AssetSync immutable PDF revision1",
    )
    try:
        store.publish(
            pdf,
            channel_id="wordcraft-pdfcraft",
            asset_id="manifest",
            format="pdf",
            mime="application/pdf",
            expected_head_revision=0,
        )
    except AssetSyncConflictError:
        check(report, True, "Core rejects stale PDF revision")
    else:
        raise AssertionError("Core accepted stale revision")
    output = args.output / "pdfcraft-consumer"
    output.mkdir(mode=0o700)
    materialized = store.materialize(revision, output, subfolder="input")
    check(report, sha(materialized) == sha(pdf), "Core materializes exact PDF bytes")
    record = {"completed": False, "asset_revision": revision.to_dict(), "steps": [], "input_sha256": sha(pdf)}
    report["pdfcraft_consumer"] = record
    with tempfile.TemporaryDirectory(prefix="registry-", dir=output) as registry:
        server = PdfCraftMcpServer(
            cli_binary=str(args.pdfcraft_cli),
            root=str(output),
            registry_dir=registry,
            port=0,
            gateway_port=0,
            enable_gateway_failover=False,
            enable_file_logging=False,
            enable_job_persistence=False,
            enable_telemetry=False,
            enable_checkpoint_persistence=False,
            enable_checkpoint_tools=False,
        )
        client, port = None, None
        try:
            handle = server.start(install_atexit_hook=False)
            port, client = handle.port, McpClient(handle.mcp_url())
            route = initialize(client, "pdfcraft", report)
            steps = [
                {"tool": "doc_open", "args": {"path": str(materialized)}},
                {"tool": "doc_info", "args": {"doc": 1}},
                {"tool": "page_render", "args": {"doc": 1, "page": 1, "dpi": 72}, "out": str(output / "page-one.png")},
                {"tool": "doc_close", "args": {"doc": 1}},
            ]
            record["steps"] = steps
            persist(args.output, report)
            raw = client.call(route("execute_pdfcraft_batch"), {"steps": steps})
            record["mcp_result"] = raw
            result = detail(raw)
            check(
                report,
                len(result["steps"]) == 4 and len(result["steps"][1]["pages"]) == 1,
                "actual PdfCraft open/info/render/close one-page consumer",
            )
            record["preview"] = png_oracle(output / "page-one.png")
            check(report, sha(materialized) == sha(pdf), "consumer leaves PDF bytes unchanged")
            record["completed"] = True
        except BaseException as exc:
            record["error"] = error(exc)
            raise
        finally:
            primary = sys.exc_info()[0] is not None
            try:
                server.stop()
                if port is not None:
                    with socket.socket() as probe:
                        check(report, probe.connect_ex(("127.0.0.1", port)) != 0, "PdfCraft Core listener closed")
            except BaseException as cleanup:
                record["completed"] = False
                record["cleanup_error"] = error(cleanup)
                report.setdefault("cleanup_errors", []).append(error(cleanup))
                if not primary:
                    raise
            persist(args.output, report)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wordcraft-cli", type=Path, required=True)
    parser.add_argument("--pdfcraft-cli", type=Path, required=True)
    parser.add_argument("--runtime-provenance", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    require(sys.platform == "linux", "audited Linux qualification only")
    args.wordcraft_cli = args.wordcraft_cli.resolve(strict=True)
    args.pdfcraft_cli = args.pdfcraft_cli.resolve(strict=True)
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False, mode=0o700)
    report = {
        "passed": False,
        "checks": [],
        "phases": [],
        "source_commit": os.environ.get("DCC_MCP_QUALIFICATION_SOURCE_COMMIT")
        or subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
        "versions": {
            package: version(package) for package in ("dcc-mcp-wordcraft", "dcc-mcp-core", "dcc-mcp-pdfcraft", "mcp")
        },
        "sample_label": "Original interoperability acceptance example, not promotional artwork",
        "original_text": TEXT,
        "gui_verified": False,
        "microsoft_word_binary_compatibility_verified": False,
        "font_pixel_equivalence_claimed": False,
        "publisher_created_or_package_uploaded": False,
    }
    try:
        provenance = json.loads(args.runtime_provenance.read_text())
        check(
            report,
            sha(args.wordcraft_cli) == PROFILE["cli_sha256"]
            and provenance["source_commit"] == PROFILE["commit"]
            and provenance["tag"] == PROFILE["tag"]
            and provenance["cli_sha256"] == PROFILE["cli_sha256"],
            "audited WordCraft source/executable provenance",
        )
        for key in ("archive_sha256", "license_mit_sha256", "notice_sha256"):
            check(report, provenance[key] == PROFILE[key], "audited runtime receipt: " + key)
        check(report, sha(args.pdfcraft_cli) == PDF_CLI_SHA, "previously audited PdfCraft executable")
        report["runtime_provenance"] = provenance
        create_steps = [
            ("new_document", {"template": "blank"}),
            ("type_text", {"text": TEXT, "paragraphs": True}),
            ("get_text", {}),
            ("inspect_document", {}),
            ("save_document", {"path": "manifest.docx"}),
            ("save_document", {"path": "manifest.txt"}),
            ("save_document", {"path": "manifest.pdf"}),
            ("render_page", {"page": 1, "scale": 1}),
        ]
        phase(args, "create", {}, create_steps, report)
        source = args.output / "create/manifest.docx"
        source_sha = sha(source)
        original = docx_oracle(source.read_bytes())
        report["created_docx"] = original
        report["created_pdf"] = pdf_oracle(args.output / "create/manifest.pdf", original["page_points"])
        check(
            report,
            (args.output / "create/manifest.txt").read_bytes() == TEXT.replace("\n", "\r\n").encode(),
            "native TXT exact predeclared CRLF bytes",
        )
        reopen_steps = [
            ("open_document", {"path": "manifest.docx"}),
            ("get_text", {}),
            ("inspect_document", {}),
            ("save_document", {"path": "reopened.docx"}),
            ("save_document", {"path": "reopened.txt"}),
            ("save_document", {"path": "reopened.pdf"}),
            ("render_page", {"page": 1, "scale": 1}),
        ]
        phase(args, "reopen", {"manifest.docx": source}, reopen_steps, report)
        first, second = [item["owned_native_child"] for item in report["phases"]]
        check(
            report,
            first["pid"] != second["pid"] and first["birth_ticks"] != second["birth_ticks"],
            "fresh reopening uses a different newly owned native PID and birth",
        )
        report["reopened_docx"] = docx_oracle((args.output / "reopen/reopened.docx").read_bytes())
        report["reopened_pdf"] = pdf_oracle(args.output / "reopen/reopened.pdf", original["page_points"])
        check(report, sha(source) == source_sha, "fresh reopening leaves original DOCX unchanged")
        check(
            report,
            (args.output / "reopen/reopened.txt").read_bytes() == TEXT.replace("\n", "\r\n").encode(),
            "fresh reopened exact native TXT bytes",
        )
        report["created_png"] = png_oracle(args.output / "create/page-one.png")
        report["reopened_png"] = png_oracle(args.output / "reopen/page-one.png")
        check(
            report,
            report["created_png"] == report["reopened_png"],
            "complete decoded render pixels identical after fresh session reopen",
        )
        consume_pdf(args, args.output / "reopen/reopened.pdf", report)
        report["native_wordcraft_calls"] = sum(len(item["steps"]) for item in report["phases"])
        report["artifacts"] = [
            {"path": str(path.relative_to(args.output)), "bytes": path.stat().st_size, "sha256": sha(path)}
            for folder in (args.output / "create", args.output / "reopen", args.output / "pdfcraft-consumer")
            for path in sorted(folder.iterdir())
            if path.is_file()
        ]
        report["passed"] = True
    except BaseException as exc:
        report["error"] = error(exc)
        raise
    finally:
        persist(args.output, report)
        print(json.dumps({"passed": report["passed"], "checks": len(report["checks"])}))


if __name__ == "__main__":
    main()
