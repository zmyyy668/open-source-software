"""Import public GitHub HTTPS repositories without a working checkout."""
import re
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def source(location, limit):
    if '://' not in location:
        path = Path(location).resolve()
        yield path, path.name
        return
    url = location.rstrip('/').removesuffix('.git')
    match = re.fullmatch(r'https://github\.com/([a-zA-Z0-9_-]+)/([a-zA-Z0-9_.-]+)', url)
    if not match or match[2] in ('.','..'):
        raise ValueError('请输入本地目录或 https://github.com/组织/仓库')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'sample'
        subprocess.run(['git','clone','--single-branch','--no-checkout','--no-tags',
                        '--depth',str(limit+1),'--',url+'.git',path],check=True)
        yield path, match[2]

