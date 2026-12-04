# Production Pipeline Implementation Plan

> **For agentic workers:** Execute inline using superpowers:executing-plans. The owner has instructed implementation of the previously proposed steps.

**Goal:** Integrate real configurable image, music, score and video workflows into H3, with durable results and frame-pair handoff.
**Architecture:** A bounded API-graph registry plus durable idempotent ComfyUI jobs, an additive FastAPI router, and a small client workspace using existing theme/navigation. Existing Story and Editor remain the downstream tools.
**Tech Stack:** Next.js 16.4.5, React 19, FastAPI, Python unittest.
**Spec:** docs/superpowers/specs/2026-12-03-production-pipeline-design.md

## Global Constraints
- Preserve existing uncommitted changes. Do not install or invent model workflows.
- Follow installed Next.js docs for routing/client boundaries.
- Store assets and metadata inside configured outputs; never trust graph/output paths.
- No automatic resubmission of uncertain or restarted jobs.

## Review Focus
- GUI-format JSON, missing links, cyclic graphs and missing model dropdowns must fail before enqueue.
- Duplicate requests must return the existing job, including after restart; a changed payload must conflict.
- ComfyUI execution failures and completed jobs without saved outputs must not appear successful.
- Invalid output filenames and path traversal cannot read/write outside production storage.
- Failed downloads must be retryable without duplicate GPU execution.

### Task 1: Registry and durable jobs
- [x] Add behavior tests in backend/tests/test_production.py; run and observe missing-module failure.
- [x] Implement production_models.py (strict bounded request types) and production_service.py (atomic storage, graph validation, preflight, deduplicated submission, refresh, output collection).
- [x] Run targeted tests including offline errors, persistence, invalid graphs and download retry.

### Task 2: HTTP integration and handoff
- [x] Add backend/app/routers/production.py and register in main.py.
- [x] Add route tests for missing records, schema failures, output serving, Editor import and pair extraction.
- [x] Use existing media extraction for first/last frame pairs and export relative asset references plus a Claude review instruction.

### Task 3: Workspace
- [x] Add lib/production.ts, components/production/production-workspace.tsx, app/(studio)/production/page.tsx.
- [x] Add navigation entries. Provide stage selection, API JSON file import/edit, explicit preflight/save/run, cached job history, status refresh, output download, Editor transfer and frame-review export.
- [x] Add Thai usage documentation explaining real model requirements, Claude boundary and manual handoff.

### Task 4: Verification
- [x] Run Python targeted tests and relevant regression suite, TypeScript and lint for touched files.
- [x] Browser-check route, empty/offline state, graph import/save and malformed input. Capture desktop/mobile evidence if available.
- [x] Review final diff. Record any verified Next.js feedback candidate and run feedback instructions only if a candidate exists.

## Execution ledger
- Owner said to start according to the proposed sequence. Use configurable real API graphs, not guessed presets.
- Work in the existing dirty checkout because features depend on uncommitted Story/Editor work; isolate by additive modules and minimal navigation/lifespan edits. No Git mutations.
- Verification: 17 focused production tests; 139 backend tests passed; TypeScript noEmit, touched-file ESLint and npm production build passed. /production is included in build output. git diff --check passed (existing CRLF notices only).
- Browser plugin skill absent; used existing cached Playwright package and installed Edge without installing dependencies. CLI lookup was unavailable through the restricted npm network. Desktop/mobile screenshots in ignored .playwright-cli/production-live-{desktop,mobile}.png. Mocked browser flow proves malformed JSON, import/save, rejection recovery, stable request-ID transport retry and output links. Read-only live flow proves actual backend/ComfyUI capabilities; no real GPU submission.
- Independent review found pending-state deadlock, unchecked connection types, and lost prompt IDs on partial acceptance. Added failing regressions, fixed all three, and review recheck found no remaining important defect. Added a regression proving slow downloads do not block history reads.
- Next.js feedback reporting pass: no qualifying verified issue retained. Outside-repository lockfile warning is expected configuration guidance, not a product defect; no report submitted.
- Remaining deployment prerequisites: actual exported API workflows and complete weights for each stage; real Thai/English singing quality and SingularityV2 PRISM2 compatibility are unverified. Fully unattended orchestration/Claude GPU tools are not part of this initial configurable integration.
