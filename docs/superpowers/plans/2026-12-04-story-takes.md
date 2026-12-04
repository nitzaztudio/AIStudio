# Story takes and review implementation plan

**Goal:** Extend the existing Story workspace with durable takes, a chosen take, clip review, notes, a storyboard and an explicit Editor handoff.

**Architecture:** Keep the existing FastAPI JSON plan store and revision checks. Server-owned take records retain a generation snapshot and completed media, separate from pre-production script approval. Extend existing React components and reuse the Editor draft API.

**Scope:** Implement the first four recommended workflow improvements together. Preserve existing drafts and generated media. GPU-intensive automatic QC, latent processing, CapCut project export and a separate upscale queue remain separate work; existing workflow upscale support remains available.

**Decisions:** Work in the current user workspace, preserving the existing uncommitted work. User's “จัดเลย” authorizes implementation of the proposed workflow without another design approval. No new dependency or database migration. Review belongs to a take, so selecting a different take never inherits approval. Script changes preserve old takes and label them out of date; only passed, current takes may enter the Editor.

- [x] Add failing backend contracts for legacy migration, multiple takes, persistence, revision conflicts, selection/review validation, metadata tampering, seed reuse and approved Editor inputs.
- [x] Add server-owned take snapshots, reconcile queue updates, explicit selection/review endpoints and selected-take Editor input.
- [x] Add frontend take controls, review notes, seed actions, paginated storyboard filters and selected-take Editor handoff using existing components.
- [x] Verify backend contracts, TypeScript, lint, build and desktop/mobile browser interactions without generating GPU jobs.

**Review focus:** Legacy jobs missing from the queue; edited prompts and old approved takes; selecting incomplete/failed takes; stale plan revisions; new generation preserving the previously selected take.

## Verification

- Full backend suite: 178 tests passed. Includes public API contracts, terminal worker notification without browser polling, seed bounds, unchanged legacy migration, take ownership and active writer conflicts.
- TypeScript, focused ESLint and final Next.js production build passed.
- Playwright exercised take switching, primary selection, review notes, changes requested, approval and a real Editor draft creation from selected approved media using an isolated backend fixture. No GPU generation. Fresh UI checks had no runtime errors; desktop 1600px and mobile 390px had no horizontal overflow.
- Independent focused review findings were fixed and rechecked. No remaining important findings.
- Existing unrelated workspace changes were preserved. Test servers stopped; own temporary history rows removed. QA files remain under ignored .playwright-cli/.
- Next.js feedback pass: no qualifying framework issue retained; the external lockfile warning was expected configuration behavior.
