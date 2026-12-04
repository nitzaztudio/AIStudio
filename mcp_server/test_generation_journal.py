import tempfile
import unittest
from pathlib import Path
from generation_journal import stage,inspect,review
class JournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db=Path(self.tmp.name)/"test.sqlite3"
    def test_dedup(self):
        self.assertEqual(stage({"a":1},self.db),stage({"a":1},self.db))
    def test_persistence(self):
        d=stage({"a":1},self.db)
        self.assertEqual(inspect(d["id"],self.db)["payload"],{"a":1})
    def test_approve(self):
        d=stage({"a":1},self.db)
        self.assertEqual(review(d["id"],d["digest"],"APPROVED",self.db)["state"],"APPROVED")
    def test_wrong_digest(self):
        d=stage({"a":1},self.db)
        with self.assertRaises(ValueError):
            review(d["id"],"wrong","APPROVED",self.db)
    def test_repeat_review(self):
        d=stage({"a":1},self.db)
        review(d["id"],d["digest"],"REJECTED",self.db)
        with self.assertRaises(ValueError):
            review(d["id"],d["digest"],"APPROVED",self.db)
    def test_canonical_payload_deduplicates_key_order(self):
        self.assertEqual(stage({'b': 2, 'a': 1}, self.db), stage({'a': 1, 'b': 2}, self.db))
    def test_invalid_json_values_do_not_create_drafts(self):
        for payload in ({'x': float('nan')}, {'x': float('inf')}, ['not a payload']):
            with self.assertRaises(ValueError):
                stage(payload, self.db)
    def test_invalid_decision_does_not_consume_review(self):
        d = stage({'a': 1}, self.db)
        with self.assertRaises(ValueError):
            review(d['id'], d['digest'], 'SUBMITTED', self.db)
        self.assertEqual(inspect(d['id'], self.db)['state'], 'PENDING_REVIEW')
    def test_tampered_payload_cannot_be_approved(self):
        import sqlite3
        from contextlib import closing
        d = stage({'a': 1}, self.db)
        with closing(sqlite3.connect(self.db)) as con:
            with con:
                con.execute('UPDATE drafts SET payload=? WHERE id=?', ('{"a":2}', d['id']))
        with self.assertRaises(ValueError):
            review(d['id'], d['digest'], 'APPROVED', self.db)
    def test_mock_requires_approval_and_reuses_result_after_reopen(self):
        from generation_mock_submit import submit_mock
        d = stage({'a': 1}, self.db)
        with self.assertRaises(ValueError):
            submit_mock(d['id'], d['digest'], self.db)
        review(d['id'], d['digest'], 'APPROVED', self.db)
        first = submit_mock(d['id'], d['digest'], self.db)
        second = submit_mock(d['id'], d['digest'], self.db)
        self.assertFalse(first['submitted'])
        self.assertFalse(first['reused'])
        self.assertTrue(second['reused'])
        self.assertEqual(first['job_id'], second['job_id'])
        with self.assertRaises(ValueError):
            submit_mock(d['id'], 'wrong', self.db)
    def test_concurrent_mock_submission_is_idempotent(self):
        from concurrent.futures import ThreadPoolExecutor
        from generation_mock_submit import submit_mock
        d = stage({'a': 1}, self.db)
        review(d['id'], d['digest'], 'APPROVED', self.db)
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: submit_mock(d['id'], d['digest'], self.db), range(8)))
        self.assertEqual(len({r['job_id'] for r in results}), 1)
        self.assertEqual(sum(not r['reused'] for r in results), 1)
if __name__=="__main__":
    unittest.main()
