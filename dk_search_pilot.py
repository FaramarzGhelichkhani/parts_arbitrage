"""Independent search evaluation; no model calls or automatic identity decisions."""
import argparse
import json
import re
import statistics
import sys
import uuid
from pathlib import Path
import requests
import xlsxwriter
from digikala_crawler import init, seed, dump
from dk_api import Client, parse_search, search_variant, detail, get_offers, nested, norm, pack, num, stamp
from brand_filter import harvest, resolve_ids, key, keys
import vehicle_filter as vf

POLICY = 'v7.1-search-only-top5'

def setup(db):
    db.executescript('''
    CREATE TABLE IF NOT EXISTS pilot_searches(url TEXT, method TEXT, params TEXT, organic_count INTEGER, total_pages INTEGER, at TEXT, PRIMARY KEY(url,method));
    CREATE TABLE IF NOT EXISTS pilot_hits(url TEXT, method TEXT, rank INTEGER, pid TEXT, card TEXT, PRIMARY KEY(url,method,rank));
    CREATE TABLE IF NOT EXISTS pilot_filters(url TEXT PRIMARY KEY, brand_ids TEXT, brand_reason TEXT, vehicle_id INTEGER, vehicle_reason TEXT, evidence TEXT);
    CREATE TABLE IF NOT EXISTS pilot_done(url TEXT PRIMARY KEY, at TEXT);
    CREATE TABLE IF NOT EXISTS pilot_missing(pid TEXT PRIMARY KEY, reason TEXT, at TEXT);
    CREATE TABLE IF NOT EXISTS pilot_requests(id INTEGER PRIMARY KEY, run_id TEXT, kind TEXT, url TEXT, pid TEXT, method TEXT, transport TEXT, state TEXT, at TEXT, finished_at TEXT);
    ''')

class Audit:
    def __init__(self,db):
        self.db=db; self.run=uuid.uuid4().hex; self.context=('search','',None,'')
    def set(self,kind,url,pid=None,method=''):
        self.context=(kind,url,pid,method)
    def event(self,action,token=None,state=''):
        kind,url,pid,method=self.context
        with self.db:
            if action=='finish':
                self.db.execute('UPDATE pilot_requests SET state=?,finished_at=? WHERE id=?',(state,stamp(),token))
                print(f'{kind.upper()} FINISH event={token} state={state}',flush=True)
                return token
            transport={'start':'network','cache':'http_cache','reuse':'db_reuse'}[action]
            c=self.db.execute('INSERT INTO pilot_requests(run_id,kind,url,pid,method,transport,state,at,finished_at) VALUES(?,?,?,?,?,?,?,?,?)',(self.run,kind,url,pid,method,transport,state or 'started',stamp(),None if action=='start' else stamp()))
            token=c.lastrowid
        print(f'{kind.upper()} {transport.upper()} event={token} method={method} dkp={pid or "-"}',flush=True)
        return token

def search(db,client,audit,url,method,params):
    audit.set('search',url,method=method)
    if db.execute('SELECT 1 FROM pilot_searches WHERE url=? AND method=?',(url,method)).fetchone():
        audit.event('reuse',state='saved search');return
    data,at=client.api('search/',params); products,total=parse_search(data)
    with db:
        harvest(db,data);vf.harvest(db,data)
        db.execute('INSERT INTO pilot_searches VALUES(?,?,?,?,?,?)',(url,method,dump(params),len(products),total,at))
        db.execute('INSERT INTO query_pages VALUES(?,?,?,?,?,?,?,?)',(url,params['q'],1,params.get('brands[0]',0),params.get('attribute_1008[0]',0),dump([str(p['id']) for p in products]),total,at))
        for rank,p in enumerate(products[:5],1):
            pid=str(p['id']);vid=search_variant(p)
            db.execute('INSERT INTO pilot_hits VALUES(?,?,?,?,?)',(url,method,rank,pid,dump(p)))
            db.execute('INSERT OR IGNORE INTO candidates VALUES(?,?,?,?)',(url,pid,dump(p),str(vid) if vid else None))
    print(f'SEARCH method={method} organic={len(products)} retained={min(len(products),5)}',flush=True)

def filters(db,url,n):
    row=db.execute('SELECT * FROM pilot_filters WHERE url=?',(url,)).fetchone()
    if row:return json.loads(row['brand_ids']),row['vehicle_id']
    bids,reason=resolve_ids(db,n.get('filter_brand',n.get('brand')));cid,creason,evidence=vf.resolve(db,n)
    with db:db.execute('INSERT INTO pilot_filters VALUES(?,?,?,?,?,?)',(url,dump(bids),reason,cid,creason,evidence))
    return bids,cid

def fetch_details(db,client,audit,url):
    for pid,vid in db.execute('SELECT pid,vid FROM candidates WHERE url=? ORDER BY rowid',(url,)):
        audit.set('detail',url,pid)
        if db.execute('SELECT 1 FROM details WHERE pid=?',(pid,)).fetchone():
            audit.event('reuse',state='saved detail');continue
        if db.execute('SELECT 1 FROM pilot_missing WHERE pid=?',(pid,)).fetchone():continue
        try:p,at=detail(client,int(pid),int(vid) if vid else None)
        except requests.HTTPError as e:
            if e.response is None or e.response.status_code not in (404,410):raise
            with db:db.execute('INSERT INTO pilot_missing VALUES(?,?,?)',(pid,'HTTP '+str(e.response.status_code),stamp()))
            continue
        with db:db.execute('INSERT INTO details VALUES(?,?,?)',(pid,dump(p),at))
        print('DETAIL SAVED dkp='+pid,flush=True)

def run(db,client,audit,after=None,method='compare'):
    rows=list(db.execute('SELECT url,body FROM source WHERE url NOT IN (SELECT url FROM pilot_done) ORDER BY rowid'))
    for i,(url,body) in enumerate(rows,1):
        n=json.loads(body);print(f'PRODUCT {i}/{len(rows)} START sku={n.get("sku") or "-"}',flush=True)
        params={'q':n['title'],'page':1}
        search(db,client,audit,url,'title',params)
        if method=='compare':
            bids,cid=filters(db,url,n);filtered=dict(params)
            if len(bids)==1:filtered['brands[0]']=bids[0]
            if cid:filtered['attribute_1008[0]']=cid
            if filtered!=params:search(db,client,audit,url,'filtered',filtered)
            else:print('FILTERED SKIPPED: no unambiguous filter',flush=True)
        fetch_details(db,client,audit,url)
        with db:
            db.execute('INSERT INTO pilot_done VALUES(?,?)',(url,stamp()))
            db.execute('INSERT OR REPLACE INTO search_done VALUES(?,?,?)',(url,1,dump(['Top five; manual review required'])))
        status(db,audit.run)
        if after:after()

def status(db,run_id=None):
    result={k:db.execute(f'SELECT count(*) FROM {k}').fetchone()[0] for k in ('source','pilot_done','pilot_searches','pilot_hits','candidates','details','pilot_missing')}
    result['unique_dkp']=db.execute('SELECT count(DISTINCT pid) FROM candidates').fetchone()[0]
    result['pending_sources']=result['source']-result['pilot_done']
    for k in ('search','detail'):
        for t in ('network','http_cache','db_reuse'):result[k+'_'+t]=0
    for k,t,c in db.execute('SELECT kind,transport,count(*) FROM pilot_requests GROUP BY kind,transport'):result[k+'_'+t]=c
    result['digikala_http_attempts']=result['search_network']+result['detail_network'];result['gemini_http_attempts']=0
    print('TOTAL '+' '.join(f'{k}={v}' for k,v in result.items()),flush=True)
    if run_id:
        print('RUN '+' '.join(f'{k}_{t}={c}' for k,t,c in db.execute('SELECT kind,transport,count(*) FROM pilot_requests WHERE run_id=? GROUP BY kind,transport',(run_id,))),flush=True)
    return result

def evidence(db,n,p):
    b=p.get('brand') or nested(p,'data_layer','brand')
    if isinstance(b,str):b={'title_fa':b}
    b=b if isinstance(b,dict) else {}
    source=n.get('filter_brand',n.get('brand'))
    bids,_=resolve_ids(db,source)
    brand='same' if source and (key(source) in keys(b) or (b.get('id') and b['id'] in bids)) else 'different_or_unmapped' if source and b and b.get('title_fa') else 'unknown'
    title=norm(str(p.get('title_fa') or '')+' '+str(p.get('title_en') or ''))
    codes=[norm(c) for field in ('manufacturer_code','title_code') for c in str(n.get(field) or '').split('|') if len(norm(c))>=3 and re.search(r'\d',norm(c))]
    code=any(re.search(r'(?<!\w)'+re.escape(c)+r'(?!\w)',title) for c in codes) if codes else None
    a=n.get('title_piece_count') or pack(n.get('title',''));q=pack(p.get('title_fa') or '')
    return b.get('title_fa') or b.get('title_en'),brand,code,a,q

def price_stats(p):
    offers=get_offers(p);by={}
    for o in offers:by[o['seller_id']]=min(by.get(o['seller_id'],float('inf')),o['price'])
    comparable=len({o['attributes'] for o in offers})<=1 and len(p.get('colors') or [])<=1
    ps=list(by.values()) if comparable else []
    rate=num(nested(p,'rating','rate'));count=num(nested(p,'rating','count'))
    return [len(by),len(offers),min(ps) if ps else None,statistics.median(ps) if ps else None,max(ps) if ps else None,p.get('comments_count'),rate/20 if rate is not None and count else None,count,'observed variants only' if comparable else 'mixed variants; prices withheld']

def export(db,path):
    path=Path(path);tmp=path.with_name(path.stem+'.tmp.xlsx')
    with xlsxwriter.Workbook(str(tmp),{'constant_memory':True,'strings_to_formulas':False,'strings_to_urls':False}) as wb:
        h=wb.add_format({'bold':True,'bg_color':'#173B50','font_color':'white'})
        def sheet(name,cols,rows):
            s=wb.add_worksheet(name);s.freeze_panes(1,0);s.write_row(0,0,cols,h)
            for j,k in enumerate(cols):s.set_column(j,j,55 if any(x in k for x in ('title','url','params','evidence','reason','specification')) else 20)
            i=0
            for i,row in enumerate(rows,1):
                if i>=1048576:raise ValueError('Excel row limit exceeded; use SQLite')
                for j,v in enumerate(row):
                    if v is not None:s.write(i,j,dump(v)[:32767] if isinstance(v,(dict,list)) else v[:32767] if isinstance(v,str) else v)
            s.autofilter(0,0,i,len(cols)-1)
        sheet('Summary',['metric','count'],status(db).items())
        def products():
            for url,body in db.execute('SELECT url,body FROM source ORDER BY rowid'):
                n=json.loads(body);counts=dict(db.execute('SELECT method,count(*) FROM pilot_hits WHERE url=? GROUP BY method',(url,)))
                done=db.execute('SELECT 1 FROM pilot_done WHERE url=?',(url,)).fetchone()
                f=db.execute('SELECT brand_ids,brand_reason,vehicle_id,vehicle_reason FROM pilot_filters WHERE url=?',(url,)).fetchone()
                yield [url,n.get('title'),n.get('brand'),n.get('vehicle_model'),n.get('listed_price_toman'),counts.get('title',0),counts.get('filtered',0),* (tuple(f) if f else (None,)*4),'READY_FOR_REVIEW' if done else 'PENDING']
        sheet('Products',['nob_url','nob_title','brand','vehicle','listed_price','title_hits','filtered_hits','brand_ids','brand_reason','vehicle_id','vehicle_reason','status'],products())
        def candidates():
            for url,pid,card,body,at in db.execute('SELECT c.url,c.pid,c.search_json,d.body,d.at FROM candidates c LEFT JOIN details d ON c.pid=d.pid ORDER BY c.url,c.rowid'):
                n=json.loads(db.execute('SELECT body FROM source WHERE url=?',(url,)).fetchone()[0]);p=json.loads(body or card)
                ranks=dict(db.execute('SELECT method,rank FROM pilot_hits WHERE url=? AND pid=?',(url,pid)))
                missing=db.execute('SELECT reason FROM pilot_missing WHERE pid=?',(pid,)).fetchone()
                yield [url,n.get('title'),n.get('brand'),n.get('vehicle_model'),n.get('title_code'),n.get('listed_price_toman'),pid,'https://www.digikala.com/product/dkp-'+pid+'/',ranks.get('title'),ranks.get('filtered'),p.get('title_fa'),*evidence(db,n,p),p.get('specifications'),bool(body),missing[0] if missing else None,at,* (price_stats(p) if body else [None]*9),'UNVERIFIED','']
        sheet('Candidates',['nob_url','nob_title','nob_brand','nob_vehicle','nob_title_code','nob_listed_price','dkp','dk_url','title_rank','filtered_rank','dk_title','dk_brand','brand_evidence','code_in_title','nob_pack','dk_pack','dk_specifications','detail_available','detail_error','dk_at','sellers','offers','dk_min','dk_median','dk_max','comments','stars','rating_count','offer_scope','status','manual_match'],candidates())
        sheet('Search_log',['nob_url','method','params','organic_count','total_pages','at'],db.execute('SELECT * FROM pilot_searches ORDER BY url,method'))
        def offers():
            for pid,body in db.execute('SELECT pid,body FROM details ORDER BY pid'):
                for o in get_offers(json.loads(body)):yield [pid,o.get('seller_id'),o.get('seller'),o.get('offer_id'),o.get('price'),o.get('attributes'),o.get('warranty')]
        sheet('Offers',['dkp','seller_id','seller','offer_id','price_toman','attributes','warranty'],offers())
        sheet('Requests',['id','run_id','kind','nob_url','dkp','method','transport','state','at','finished_at'],db.execute('SELECT * FROM pilot_requests ORDER BY id'))
        sheet('Errors',['at','stage','item','error'],db.execute('SELECT * FROM errors ORDER BY rowid'))
    tmp.replace(path);print('EXPORT '+str(path),flush=True)

def main():
    p=argparse.ArgumentParser(description='Digikala search pilot, no AI calls');p.add_argument('--nob-db',default='nob_available.sqlite');p.add_argument('--db',default='dk_search_v71.sqlite');p.add_argument('--cache',default='dk_http_cache.sqlite');p.add_argument('--output',default='dk_search_v71.xlsx');p.add_argument('--limit',type=int,default=20);p.add_argument('--delay',type=float,default=2);p.add_argument('--export-every',type=int,default=1);p.add_argument('--method',choices=['compare','title'],default='compare');p.add_argument('--status',action='store_true');p.add_argument('--export-only',action='store_true');p.add_argument('--seed-only',action='store_true');a=p.parse_args()
    if a.limit<0 or a.delay<1 or a.export_every<0:p.error('Invalid limit/delay/export interval')
    if len({Path(x).resolve() for x in (a.nob_db,a.db,a.cache,a.output)})!=4:p.error('All paths must differ')
    if (a.status or a.export_only) and not Path(a.db).is_file():p.error('Database does not exist')
    db=init(a.db);client=None;ready=False;rc=0
    try:
        prior=db.execute("SELECT v FROM config WHERE k='pilot_policy'").fetchone()
        if not prior and db.execute("SELECT 1 FROM config WHERE k='snapshot'").fetchone():raise ValueError('Previous pipeline database: use a new --db')
        if not prior and (a.status or a.export_only):raise ValueError('Not a search pilot database')
        policy=POLICY+':'+a.method
        if prior and not (a.status or a.export_only) and prior[0]!=policy:raise ValueError('Method changed; use a new --db')
        setup(db)
        if a.status:status(db);return 0
        if a.export_only:export(db,a.output);return 0
        with db:db.execute("INSERT OR IGNORE INTO config VALUES('pilot_policy',?)",(policy,))
        seed(db,a.nob_db,a.limit,1,5,combined_top=5);ready=True
        if a.seed_only:export(db,a.output);return 0
        audit=Audit(db);client=Client(a.cache,a.delay,24*365,audit=audit.event);done=0
        def after():
            nonlocal done
            done+=1
            if a.export_every and done%a.export_every==0:export(db,a.output)
        run(db,client,audit,after,a.method)
    except (Exception,KeyboardInterrupt) as e:
        rc=1;msg=str(e) or type(e).__name__;print('STOP: committed progress saved: '+msg,file=sys.stderr,flush=True)
        with db:db.execute('INSERT INTO errors VALUES(?,?,?,?)',(stamp(),'pilot','run',msg))
    finally:
        if client is not None:
            client.s.close();client.db.close()
            if ready:
                try:export(db,a.output)
                except Exception as e:print('EXPORT FAILED: '+str(e),file=sys.stderr);rc=1
        db.close()
    return rc
