"""Product policy around one owned official WordCraft MCP SDK session."""

from __future__ import annotations

import copy
import json
import threading
from dataclasses import dataclass
from pathlib import Path

from .admission import MAX_DOCUMENT_BYTES, inspect_docx, validate_export, validate_text
from .host import resolve_cli
from .sdk import ManagedMcpSession, NativeOutcomeUnknown, StdioMcpConfig
from .workspace import Workspace, logical_name, require_publication_support

REVIEWED_TOOLS = frozenset(
    {"new_document", "open_document", "save_document", "type_text", "get_text", "inspect_document", "render_page"}
)


@dataclass(frozen=True)
class SessionConfig:
    cli: str | Path | None
    workspace: str | Path
    timeout: float = 30


def _closed(args, allowed, required=()):
    if not isinstance(args, dict) or set(args) - set(allowed) or not set(required) <= set(args):
        raise ValueError("arguments are outside the reviewed WordCraft operation")


class NativeSession:
    def __init__(self, config: SessionConfig):
        self.config = config
        self._operation_lock = threading.RLock()
        self.binary, self.binary_source = resolve_cli(config.cli)
        if self.binary is None:
            raise FileNotFoundError("WordCraft CLI not found; configure WORDCRAFT_CLI or cli explicitly")
        self.workspace = Workspace(Path(config.workspace))
        root = str(self.workspace.private)
        self.session = ManagedMcpSession(
            StdioMcpConfig(
                product="wordcraft",
                binary=self.binary,
                args=["mcp", "--automation-read-root", root, "--automation-write-root", root],
                cwd=self.workspace.private,
                timeout=config.timeout,
            )
        )
        self._staged: dict[str, bytes] = {}
        self._text: str | None = None

    @property
    def state(self):
        return self.session.state

    @property
    def server_info(self):
        return self.session.server_info

    def list_tools(self):
        return [dict(tool, adapter_callable=tool["name"] in REVIEWED_TOOLS) for tool in self.session.list_tools()]

    def describe_tool(self, name):
        return dict(self.session.describe_tool(name), adapter_callable=name in REVIEWED_TOOLS)

    def stage_input(self, source, name=None):
        with self._operation_lock:
            if self.state not in {"new", "ready"}:
                raise RuntimeError("cannot stage input in a closed or indeterminate session")
            filename = logical_name(name if name is not None else Path(source).name)
            if Path(filename).suffix.lower() != ".docx":
                raise ValueError("only admitted passive DOCX input is reviewed")
            receipt = self.workspace.stage(Path(source), filename)
            data = self.workspace.read_private(filename, limit=MAX_DOCUMENT_BYTES)
            inspect_docx(data)
            self._staged[filename] = data
            return receipt

    def _prepare(self, name, arguments):
        if name not in REVIEWED_TOOLS:
            raise ValueError("native tool is outside the reviewed WordCraft policy")
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be an object")
        try:
            if len(json.dumps(arguments, allow_nan=False).encode()) > 8192:
                raise ValueError("arguments exceed8KiB")
            args = copy.deepcopy(arguments)
        except (TypeError, OverflowError, RecursionError) as exc:
            raise ValueError("arguments must be finite bounded JSON") from exc
        output, new_text = None, None
        if name not in {"new_document", "open_document", "get_text", "inspect_document"} and self._text is None:
            raise ValueError("create or open a reviewed document first")
        if name not in {"get_text", "inspect_document"}:
            require_publication_support()
        if name in {"get_text", "inspect_document"}:
            _closed(args, ())
        elif name == "new_document":
            _closed(args, {"template"}, {"template"})
            if args["template"] != "blank":
                raise ValueError("only the blank template is reviewed")
            new_text = ""
        elif name == "type_text":
            _closed(args, {"text", "paragraphs"}, {"text", "paragraphs"})
            if args["paragraphs"] is not True:
                raise ValueError("the reviewed profile requires explicit paragraph splitting")
            if self._text != "":
                raise ValueError("this initial profile types once into its blank owned document")
            new_text = validate_text(args["text"])
        elif name == "render_page":
            _closed(args, {"page", "scale"}, {"page", "scale"})
            if (
                isinstance(args["page"], bool)
                or args["page"] != 1
                or isinstance(args["scale"], bool)
                or args["scale"] != 1
            ):
                raise ValueError("only official one-based page1 at scale1 is reviewed")
        elif name in {"open_document", "save_document"}:
            _closed(args, {"path"}, {"path"})
            filename = logical_name(args["path"])
            extension = Path(filename).suffix.lower()
            if name == "open_document":
                if extension != ".docx" or filename not in self._staged:
                    raise ValueError("open requires an explicitly staged passive DOCX")
                data = self.workspace.read_private(filename, limit=MAX_DOCUMENT_BYTES)
                if data != self._staged[filename]:
                    raise ValueError("staged DOCX snapshot changed before open")
                new_text = inspect_docx(data)["text"]
            else:
                if extension not in {".docx", ".pdf", ".txt"} or not self._text:
                    raise ValueError("save requires authored text and a new DOCX/PDF/TXT name")
                output = filename
            args["path"] = str(self.workspace.path(filename))
        if output is not None and (self.workspace.path(output).exists() or (self.workspace.root / output).exists()):
            raise FileExistsError("output already exists; never overwrite or replay native edits")
        return args, output, new_text

    def call(self, name, arguments=None):
        with self._operation_lock:
            args, output, new_text = self._prepare(name, arguments if arguments is not None else {})
            native = self.session.call(name, args)
            result = {"ok": not native.get("isError", False), "outcome": "completed", "native": native}
            if native.get("isError"):
                # Native type_text is a sequence of inserts, so even a complete
                # tool error may follow a partial mutation. Revoke all reuse.
                if name not in {"get_text", "inspect_document", "render_page"}:
                    self.session.invalidate("completed native mutation failed; document reuse revoked")
                return result
            if new_text is not None:
                self._text = new_text
            if output is not None:
                try:
                    data = self.workspace.read_private(output, limit=MAX_DOCUMENT_BYTES)
                    result["admission"] = validate_export(data, Path(output).suffix.lower(), self._text)
                    result["published"] = self.workspace.publish_snapshot(output, data)
                except BaseException as exc:
                    self.session.invalidate("native write completed but artifact admission/publication failed")
                    unknown = NativeOutcomeUnknown("native write completed but publication is unknown; do not replay")
                    unknown.native_result = native
                    raise unknown from exc
            return result

    def close(self):
        with self._operation_lock:
            self.session.close()
