# Original document native qualification contract

This fixed-release case writes the exact five ASCII paragraphs declared in
`scripts/wordcraft_case_oracles.py`. It uses only a new owned headless session,
blank template, one explicit paragraph insertion, text/structure inspection,
create-new DOCX/TXT/PDF saves and one-based page1 at scale1. It then stops that
service and starts a separate service/process, stages the saved passive DOCX
and performs the same text/structure/export checks. Gateway registration and
GUI are disabled in CI. This is not Microsoft Word binary or typography parity.

All original characters and paragraph order must match independently parsed
`word/document.xml`, actual get_text and exported TXT. Exact v0.10 TXT export
uses CRLF between paragraphs with no final terminator; the oracle does not
trim it. The DOCX page size is declared in twips and may be Letter or A4 by
upstream region. The PDF page must agree within0.1point and independent pypdf
text extraction must preserve every original word and order. DOCX byte equality
is not required because native metadata can change across saves.

All decoded RGB pixels of the official page render must match across the
fresh-session reopen. That establishes persistence for this exact work and
runtime; it does not promise identical pixels across OS, fonts or renderers.
The PDF is actually handed through Core AssetSync revision/conflict/materialize
to the existing PdfCraft adapter at60374134, which opens, inspects, renders and
closes it through its typed MCP batch. Its render must be one bounded page with
ink. No cross-renderer pixel equality is claimed. The independent PDF text and
physical page checks remain separate from that consumer capability proof.

Source, license, archive and CLI receipts are pinned before any CI execution.
The case preserves raw MCP outcomes and partial attempts, explicit unadmitted
failed-save bytes as opaque diagnostics, and cleanup errors separately. It
never replays an unknown operation or weakens original text/pixel criteria.
Local unit fixture children are never labeled official native acceptance.
