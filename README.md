# DCC-MCP WordCraft

Independent, unpublished `0.1.0.dev0` candidate for the official WordCraft MCP
server. It reuses public DCC-MCP Core lifecycle, Skill routing and AssetSync,
and the official MCP SDK; it does not depend on Craft or another adapter.

## Install and enable the standard CLI

Use the official `dccmcp` command-line tool as the standard installation and
activation path. `dcc-mcp-cli` is a compatibility alias installed beside it.
Install or update the CLI from the official project; inspect the installer
before running it.

```sh
curl -fL https://raw.githubusercontent.com/dcc-mcp/dcc-mcp-cli/main/scripts/install-cli.sh -o install-cli.sh
cat install-cli.sh
sh ./install-cli.sh
dccmcp update
```

On Windows, use `scripts/install-cli.ps1` from the same repository or
`winget install --id DccMcp.DccMcpCli --exact`. On macOS, use the maintained
formula with `brew tap dcc-mcp/tap && brew install dccmcp`.

For an installed WordCraft adapter, use the official CLI control plane to
discover MCP endpoints or call tools. This candidate has no published adapter
package yet, so these commands verify CLI readiness rather than claiming that
WordCraft is installed or native-qualified:

```sh
dccmcp --version
dccmcp mcp initialize --url http://127.0.0.1:9765/mcp
dccmcp mcp tools list --url http://127.0.0.1:9765/mcp
```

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

This review slice has no published Python distribution or dependency manifest on
the default branch. The planned host adapter must declare `dcc-mcp-core>=0.22.2`;
no dependency is added to this documentation-only branch.

The native target is official v0.10.0, not an implicit upgrade to a newer release.
Root code dual licensing does not cover all fonts, hyphenation data, PDF-writer
components or marks. No vendor binary, font, model or credential is packaged.
Independent local and native qualification status is recorded in evidence, not
inferred from the existence of this source. No publication workflow or publisher
is included. The frozen Craft draft is preserved.

## License and qualification scope

This repository uses the MIT License. Skill manifests and native qualification
evidence belong to the implementation PR and are not present on this
documentation-only default branch. This branch does not add or change Python
runtime requirements, and it does not remove Python 3.7 compatibility.
