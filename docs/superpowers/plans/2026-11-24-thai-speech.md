# Thai Speech Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Generate Thai speech from a dedicated menu using local ComfyUI Dots TTS.

**Architecture:** FastAPI speech service builds audio-only workflows, persists jobs to outputs/speech, and reconciles ComfyUI history in a backend worker. React polls active jobs, plays and downloads finished audio. ComfyUI owns the shared GPU queue.

**Tech Stack:** Next.js, React, existing UI components, FastAPI, unittest, ComfyUI Dots TTS.

**Spec:** docs/superpowers/specs/2026-11-24-thai-speech-design.md

## Global Constraints

- Thai (`th`) by default; max 1,000 characters.
- Existing configuration and authentication; no new cloud service.
- Persist history and audio; global ComfyUI interruption is prohibited for this feature.
- Keep existing uncommitted package-lock.json changes.

## Review Focus

- Missing custom nodes or offline ComfyUI must produce actionable errors.
- Failed or interrupted execution and missing audio must not appear successful.
- A backend restart must preserve jobs and downloadable outputs.
- ComfyUI paths must not allow local traversal; downloads use generated IDs.
- Mobile layout and failed polling must remain usable without duplicate submissions.

### Task 1: Speech backend

Files: backend/app/services/speech_service.py, backend/app/routers/speech.py, backend/app/main.py, backend/tests/test_speech.py.

- [x] Write unittest contracts for workflow, validation, error reconciliation, persisted history and file access; run red.
- [x] Implement `SpeechService.status()`, `.create(...)`, `.list_jobs()`, `.get_audio(job_id)` using the configured ComfyUI client.
- [x] Register `/api/speech` routes and run tests green.

### Task 2: Speech menu

Files: lib/speech.ts, components/speech/speech-studio.tsx, app/(studio)/speech/page.tsx, components/layout/sidebar.tsx, components/layout/topbar.tsx.

- [x] Implement typed API, form, readiness/error states, active-job polling, playback/download and history.
- [x] Run TypeScript and focused lint; verify desktop/mobile and submission behavior in browser.

### Task 3: Installation and integration proof

Files: scripts/install-dots-tts.ps1, README.md.

- [x] Install node dependencies without upgrading the ComfyUI torch stack; document reproducible setup.
- [x] Restart ComfyUI only while idle; validate live object_info and generate a short Thai sample.
- [x] Review whole change, rerun affected checks, record verified outcome and any limitations.

## Execution ledger

- Worktree creation denied by sandbox (.git refs are read-only); proceeding in existing workspace per skill fallback.
- GPU: RTX 4070 Laptop, 8,187 MiB; Python 3.13, torch 2.14, transformers 5.17. BF16 and SDPA chosen; compile disabled.

- Review correction: background result collector persists audio when the user navigates away; history/file reads never perform ComfyUI requests.
- Shared-queue safeguard: video cancellation now includes prompt_id in /interrupt, supported by installed ComfyUI, to preserve unrelated speech execution.
- Worktree audit: the first delayed create ultimately succeeded; a duplicate attempt was denied. The unused clean worktree was removed using git worktree remove. Implementation remains in the original workspace.

## Verified results

- Backend unittest: 12 passed, including background collection, offline restart recovery, submission/worker race, prompt-scoped video cancellation, validation, and safe file lookup.
- TypeScript and focused ESLint: passed. Production build: passed with /speech included.
- Playwright: desktop1440 and mobile390 layouts; no horizontal overflow; submission, text reuse, playback, actual download verified. Browser plugin absent; used Playwright CLI.
- Installed Dots-TTS-ComfyUI and dependencies on the configured ComfyUI; downloaded SOAR BF16 plus common weights (~5.2 GB). Waited for the existing video job to reach DONE before restart, checked its history persisted, and saved a recovery snapshot in outputs.
- Live Thai sample generated from the production /speech page: MP3 and FLAC, both 4.64 seconds, 48 kHz mono. Collected while the browser was on the dashboard. Reopened page, played audio, and downloaded FLAC with no browser playback/download error.
- HTTP audio delivery: 200 attachment and 206 byte range. Backend restarted and both DONE jobs persisted. Production frontend3000, backend8000, ComfyUI8188 are running. Temporary test servers stopped.
- Original package-lock.json changes preserved. No commit or push performed.
- No pronunciation/voice-quality assessment was made; users should listen before production use.
