# Thai speech generation

Approved direction: the user requested a dedicated speech menu, Thai as the primary language, and approved proceeding with Dots TTS through ComfyUI.

Add `/speech` to existing navigation. The page accepts Thai text, model, seed and MP3/FLAC format, submits an audio-only workflow, shows queue/running/error states, and retains audio history with playback and downloads. Use the existing design system and FastAPI/ComfyUI connection including remote credentials. Show actionable missing-node or connection errors.

## Approaches

- Dots TTS: chosen; Thai is included in the supported language set and a ComfyUI node is available. Install and verify on the current machine; no quality claim before a real generation.
- F5-TTS Thai: considered; its node documents an unstable status and Python 3.10–3.12, whereas the existing ComfyUI uses Python 3.13.
- H3 audio extraction: does not meet the request for dedicated speech generation.

Implementation decisions: persist separate speech job JSON records and audio in the existing outputs directory; retain ComfyUI prompt IDs and reconcile history in a backend worker, including after backend restart. Let ComfyUI serialize GPU execution with video jobs. Do not use its global interrupt for speech cancellation. Default Thai (`TH`), SOAR BF16, SDPA, compilation off. Expose seed as a reproducibility setting, not a named speaker. Voice cloning and long-form automatic chunking are outside this first version. Limit text to 1,000 characters and state the generation audio budget in the UI.

Verification: contract tests for workflow construction, validation, persistence, completed/failed/interrupted/missing outputs, unavailable ComfyUI, media delivery; TypeScript and focused lint; desktop/mobile browser flow; real Thai generation if installation succeeds.
