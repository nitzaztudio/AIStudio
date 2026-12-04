# Story imports from ChatGPT and Claude

## Intent
Accept scripts and prompts written in ChatGPT or Claude through both manual import and direct MCP submission, using the existing Story editor and durable story storage.

## Approaches
- Manual import alone is simplest but requires copying every update.
- MCP alone enables direct submission but requires connector configuration and a reachable server.
- Both channels sharing one validated import format support either workflow. The user selected both channels and requested Claude support.

## Proposed behavior
- Add an import dialog to Story accepting pasted plain text, pasted JSON, or a JSON file.
- Plain text becomes a story premise without guessing scene boundaries. Structured JSON carries title, premise, chapters, scenes, shots, dialogue, prompts, and negative prompts.
- Provide a copyable instruction/template usable in either ChatGPT or Claude to produce the supported JSON format.
- Show validation errors and a preview with chapter, scene, and shot counts before saving a new story. Importing creates a new draft by default and does not overwrite an existing story.
- Generate fresh internal IDs and clear approval and production metadata. Resolve character references only against actual project characters; never invent character IDs.
- Extend existing MCP tools with schema/help, import preview, and explicit import submission using the same backend validation as the UI.
- Retain stdio support for compatible local MCP clients and add Streamable HTTP for remote connectors. Document ChatGPT and Claude remote setup separately and provide local client configuration where supported.
- Remote access must use HTTPS and authenticated access compatible with the clients. Do not expose the general backend. Choose the concrete authentication/tunnel deployment after checking available infrastructure and current client requirements.
- The Story saved-list refresh must discover newly imported stories without losing unsaved editor changes.

## Constraints and boundaries
Build on the current Next.js frontend, FastAPI backend, Pydantic story models, and Python FastMCP tooling. Preserve unrelated working-tree edits. Imports never enqueue text generation or video production. Automatic interpretation of arbitrary prose into shots is outside this change.

## Validation
Cover plain text and JSON import, fenced JSON, malformed and oversized data, invalid structure, fresh IDs, cleared approval/production metadata, and UI/MCP parity. Verify frontend checks and focused backend/MCP tests. Test connector transport locally; distinguish local verification from a real account connection.

## Remaining deployment input
Actual ChatGPT/Claude account connection and public HTTPS/tunnel setup depend on the user's available accounts and deployment environment. Prepare the implementation and instructions before requesting any required account action.
