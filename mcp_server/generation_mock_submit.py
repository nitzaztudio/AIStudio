"""Offline-only submission adapter. Never sends work to H3 or ComfyUI."""
from generation_journal import mock_submit


def submit_mock(draft_id, digest, db=None):
    return mock_submit(draft_id, digest, db)
