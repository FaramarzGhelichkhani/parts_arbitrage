"""Freeze a recent import cohort across interrupted rematches."""
import json


def recent_scope(db,policy,count):
    if count<=0:raise ValueError('Recent rematch count must be positive')
    key='v89_recent_scope:'+policy
    saved=db.execute('SELECT v FROM config WHERE k=?',(key,)).fetchone()
    if saved:
        data=json.loads(saved[0])
        if data.get('kind')=='affected':raise ValueError('Affected rematch scope already fixed for this policy')
        if data['count']!=count:raise ValueError('Recent rematch scope already fixed for this policy; use the original count')
        urls=data['urls']
    else:
        urls=[r[0] for r in db.execute('SELECT url FROM source ORDER BY rowid DESC LIMIT ?',(count,))][::-1]
        if len(urls)!=count:raise ValueError('Recent rematch count exceeds catalog size')
    selected=set(urls)
    # Do not silently process or change unrelated partially completed products.
    pending={r[0] for r in db.execute('SELECT url FROM source WHERE url NOT IN (SELECT url FROM v8_results)')}
    queued={r[0] for r in db.execute('SELECT url FROM v88_rematch_queue')}
    if (pending|queued)-selected:raise ValueError('Finish unrelated pending products before a scoped rematch')
    known={r[0] for r in db.execute('SELECT url FROM source')}
    if not selected<=known:raise ValueError('Recent rematch scope contains missing sources')
    for url in urls:
        if not db.execute("SELECT 1 FROM pilot_searches WHERE url=? AND method='title'",(url,)).fetchone():
            raise ValueError('Missing stored title search for '+url)
    if not saved:
        db.execute('INSERT INTO config VALUES(?,?)',(key,json.dumps({'count':count,'urls':urls},ensure_ascii=False)))
    return selected


def recent_changes(db,policy):
    """One audit row for every source in the frozen cohort (including pending)."""
    row=db.execute('SELECT v FROM config WHERE k=?',('v89_recent_scope:'+policy,)).fetchone()
    if not row:return
    for url in json.loads(row[0])['urls']:
        h=db.execute('SELECT policy,result FROM v88_history WHERE url=? AND result IS NOT NULL AND policy<>? ORDER BY archived_at DESC,rowid DESC LIMIT 1',(url,policy)).fetchone()
        previous=json.loads(h[1]) if h else [url,None,None,None,None]
        cur=db.execute('SELECT status,pid,reason FROM v8_results WHERE url=?',(url,)).fetchone()
        current=list(cur) if cur else ['PENDING',None,None]
        old_status,old_pid=previous[1:3];status,pid=current[:2]
        if status=='PENDING':change='PENDING'
        elif old_status!='MATCHED' and status=='MATCHED':change='NEW_MATCH'
        elif old_status=='MATCHED' and status!='MATCHED':change='LOST_MATCH'
        elif old_status==status=='MATCHED' and old_pid!=pid:change='CHANGED_DKP'
        elif old_status!=status:change='STATUS_CHANGED'
        else:change='UNCHANGED'
        source=db.execute('SELECT body FROM source WHERE url=?',(url,)).fetchone()
        n=json.loads(source[0]) if source else {}
        yield [url,n.get('sku'),n.get('title'),h[0] if h else None,old_status,old_pid,status,pid,change,current[2]]
