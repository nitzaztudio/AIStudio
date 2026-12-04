# Story reference images implementation plan

> Execute inline with superpowers:executing-plans; preserve the existing working tree changes.

**Goal:** Attach up to nine images per chapter or scene and produce shots using their effective references.
**Architecture:** Persist ComfyUI input names on chapter/scene records. A nonempty scene list overrides the chapter list. Reuse existing upload and character preparation; select REF2VA_LOW whenever effective references or cast exist. Include effective references in shot fingerprints.
**Tech stack:** Next.js client components, FastAPI, Pydantic, existing ComfyUI workflows.
**Approved design:** User confirmed chapter/scene uploads, previews/removal, scene override with chapter fallback, maximum nine including character images, and renewed shot review after image changes.

## Constraints and review focus
- Existing drafts default to empty image lists; preserve generation jobs and media.
- Reject invalid paths, non-image filenames and over-nine lists on the backend.
- Do not silently truncate references when combined with characters.
- Preserve references when saving; avoid applying uploads to a newly selected scene.
- Remote and local ComfyUI use the existing upload implementation and an image preview proxy.

## Tasks
- [x] Add regression tests for persistence, override/fallback, approval invalidation and workflow payloads.
- [x] Add validated reference_names to Chapter/Scene, effective reference resolution and production payload.
- [x] Add safe image preview endpoint reusing ComfyUI view; test invalid paths/types.
- [x] Add upload, preview and remove controls for chapters/scenes; use global busy state for async uploads.
- [x] Verify story tests, workflow tests, TypeScript, ESLint and rendered UI if available.

## Execution ledger
- Working in place: the existing uncommitted Story implementation is required for this change and absent from HEAD.
- Passed 27 Story tests, 10 character tests and 2 workflow tests, including nine connected reference images and the eight scene images plus one character image boundary.
- TypeScript and targeted ESLint passed. Playwright CLI used the existing cached installation; no Browser plugin runtime was available. Mocked API UI flow verified uploads, removal, fallback, saved filenames, invalidation, over-limit rejection and mobile layout without modifying real drafts or running GPU jobs.
- Independent code review reported no important findings. No qualifying Next.js feedback candidates retained (only expected development cache diagnostic).
