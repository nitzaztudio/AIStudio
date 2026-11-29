# Project Characters Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans.

**Goal:** Upload character references once per project and reuse them in shots.
**Architecture:** Durable backend character store and job enrichment; existing project page gains a manager; reusable selection controls integrate both video creation surfaces and short-film drafts.
**Tech Stack:** FastAPI, FFmpeg, ComfyUI, React/Next.js, existing Prisma projects.
**Spec:** docs/superpowers/specs/2026-11-25-project-characters-design.md

## Global Constraints
- No database reset/schema migration; preserve existing user data and uncommitted work.
- No interruption/restart of active GPU/video jobs.
- Max3 images per character, 10MiB per image; PNG/JPEG/WebP decoded and normalized.
- ComfyUI limits9 images/3 audio refs; errors precede uploads.
- FL2VA uses character text only; automatic T2V->REF2VA retains LowVRAM choice.

## Review Focus
- Saved selections after deletion/rename must fail explicitly instead of generating a different cast.
- Profile updates must retain existing images unless new ones are supplied.
- Manual refs and cast refs need stable order and numbered prompt mappings.
- Changing project must clear cross-project cast selections; async loads must not overwrite current project.
- Project history association must not overwrite manual reassignment of existing videos.

### Task1 Backend
- [x] Add failing tests for durable profiles, validated images, project isolation, outfit/voice enrichment and limits.
- [x] Implement character_service.py and characters router; register routes.
- [x] Integrate generation request enrichment, cast snapshots and project_id in queue.
- [x] Run backend suite green.

### Task2 UI
- [x] Add lib/characters.ts, reusable project selector and cast picker.
- [x] Add create/edit/preview/delete library manager in project details.
- [x] Integrate Studio and short-film per-scene selection, draft persistence and history project ID.
- [x] Typecheck, focused lint and build.

### Task3 Proof
- [x] Review complete feature and fix material findings.
- [x] Browser project CRUD, persistence, scene selection, named outfits, mobile layout and generation payload.
- [x] Safely deploy production and document usage. No automatic full-video rendering is required.

## Ledger
- Existing speech/voice feature is uncommitted in this shared workspace and must remain intact.
- Backend filesystem persistence chosen to avoid database migration while sharing assets across LAN clients.

- Review fix: preserved safe ComfyUI input subfolders in H3 selectors, standard/GGUF image/audio workflows and validation. Four red-green regressions cover relative paths and unsafe path rejection.
- Browser caught preexisting localStorage/SSR hydration mismatch exposed by saved project selection. Short-film editor now mounts after hydration using useSyncExternalStore; repeated saved-draft reload returned no page errors.
- Studio submission tested against an isolated real API server with queue worker disabled: correct project, cast snapshot, selected casual outfit, numbered reference prompt and actual ComfyUI uploaded PNG. No GPU generation started.
- New character components/API helpers, history/draft/backend helpers pass focused ESLint. Existing project-detail and Studio files retain preexisting set-state-in-effect lint findings in untouched code.


## Final verification
- Backend suite36 tests passed; draft persistence/legacy migration test passed; TypeScript and focused new-code ESLint passed; production build passed.
- Browser verified real project character creation, metadata edit without replacing image IDs, named outfit choice, automatic T2V_LOW->REF2VA_LOW, actual stored-image upload and enriched queue payload. Isolated queue worker disabled, so no full video was rendered.
- Short-film reload preserved project/cast/outfit, with no page errors after hydration correction. Changing project cleared selections. Desktop/mobile had no horizontal overflow or nested forms.
- New queue jobs associated with the selected project in SQLite history; verified with the cancelled isolated QA job. That record was removed afterwards.
- Production restart performed while ComfyUI and video queues were idle. Profile/image remained readable (HTTP200). Production UI deletion worked, and a deleted-cast request returned HTTP400 without queueing work.
- QA project, character and synthetic history/queue records were removed. Temporary test servers stopped; frontend3000 and backend8000 remain running. Existing speech/voice data and user changes were retained.
- Fresh review's conditional subfolder issue was fixed and covered by tests. Next.js feedback pass found no framework issue candidates; hydration mismatch was an application initialization bug.
- No commits or pushes performed.
