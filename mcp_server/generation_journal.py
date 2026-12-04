"""Local, durable review journal. This module never contacts a generation API."""
from contextlib import contextmanager
import hashlib
import hmac
import json
from pathlib import Path
import sqlite3
import uuid

DEFAULT_DB = Path(__file__).with_name('generation_journal.sqlite3')


def _canonical(payload):
    if not isinstance(payload, dict):
        raise ValueError('Payload must be a JSON object')
    try:
        value = json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
        if len(value.encode('utf-8')) > 2_000_000:
            raise ValueError('Payload exceeds 2 MB')
    except (TypeError, RecursionError, UnicodeError) as exc:
        raise ValueError('Invalid JSON payload') from exc
    return value


@contextmanager
def _transaction(db=None):
    con = sqlite3.connect(db if db is not None else DEFAULT_DB, timeout=15)
    con.row_factory = sqlite3.Row
    try:
        con.execute('''CREATE TABLE IF NOT EXISTS drafts (
            id TEXT PRIMARY KEY, digest TEXT NOT NULL UNIQUE, payload TEXT NOT NULL,
            state TEXT NOT NULL, job_id TEXT)''')
        con.execute('BEGIN IMMEDIATE')
        yield con
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()


def _read(con, draft_id, digest=None):
    row = con.execute('SELECT * FROM drafts WHERE id=?', (draft_id,)).fetchone()
    if row is None:
        raise ValueError('Unknown draft')
    payload = json.loads(row['payload'])
    actual = hashlib.sha256(_canonical(payload).encode('utf-8')).hexdigest()
    if not hmac.compare_digest(actual, row['digest']):
        raise ValueError('Journal payload integrity check failed')
    if digest is not None and (not isinstance(digest, str) or not hmac.compare_digest(digest, actual)):
        raise ValueError('Digest does not match the reviewed payload')
    return dict(id=row['id'], digest=actual, payload=payload, state=row['state'], job_id=row['job_id'])


def stage(payload, db=None):
    """Persist an immutable, deduplicated payload pending local owner review."""
    encoded = _canonical(payload)
    digest = hashlib.sha256(encoded.encode('utf-8')).hexdigest()
    with _transaction(db) as con:
        con.execute('INSERT OR IGNORE INTO drafts(id,digest,payload,state) VALUES(?,?,?,?)',
                    (uuid.uuid4().hex, digest, encoded, 'PENDING_REVIEW'))
        draft_id = con.execute('SELECT id FROM drafts WHERE digest=?', (digest,)).fetchone()['id']
        return _read(con, draft_id)


def inspect(draft_id, db=None):
    """Read a stored payload and verify its digest before displaying it."""
    with _transaction(db) as con:
        return _read(con, draft_id)


def review(draft_id, digest, decision, db=None):
    """Owner-side decision; never exposed as an MCP approval tool."""
    if decision not in ('APPROVED', 'REJECTED'):
        raise ValueError('Decision must be APPROVED or REJECTED')
    with _transaction(db) as con:
        draft = _read(con, draft_id, digest)
        if draft['state'] != 'PENDING_REVIEW':
            raise ValueError('Draft already reviewed')
        con.execute('UPDATE drafts SET state=? WHERE id=?', (decision, draft_id))
        return _read(con, draft_id)


def mock_submit(draft_id, digest, db=None):
    """Atomically record a mock job once; performs no network/GPU operation."""
    with _transaction(db) as con:
        draft = _read(con, draft_id, digest)
        if draft['state'] not in ('APPROVED', 'MOCK_SUBMITTED'):
            raise ValueError('Local owner approval is required')
        reused = draft['state'] == 'MOCK_SUBMITTED'
        job_id = draft['job_id'] if reused else 'mock_' + uuid.uuid4().hex
        con.execute('UPDATE drafts SET state=?,job_id=? WHERE id=?', ('MOCK_SUBMITTED', job_id, draft_id))
        return dict(submitted=False, mock=True, reused=reused, job_id=job_id, draft_id=draft_id)
