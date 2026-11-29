# Long-form story planner implementation plan

**Goal:** Turn a premise and configurable length (1–720 minutes) into a durable, editable story bible, chapters, scenes and shot prompts. Video production requires explicit review and an individual shot production click.

**Architecture:** New `/story` route and `/api/story` API. File-backed plans and text-writing jobs under outputs/story; one resumable worker. Existing ComfyUI Gemma TextGenerateV2 handles text-only requests; existing generation API handles individually requested video shots. Preserve existing shortfilm/editor behavior. Implement native integration with focused parallel backend/frontend work using the contract below.

**Design:** Use the existing app theme and components. Brief and saved-plan controls at top, story/synopsis memory editors, chapter/scene navigation, one selected-shot editor with explicit review checkbox and production button, writing progress/cancel, and selected-shot video status. Avoid rendering thousands of shot editors simultaneously. Text planning never queues video.

## Contract
Story input: title, premise, genre, target_minutes (1..720), shot_seconds (3..15), style, project_id (nullable), characters [{id,outfit}], resolution (default `0.5 MP`), aspect_ratio (default `16:9 (Widescreen)`), synopsis, bible (text), chapters[]. Saved plan adds id/revision/created_at/updated_at.
Chapter: id,title,summary,duration_seconds,scenes[]. Scene: id,title,summary,location,time_of_day,continuity_in,continuity_out,duration_seconds,shots[]. Shot: id,title,action,camera,prompt,negative_prompt,dialogue[{speaker,text}],duration_seconds,characters[{id,outfit}],continuity_in,continuity_out,approved(false),review_token(nullable UUID hex),job_id(nullable),produced_fingerprint(nullable).
IDs are UUID hex. Editing production-affecting content resets approval; explicitly reviewing creates a fresh review_token. Server preserves production metadata, detects stale approval tokens and stale revisions. Character references belong to the selected project.

## API
- GET/POST `/api/story/`: list summaries / create plan.
- GET/PUT `/api/story/{id}`: get/save with optimistic revision.
- POST `/api/story/{id}/write`: {kind:outline|chapter|shots|all,chapter_id?,scene_id?,revision,replace:false}; returns durable StoryJob.
- GET `/api/story/{id}/jobs`; POST `/api/story/jobs/{id}/cancel`.
- POST `/api/story/{id}/shots/{shot_id}/produce`: {revision}; returns {plan,job}.
Job: id,plan_id,kind,status(queued|running|completed|failed|cancelled|interrupted),stage,error(nullable),cancel_requested,created_at,updated_at,chapter_id?,scene_id?.
Save is blocked while a writing job is active. Cancellation stops after the current text batch, preserving written progress. Restart marks running jobs interrupted; `all` skips completed sections and resumes remaining work. Reject destructive regeneration unless replace=true. No automatic video generation.

## Generation structure
Initial outline has min(48,ceil(minutes/10)) chapters with exact deterministic time budgets; LLM returns title,synopsis,bible,chapters[{title,summary}]. Chapter writing makes ceil(chapter seconds/120) scenes (max30) with deterministic budgets; returns scenes[{title,summary,location,time_of_day,continuity_in,continuity_out}]. Shot writing appends up to12 shot descriptions; deterministic scene budget/shot_seconds determines durations and total count. LLM shot JSON: shots[{title,action,camera,prompt,negative_prompt,dialogue:[{speaker,text}],character_ids:[],continuity_in,continuity_out}]. All counts validated, not silently truncated. Instructions include compact global story/character memory, chapter/scene context and prior shot continuity. Selected character IDs must come from plan cast.

## Ownership / tasks
- [x] Backend worker: story_models.py, story_service.py, routers/story.py, story tests. Constructor StoryService(root, generator=None, producer=None, job_lookup=None, cast_lookup=None); generator(instruction)->dict injected from story_text.generate_json. API default binds generator, existing generations.create_generation, queue lookup and character store. Do not modify main.py (primary integrates).
- [x] Frontend: lib/story.ts contract, components/story/*, app/(studio)/story/page.tsx. Own recovery, job polling, forms, hierarchical shot review, API calls, selected-shot status and backup JSON download. Do not modify navigation/shortfilm (primary integrates).
- [x] Primary: text-only workflow extension, story_text.py strict JSON runner, main lifecycle/router, navigation and shortfilm entry link, integration/provider validation, full verification/docs.

## Proof
Test long budgets and chunk limits; JSON validation; durable revision/cancellation/restart; no video calls from planning; approval invalidation, idempotent explicit production and metadata preservation. Check TypeScript/lint and browser stages/reload/edits/review gate with an isolated backend. Attempt real local ComfyUI text-only inference without triggering video or disturbing unrelated GPU tasks. Report provider availability accurately.

