# FL2VA Negative Prompt fix

Request: expose Negative Prompt for FL2VA. Root cause: Studio restricted field/payload to REF2VA; short-film drafts had no negative field; H3 builders ignored the existing queue negative_prompt value.

Added field/payload for normal and LowVRAM FL2VA, per-scene short-film field and backward-compatible draft persistence. Since templates use BasicGuider without a negative-conditioning input, compose exclusions as explicit avoidance instructions in effective_prompt at execution, keeping original prompt/negative fields intact for history and leaving sampler/CFG unchanged. Empty negatives preserve the original prompt exactly. UI explains this behavior.

Verification:39 backend tests passed, including interception of actual normal/GGUF FL2VA graphs before submission proving exclusion text reaches ComfyUI. Browser mocked submissions captured negative_prompt and first-frame filenames for both FL2VA variants; short-film reload preserved the value and mobile layout had no overflow. Production build passed. No full video was rendered for this fix. Existing running video was allowed to complete before production restart; completed history was preserved.

Next.js feedback pass: no qualifying framework candidates; one Playwright file-chooser interruption was a QA-tool interaction and was resolved using direct file-input upload.
