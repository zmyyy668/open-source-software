import json
import tempfile
import unittest
from pathlib import Path

from analyze import ROOT
from manage import restore, validate
from storage import list_runs, load_run, save_batch


class ArchiveIntegration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.root/'qwerty.sqlite'
        self.samples = json.loads((ROOT/'demo/data.json').read_text(encoding='utf8'))

    def test_rollback_preserves_previous_batch(self):
        first, second = self.samples[:2]
        save_batch([first], self.root)
        with self.assertRaises(ValueError):
            save_batch([dict(first, rho=0), dict(second, rho=float('nan'))], self.root)
        self.assertEqual(len(list_runs(self.db)), 1)
        self.assertEqual(load_run(self.db, 1), first)

    def test_update_preserves_id(self):
        save_batch(self.samples, self.root)
        rows = list_runs(self.db)
        save_batch(list(reversed(self.samples)), self.root)
        self.assertEqual(list_runs(self.db), rows)
        self.assertEqual(len(rows), 6)

    def test_restore_outputs(self):
        save_batch(self.samples, self.root)
        target = self.root/'恢复结果'
        restore(self.db, 1, target)
        self.assertEqual(json.loads((target/'data.json').read_text(encoding='utf8')), self.samples[:1])
        self.assertIn('make_response', (target/'index.html').read_text(encoding='utf8'))
        self.assertEqual(len(list(target.glob('*.csv'))), 7)

    def test_restore_never_overwrites(self):
        save_batch(self.samples, self.root)
        with self.assertRaises(FileExistsError):
            restore(self.db, 1, self.root)
        with self.assertRaises(ValueError):
            restore(self.db, 999, self.root/'missing')
        self.assertFalse((self.root/'missing').exists())

    def test_read_does_not_create_db(self):
        with self.assertRaises(FileNotFoundError):
            list_runs(self.db)
        self.assertFalse(self.db.exists())

    def test_bad_score(self):
        self.samples[0]['files'][0]['score'] += 1
        with self.assertRaisesRegex(ValueError, 'app.py'):
            validate(self.samples)

    def test_bad_month(self):
        self.samples[0]['months'][0][1] += 1
        with self.assertRaisesRegex(ValueError, 'months'):
            validate(self.samples)

    def test_duplicate_sample(self):
        self.samples[0] = self.samples[1]
        with self.assertRaises(ValueError):
            validate(self.samples)
