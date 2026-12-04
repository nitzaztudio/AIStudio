# Per-clip generation timing plan

Goal: Show queue wait, processing and total elapsed time for each video job and retain it in history. User approved this scope with “จัดไป”.

Semantics: Queue wait starts at creation and ends when the worker claims the job. Processing includes worker setup, model/ComfyUI work and output collection; it ends at completion, failure or cancellation. This is not GPU sampling time alone. Pending cancellation has zero processing. Terminal timestamps never change. Video duration stays separate. Legacy records retain generationTime as the old inclusive total; never infer a processing breakdown without evidence.

- [x] Tests first: deterministic worker clocks, queued cancellation, success/failure/cancellation freeze, serialization; TS history normalization, old data, malformed chronology and duration formatting.
- [x] Backend: started_at/finished_at plus versioned elapsed fields in queue snapshots; all terminal paths freeze timing.
- [x] History: additive nullable timing columns, online SQLite backup before schema expansion, Prisma generation, preserve old values and mixed-version upserts. New installs use existing db push. Rollback uses old code with additive columns retained; no destructive contraction. See continuation ruling for existing installed schema.
- [x] UI: shared timing display in Studio queue, History and selected story shot result; forward timing fields through all history writers. Polling supplies live elapsed seconds. State clearly when old records have only total.
- [x] Verify: backend suite, helper scripts, TS/lint, isolated DB/API persistence and browser History tests. Queue terminal/live transitions covered by deterministic backend tests. Never generate a real paid/GPU job for QA. Update usage guide.

Preserve uncommitted editor-layer work. Do not push or alter user projects/media. Database expansion is additive; verify row counts after migration. No Next.js feedback candidates identified at planning.

## Continuation verification — 2026-12-01

- Existing implementation retained; no application behavior changed in this verification pass. README and Thai guide now explain wait/processing/total and legacy timing.
- Backend: 122/122 tests pass, including all five timing tests and real FFmpeg rendering. Run from backend with the physical FFmpeg bin directory on this process PATH; root-directory discovery imports the frontend app namespace and does not test the backend correctly.
- All 11 scripts/test-*.cjs suites pass, including history persistence and mixed-version resync. TypeScript and production build pass.
- Scoped timing ESLint passes. Broad source lint reports 11 errors and 9 warnings in existing components. Default lint additionally scans ignored browser QA artifacts; do not treat its generated-file findings as source defects.
- Browser plugin not available; installed Playwright with system Edge used against the fresh production build on isolated port 3012. History detailed timing, legacy fallback, desktop/mobile screenshots, mobile width fit and no page exceptions pass. Browser API responses were intercepted. Queue lifecycle is covered by backend timing tests; live queue/Story browser flow was not repeated.
- Read-only live database inspection: all five nullable timing columns are present; 37 Generation rows. No database migration or user-record writes performed in this pass.
- Ruling: existing installed schema already contains the additive fields, so no further live migration is needed. The historical pre-expansion backup cannot be proven from this checkout. Created a fresh SQLite online backup into an isolated ignored QA database and verified all 37 rows; production API on port 3013 successfully persisted 10s wait/30s processing/40s total through real Prisma and SQLite, GET returned the fields, and a legacy resync retained precise terminal timestamps. Rechecked live DB: 37 rows and no QA fixture. Both isolated production servers stopped after verification. No rollback requiring schema contraction is needed.
- Story Import MCP regression: 9/9 tests pass. The separate unfinished generation-journal prototype remains outside this timing plan; previous ledger identifies its missing modules.
- Final Next.js feedback audit: no qualifying verified issue retained. Build succeeded; outer lockfile warning is routine configuration guidance.
