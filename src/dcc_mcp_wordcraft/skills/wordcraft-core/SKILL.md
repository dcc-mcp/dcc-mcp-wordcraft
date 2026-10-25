---
name: wordcraft-core
description: Discover and call a bounded official WordCraft plain-text document workflow through Core.
compatibility: Python 3.10+; official MCP SDK; approved shared DCC-MCP Runtime
metadata:
  dcc-mcp:
    dcc: wordcraft
    version: "0.1.0.dev0"
    layer: application
    requires_in_process: true
    tools: tools.yaml
    tags: [pipeline]
---

Load this Skill on the selected WordCraft standalone service, discover the
installed native schemas with native_tools, and inspect one with native_describe.
native_call executes only the reviewed blank/plain-text document,
DOCX save/reopen and TXT/PDF workflow; discovery does not grant execution
of every upstream command. Use explicit logical basenames for saved outputs.

The official CLI session is headless (`mcp` and explicit read/write roots).
It never attaches to an existing editor or reads a desktop control key.
Files publish only with POSIX no-follow create-new support; Windows mutation
is unavailable. A native timeout or uncertain output cannot be replayed.

Create the blank template and type at most eight short ASCII paragraphs once,
save `.docx`, close the owned service, and reopen in a new service using
explicitly staged input_paths. Read the exact text and passive package back.
The official render_page uses one-based page1; only fixed scale1 is admitted.
No execute, batch, passwords, pictures, links, Zotero or external resources are
admitted. This does not establish GUI, Word binary parity or typography parity.
