"""Bounded, passive plain-text DOCX admission; not a general Office validator."""

from __future__ import annotations

import io
import stat
import zipfile
from pathlib import PurePosixPath
from xml.etree import ElementTree as ET

MAX_DOCUMENT_BYTES = 4 * 1024 * 1024
MAX_TEXT = 720
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
NAMES = {
    "[Content_Types].xml",
    "_rels/.rels",
    "docProps/app.xml",
    "docProps/core.xml",
    "word/document.xml",
    "word/styles.xml",
    "word/settings.xml",
    "word/numbering.xml",
    "word/fontTable.xml",
    "word/theme/theme1.xml",
    "word/webSettings.xml",
    "word/_rels/document.xml.rels",
}
BODY_NODES = {
    "document",
    "body",
    "p",
    "pPr",
    "r",
    "rPr",
    "t",
    "sectPr",
    "pgSz",
    "pgMar",
    "cols",
    "docGrid",
    "type",
    "pStyle",
    "rStyle",
    "rFonts",
    "b",
    "i",
    "sz",
    "szCs",
    "bCs",
    "iCs",
    "color",
    "lang",
    "spacing",
    "jc",
    "ind",
    "widowControl",
    "keepNext",
    "keepLines",
    "contextualSpacing",
    "outlineLvl",
    "tabs",
    "tab",
    "snapToGrid",
    "numPr",
    "numId",
    "ilvl",
    "shd",
    "u",
    "kern",
    "vertAlign",
    "textAlignment",
    "bidi",
    "rtl",
}
SAFE_RELATIONS = {
    "officeDocument",
    "metadata/core-properties",
    "extended-properties",
    "styles",
    "settings",
    "numbering",
    "fontTable",
    "theme",
    "webSettings",
}


def validate_text(value: str) -> str:
    if not isinstance(value, str) or not value or len(value) > MAX_TEXT:
        raise ValueError("plain text must contain 1..720 characters")
    lines = value.split("\n")
    if len(lines) > 8 or any(len(line) > 90 for line in lines):
        raise ValueError("plain document is limited to eight paragraphs of at most90 characters")
    if any(c != "\n" and not " " <= c <= "~" for c in value):
        raise ValueError("this initial profile admits printable ASCII and paragraph newlines only")
    return value


def _xml(data: bytes):
    try:
        text = data.decode("utf-8-sig")
    except UnicodeError as exc:
        raise ValueError("this passive DOCX profile requires UTF-8 XML") from exc
    if "\x00" in text:
        raise ValueError("this passive DOCX profile requires UTF-8 XML without NUL")
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        raise ValueError("DTD/entity declarations are outside passive DOCX admission")
    try:
        return ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError("DOCX XML is invalid") from exc


def inspect_docx(data: bytes) -> dict:
    if not isinstance(data, bytes) or not 0 < len(data) <= MAX_DOCUMENT_BYTES:
        raise ValueError("DOCX exceeds the4MiB snapshot bound")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = archive.infolist()
            names = [member.filename for member in members]
            if (
                len(members) > 32
                or len(names) != len(set(names))
                or not {"word/document.xml", "[Content_Types].xml"} <= set(names)
            ):
                raise ValueError("DOCX requires unique bounded package members")
            if any(name not in NAMES for name in names):
                raise ValueError("DOCX contains an unreviewed package member")
            total, roots = 0, {}
            for member in members:
                path = PurePosixPath(member.filename)
                mode = member.external_attr >> 16
                if path.is_absolute() or ".." in path.parts or "\\" in member.filename or stat.S_ISLNK(mode):
                    raise ValueError("DOCX package paths must be regular relative members")
                if member.flag_bits & 1 or not 0 <= member.file_size <= 1024 * 1024:
                    raise ValueError("DOCX has protected or oversized members")
                total += member.file_size
                if total > MAX_DOCUMENT_BYTES:
                    raise ValueError("DOCX expanded bytes exceed4MiB")
                roots[member.filename] = _xml(archive.read(member))
            for name, root in roots.items():
                for element in root.iter():
                    local = element.tag.rsplit("}", 1)[-1]
                    if element.tag in {W + "sz", W + "szCs"}:
                        try:
                            size = int(element.attrib[W + "val"])
                        except (KeyError, ValueError) as exc:
                            raise ValueError("DOCX font size is not a reviewed integer") from exc
                        if not 1 <= size <= 96:
                            raise ValueError("DOCX font size exceeds the48pt profile")
                    if local.lower() in {
                        "externaldata",
                        "attachedtemplate",
                        "mailmerge",
                        "altchunk",
                        "object",
                        "oleobject",
                        "fldsimple",
                        "fldchar",
                        "instrtext",
                        "hyperlink",
                        "drawing",
                        "pict",
                    }:
                        raise ValueError("DOCX active, linked or embedded content is outside this profile")
                    if name.endswith(".rels"):
                        if element.tag == REL + "Relationship":
                            target = element.attrib.get("Target", "")
                            relation = element.attrib.get("Type", "").split("/relationships/")[-1]
                            if (
                                element.attrib.get("TargetMode", "Internal") != "Internal"
                                or relation not in SAFE_RELATIONS
                            ):
                                raise ValueError("DOCX relationship is external or unreviewed")
                            base = PurePosixPath("word") if name.startswith("word/") else PurePosixPath()
                            if (
                                not target
                                or ":" in target
                                or "\\" in target
                                or ".." in PurePosixPath(target).parts
                                or str(base / target) not in roots
                            ):
                                raise ValueError("DOCX relationship target is not a reviewed package member")
            doc = roots["word/document.xml"]
            if doc.tag != W + "document":
                raise ValueError("DOCX document root differs")
            for element in doc.iter():
                if not element.tag.startswith(W) or element.tag[len(W) :] not in BODY_NODES:
                    raise ValueError("DOCX body contains an unreviewed node")
                if element.tag == W + "pgSz":
                    for key, maximum in (("w", 13000), ("h", 18000)):
                        value = int(element.attrib.get(W + key, 0))
                        if not 1000 <= value <= maximum:
                            raise ValueError("DOCX page dimensions exceed this profile")
            body = doc.find(W + "body")
            if body is None:
                raise ValueError("DOCX has no document body")
            if list(doc) != [body]:
                raise ValueError("DOCX document has an unreviewed root child")
            children = list(body)
            if len(children) > 9 or sum(child.tag == W + "sectPr" for child in children) != 1:
                raise ValueError("DOCX body requires one final section and at most eight paragraphs")
            if children[-1].tag != W + "sectPr":
                raise ValueError("DOCX final section must be last")
            parents = {child: parent for parent in doc.iter() for child in parent}
            required_parent = {
                "body": "document",
                "p": "body",
                "r": "p",
                "t": "r",
                "pPr": "p",
                "rPr": "r",
                "sectPr": "body",
                "pgSz": "sectPr",
                "pgMar": "sectPr",
                "cols": "sectPr",
                "type": "sectPr",
            }
            for element in doc.iter():
                local = element.tag[len(W) :]
                if local in required_parent and parents[element].tag != W + required_parent[local]:
                    raise ValueError("DOCX plain-text body has an invalid node context")
                if local != "t" and element.text and element.text.strip():
                    raise ValueError("DOCX body has text outside a text run")
                if element.tail and element.tail.strip():
                    raise ValueError("DOCX body has unreviewed tail text")
                allowed = {
                    "document": {"body"},
                    "body": {"p", "sectPr"},
                    "p": {"pPr", "r"},
                    "r": {"rPr", "t"},
                    "t": set(),
                }.get(local)
                if allowed is not None and any(child.tag[len(W) :] not in allowed for child in element):
                    raise ValueError("DOCX plain-text container has an invalid child")
                if local in {"p", "r"}:
                    prop = "pPr" if local == "p" else "rPr"
                    if sum(child.tag == W + prop for child in element) > 1:
                        raise ValueError("DOCX plain-text container repeats its properties")
            # Formatting whitespace is not text. Only w:t nodes contain authored content.
            paragraphs = ["".join(t.text or "" for t in p.iter(W + "t")) for p in body.findall(W + "p")]
            text = "\n".join(paragraphs)
            validate_text(text)
            return {"text": text, "paragraphs": len(paragraphs), "members": names, "passive_profile": True}
    except zipfile.BadZipFile as exc:
        raise ValueError("DOCX is not a valid ZIP package") from exc


def validate_export(data: bytes, extension: str, expected_text: str) -> dict:
    if extension == ".docx":
        result = inspect_docx(data)
        if result["text"] != expected_text:
            raise ValueError("native saved DOCX text differs from the admitted authored text")
        return result
    if not 0 < len(data) <= MAX_DOCUMENT_BYTES:
        raise ValueError("export exceeds the4MiB byte bound")
    if extension == ".txt":
        # Official v0.10 formats/txt.rs exports lines.join("\r\n"), with no
        # final terminator. Do not silently trim or normalize changed content.
        if data.decode("utf-8") != expected_text.replace("\n", "\r\n"):
            raise ValueError("native saved text differs from the admitted authored text")
    elif extension == ".pdf":
        if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-1024:]:
            raise ValueError("export is not a complete PDF")
    else:
        raise ValueError("unreviewed document export")
    return {"bytes": len(data), "format": extension[1:]}
