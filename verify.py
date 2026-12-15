"""Recount each demo path independently with git rev-list."""
import json
import subprocess
from analyze import ROOT


def verify():
    samples = json.loads((ROOT/'demo/data.json').read_text(encoding='utf8'))
    for d in samples:
        repo = ROOT.parent/('sample-'+d['project'].lower())
        span = d['base']+'..'+d['head']
        for f in d['files']:
            count = int(subprocess.check_output(['git','-C',repo,'rev-list','--first-parent',
                                                 '--count',span,'--',f['path']]))
            if count != f['edits']:
                raise ValueError((span,f['path'],count,f['edits']))
        print(d['project'], d['requested'],len(d['files']),'paths verified')


if __name__ == '__main__':
    verify()

