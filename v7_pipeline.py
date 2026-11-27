"""V7: bounded search, summary screening, sequential detail confirmation, durable audit."""
import argparse, hashlib, json, os, re, sqlite3, sys, time, uuid
from pathlib import Path
import requests
import xlsxwriter
from digikala_crawler import init,seed,dump
from dk_api import Client,parse_search,search_variant,detail,pack,stamp,nested,get_offers,norm
from brand_filter import harvest,resolve_ids,key,keys
import vehicle_filter as vf
from gemini_matcher import (PROMPT,call,validate,nob_payload,dk_payload,safe_text,report_row)

POLICY='v7.0-two-search-top5'
SHARED='''Different vehicle names in titles are not by themselves a mismatch. A shared manufacturer part number and brand can identify a part used on multiple vehicles. Verify actual compatibility and configuration from the supplied data; do not assume interchangeability or invent cross references. If the vehicle evidence is incomplete or conflicting, mark uncertain, not exact. The source and target brand must be supported independently. Never infer identity just from title similarity or price.'''
SCREEN_PROMPT=PROMPT+'\n'+SHARED+'''\nThis is a screening stage based on incomplete search cards, not final verification. Only reject as DIFFERENT or EQUIVALENT with high confidence and explicit concrete conflicts. Missing code, brand, pack or fitment is uncertainty: UNKNOWN or PROBABLE_MATCH, not a rejection. Different car names alone are not a conflict. An exact label here is only a provisional candidate. Preserve all IDs.'''
FINAL_PROMPT=PROMPT+'\n'+SHARED+'''\nThis is final identity verification using detailed product data. Only return EXACT_MATCH if identity, actual brand, compatible technical configuration and pack count are supported. An ordinary clearly single component may count as one if the supplied descriptions support it. If any material criterion is unknown, return PROBABLE_MATCH or UNKNOWN. Do not infer price basis.'''


def setup(db):
    db.executescript('''
    CREATE TABLE IF NOT EXISTS v7_searches(url TEXT,round INTEGER,params TEXT,organic_count INTEGER,total_pages INTEGER,ids TEXT,at TEXT,PRIMARY KEY(url,round));
    CREATE TABLE IF NOT EXISTS v7_hits(url TEXT,round INTEGER,rank INTEGER,pid TEXT,PRIMARY KEY(url,round,rank));
    CREATE TABLE IF NOT EXISTS v7_decisions(url TEXT,pid TEXT,stage TEXT,result TEXT,at TEXT,PRIMARY KEY(url,pid,stage));
    CREATE TABLE IF NOT EXISTS v7_results(url TEXT PRIMARY KEY,status TEXT,pid TEXT,reason TEXT,at TEXT);
    CREATE TABLE IF NOT EXISTS v7_request_log(id INTEGER PRIMARY KEY,run_id TEXT,kind TEXT,url TEXT,pid TEXT,round INTEGER,transport TEXT,state TEXT,at TEXT,finished_at TEXT,usage TEXT);
    CREATE TABLE IF NOT EXISTS v7_detail_missing(pid TEXT PRIMARY KEY,reason TEXT,at TEXT);
    ''')

class Audit:
    def __init__(self,db,max_ai=0):self.db=db;self.run=uuid.uuid4().hex;self.context=('search','',None,0);self.max_ai=max_ai
    def set(self,kind,url,pid=None,round=0):self.context=(kind,url,pid,round)
    def event(self,action,token=None,state='',usage=None):
        kind,url,pid,round=self.context
        if action=='start' and kind.startswith('gemini_') and self.max_ai:
            used=self.db.execute("SELECT count(*) FROM v7_request_log WHERE run_id=? AND kind LIKE 'gemini_%' AND transport='network'",(self.run,)).fetchone()[0]
            if used>=self.max_ai:raise RuntimeError('Per-run Gemini request budget reached; rerun the same command to continue')
        with self.db:
            if action=='finish':
                self.db.execute('UPDATE v7_request_log SET state=?,finished_at=?,usage=? WHERE id=?',(state,stamp(),dump(usage) if usage is not None else None,token))
                print(f'{kind.upper()} FINISH request_event={token} state={state}',flush=True);return token
            transport={'start':'network','cache':'http_cache','reuse':'db_reuse'}[action]
            cur=self.db.execute('INSERT INTO v7_request_log(run_id,kind,url,pid,round,transport,state,at,finished_at) VALUES(?,?,?,?,?,?,?,?,?)',(self.run,kind,url,pid,round,transport,state or 'started',stamp(),None if action=='start' else stamp()))
            token=cur.lastrowid
        print(f'{kind.upper()} {transport.upper()} request_event={token} round={round} dkp={pid or "-"}',flush=True)
        return token


def saved_decision(db,url,pid,stage):
    r=db.execute('SELECT result FROM v7_decisions WHERE url=? AND pid=? AND stage=?',(url,pid,stage)).fetchone()
    return json.loads(r[0]) if r else None

def put_decisions(db,url,stage,decisions):
    with db:db.executemany('INSERT INTO v7_decisions VALUES(?,?,?,?,?)',[(url,x['id'],stage,dump(x),stamp()) for x in decisions])

def decision(pid,label,reason,conflicts=None):
    return dict(id=str(pid),label=label,confidence='high' if label=='DIFFERENT' else 'low',nob_count=0,dk_count=0,reason=reason,conflicts=conflicts or [])

def summary_payload(pid,p):
    # Whitelist only identity fields. No seller, price, rating, or promotion information.
    b=p.get('brand') or nested(p,'data_layer','brand')
    if isinstance(b,dict):b={k:b.get(k) for k in ('title_fa','title_en','code')}
    return dict(id=pid,title_fa=safe_text(p.get('title_fa',''),500),title_en=safe_text(p.get('title_en',''),500),brand=b,category=safe_text(nested(p,'category','title_fa') or nested(p,'data_layer','category') or '',300))

def explicit_pack_conflict(n,p):
    a=n.get('title_piece_count') or pack(n.get('title','')); b=pack(p.get('title_fa',''))
    return bool(a and b and a!=b)

def confirmed_brand(db,n,p):
    source=n.get('filter_brand',n.get('brand'))
    if not source or n.get('brand_conflict'):return False
    b=p.get('brand') or nested(p,'data_layer','brand')
    if isinstance(b,str):b={'title_fa':b}
    if not isinstance(b,dict):return False
    if key(source) in keys(b):return True
    bids,_=resolve_ids(db,source)
    return bool(b.get('id') and b['id'] in bids)

def shared_code_hint(db,n,p):
    # A title code is only a reason to inspect the detail, never proof of identity.
    if not confirmed_brand(db,n,p):return False
    text=norm(str(p.get('title_fa') or '')+' '+str(p.get('title_en') or ''))
    for value in (n.get('manufacturer_code'),n.get('title_code')):
        for code in str(value or '').split('|'):
            code=norm(code)
            if len(code)>=3 and re.search(r'\d',code) and re.search(r'(?<!\w)'+re.escape(code)+r'(?!\w)',text):return True
    return False


def final_guard(db,n,p,d):
    if d['label']!='EXACT_MATCH':return d
    issues=[]
    if not confirmed_brand(db,n,p):issues.append('Part brand not independently confirmed')
    if nested(p,'properties','is_fake') is True:issues.append('Target marked fake')
    a=n.get('title_piece_count') or pack(n.get('title',''));b=pack(p.get('title_fa',''))
    if explicit_pack_conflict(n,p) or (a and a!=d['nob_count']) or (b and b!=d['dk_count']):issues.append('Explicit pack count conflict')
    if issues:
        d=dict(d,label='PROBABLE_MATCH',conflicts=d['conflicts']+issues,reason=d['reason']+' | '+ '; '.join(issues))
    return d


def ask(db,audit,model,keyval,caller,n,items,stage,round,url,delay):
    audit.set('gemini_'+stage,url,items[0]['id'] if len(items)==1 else None,round)
    token=audit.event('start');
    try:
        obj,usage=caller(model,keyval,{'source':nob_payload(n),'candidates':items},prompt=SCREEN_PROMPT if stage=='screen' else FINAL_PROMPT)
        decisions=validate(obj,{x['id'] for x in items})
    except BaseException as e:
        audit.event('finish',token,type(e).__name__);raise
    audit.event('finish',token,'validated',usage)
    # Save the validated response before delay; final guard is reapplied on resume.
    put_decisions(db,url,stage,decisions)
    if delay:time.sleep(delay)
    return decisions


def fallback(db,url,n):
    r=db.execute('SELECT ids FROM brand_ids_plan WHERE url=?',(url,)).fetchone()
    v=db.execute('SELECT vehicle_id FROM vehicle_plan WHERE url=?',(url,)).fetchone()
    if r and v:bids,cid=json.loads(r[0]),v[0]
    else:
        bids,reason=resolve_ids(db,n.get('filter_brand',n.get('brand')));cid,creason,evidence=vf.resolve(db,n)
        with db:
            db.execute('INSERT OR REPLACE INTO brand_ids_plan VALUES(?,?)',(url,dump(bids)))
            db.execute('INSERT OR REPLACE INTO brand_plan VALUES(?,?,?)',(url,bids[0] if len(bids)==1 else 0,reason))
            db.execute('INSERT OR REPLACE INTO vehicle_plan VALUES(?,?,?,?)',(url,cid,creason,evidence))
    # Only the single-ID parameter syntax was verified in actual captures. Never guess which duplicate brand ID is right.
    params={'q':n['title'],'page':1}
    if len(bids)==1:params['brands[0]']=bids[0]
    if cid:params['attribute_1008[0]']=cid
    return params if len(params)>2 else None


def search_round(db,client,audit,url,round,params):
    saved=db.execute('SELECT 1 FROM v7_searches WHERE url=? AND round=?',(url,round)).fetchone()
    audit.set('search',url,round=round)
    if saved:audit.event('reuse',state='saved search')
    else:
        data,at=client.api('search/',params);ps,total=parse_search(data);top=ps[:5]
        ids=[str(p['id']) for p in top]
        with db:
            harvest(db,data);vf.harvest(db,data)
            db.execute('INSERT INTO v7_searches VALUES(?,?,?,?,?,?,?)',(url,round,dump(params),len(ps),total,dump(ids),at))
            db.execute('INSERT INTO query_pages VALUES(?,?,?,?,?,?,?,?)',(url,params['q'],1,params.get('brands[0]',0),params.get('attribute_1008[0]',0),dump([str(p['id']) for p in ps]),total,at))
            for i,p in enumerate(top,1):
                pid=str(p['id']);vid=search_variant(p)
                db.execute('INSERT OR IGNORE INTO candidates VALUES(?,?,?,?)',(url,pid,dump(p),str(vid) if vid else None))
                db.execute('INSERT INTO v7_hits VALUES(?,?,?,?)',(url,round,i,pid))
        print(f'SEARCH round={round} organic={len(ps)} selected={len(top)} filters={len(params)-2}',flush=True)
    return [(r['pid'],json.loads(r['search_json']),r['vid']) for r in db.execute('SELECT h.pid,c.search_json,c.vid FROM v7_hits h JOIN candidates c ON c.url=h.url AND c.pid=h.pid WHERE h.url=? AND h.round=? ORDER BY h.rank',(url,round))]


def process_round(db,client,audit,model,keyval,caller,url,n,round,params,delay):
    hits=search_round(db,client,audit,url,round,params)
    need=[]
    for pid,p,vid in hits:
        if saved_decision(db,url,pid,'screen'):continue
        if explicit_pack_conflict(n,p):put_decisions(db,url,'screen',[decision(pid,'DIFFERENT','Explicit package count mismatch',['pack count'])])
        else:need.append(summary_payload(pid,p))
    if need:ask(db,audit,model,keyval,caller,n,need,'screen',round,url,delay)
    for pid,p,vid in hits:
        screen=saved_decision(db,url,pid,'screen')
        if screen['label'] in ('DIFFERENT','EQUIVALENT') and screen['confidence']=='high' and screen['conflicts']:
            if explicit_pack_conflict(n,p) or not shared_code_hint(db,n,p):continue
            # Shared code/brand can be used across cars; inspect rather than discard.
            print('SCREEN override: shared brand/code requires detail check dkp='+pid,flush=True)
        prior_final=saved_decision(db,url,pid,'final')
        if prior_final and prior_final['label']!='EXACT_MATCH':continue
        if db.execute('SELECT 1 FROM v7_detail_missing WHERE pid=?',(pid,)).fetchone():continue
        raw=db.execute('SELECT body,at FROM details WHERE pid=?',(pid,)).fetchone()
        audit.set('detail',url,pid,round)
        if raw:
            product,at=json.loads(raw[0]),raw[1];audit.event('reuse',state='saved detail')
        else:
            try:product,at=detail(client,int(pid),int(vid) if vid else None)
            except requests.HTTPError as e:
                if e.response is None or e.response.status_code not in (404,410):raise
                with db:db.execute('INSERT OR IGNORE INTO v7_detail_missing VALUES(?,?,?)',(pid,'HTTP '+str(e.response.status_code),stamp()))
                continue
            with db:db.execute('INSERT INTO details VALUES(?,?,?)',(pid,dump(product),at))
            print('DETAIL saved dkp='+pid,flush=True)
        final=saved_decision(db,url,pid,'final')
        if final is None:
            final=ask(db,audit,model,keyval,caller,n,[dk_payload(pid,product)],'final',round,url,delay)[0]
        guarded=final_guard(db,n,product,final)
        if guarded!=final:
            with db:db.execute('UPDATE v7_decisions SET result=? WHERE url=? AND pid=? AND stage=\'final\'',(dump(guarded),url,pid))
        print('FINAL dkp='+pid+' label='+guarded['label'],flush=True)
        if guarded['label']=='EXACT_MATCH':return pid
    return None


def finish(db,url,pid,reason):
    if pid:status='MATCHED'
    else:
        status='REVIEW' if db.execute("""SELECT 1 FROM v7_decisions x WHERE x.url=? AND json_extract(x.result,'$.label') IN ('PROBABLE_MATCH','UNKNOWN','EXACT_MATCH') AND (x.stage='final' OR NOT EXISTS (SELECT 1 FROM v7_decisions f WHERE f.url=x.url AND f.pid=x.pid AND f.stage='final')) LIMIT 1""",(url,)).fetchone() or db.execute('SELECT 1 FROM candidates c JOIN v7_detail_missing m ON m.pid=c.pid WHERE c.url=?',(url,)).fetchone() else 'NOT_FOUND'
    with db:
        db.execute('INSERT INTO v7_results VALUES(?,?,?,?,?)',(url,status,pid,reason,stamp()))
        db.execute('INSERT OR REPLACE INTO search_done VALUES(?,?,?)',(url,1,dump([reason,'bounded top-five search; not exhaustive'])))
    print(f'PRODUCT {status} dkp={pid or "-"} reason={reason}',flush=True)


def run(db,client,audit,model,keyval,caller=call,delay=0,after=None):
    rows=list(db.execute('SELECT url,body FROM source WHERE url NOT IN (SELECT url FROM v7_results) ORDER BY rowid'))
    for index,(url,body) in enumerate(rows,1):
        n=json.loads(body);print(f'PRODUCT {index}/{len(rows)} START sku={n.get("sku") or "-"}',flush=True)
        pid=process_round(db,client,audit,model,keyval,caller,url,n,1,{'q':n['title'],'page':1},delay)
        reason='primary exact match'
        if not pid:
            params=fallback(db,url,n)
            if params:
                pid=process_round(db,client,audit,model,keyval,caller,url,n,2,params,delay)
                reason='fallback exact match' if pid else 'no verified match in two searches'
            else:reason='no verified match; no unambiguous fallback filters'
        finish(db,url,pid,reason)
        status(db,audit.run)
        if after:after()


def status(db,run_id=None):
    counts={k:db.execute(f'SELECT count(*) FROM {k}').fetchone()[0] for k in ('source','v7_results','v7_searches','candidates','details','v7_decisions')}
    counts.update({k:db.execute('SELECT count(*) FROM v7_results WHERE status=?',(k,)).fetchone()[0] for k in ('MATCHED','REVIEW','NOT_FOUND')})
    for kind in ('search','detail','gemini_screen','gemini_final'):
        for transport in ('network','http_cache','db_reuse'):counts[kind+'_'+transport]=0
    for kind,transport,count in db.execute('SELECT kind,transport,count(*) FROM v7_request_log GROUP BY kind,transport'):counts[kind+'_'+transport]=count
    counts['digikala_http_attempts']=counts['search_network']+counts['detail_network']
    counts['gemini_http_attempts']=counts['gemini_screen_network']+counts['gemini_final_network']
    counts['http_attempts_total']=counts['digikala_http_attempts']+counts['gemini_http_attempts']
    counts['http_cache_hits']=counts['search_http_cache']+counts['detail_http_cache']
    counts['unique_dkp']=db.execute('SELECT count(DISTINCT pid) FROM candidates').fetchone()[0]
    counts['pending_sources']=counts['source']-counts['v7_results']
    print('TOTAL '+ ' '.join(f'{k}={v}' for k,v in counts.items()),flush=True)
    if run_id:
        r=db.execute('SELECT kind,transport,count(*) FROM v7_request_log WHERE run_id=? GROUP BY kind,transport',(run_id,))
        print('RUN '+ ' '.join(f'{k}_{t}={c}' for k,t,c in r),flush=True)
    return counts


def export(db,path):
    # This is runtime application code, not a one-off workbook: streaming XLSX export.
    path=Path(path);tmp=path.with_name(path.stem+'.tmp.xlsx')
    wb=xlsxwriter.Workbook(str(tmp),{'constant_memory':True,'strings_to_formulas':False,'strings_to_urls':False})
    head=wb.add_format({'bold':True,'bg_color':'#173B50','font_color':'white','text_wrap':True})
    money=wb.add_format({'num_format':'#,##0.##'});pct=wb.add_format({'num_format':'0.0%'})
    def sheet(name,cols,rows):
        s=wb.add_worksheet(name);s.freeze_panes(1,0);s.write_row(0,0,cols,head);s.set_row(0,30)
        for j,k in enumerate(cols):s.set_column(j,j,48 if any(x in k for x in ('title','url','reason','conflicts','params','evidence','usage','error')) else 19)
        i=0
        for i,row in enumerate(rows,1):
            if i>=1048576:raise ValueError('Excel row limit exceeded: use SQLite for complete results')
            for j,(k,v) in enumerate(zip(cols,row)):
                if v is None:continue
                if isinstance(v,(dict,list)):v=dump(v)
                if isinstance(v,str):v=v[:32767]
                s.write(i,j,v,pct if k.startswith('roi_') else money if k.startswith(('dk_min','dk_median','dk_max','gap_')) or k in ('listed_price','purchase_cost','price') else None)
        s.autofilter(0,0,i,len(cols)-1)
    try:
        metrics=status(db);sheet('Summary',['metric','count'],metrics.items())
        cols=['nob_url','nob_title','brand','vehicle','listed_price','price_basis','status','selected_dkp','reason','searches','candidates','details','dk_title','dk_url','dk_min','dk_median','dk_max','sellers','offers','comments','stars','rating_count','purchase_cost','gap_min','gap_median','gap_max','roi_min','roi_median','roi_max','match_reason','match_conflicts','offer_scope','dk_at']
        def products():
            for url,body,state,pid,why in db.execute('SELECT s.url,s.body,r.status,r.pid,r.reason FROM source s LEFT JOIN v7_results r ON r.url=s.url ORDER BY s.rowid'):
                n=json.loads(body);r={};
                if pid:
                    d,at=db.execute('SELECT body,at FROM details WHERE pid=?',(pid,)).fetchone();p=json.loads(d);dec=saved_decision(db,url,pid,'final') or {};r=report_row(url,n,pid,p,at,1,dec)
                ct=db.execute('SELECT count(*) FROM candidates WHERE url=?',(url,)).fetchone()[0];dt=db.execute('SELECT count(*) FROM candidates c JOIN details d ON c.pid=d.pid WHERE c.url=?',(url,)).fetchone()[0];sc=db.execute('SELECT count(*) FROM v7_searches WHERE url=?',(url,)).fetchone()[0]
                base=[url,n.get('title'),n.get('brand'),n.get('vehicle_model') or n.get('compatibility'),n.get('listed_price_toman'),n.get('price_basis'),state or 'PENDING',pid,why,sc,ct,dt]
                yield base+[r.get(k) for k in cols[12:29]]+[r.get('reason'),r.get('conflicts'),'Observed seller variants on selected DKP only' if pid else None,r.get('dk_at')]
        sheet('Products',cols,products())
        def cand():
            for url,pid,pbody,body,at in db.execute('SELECT c.url,c.pid,c.search_json,d.body,d.at FROM candidates c LEFT JOIN details d ON c.pid=d.pid ORDER BY c.url,c.rowid'):
                p=json.loads(body or pbody);n=json.loads(db.execute('SELECT body FROM source WHERE url=?',(url,)).fetchone()[0]);s=saved_decision(db,url,pid,'screen') or {};f=saved_decision(db,url,pid,'final') or {};selected=db.execute('SELECT 1 FROM v7_results WHERE url=? AND pid=?',(url,pid)).fetchone() is not None
                ranks=[f'{a}:{b}' for a,b in db.execute('SELECT round,rank FROM v7_hits WHERE url=? AND pid=? ORDER BY round',(url,pid))];missing=db.execute('SELECT reason FROM v7_detail_missing WHERE pid=?',(pid,)).fetchone()
                yield [url,n.get('title'),n.get('brand'),pid,'https://www.digikala.com/product/dkp-'+pid+'/',p.get('title_fa'),nested(p,'brand','title_fa') or nested(p,'data_layer','brand'),','.join(ranks),s.get('label'),s.get('confidence'),s.get('reason'),s.get('conflicts'),f.get('label'),f.get('confidence'),f.get('reason'),f.get('conflicts'),f.get('nob_count'),f.get('dk_count'),bool(body),missing[0] if missing else None,selected]
        sheet('Candidates',['nob_url','nob_title','nob_brand','dkp','dk_url','dk_title','dk_brand','round_rank','screen_label','screen_confidence','screen_reason','screen_conflicts','final_label','final_confidence','final_reason','final_conflicts','nob_count','dk_count','detail_available','detail_error','selected'],cand())
        sheet('Search_log',['nob_url','round','params','organic_count','total_pages','selected_ids','at'],db.execute('SELECT * FROM v7_searches ORDER BY url,round'))
        def offers():
            for pid,body in db.execute('SELECT d.pid,d.body FROM details d WHERE d.pid IN (SELECT pid FROM v7_results WHERE pid IS NOT NULL)'):
                for o in get_offers(json.loads(body)):yield [pid,o.get('seller_id'),o.get('seller'),o.get('offer_id'),o.get('price'),o.get('attributes'),o.get('warranty'),o.get('stock_reported')]
        sheet('Offers',['dkp','seller_id','seller','offer_id','price','attributes','warranty','stock_reported'],offers())
        sheet('Requests',['id','run_id','kind','nob_url','dkp','round','transport','state','at','finished_at','usage'],db.execute('SELECT * FROM v7_request_log ORDER BY id'))
        sheet('Errors',['at','stage','item','error'],db.execute('SELECT * FROM errors ORDER BY rowid'))
    finally:wb.close()
    os.replace(tmp,path);print('EXPORT '+str(path),flush=True)


def main():
    p=argparse.ArgumentParser(description='V7 bounded matching and seller-price report');p.add_argument('--nob-db',default='nob_available.sqlite');p.add_argument('--db',default='digikala_catalog_v7.sqlite');p.add_argument('--cache',default='dk_http_cache.sqlite');p.add_argument('--output',default='dk_candidates_v7.xlsx');p.add_argument('--limit',type=int,default=0);p.add_argument('--delay',type=float,default=2);p.add_argument('--ai-delay',type=float,default=6);p.add_argument('--model',default=os.getenv('GEMINI_MODEL'));p.add_argument('--status',action='store_true');p.add_argument('--export-only',action='store_true');p.add_argument('--seed-only',action='store_true');p.add_argument('--export-every',type=int,default=20);p.add_argument('--max-ai-requests',type=int,default=0,help='Per-run Gemini request budget, 0 = unlimited');a=p.parse_args()
    if a.limit<0 or a.delay<1 or a.ai_delay<0 or a.export_every<0 or a.max_ai_requests<0:p.error('Invalid limit/delay/export interval')
    if len({Path(x).resolve() for x in (a.nob_db,a.db,a.cache,a.output)})!=4:p.error('Source, output, cache, and database paths must be different')
    if not (a.status or a.export_only or a.seed_only) and (not a.model or not os.getenv('GEMINI_API_KEY')):p.error('Set GEMINI_API_KEY and GEMINI_MODEL locally (or --model)')
    if (a.status or a.export_only) and not Path(a.db).is_file():p.error('Database does not exist')
    db=init(a.db);client=None;rc=0
    try:
        prior=db.execute("SELECT v FROM config WHERE k='v7_policy'").fetchone()
        if not prior and db.execute("SELECT 1 FROM config WHERE k='snapshot'").fetchone():raise ValueError('V6 database detected: use a new V7 --db; keep the HTTP cache')
        if not prior and (a.status or a.export_only):raise ValueError('Not a V7 database')
        policy=POLICY+':'+hashlib.sha256((SCREEN_PROMPT+FINAL_PROMPT).encode()).hexdigest()[:16]
        if prior and prior[0]!=policy:raise ValueError('Policy changed: use new database')
        setup(db)
        if a.status:status(db);return 0
        if a.export_only:export(db,a.output);return 0
        with db:db.execute("INSERT OR IGNORE INTO config VALUES('v7_policy',?)",(policy,))
        seed(db,a.nob_db,a.limit,1,5,combined_top=5)
        if a.seed_only:export(db,a.output);return 0
        oldmodel=db.execute("SELECT v FROM config WHERE k='v7_model'").fetchone()
        if oldmodel and oldmodel[0]!=a.model:raise ValueError('Gemini model changed: use new database or original model')
        with db:db.execute("INSERT OR IGNORE INTO config VALUES('v7_model',?)",(a.model,))
        audit=Audit(db,a.max_ai_requests);client=Client(a.cache,a.delay,24*365,audit=audit.event);done=0
        def after():
            nonlocal done
            done+=1
            if a.export_every and done%a.export_every==0:export(db,a.output)
        run(db,client,audit,a.model,os.environ['GEMINI_API_KEY'],delay=a.ai_delay,after=after)
    except (Exception,KeyboardInterrupt) as e:
        rc=1;msg=str(e) or type(e).__name__;print('STOP: committed progress saved: '+msg,file=sys.stderr,flush=True)
        with db:db.execute('INSERT INTO errors VALUES(?,?,?,?)',(stamp(),'v7','run',msg))
    finally:
        if client is not None:
            client.s.close();client.db.close()
            try:export(db,a.output)
            except Exception as e:print('EXPORT FAILED: '+str(e),file=sys.stderr);rc=1
        db.close()
    return rc
