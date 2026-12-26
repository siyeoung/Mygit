import json
import os
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager
from .rules import evaluate
from .fixtures import sample

DB_PATH=Path(os.environ.get("SECGUARD_DB",str(Path(__file__).resolve().parents[1]/"data"/"secguard.db")))
def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    db=sqlite3.connect(DB_PATH,timeout=5)
    db.row_factory=sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:yield db
    finally:db.close()
def scan_insert(db,asset_id,source,evidence):
    report=evaluate(evidence)
    cur=db.execute("INSERT INTO scans(asset_id,source,created_at,score,coverage) VALUES(?,?,?,?,?)",
                   (asset_id,source,now(),report["score"],report["coverage"]))
    sid=cur.lastrowid
    db.executemany("INSERT INTO findings(scan_id,rule_id,status,severity,payload,state) VALUES(?,?,?,?,?,?)",
                   [(sid,f["id"],f["status"],f["severity"],json.dumps(f,ensure_ascii=False),"open" if f["status"]=="fail" else None) for f in report["findings"]])
    return sid
def init():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS assets(id INTEGER PRIMARY KEY, name TEXT NOT NULL, address TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('demo','linux')), created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS scans(id INTEGER PRIMARY KEY AUTOINCREMENT, asset_id INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE, source TEXT NOT NULL, created_at TEXT NOT NULL, score INTEGER, coverage INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS findings(scan_id INTEGER NOT NULL REFERENCES scans(id) ON DELETE CASCADE, rule_id TEXT NOT NULL, status TEXT NOT NULL, severity TEXT NOT NULL, payload TEXT NOT NULL, state TEXT, PRIMARY KEY(scan_id,rule_id));
        CREATE INDEX IF NOT EXISTS idx_scans_asset ON scans(asset_id,id DESC);
        """)
        if not db.execute("SELECT 1 FROM settings WHERE key='seeded'").fetchone():
            for name,address,scen in [("WEB-01","LAB / Web server","vulnerable"),("DB-01","LAB / Database server","hardened")]:
                asset_id=db.execute("INSERT INTO assets(name,address,kind,created_at) VALUES(?,?,?,?)",(name,address,"demo",now())).lastrowid
                scan_insert(db,asset_id,"demo:"+scen,sample(scen))
            db.execute("INSERT INTO settings VALUES('seeded','1')")
    os.chmod(DB_PATH,0o600)

def get_assets(db):
    return [dict(r) for r in db.execute("""
    SELECT a.*, s.id AS scan_id, s.score, s.coverage, s.created_at AS scanned_at, s.source,
    (SELECT COUNT(*) FROM findings f WHERE f.scan_id=s.id AND f.status='fail') AS failures
    FROM assets a LEFT JOIN scans s ON s.id=(SELECT MAX(id) FROM scans WHERE asset_id=a.id) ORDER BY a.id
    """)]
def get_scans(db):
    return [dict(r) for r in db.execute("""
    SELECT s.*, a.name AS asset_name,a.kind,
    (SELECT COUNT(*) FROM findings f WHERE f.scan_id=s.id AND status='fail') AS failures
    FROM scans s JOIN assets a ON a.id=s.asset_id ORDER BY s.id DESC
    """)]
def get_detail(db,sid):
    row=db.execute("SELECT s.*, a.name AS asset_name,a.kind FROM scans s JOIN assets a ON a.id=s.asset_id WHERE s.id=?",(sid,)).fetchone()
    if not row:return None
    report=dict(row)
    report["findings"]=[dict(json.loads(r["payload"]),state=r["state"]) for r in db.execute("SELECT payload,state FROM findings WHERE scan_id=? ORDER BY rowid",(sid,))]
    return report
