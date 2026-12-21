"""SQLite storage for RepoLens batches. The old runs schema stays readable."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

KEYS = ('project', 'head', 'prefix', 'requested', 'base')


def save_batch(samples, root):
    root.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(root / 'qwerty.sqlite')) as db, db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('''CREATE TABLE IF NOT EXISTS runs(
                   project TEXT, head TEXT, prefix TEXT, requested INTEGER, base TEXT, payload TEXT,
                   PRIMARY KEY(project,head,prefix,requested,base))''')
        db.execute('''CREATE VIEW IF NOT EXISTS file_metrics AS
                   SELECT project,head,prefix,requested,base,
                   json_extract(value,'$.path') AS path, json_extract(value,'$.score') AS score,
                   json_extract(value,'$.edits') AS edits, json_extract(value,'$.peak') AS peak
                   FROM runs,json_each(payload,'$.files')''')
        for sample in samples:
            key = tuple(sample[k] for k in KEYS)
            payload = json.dumps(sample, ensure_ascii=False, allow_nan=False)
            db.execute('''INSERT INTO runs VALUES(?,?,?,?,?,?)
                        ON CONFLICT(project,head,prefix,requested,base)
                        DO UPDATE SET payload=excluded.payload''', (*key, payload))


def read_only(path):
    uri = Path(path).resolve(strict=True).as_uri() + '?mode=ro'
    return closing(sqlite3.connect(uri, uri=True))


def list_runs(path):
    with read_only(path) as db:
        return db.execute('''SELECT rowid,project,head,prefix,requested,base,
                          json_extract(payload,'$.transitions') FROM runs ORDER BY rowid''').fetchall()


def load_run(path, run_id):
    with read_only(path) as db:
        row = db.execute('SELECT project,head,prefix,requested,base,payload FROM runs WHERE rowid=?',
                         (run_id,)).fetchone()
    if row is None:
        raise ValueError(f'找不到批次 {run_id}')
    sample = json.loads(row[-1])
    if tuple(sample[k] for k in KEYS) != row[:-1]:
        raise ValueError(f'批次 {run_id} 的索引与数据不一致')
    return sample
