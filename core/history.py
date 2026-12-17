import json
import sqlite3
from datetime import datetime

from core.alerts import Alerts
from core.parser import diff, parse


class History:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS snapshots(
            id INTEGER PRIMARY KEY, created TEXT NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS packages(
            snapshot INTEGER, code TEXT, idx INTEGER, PRIMARY KEY(snapshot,idx));
        CREATE INDEX IF NOT EXISTS by_code ON packages(code,snapshot DESC);
        """)

        self.alerts = Alerts(self.db)

    def save(self, doc):
        items = parse(doc)
        stamp = datetime.now().astimezone().isoformat(timespec="seconds")
        with self.db:
            key = self.db.execute(
                "INSERT INTO snapshots(created,payload) VALUES(?,?)",
                (stamp, json.dumps(doc, ensure_ascii=False, allow_nan=False)),
            ).lastrowid
            self.db.executemany(
                "INSERT INTO packages VALUES(?,?,?)", [(key, p["code"], p["index"]) for p in items]
            )
            self.alerts.enqueue(key, items)
        return key, items

    def codes(self):
        return [
            r[0]
            for r in self.db.execute(
                "SELECT code FROM packages GROUP BY code ORDER BY max(snapshot) DESC, min(idx)"
            )
        ]

    def versions(self, code):
        return self.db.execute(
            """SELECT id,created,idx FROM snapshots JOIN packages ON id=snapshot
            WHERE code=? ORDER BY id DESC,idx""",
            (code,),
        ).fetchall()

    def view(self, code, pos=0):
        versions = self.versions(code)

        def read(row):
            payload = self.db.execute("SELECT payload FROM snapshots WHERE id=?", (row[0],)).fetchone()[
                0
            ]
            doc = json.loads(payload)
            return doc, parse(doc)[row[2]]

        doc, item = read(versions[pos])
        prior = next((v for v in versions[pos + 1 :] if v[0] != versions[pos][0]), None)
        prev, old = read(prior) if prior else (None, None)
        changes = diff(old, item)
        if not changes and doc != prev:
            changes.append("Cambios en la expedición")
        return doc, item, prev, changes
