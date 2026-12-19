"""Local audit trail and Prometheus text exposition."""
import json
import sqlite3
import time
from contextlib import closing


class Journal:
    def __init__(self, path, keep_events=None):
        if keep_events is not None and (type(keep_events) is not int or keep_events < 1):
            raise ValueError('keep_events must be a positive integer')
        self.keep_events = keep_events
        self.path = path
        with closing(sqlite3.connect(path)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY, timestamp REAL NOT NULL,
                mode TEXT NOT NULL, event TEXT NOT NULL, incident TEXT
            )""")

            db.execute('CREATE INDEX IF NOT EXISTS events_by_mode ON events(mode,id)')

    def write(self, mode, event, incident):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('INSERT INTO events(timestamp,mode,event,incident) VALUES(?,?,?,?)',
                       (time.time(), mode, event, json.dumps(incident)))

            if self.keep_events is not None:
                db.execute("""DELETE FROM events WHERE mode=? AND id < (
                    SELECT id FROM events WHERE mode=? ORDER BY id DESC LIMIT 1 OFFSET ?
                )""", (mode, mode, self.keep_events - 1))

    def export(self, mode):
        # Page backwards without holding a read lock while the client downloads.
        before = 2**63 - 1
        while True:
            with closing(sqlite3.connect(self.path)) as db:
                rows = db.execute("""SELECT id,timestamp,event,incident FROM events
                    WHERE mode=? AND id<? ORDER BY id DESC LIMIT 100""",
                    (mode, before)).fetchall()
            if not rows:
                return
            for before, timestamp, event, data in rows:
                yield json.dumps(dict(id=before, mode=mode, timestamp=timestamp,
                                      event=event, incident=json.loads(data))) + '\n'

    def latest(self, mode):
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute(
                'SELECT timestamp,event,incident FROM events WHERE mode=? ORDER BY id DESC LIMIT 100',
                (mode,))
            return [dict(timestamp=t, event=e, incident=json.loads(data)) for t,e,data in rows]


def metrics(rows):
    lines = []
    fields = {
        'healthy': lambda r: int(r['status'] == 'Healthy'),
        'primary': lambda r: int(r['role'] == 'Primary') if 'role' in r else None,
        'drift': lambda r: int(r['status'] == 'Drift') if 'role' in r and r['status'] in ('Healthy','Drift') else None,
        'ping_seconds': lambda r: r['ms'] / 1000 if r['ms'] is not None else None,
        'keys': lambda r: r['stats'][2] if r['stats'] else None,
        'hits_total': lambda r: r['stats'][0] if r['stats'] else None,
        'misses_total': lambda r: r['stats'][1] if r['stats'] else None,
    }
    for name, read in fields.items():
        kind = 'counter' if name.endswith('_total') else 'gauge'
        lines.append(f'# TYPE sentinel_{name} {kind}')
        for row in rows:
            value = read(row)
            if value is not None:
                lines.append(f'sentinel_{name}{{node="{row["name"]}"}} {value}')
    return '\n'.join(lines) + '\n'
