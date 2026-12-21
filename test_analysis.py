import unittest
import tempfile
import subprocess
from pathlib import Path
from analyze import analyze, functions


class Tests(unittest.TestCase):
    def test_scope(self):
        self.assertEqual(functions('def f():\n def g():\n  if x and y: pass'), [('f',1,1),('g',2,3)])

    def test_async(self):
        self.assertEqual(functions('async def f(): return a if b else c')[0][-1], 2)

    def test_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                subprocess.run(['git','-C',tmp,'-c','user.name=Test','-c','user.email=test@example.org','-c','commit.gpgsign=false',*args],check=True)
            git('init','-q')
            for i in range(3):
                (root/'x.py').write_text(f'def f(): return {i}\n')
                git('add','x.py')
                git('commit','-qm','fixture')
            self.assertEqual(analyze(tmp,'.',1,root/'out'), [('x.py',1,1,1,1)])
            self.assertEqual(analyze(tmp,'.',20,root/'out'), [('x.py',2,1,1,2)])
