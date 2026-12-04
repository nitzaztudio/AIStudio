# H3 Studio MCP Foundation

## Offline generation review prototype

`generation_review_server.py` exposes six local stdio tools: generation preview,
queue/status/ComfyUI reads, draft staging, and review-status reads. Staging stores
a validated payload in `generation_journal.sqlite3`; it does not generate video.
The database is local and ignored by Git. Repeated identical payloads reuse the
same draft and its existing review state.

Owner review is a local Python operation, deliberately absent from MCP tools:
inspect the stored payload with `generation_journal.inspect(draft_id)`, then call
`generation_journal.review(draft_id, digest, 'APPROVED')` or `'REJECTED'` using
the displayed digest. Review is one-time and rejects changed payloads/digests.
`generation_mock_submit.submit_mock(draft_id, digest)` requires approval and
records one reusable mock job atomically, including concurrent calls. Its result
always has `submitted=false`; there is no real submission adapter.

From this directory, using the installed environment:

```powershell
& ./.venv/Scripts/python.exe generation_review_server.py
& ./.venv/Scripts/python.exe -m unittest test_generation_journal
& ./.venv/Scripts/python.exe integration_generation_offline.py
```

The offline integration uses a temporary database and subprocesses without a
running H3 server. Full `unittest discover -s .` also includes `test_connection`:
start the frontend on port 3000 and backend on port 8000 for its two live GET
smoke checks. Preview/staging do not verify reference files, workflow nodes or
VRAM compatibility.

## Story import bridge (ChatGPT / Claude)

`story_import_server.py` provides shared-format preview/new-draft imports,
story/project/character reads, local stdio, and OAuth-protected Streamable HTTP.
It never approves shots or produces videos. Install `requirements.txt` first.
See [Thai setup and usage guide](../docs/STORY-AI-IMPORT.th.md).

```powershell
# Local stdio
& ./.venv/Scripts/python.exe story_import_server.py
# Remote mode requires H3_MCP_PUBLIC_URL (HTTPS origin) and
# H3_MCP_OWNER_SECRET (32–256 chars); only expose bridge port 8766.
& ./.venv/Scripts/python.exe story_import_server.py --http
```

## Original read-only prototype
Read-only prototype. Run on the Windows computer hosting H3 Studio.
From this directory:
```bat
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m unittest test_connection
.venv\Scripts\python.exe server.py
```
The last command starts a stdio MCP server, not an HTTP listener.
Do not register downstream until its execution host is verified.
No existing backend files are modified. No generation or mutation tools.
