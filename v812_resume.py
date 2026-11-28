"""Upgrade and resume existing pending sources without requeueing completed rows."""
import json
from datetime import datetime, timezone
from v812_evidence import new_blockers


def repair_candidates(db,policy,evaluate):
    """Audit selected cached details only; never fetch or archive unrelated matches."""
    out=[]
    for url,n,p in db.execute("""SELECT r.url,s.body,d.body FROM v8_results r JOIN source s ON s.url=r.url
        JOIN details d ON d.pid=r.pid JOIN v88_result_policy v ON v.url=r.url
        WHERE r.status='MATCHED' AND v.policy<>? ORDER BY s.rowid""",(policy,)):
        decision=evaluate(db,json.loads(n),json.loads(p),'detail')
        if decision.get('label')!='MATCHED' and new_blockers(decision):out.append(url)
    return out


def prepare_resume(db,old,new,repair_urls=()):
    if not old:raise ValueError('Resume requires an existing V8 catalog')
    key='v89_recent_scope:'+new
    now=datetime.now(timezone.utc).isoformat(timespec='seconds')
    with db:
        pending=[r[0] for r in db.execute('SELECT url FROM source WHERE url NOT IN (SELECT url FROM v8_results) ORDER BY rowid')]
        if db.execute('SELECT 1 FROM v88_rematch_queue q JOIN v8_results r ON r.url=q.url LIMIT 1').fetchone():
            raise ValueError('Inconsistent queue: completed source is still queued')
        db.execute('INSERT OR IGNORE INTO v88_result_policy SELECT url,? FROM v8_results',(old,))
        repair=[]
        for url in dict.fromkeys(repair_urls):
            row=db.execute('SELECT r.status,p.policy FROM v8_results r JOIN v88_result_policy p ON p.url=r.url WHERE r.url=?',(url,)).fetchone()
            if row and row[0]=='MATCHED' and row[1]!=new:repair.append((url,row[1]))
        affected=list(dict.fromkeys(pending+[u for u,_ in repair]))
        for url in affected:
            if not db.execute("SELECT 1 FROM pilot_searches WHERE url=? AND method='title'",(url,)).fetchone():
                raise ValueError('Missing stored title search for '+url+'; no new search in resume mode')
        saved=db.execute('SELECT v FROM config WHERE k=?',(key,)).fetchone()
        scope=json.loads(saved[0]) if saved else {'kind':'pending','urls':[]}
        if scope.get('kind')!='pending':raise ValueError('Different rematch scope already fixed for this policy')
        def archive(url,version,result):
            decisions=[list(r) for r in db.execute('SELECT * FROM v8_decisions WHERE url=?',(url,))]
            alternatives=[list(r) for r in db.execute('SELECT * FROM v81_alternatives WHERE url=?',(url,))]
            if result or decisions or alternatives:
                db.execute('INSERT OR IGNORE INTO v88_history VALUES(?,?,?,?,?,?)',(url,version,now,json.dumps(list(result),ensure_ascii=False) if result else None,json.dumps(decisions,ensure_ascii=False),json.dumps(alternatives,ensure_ascii=False)))
            for table in ('v8_results','v8_decisions','v81_alternatives','pilot_done','search_done','v88_result_policy'):
                db.execute(f'DELETE FROM {table} WHERE url=?',(url,))
        for url in pending:
            if old!=new:archive(url,old,None)
            else:
                # Preserve valid partial decisions on a same-version restart.
                for table in ('pilot_done','search_done','v88_result_policy'):
                    db.execute(f'DELETE FROM {table} WHERE url=?',(url,))
        for url,version in repair:
            archive(url,version,db.execute('SELECT * FROM v8_results WHERE url=?',(url,)).fetchone())
        db.executemany('INSERT OR IGNORE INTO v88_rematch_queue VALUES(?)',[(u,) for u in affected])
        scope['urls']=list(dict.fromkeys(scope['urls']+affected));scope['count']=len(scope['urls'])
        db.execute('INSERT OR REPLACE INTO config VALUES(?,?)',(key,json.dumps(scope,ensure_ascii=False)))
        db.execute("INSERT OR REPLACE INTO config VALUES('v8_policy',?)",(new,))
    return len(pending),len(repair)
