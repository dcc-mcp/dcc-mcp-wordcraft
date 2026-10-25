# DCC-MCP WordCraft

Independent, unpublished `0.1.0.dev0` candidate for the official WordCraft MCP
server. It reuses public DCC-MCP Core lifecycle, Skill routing and AssetSync,
and the official MCP SDK; it does not depend on Craft or another adapter.

The reviewed slice is one bounded plain-text document: blank creation, at most
eight short paragraphs, native DOCX save, explicit fresh-service DOCX admission
and reopen, TXT/PDF export and page-one rendering. The official live catalog
remains discoverable, with the executable subset marked explicitly. Passwords,
generic commands, batch, links, images, active content, Zotero and GUI control
are outside this profile. DOCX input admission is deliberately narrower than
WordCraft's full format support.

`dcc-mcp-wordcraft info` is metadata only. `doctor --cli PATH` checks a location
without starting a host. `serve --cli PATH --workspace OWNED_DIRECTORY` starts
one independent headless Core service with an OS-selected port. An explicit
`--input name.docx=PATH` stages a validated source; the caller selects the file.
No process or window is reused. Use the approved shared DCC-MCP Runtime for the
external Python environment at deployment; this package installs no interpreter.

The native target is official v0.10.0, not an implicit upgrade to a newer release.
Root code dual licensing does not cover all fonts, hyphenation data, PDF-writer
components or marks. No vendor binary, font, model or credential is packaged.
Independent local and native qualification status is recorded in evidence, not
inferred from the existence of this source. No publication workflow or publisher
is included. The frozen Craft draft is preserved.
