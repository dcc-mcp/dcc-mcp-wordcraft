import io
import zipfile

import pytest

from dcc_mcp_wordcraft.admission import W, inspect_docx, validate_export, validate_text


def docx(text="Original manifest", *, extra=None, body=None):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(
            "[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>'
        )
        content = (
            body
            if body is not None
            else "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in text.split("\n"))
        )
        archive.writestr(
            "word/document.xml",
            f'<w:document xmlns:w="{W[1:-1]}"><w:body>{content}'
            '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/></w:sectPr></w:body></w:document>',
        )
        for name, data in (extra or {}).items():
            archive.writestr(name, data)
    return output.getvalue()


def test_plain_original_docx_admits_exact_paragraph_text():
    result = inspect_docx(docx("DCC original\nShot A: 120 frames\nShot B: 80 frames"))
    assert result["text"] == "DCC original\nShot A: 120 frames\nShot B: 80 frames"
    assert result["paragraphs"] == 3 and result["passive_profile"]


@pytest.mark.parametrize("value", [None, "", "x" * 721, "x" * 91, "a\n" * 8, "unicode\u4e2d", "a\tb", "a\rb", "a\x00b"])
def test_text_bounds(value):
    with pytest.raises(ValueError):
        validate_text(value)


@pytest.mark.parametrize(
    "name",
    [
        "../outside.xml",
        "/absolute.xml",
        "word/media/image.png",
        "word/vbaProject.bin",
        "customXml/item1.xml",
        "word/embeddings/file.bin",
        "word/header1.xml",
    ],
)
def test_unreviewed_package_members_rejected(name):
    with pytest.raises(ValueError, match="unreviewed"):
        inspect_docx(docx(extra={name: b"payload"}))


@pytest.mark.parametrize(
    "node", ["hyperlink", "fldSimple", "fldChar", "instrText", "drawing", "pict", "object", "altChunk", "tbl", "sdt"]
)
def test_unreviewed_body_rejected(node):
    with pytest.raises(ValueError):
        inspect_docx(docx(body=f"<w:p><w:{node}>x</w:{node}></w:p>"))


def test_external_relationship_rejected():
    rel = (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="https://example.invalid/x" TargetMode="External"/></Relationships>'
    )
    with pytest.raises(ValueError, match="external"):
        inspect_docx(docx(extra={"word/_rels/document.xml.rels": rel}))


def test_dtd_rejected_before_xml_resolution():
    with pytest.raises(ValueError, match="DTD"):
        inspect_docx(docx(extra={"word/styles.xml": '<!DOCTYPE x [<!ENTITY x SYSTEM "file:///outside">]><x/>'}))


@pytest.mark.parametrize("encoding", ["utf-16", "utf-16-le", "utf-32", "utf-32-le"])
def test_non_utf8_entity_declarations_cannot_bypass_scan(encoding):
    xml = '<!DOCTYPE x [<!ENTITY x "expanded">]><x>&x;</x>'.encode(encoding)
    with pytest.raises(ValueError, match="UTF-8"):
        inspect_docx(docx(extra={"word/styles.xml": xml}))


def test_large_style_font_size_rejected_before_native_render():
    styles = f'<w:styles xmlns:w="{W[1:-1]}"><w:rPr><w:sz w:val="999999"/></w:rPr></w:styles>'
    with pytest.raises(ValueError, match="font size"):
        inspect_docx(docx(extra={"word/styles.xml": styles}))


@pytest.mark.parametrize(
    "body",
    [
        "<w:p><w:r><w:p><w:r><w:t>A</w:t></w:r></w:p></w:r></w:p>",
        "<w:p><w:r><w:t>A</w:t></w:r></w:p>UNREVIEWED BODY TEXT",
        "<w:r><w:t>A</w:t></w:r>",
        "<w:p><w:t>A</w:t></w:p>",
        "<w:p>hidden text<w:r><w:t>A</w:t></w:r></w:p>",
    ],
)
def test_node_names_alone_do_not_admit_invalid_context(body):
    with pytest.raises(ValueError):
        inspect_docx(docx(body=body))


def test_page_dimensions_bound():
    with pytest.raises(ValueError, match="dimensions"):
        inspect_docx(
            docx(body='<w:p><w:r><w:t>x</w:t></w:r></w:p><w:sectPr><w:pgSz w:w="999999" w:h="16838"/></w:sectPr>')
        )


def test_saved_text_oracle_never_accepts_changed_native_text():
    assert validate_export(docx("Original"), ".docx", "Original")["text"] == "Original"
    assert validate_export(b"Original\r\nSecond", ".txt", "Original\nSecond")["format"] == "txt"
    for raw, extension in [(docx("Different"), ".docx"), (b"Different", ".txt"), (b"%PDF-incomplete", ".pdf")]:
        with pytest.raises(ValueError):
            validate_export(raw, extension, "Original")
