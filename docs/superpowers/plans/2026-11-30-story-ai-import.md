# Story AI Import Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement task-by-task.

**Goal:** Import ChatGPT/Claude text or structured stories through Story UI and MCP.
**Architecture:** One backend parser and preview endpoint validates imports. UI and a dedicated MCP import server consume it; HTTP MCP adds OAuth authorization while stdio remains available.
**Tech Stack:** Next.js/React, FastAPI/Pydantic, Python FastMCP.
**Spec:** `docs/superpowers/specs/2026-11-30-story-ai-import-design.md`

## Global constraints
Preserve existing working changes. New draft only; never import production approval or enqueue generation. Remote endpoint exposes import/read tools only. Plain text remains premise.

## Review focus
Malformed fenced JSON must fail instead of becoming prose. Editing preview input must invalidate preview. Dirty Story drafts must survive list refresh/import. Imported character references must belong to the selected project. Remote MCP must reject unauthenticated access.

### Task 1: Shared importer
- [x] Add failing `backend/tests/test_story_import.py` for text, JSON/fences, bounds, invalid shapes, fresh IDs, production metadata clearing, characters and preview/save parity.
- [x] Implement `backend/app/services/story_import.py`: `parse_story_import(content, project_id, cast_lookup) -> dict` with plan/counts/warnings; template/schema helpers.
- [x] Add `/import/template`, `/import/preview`, `/import` routes before dynamic story routes. Validate both preview and submit; only submit saves a new draft.
- [x] Run focused backend tests.

### Task 2: Story UI
- [x] Add `lib/story-import.ts` request helpers and `components/story/story-import-dialog.tsx` for text/JSON/file input, copied AI template, preview and save.
- [x] Integrate Story header action; importing preserves unsaved editor via discard confirmation. Refresh saved list periodically without adopting another plan.
- [x] Run TypeScript/lint and browser interaction checks.

### Task 3: MCP connectivity
- [x] Add failing `mcp_server/test_story_import_server.py` for preview/submit and bounded allowlisted requests.
- [x] Implement dedicated `story_import_server.py`: schema, list, get, preview and import tools; stdio default and authenticated Streamable HTTP option.
- [x] Add OAuth authorization implementation/tests using SDK PKCE and registration handlers; owner enters local setup secret on consent page. Bound expiring state and reject foreign resources.
- [x] Document ChatGPT/Claude connector setup, HTTPS tunnel and local stdio configuration in `docs/STORY-AI-IMPORT.th.md` and MCP README.
- [x] Verify MCP transport and relevant regression suites; perform final review.

## Execution ledger
- Design approved by user; proceeding inline under their instruction to go ahead.
- Ruling: work in current checkout to retain existing uncommitted MCP foundation and live environment; isolate edits by files/hunks. No commits or destructive Git operations.
- No verified Next.js feedback candidates at start.
- Shared importer: RED (missing module), then GREEN; 20 Story backend tests pass including nested malformed JSON regression from reviewer.
- UI: TypeScript and scoped ESLint pass; existing Story JS checks pass. Browser plugin unavailable; CUA browser host unavailable, used installed Playwright CLI. QA used separate frontend 3001 and temporary-storage backend 8011 because running 3000/8000 serve old code. Verified malformed/fenced JSON, plain text, preview invalidation, save/adopt, file upload, clipboard template, discard cancellation, external draft discovery, unsaved-state preservation, desktop/mobile screenshots and no runtime page errors. Expected HTTP 400 for invalid JSON is the only new console error; dev cache and offline font warnings are environment behavior.
- MCP: RED (missing modules), then GREEN; 28 related MCP tests pass, including real OAuth/PKCE, code replay, refresh rotation, revocation and authenticated HTTP initialization. Real stdio subprocess initialization/tool discovery and annotations pass.
- Broad pre-existing MCP discovery has one unrelated failure: test_generation_journal imports missing generation_journal; did not modify that existing unfinished subsystem.
- Fresh reviewer found no Critical/Important issues; minor deep-input failure fixed with a failing regression first and all Story tests rerun green.
- Deployment boundary: no public tunnel or external-account grant created. Remote transport is locally verified; user must set HTTPS origin and authorize ChatGPT/Claude using the setup guide. Existing frontend/backend need restart/rebuild to load changes.
- Final Next.js feedback pass: no qualifying verified Next.js issue retained; network font fallback and old-process behavior are routine environment/debugging conditions.
