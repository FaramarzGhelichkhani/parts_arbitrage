"""Durable catalog adoption, versioned decisions and resumable rematch queue."""
import json, sqlite3, os, uuid
from pathlib import Path
from datetime import datetime, timezone
from v89_scope import recent_scope
from v811_scope import affected_scope


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def setup(db):
    db.executescript('''
    CREATE TABLE IF NOT EXISTS v88_result_policy(url TEXT PRIMARY KEY, policy TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS v88_rematch_queue(url TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS v88_history(url TEXT NOT NULL, policy TEXT NOT NULL, archived_at TEXT NOT NULL,
        result TEXT, decisions TEXT NOT NULL, alternatives TEXT NOT NULL, PRIMARY KEY(url,policy));
    ''')


def adopt_database(source, target):
    """Copy using SQLite's online backup API (includes committed WAL data)."""
    source,target=Path(source).resolve(),Path(target).resolve()
    if source==target:raise ValueError('Adoption source and catalog must differ')
    if target.exists():
        with sqlite3.connect(target.as_uri()+'?mode=ro',uri=True) as db:
            row=db.execute("SELECT v FROM config WHERE k='v88_adopted_from'").fetchone()
        if not row or row[0]!=str(source):raise ValueError('Catalog already exists with different origin')
        return False
    if not source.is_file():raise FileNotFoundError(source)
    tmp=target.with_name(target.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        src=sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)
        dst=sqlite3.connect(tmp)
        try:
            if not src.execute("SELECT 1 FROM config WHERE k='v8_policy'").fetchone():raise ValueError('Not a V8 catalog')
            src.backup(dst)
            with dst:
                dst.execute("INSERT OR REPLACE INTO config VALUES('v88_adopted_from',?)",(str(source),))
            if dst.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('Copied catalog failed integrity check')
        finally:src.close();dst.close()
        if target.exists():raise FileExistsError(target)
        os.replace(tmp,target)
        return True
    finally:
        if tmp.exists():tmp.unlink()


def backup_database(db,path):
    path=Path(path)
    dst=path.with_name(path.name+'.pre-upgrade-'+uuid.uuid4().hex[:12]+'.sqlite')
    copy=sqlite3.connect(dst)
    try:db.backup(copy)
    finally:copy.close()
    return dst


def policy_for(db,url):
    row=db.execute('SELECT policy FROM v88_result_policy WHERE url=?',(url,)).fetchone()
    return row[0] if row else None


def prepare(db,old_policy,new_policy,mode=None,recent_count=None,affected=False):
    """Archive stale rows atomically. Completed current-version rows are never requeued.

    mode is unmatched/all; a version change requires an explicit mode.
    Raw searches, source snapshots, requests and DK details remain untouched.
    """
    if (recent_count is not None or affected) and mode!='all':raise ValueError('Scoped rematch requires all-result mode')
    if affected and recent_count is not None:raise ValueError('Choose a single rematch scope')
    if old_policy and old_policy!=new_policy and mode not in ('unmatched','all'):
        raise ValueError('Policy changed: use --rematch-unmatched or --rematch-all')
    if mode not in (None,'unmatched','all'):raise ValueError('Unknown rematch mode')
    def archive(url,policy):
        result=db.execute('SELECT * FROM v8_results WHERE url=?',(url,)).fetchone()
        decisions=[list(r) for r in db.execute('SELECT * FROM v8_decisions WHERE url=?',(url,))]
        alternatives=[list(r) for r in db.execute('SELECT * FROM v81_alternatives WHERE url=?',(url,))]
        db.execute('INSERT OR IGNORE INTO v88_history VALUES(?,?,?,?,?,?)',(url,policy,now(),json.dumps(list(result),ensure_ascii=False) if result else None,json.dumps(decisions,ensure_ascii=False),json.dumps(alternatives,ensure_ascii=False)))
        for table in ('v8_results','v8_decisions','v81_alternatives','pilot_done','search_done','v88_result_policy'):
            db.execute(f'DELETE FROM {table} WHERE url=?',(url,))
        if db.execute("SELECT 1 FROM pilot_searches WHERE url=? AND method='title'",(url,)).fetchone():
            db.execute('INSERT OR IGNORE INTO v88_rematch_queue VALUES(?)',(url,))
    with db:
        if old_policy:
            db.execute('INSERT OR IGNORE INTO v88_result_policy SELECT url,? FROM v8_results',(old_policy,))
        scope=affected_scope(db,new_policy) if affected else recent_scope(db,new_policy,recent_count) if recent_count is not None else None
        if old_policy and old_policy!=new_policy:
            # Discard partial decisions from older policy (not completed outcomes).
            partial=[r[0] for r in db.execute('SELECT DISTINCT url FROM v8_decisions WHERE url NOT IN (SELECT url FROM v8_results)')]
            for url in partial:
                if scope is None or url in scope:archive(url,old_policy)
        rows=[]
        if mode:
            rows=list(db.execute("SELECT r.url,p.policy FROM v8_results r JOIN v88_result_policy p ON p.url=r.url WHERE p.policy<>? AND (?='all' OR r.status<>'MATCHED') ORDER BY r.rowid",(new_policy,mode)))
            if scope is not None:rows=[row for row in rows if row[0] in scope]
            for url,policy in rows:
                if not db.execute("SELECT 1 FROM pilot_searches WHERE url=? AND method='title'",(url,)).fetchone():raise ValueError('Missing stored title search for '+url)
                archive(url,policy)
        db.execute("INSERT OR REPLACE INTO config VALUES('v8_policy',?)",(new_policy,))
    return len(rows)


def complete(db,url,policy):
    # Caller commits this atomically with the new result.
    db.execute('INSERT OR REPLACE INTO v88_result_policy VALUES(?,?)',(url,policy))
    db.execute('DELETE FROM v88_rematch_queue WHERE url=?',(url,))
