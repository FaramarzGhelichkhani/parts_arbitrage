"""Catalog matching entry point (V7); legacy V6 helpers remain for regression tests."""
import argparse, json, sqlite3, sys, re
import requests
from pathlib import Path
from dk_api import Client, parse_search, search_variant, detail, stamp, compact
from brand_filter import initialize, harvest, resolve_ids
import vehicle_filter as vf
from nob_source import read_source, VERSION

def dump(x): return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def connect(path):
    db=sqlite3.connect(path,timeout=30); db.row_factory=sqlite3.Row
    return db

def init(path):
    db=connect(path); db.execute('PRAGMA journal_mode=WAL'); db.execute('PRAGMA synchronous=FULL')
    db.executescript('''CREATE TABLE IF NOT EXISTS source(url TEXT PRIMARY KEY,body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS query_pages(url TEXT,q TEXT,page INTEGER,brand_id INTEGER NOT NULL,vehicle_id INTEGER NOT NULL,ids TEXT,total INTEGER,at TEXT,PRIMARY KEY(url,q,page,brand_id,vehicle_id));
    CREATE TABLE IF NOT EXISTS candidates(url TEXT,pid TEXT,search_json TEXT,vid TEXT,PRIMARY KEY(url,pid));
    CREATE TABLE IF NOT EXISTS search_done(url TEXT PRIMARY KEY,truncated INTEGER,notes TEXT);
    CREATE TABLE IF NOT EXISTS details(pid TEXT PRIMARY KEY,body TEXT,at TEXT);
    CREATE TABLE IF NOT EXISTS config(k TEXT PRIMARY KEY,v TEXT);
    CREATE TABLE IF NOT EXISTS errors(at TEXT,stage TEXT,item TEXT,error TEXT);'''); initialize(db); vf.initialize(db); return db

def get_queries(n):
    t=n['title']; brand=n.get('brand') or ''; short=re.split(r'\s+برند\s+',t)[0]; codes=[]
    for key in ('manufacturer_code','title_code'):
        for c in str(n.get(key) or '').split('|'):
            c=c.strip()
            if c and len(c)<=50 and compact(c) not in [compact(x) for x in codes]: codes.append(c)
    q=[t,short]+[f'{c} {brand}'.strip() for c in codes[:2]]
    return list(dict.fromkeys(x.strip() for x in q if x.strip()))

def seed(db,source,limit,pages,top=10,brand_mode="auto",vehicle_mode="auto",combined_top=5):
    cfg={'nob_db':str(Path(source).resolve()),'limit':limit,'pages':pages,'top_per_page':top,'query_version':VERSION,'brand_mode':brand_mode,'vehicle_mode':vehicle_mode,'combined_top':combined_top}
    old=db.execute("SELECT v FROM config WHERE k='snapshot'").fetchone()
    if old and json.loads(old[0])!=cfg:raise ValueError('Snapshot settings changed: use same options or new --db')
    existing={u:json.loads(body) for u,body in db.execute('SELECT url,body FROM source')}
    fresh=list(read_source(source)); new=[(u,n) for u,n in fresh if u not in existing]
    changed=sum(existing[u]!=n for u,n in fresh if u in existing)
    missing=len(set(existing)-{u for u,n in fresh})
    if changed or missing:print(f'WARNING: existing snapshot unchanged: {changed} changed, {missing} absent/unavailable; refresh with a separate run if needed.',file=sys.stderr)
    if limit:
        # Round-robin across actual part brands, then preserve source order within each brand.
        from collections import defaultdict,deque
        groups=defaultdict(deque)
        for u,n in new:groups[compact(n.get('brand'))].append((u,n))
        new=[]; remaining=max(0,limit-len(existing))
        while remaining and groups:
            for k in list(groups):
                if not remaining:break
                new.append(groups[k].popleft());remaining-=1
                if not groups[k]:del groups[k]
    if not new and not existing:raise ValueError('No confirmed available products with positive price in Nob database')
    with db:
        db.executemany('INSERT INTO source VALUES(?,?)',[(u,dump(n)) for u,n in new])
        db.execute("INSERT OR IGNORE INTO config VALUES('snapshot',?)",(dump(cfg),))
    print(f'NOB available={len(fresh)} imported_new={len(new)} total_snapshot={len(existing)+len(new)}',flush=True)

def collect(db,client,pages,top=10,brand_mode="auto",vehicle_mode="auto",combined_top=5):
    def run_query(url,q,brand_id,page_cap,notes,vehicle_id=0,cap=None):
        cap=top if cap is None else cap
        truncated=False; previous=set()
        for page in range(1,page_cap+1):
            saved=db.execute('SELECT * FROM query_pages WHERE url=? AND q=? AND page=? AND brand_id=? AND vehicle_id=?',(url,q,page,brand_id,vehicle_id)).fetchone()
            if saved: ids=json.loads(saved['ids']); total=saved['total']
            else:
                params={'q':q,'page':page}
                if brand_id:params['brands[0]']=brand_id
                if vehicle_id:params['attribute_1008[0]']=vehicle_id
                data,at=client.api('search/',params); ps,total=parse_search(data); ids=[str(p['id']) for p in ps]
                with db:
                    harvest(db,data); vf.harvest(db,data)
                    for p in (ps[:cap] if cap else ps):
                        vid=search_variant(p)
                        db.execute('INSERT OR IGNORE INTO candidates VALUES(?,?,?,?)',(url,str(p['id']),dump(p),str(vid) if vid else None))
                    db.execute('INSERT INTO query_pages VALUES(?,?,?,?,?,?,?,?)',(url,q,page,brand_id,vehicle_id,dump(ids),total,at))
            context=f'brand={brand_id} vehicle={vehicle_id} {q}'
            if cap and len(ids)>cap:
                truncated=True; notes.append(f'top {cap} of {len(ids)} on page {page}: '+context)
            fingerprint=tuple(sorted(ids))
            if ids and fingerprint in previous:
                truncated=True; notes.append('repeated page: '+context); break
            previous.add(fingerprint)
            if not ids:
                if total and page<=total: truncated=True; notes.append('empty page before total: '+context)
                break
            if total is not None and page>=total: break
            if page==page_cap: truncated=True; notes.append('page cap: '+context)
        return truncated
    for row in db.execute('SELECT * FROM source WHERE url NOT IN (SELECT url FROM search_done) ORDER BY rowid'):
        url=row['url']; n=json.loads(row['body']); truncated=False; notes=[]; qs=get_queries(n)
        # Always retain a broad organic probe, independent of Gemini.
        if qs:truncated=run_query(url,qs[0],0,1,notes) or truncated
        plan=db.execute('SELECT p.ids,b.reason FROM brand_ids_plan p JOIN brand_plan b ON b.url=p.url WHERE p.url=?',(url,)).fetchone()
        if plan: bids,reason=json.loads(plan[0]),plan[1]
        else:
            bids,reason=resolve_ids(db,n.get('filter_brand',n.get('brand'))) if brand_mode=='auto' else ([],'disabled')
            with db:
                db.execute('INSERT INTO brand_plan VALUES(?,?,?)',(url,bids[0] if len(bids)==1 else 0,reason))
                db.execute('INSERT INTO brand_ids_plan VALUES(?,?)',(url,dump(bids)))
        carplan=db.execute('SELECT vehicle_id,reason,evidence FROM vehicle_plan WHERE url=?',(url,)).fetchone()
        if carplan: cid,creason,evidence=carplan
        else:
            cid,creason,evidence=vf.resolve(db,n) if vehicle_mode=='auto' else (0,'disabled','')
            with db:db.execute('INSERT INTO vehicle_plan VALUES(?,?,?,?)',(url,cid,creason,evidence))
        notes.extend([f'brand resolution: {bids} {reason}',f'vehicle resolution: {cid} {creason} {evidence}'])
        if bids and cid and qs:
            # Separate single-brand requests: only that API syntax was captured and confirmed.
            for bid in bids:
                truncated=run_query(url,qs[0],bid,1,notes,cid,combined_top) or truncated
                truncated=run_query(url,qs[-1],bid,pages,notes) or truncated
        else:
            if cid and qs:truncated=run_query(url,qs[0],0,pages,notes,cid) or truncated
            for bid in bids or [0]:
                for q in ((qs[1:] or qs) if bid else qs):truncated=run_query(url,q,bid,pages,notes) or truncated
        with db: db.execute('INSERT INTO search_done VALUES(?,?,?)',(url,int(truncated),dump(notes)))
        print('SEARCH',n['title'],flush=True)

def collect_details(db,client):
    # One details request per selected DKP across all source products.
    rows=db.execute('SELECT pid,max(vid) AS vid FROM candidates WHERE pid NOT IN (SELECT pid FROM details) GROUP BY pid ORDER BY pid')
    for row in rows:
        pid=row['pid']; vid=row['vid']
        try:p,at=detail(client,int(pid),int(vid) if vid else None)
        except requests.HTTPError as e:
            if e.response is None or e.response.status_code not in (404,410):raise
            with db:db.execute('INSERT INTO errors VALUES(?,?,?,?)',(stamp(),'details',pid,str(e)))
            print('UNRESOLVED DETAIL',pid,flush=True);continue
        with db: db.execute('INSERT INTO details VALUES(?,?,?)',(pid,dump(p),at))
        print('DETAIL',pid,flush=True)

def status(db):
    for table in ('source','search_done','query_pages','candidates','details'):
        print(table,db.execute(f'SELECT count(*) FROM {table}').fetchone()[0])
    print('vehicle_registry',db.execute('SELECT count(*) FROM vehicles').fetchone()[0]); print('resolved_vehicle_sources',db.execute('SELECT count(*) FROM vehicle_plan WHERE vehicle_id>0').fetchone()[0]); print('combined_query_pages',db.execute('SELECT count(*) FROM query_pages WHERE brand_id>0 AND vehicle_id>0').fetchone()[0]); print('brand_registry',db.execute('SELECT count(*) FROM brands').fetchone()[0]); print('resolved_brand_sources',db.execute('SELECT count(*) FROM brand_ids_plan WHERE ids<>\'[]\'').fetchone()[0]); print('unique_dkp',db.execute('SELECT count(DISTINCT pid) FROM candidates').fetchone()[0]); print('truncated_sources',db.execute('SELECT count(*) FROM search_done WHERE truncated=1').fetchone()[0])

def main():
    p=argparse.ArgumentParser(); p.add_argument('--nob-db',default='nob_available.sqlite'); p.add_argument('--db',default='digikala_catalog_v6.sqlite'); p.add_argument('--cache',default='dk_http_cache.sqlite'); p.add_argument('--pages',type=int,default=1); p.add_argument('--top',type=int,default=10,help='First N products per query page in API order; 0 = all'); p.add_argument('--limit',type=int,default=0); p.add_argument('--delay',type=float,default=2); p.add_argument('--stage',choices=['all','search','details'],default='all'); p.add_argument('--status',action='store_true'); p.add_argument('--seed-only',action='store_true',help='Import available source rows only, no network'); p.add_argument('--brand-mode',choices=['auto','off'],default='auto'); p.add_argument('--vehicle-mode',choices=['auto','off'],default='auto'); p.add_argument('--combined-top',type=int,default=5); a=p.parse_args()
    if a.pages<1 or a.limit<0 or a.top<0 or a.delay<1 or a.combined_top<1: p.error('pages >=1, limit >=0, top >=0, delay >=1')
    db=init(a.db)
    if a.status: status(db); return 0
    try:
        seed(db,a.nob_db,a.limit,a.pages,a.top,a.brand_mode,a.vehicle_mode,a.combined_top)
        if a.seed_only:status(db);return 0
        c=Client(a.cache,a.delay,24*365)
        if a.stage in ('all','search'): collect(db,c,a.pages,a.top,a.brand_mode,a.vehicle_mode,a.combined_top)
        if a.stage in ('all','details'): collect_details(db,c)
    except (Exception,KeyboardInterrupt) as e:
        with db: db.execute('INSERT INTO errors VALUES(?,?,?,?)',(stamp(),a.stage,'run',str(e)))
        print('STOP: progress saved:',str(e),file=sys.stderr); status(db); return 1
    status(db); return int(db.execute('SELECT count(DISTINCT pid) FROM candidates WHERE pid NOT IN (SELECT pid FROM details)').fetchone()[0]>0) if a.stage!='search' else 0
if __name__=='__main__':
    from dk_search_pilot import main as pilot_main
    sys.exit(pilot_main())
