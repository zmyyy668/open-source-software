import json
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from analyze import dashboard, experiment, archive, safe_cell
from metrics import ranks, definitions
from sources import source


class Pipeline(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git('init','-q','-b','main')
        self.commit('x.py', 'def f(): return 1\n')

    def git(self,*args):
        subprocess.run(['git','-C',self.root,'-c','user.name=Fixture',
                        '-c','user.email=fixture@example.org','-c','commit.gpgsign=false',
                        *args], check=True, capture_output=True)

    def commit(self, path, content):
        (self.root/path).write_text(content,encoding='utf8')
        self.git('add',path)
        self.git('commit','-qm','fixture')

    def run_window(self):
        return experiment(self.root,'.',[200],'fixture')[0]

    def test_merge_first_parent(self):
        self.git('switch','-c','feature')
        self.commit('x.py','def f(): return 2\n')
        self.commit('x.py','def f(): return 3\n')
        self.git('switch','main')
        self.commit('note.md','notes')
        self.git('merge','--no-ff','-m','merge','feature')
        d = self.run_window()
        self.assertEqual((d['transitions'],len(d['active']),d['files'][0]['edits']),(2,1,1))

    def test_short_history(self):
        d = self.run_window()
        self.assertEqual(d['transitions'],0)
        self.assertIsNone(d['rho'])
        self.assertEqual(d['active'],[])

    def test_skipped_syntax(self):
        self.commit('oops.py','def (')
        d = self.run_window()
        self.assertEqual(d['errors'][0]['path'],'oops.py')
        self.assertEqual(len(d['files']),1)

    def test_archive(self):
        self.commit('y.py','pass')
        for d in experiment(self.root,'.',[1,2],'fixture'):
            archive(d,self.root)
            archive(d,self.root)
        with closing(sqlite3.connect(self.root/'qwerty.sqlite')) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM runs').fetchone(),(2,))
            self.assertEqual(db.execute('SELECT sum(edits) FROM file_metrics').fetchone(),(2,))

    def test_dashboard_escape(self):
        d = self.run_window()
        d['project'] = '</script><div>'
        dashboard([d],self.root)
        self.assertNotIn(d['project'],(self.root/'index.html').read_text(encoding='utf8'))
        self.assertEqual(json.loads((self.root/'data.json').read_text(encoding='utf8'))[0]['project'],d['project'])
        self.assertEqual(safe_cell('=2+3'),"'=2+3")

    def test_reject_other_url(self):
        with self.assertRaises(ValueError), source('https://example.org/a/b',1):
            pass

    def test_names_and_ties(self):
        self.assertEqual(ranks([3,4,1,3]),[2.5,4,1,2.5])
        items = definitions('class A:\n def run(self): pass\nclass B:\n def run(self): pass')
        self.assertEqual([x['qualified'] for x in items],['A.run','B.run'])

    def test_pairs(self):
        self.commit('y.py','pass')
        (self.root/'y.py').write_text('x=1')
        self.git('add','y.py')
        self.commit('x.py','pass')
        self.assertEqual(self.run_window()['pairs'][0]['cosine'],0.707)

