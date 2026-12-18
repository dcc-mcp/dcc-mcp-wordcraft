# Pinned WordCraft source receipts

These are byte-exact source files retrieved using the authorized `gh` CLI from
`storytold/wordcraft` commit `9130181a5fdaee2293e67756fd5458c601489f3c`
(tag `v0.10.0`). JSON receipt files give immutable source URLs, lengths and SHA-256.
The adapter does not bundle or execute the upstream editor, fonts or CLI.

## License scope

Root code is MIT OR Apache-2.0. `NOTICE` and `ATTRIBUTION.md` retain separate
font (OFL-1.1), hyphenation, PDF backend and other component terms. ArtCraft and
WordCraft marks are excluded from the root code grant. This receipt is not a
claim that every upstream component can be redistributed without conditions.
The runtime archive was downloaded and streamed to hash its regular CLI member;
no binary was extracted, installed or executed locally. The current latest
`v0.11.0` is observed only; this candidate stays at the audited `v0.10.0`.

## Exact MCP surface

`crates/mcp/src/tools.rs` defines `new_document` (blank/sample/letter/resume/report,
optional template), `type_text` (required text, optional paragraphs), `get_text`
(no args), `inspect_document` (no args), `open_document` (required path, optional
password), `save_document` (optional path), and `render_page` (optional one-based
page default 1, scale default 1.0). There is no `get_document_info` tool.
For this adapter's bounded plain-text profile, password and nonblank templates
are not admitted, save paths are required, and render is fixed to page 1/scale 1.

`get_text` calls `document.text`; `crates/engine/src/cmd/file.rs:163` returns JSON
`{"text": s.doc.final_text(story)}`. `crates/doc/src/lib.rs:988` removes exactly
one final newline emitted by the story traversal, not every trailing whitespace
character. Newline separators within and between the authored paragraphs remain.
The TXT exporter in `crates/formats/src/txt.rs` joins paragraph lines with CRLF
and does not append a final newline. A source text with no trailing blank
paragraph therefore exports exactly `text.replace("\n", "\r\n")` as UTF-8.
`open_document` returns path/paragraphs/words/encrypted; save returns
saved/path/encrypted. `render_page` returns image content plus JSON dimensions
(width/height/pages), rather than writing a caller path.

## Plain DOCX writer defaults

`crates/docx/src/write/mod.rs:138` writes the package; `crates/engine/src/io.rs`
routes DOCX to that writer. Default plain documents include `[Content_Types].xml`,
`_rels/.rels`, `word/document.xml`, `word/_rels/document.xml.rels`,
`word/styles.xml`, `word/settings.xml`, `word/theme/theme1.xml`,
`docProps/core.xml`, and `docProps/app.xml`. Styles, settings and theme are
ordinary defaults; they are not evidence of imported external resources.
`crates/doc/src/lib.rs:774` starts with empty media, passthrough, parts, sources,
custom properties, comments and revisions; attached_template defaults to None
(`lib.rs:689`). Font table copying only preserves an existing package font table
(`write/embed.rs:100`), so a fresh plain document does not embed fonts. Conditional
media, macros, headers/footers, custom XML and external targets stay excluded by
the candidate admission profile.

Default body section serialization (`write/story.rs:1372`) emits `w:type`
(nextPage), `w:pgSz`, `w:pgMar`, and single-column `w:cols`. Header/footer distances
are margin properties even when no actual header/footer part exists. Defaults
have no titlePg, bidi, docGrid, textDirection, borders, line numbering, header or
footer references (`doc/src/section.rs:756`). Margins are 72pt and header/footer
distances 36pt. `Document::new` uses US Letter 612x792pt; actual `new_document`
uses `Session::blank_document`, whose paper follows the process region: Letter
in Letter regions, A4 elsewhere (`engine/src/session.rs:1191,1611`). It would be
incorrect to claim every locale always creates A4. Body/heading style names are
Aptos/Aptos Display (`doc/src/styles.rs:461`); this does not prove those proprietary
fonts are bundled or the raster renderer uses identical installed font bytes.

## CLI roots

Headless launch is `wordcraft-cli mcp --automation-read-root ROOT
--automation-write-root ROOT`. Each root flag is accepted once and must name an
existing directory. Root flags cannot be combined with desktop `--connect`.
Official root checks are not a race-proof operating system sandbox. No desktop
or GUI route was used for these receipts. New independent native CI remains
separate from source review and local fixture tests.
