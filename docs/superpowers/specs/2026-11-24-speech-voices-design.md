# Voice library and Thai voice cloning

The user approved adding reference-voice selection to the existing speech menu. Provide named reusable voice profiles tagged male/female/other, each with a clean 3–15s uploaded sample and its exact transcript. No bundled speakers are available: the UI must explain how to add male/female samples rather than imply gender is controlled by seed.

Keep default unconditioned speech. Selecting a profile switches to DotsTTSVoiceClone with LoadAudio and reference_text. Persist profiles separately under outputs/speech/voices. Normalize uploads to 24kHz mono WAV; validate actual decoded length, format and max20MiB. Re-upload the stored sample to the configured ComfyUI at generation time so profile data survives remote restarts/connection changes. Preserve chosen voice name/id on jobs and restore selection when reusing a job. Profile preview and deletion are included; deleting a profile must not remove completed speech or in-flight ComfyUI inputs.

Use existing FastAPI, FFmpeg detection, ComfyUI credentials, and UI components. Tests cover media validation, durable profiles, safe access/deletion, remote upload, cloning graph, missing clone nodes, unknown profiles, and the default workflow. Verify desktop/mobile UI, build, and a real clone when the GPU queue becomes available. Do not interrupt active video jobs.
