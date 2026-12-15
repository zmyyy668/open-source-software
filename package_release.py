"""Package only committed files plus a freshly rebuilt SQLite demo."""
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from analyze import ROOT
from storage import save_batch


def package():
    rev = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    output = ROOT/'output'
    output.mkdir(exist_ok=True)
    bundle = output/f'RepoLens-{rev[:10]}.zip'
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        work = Path(tmp)
        archive = work/'source.zip'
        subprocess.run(['git', 'archive', '--format=zip', '--prefix=RepoLens/',
                        '-o', archive, rev], cwd=ROOT, check=True)
        with zipfile.ZipFile(archive) as src:
            src.extractall(work)
        project = work/'RepoLens'
        for args in (['-m', 'unittest'], ['manage.py', 'check']):
            subprocess.run([sys.executable, *args], cwd=project, check=True)
        samples = json.loads((project/'demo/data.json').read_text(encoding='utf8'))
        save_batch(samples, project/'demo')
        with zipfile.ZipFile(archive, 'a', compression=zipfile.ZIP_DEFLATED) as src:
            src.write(project/'demo/qwerty.sqlite', 'RepoLens/demo/qwerty.sqlite')
            src.writestr('RepoLens/REVISION.txt', rev+'\n')
        with zipfile.ZipFile(archive) as src:
            bad = src.testzip()
            if bad:
                raise ValueError(bad)
        archive.replace(bundle)
    digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
    bundle.with_suffix('.zip.sha256').write_text(f'{digest}  {bundle.name}\n', encoding='ascii')
    print(bundle, digest)


if __name__ == '__main__':
    package()
