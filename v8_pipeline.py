"""One title query, conservative rules, sequential detail lookup, resumable audit."""
import argparse,json,sqlite3,sys,statistics
from pathlib import Path
from collections import defaultdict,deque
import requests,xlsxwriter
from digikala_crawler import init,dump
from dk_api import Client,detail,get_offers,stamp,compact,nested,num
from nob_source import read_source
from dk_search_pilot import setup as pilot_setup,Audit,search,price_stats,status as pilot_status
from product_matcher import evaluate,dk_specs
from part_taxonomy import classify
import catalog_state as cs
from v89_scope import recent_changes
from v810_report import diagnostics as brand_diagnostics, COLUMNS as BRAND_DIAGNOSTIC_COLS
from brand_filter import canonical_brand
from v812_resume import prepare_resume, repair_candidates

POLICY='v8.12-explicit-technical-resume-top5'
SCOPE='First five organic results only; not evidence of absence across the marketplace.'

def setup(db):
    pilot_setup(db)
    db.executescript('''
    CREATE TABLE IF NOT EXISTS v8_decisions(url TEXT,pid TEXT,stage TEXT,result TEXT,at TEXT,PRIMARY KEY(url,pid,stage));
    CREATE TABLE IF NOT EXISTS v8_results(url TEXT PRIMARY KEY,status TEXT,pid TEXT,reason TEXT,at TEXT);
    CREATE TABLE IF NOT EXISTS v8_excluded(url TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS v82_replay_sources(url TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS v81_alternatives(url TEXT,pid TEXT,kind TEXT,result TEXT,at TEXT,PRIMARY KEY(url,pid));
    ''')
    cs.setup(db)

def seed(db,source,limit,exclude,extend=False):
    cfg={'source':str(Path(source).resolve()),'limit':limit,'exclude':[str(Path(x).resolve()) for x in exclude]}
    old=db.execute("SELECT v FROM config WHERE k='v8_snapshot'").fetchone()
    if old and json.loads(old[0])!=cfg:
        previous=json.loads(old[0])
        if not extend or previous['source']!=cfg['source'] or previous['exclude']!=cfg['exclude'] or not previous['limit'] or limit<previous['limit']:
            raise ValueError('Snapshot settings changed: use same options or new database')
    if not old:
        excluded=set()
        for path in cfg['exclude']:
            if not Path(path).is_file():raise FileNotFoundError('Exclusion database not found: '+path)
            with sqlite3.connect(Path(path).as_uri()+'?mode=ro',uri=True) as src:
                excluded.update(x[0] for x in src.execute('SELECT url FROM source'))
        with db:
            db.executemany('INSERT OR IGNORE INTO v8_excluded VALUES(?)',[(x,) for x in excluded])
            db.execute("INSERT INTO config VALUES('v8_snapshot',?)",(dump(cfg),))
    excluded={r[0] for r in db.execute('SELECT url FROM v8_excluded')}; existing={r[0] for r in db.execute('SELECT url FROM source')}
    fresh=list(read_source(source));new=[(u,n) for u,n in fresh if u not in existing|excluded]
    if limit:
        groups=defaultdict(deque)
        for u,n in new:groups[compact(n.get('brand'))].append((u,n))
        new=[];remaining=max(0,limit-len(existing))
        while remaining and groups:
            for k in list(groups):
                if not remaining:break
                new.append(groups[k].popleft());remaining-=1
                if not groups[k]:del groups[k]
    if not new and not existing:raise ValueError('No eligible source products remain')
    with db:
        db.executemany('INSERT INTO source VALUES(?,?)',[(u,dump(n)) for u,n in new])
        if extend:db.execute("UPDATE config SET v=? WHERE k='v8_snapshot'",(dump(cfg),))
    print(f'SOURCE available={len(fresh)} excluded={len(excluded)} imported_new={len(new)} total={len(existing)+len(new)}',flush=True)

def saved(db,url,pid,stage):
    r=db.execute('SELECT result FROM v8_decisions WHERE url=? AND pid=? AND stage=?',(url,pid,stage)).fetchone()
    return json.loads(r[0]) if r else None

def assess(db,url,pid,n,p,stage):
    d=saved(db,url,pid,stage)
    if d is None:
        d=evaluate(db,n,p,stage)
        with db:db.execute('INSERT INTO v8_decisions VALUES(?,?,?,?,?)',(url,pid,stage,dump(d),stamp()))
    print(f'{stage.upper()} dkp={pid} label={d["label"]} conflicts={",".join(d["conflicts"]) or "-"}',flush=True)
    return d

def fetch_one(db,client,audit,url,pid,vid):
    audit.set('detail',url,pid)
    row=db.execute('SELECT body,at FROM details WHERE pid=?',(pid,)).fetchone()
    if row:audit.event('reuse',state='saved detail');return json.loads(row[0]),row[1]
    if db.execute('SELECT 1 FROM pilot_missing WHERE pid=?',(pid,)).fetchone():return None,None
    try:p,at=detail(client,int(pid),int(vid) if vid else None)
    except requests.HTTPError as e:
        if e.response is None or e.response.status_code not in (404,410):raise
        with db:db.execute('INSERT OR IGNORE INTO pilot_missing VALUES(?,?,?)',(pid,'HTTP '+str(e.response.status_code),stamp()))
        return None,None
    with db:db.execute('INSERT INTO details VALUES(?,?,?)',(pid,dump(p),at))
    print('DETAIL SAVED dkp='+pid,flush=True);return p,at

def replay_import(db,paths):
    """Import exactly the original source snapshots and title hits. No HTTP/cache required."""
    cfg=[str(Path(x).resolve()) for x in paths]
    if len(set(cfg))!=len(cfg):raise ValueError('Duplicate replay input')
    old=db.execute("SELECT v FROM config WHERE k='v81_replay'").fetchone()
    if old:
        if json.loads(old[0])!=cfg:raise ValueError('Replay inputs changed: use new database')
        return
    if db.execute('SELECT 1 FROM source LIMIT 1').fetchone():raise ValueError('Replay needs an empty database')
    with db:
        for path in cfg:
            if not Path(path).is_file():raise FileNotFoundError(path)
            src=sqlite3.connect(Path(path).as_uri()+'?mode=ro',uri=True)
            try:
                for url,body in src.execute('SELECT url,body FROM source ORDER BY rowid'):
                    if not src.execute("SELECT 1 FROM pilot_searches WHERE url=? AND method='title'",(url,)).fetchone():raise ValueError('Missing saved title search for '+url)
                    db.execute('INSERT OR IGNORE INTO source VALUES(?,?)',(url,body))
                    db.execute('INSERT OR IGNORE INTO v82_replay_sources VALUES(?)',(url,))
                for row in src.execute("SELECT * FROM pilot_searches WHERE method='title'"):
                    db.execute('INSERT OR IGNORE INTO pilot_searches VALUES(?,?,?,?,?,?)',row)
                for url,method,rank,pid,card in src.execute("SELECT * FROM pilot_hits WHERE method='title' ORDER BY url,rank"):
                    db.execute('INSERT OR IGNORE INTO pilot_hits VALUES(?,?,?,?,?)',(url,method,rank,pid,card))
                    vid=src.execute('SELECT vid FROM candidates WHERE url=? AND pid=?',(url,pid)).fetchone()
                    db.execute('INSERT OR IGNORE INTO candidates VALUES(?,?,?,?)',(url,pid,card,vid[0] if vid else None))
                for pid,body,at in src.execute('SELECT pid,body,at FROM details'):
                    db.execute('INSERT INTO details VALUES(?,?,?) ON CONFLICT(pid) DO UPDATE SET body=excluded.body,at=excluded.at WHERE excluded.at>details.at',(pid,body,at))
                for table in ('brands','vehicles'):
                    db.executemany(f'INSERT OR IGNORE INTO {table} VALUES(?,?)',src.execute(f'SELECT id,body FROM {table}'))
            finally:src.close()
        db.execute('DELETE FROM details WHERE pid NOT IN (SELECT pid FROM candidates)')
        db.execute("INSERT INTO config VALUES('v81_replay',?)",(dump(cfg),))
    print('REPLAY imported_sources='+str(db.execute('SELECT count(*) FROM source').fetchone()[0])+' mode=offline',flush=True)


def run(db,client,audit,after=None,offline=False,fill_missing_details=False,only_rematch=False):
    rows=list(db.execute('SELECT s.url,s.body FROM source s LEFT JOIN v88_rematch_queue q ON q.url=s.url WHERE s.url NOT IN (SELECT url FROM v8_results) AND (?=0 OR q.url IS NOT NULL) ORDER BY CASE WHEN q.url IS NOT NULL THEN 0 ELSE 1 END,s.rowid',(int(only_rematch),)))
    for i,(url,body) in enumerate(rows,1):
        rematch=bool(db.execute('SELECT 1 FROM v88_rematch_queue WHERE url=?',(url,)).fetchone())
        replay=offline or rematch or bool(db.execute('SELECT 1 FROM v82_replay_sources WHERE url=?',(url,)).fetchone())
        if replay and not db.execute("SELECT 1 FROM pilot_searches WHERE url=? AND method='title'",(url,)).fetchone():raise ValueError('Missing saved replay search: '+url)
        n=json.loads(body);print(f'PRODUCT {i}/{len(rows)} START sku={n.get("sku") or "-"}',flush=True)
        search(db,client,audit,url,'title',{'q':n['title'],'page':1})
        hits=list(db.execute("SELECT h.pid,h.card,c.vid FROM pilot_hits h JOIN candidates c ON c.url=h.url AND c.pid=h.pid WHERE h.url=? AND h.method='title' ORDER BY h.rank",(url,)))
        seen=[];selected=None;missing=False
        for pid,card,vid in hits:
            p=json.loads(card);d=assess(db,url,pid,n,p,'summary')
            raw=db.execute('SELECT body,at FROM details WHERE pid=?',(pid,)).fetchone()
            if raw:
                audit.set('detail',url,pid);audit.event('reuse',state='saved detail');p=json.loads(raw[0]);d=assess(db,url,pid,n,p,'detail')
            elif d['label'] not in ('REJECTED','EQUIVALENT'):
                promising=(d.get('brand')=='same' and d.get('part_type')=='same' and d.get('vehicle')=='compatible' and not d.get('conflicts'))
                if replay and not (fill_missing_details and promising):missing=True
                else:
                    p,at=fetch_one(db,client,audit,url,pid,vid)
                    if p is None:missing=True
                    else:d=assess(db,url,pid,n,p,'detail')
            # Never fetch details merely to price a rejected/alternative candidate.
            if d.get('alternative'):
                with db:db.execute('INSERT OR REPLACE INTO v81_alternatives VALUES(?,?,?,?,?)',(url,pid,d['alternative'],dump(d),stamp()))
            seen.append(d)
            if d['label']=='MATCHED' and selected is None:
                selected=pid
                if rematch or not replay:break
        if selected:state,reason='MATCHED','First rule-confirmed candidate in title rank order'
        elif missing or any(d['label'] in ('UNKNOWN','PROBABLE_MATCH') for d in seen):state,reason='REVIEW','Incomplete or ambiguous identity evidence'
        elif any(d.get('alternative') for d in seen):state,reason='ALTERNATIVES_ONLY','Other brands or related versions observed; no exact match confirmed'
        elif not hits or (len(seen)==len(hits) and all(d.get('unrelated',False) for d in seen)):
            state,reason='NO_SIMILAR_FOUND','No relevant candidate observed in top five; verify broader market manually'
        else:state,reason='NOT_FOUND','Similar products observed, but no verified identical product or supported alternative'
        with db:
            db.execute('INSERT INTO v8_results VALUES(?,?,?,?,?)',(url,state,selected,reason,stamp()))
            db.execute('INSERT INTO pilot_done VALUES(?,?)',(url,stamp()))
            cs.complete(db,url,POLICY)
            db.execute('INSERT OR REPLACE INTO search_done VALUES(?,?,?)',(url,1,dump([reason,SCOPE])))
        print(f'PRODUCT {state} dkp={selected or "-"} reason={reason}',flush=True)
        if i%50==0 or i==len(rows):status(db,audit.run)
        if after:after()

def status(db,run_id=None):
    counts=pilot_status(db,run_id)
    for state in ('MATCHED','REVIEW','NOT_FOUND','NO_SIMILAR_FOUND','ALTERNATIVES_ONLY'):
        counts[state]=db.execute('SELECT count(*) FROM v8_results WHERE status=?',(state,)).fetchone()[0]
    counts['replay_sources']=db.execute('SELECT count(*) FROM v82_replay_sources').fetchone()[0]
    counts['new_sources']=counts['source']-counts['replay_sources']
    print(f'SAMPLE replay_sources={counts["replay_sources"]} new_sources={counts["new_sources"]}',flush=True)
    counts['excluded_sources']=db.execute('SELECT count(*) FROM v8_excluded').fetchone()[0]
    counts['alternative_candidates']=db.execute('SELECT count(*) FROM v81_alternatives').fetchone()[0]
    counts['decisions']=db.execute('SELECT count(*) FROM v8_decisions').fetchone()[0]
    counts['rematch_pending']=db.execute('SELECT count(*) FROM v88_rematch_queue').fetchone()[0]
    counts['archived_results']=db.execute('SELECT count(*) FROM v88_history WHERE result IS NOT NULL').fetchone()[0]
    counts['result_policies']=dict(db.execute('SELECT policy,count(*) FROM v88_result_policy GROUP BY policy'))
    print('MATCH RESULTS '+' '.join(f'{k}={counts[k]}' for k in ('MATCHED','REVIEW','NOT_FOUND','NO_SIMILAR_FOUND','ALTERNATIVES_ONLY','excluded_sources','decisions','alternative_candidates')),flush=True)
    return counts

def price_row(p):
    stats=price_stats(p)
    if stats[5] is None:stats[5]=p.get('_comments_count')
    return stats

PRICE_COLS=['sellers','offers','dk_min_toman','dk_median_toman','dk_max_toman','comments','stars','rating_count','offer_scope']

def export(db,path):
    path=Path(path);tmp=path.with_name(path.stem+'.tmp.xlsx')
    with xlsxwriter.Workbook(str(tmp),{'constant_memory':True,'strings_to_formulas':False,'strings_to_urls':False}) as wb:
        h=wb.add_format({'bold':True,'bg_color':'#173B50','font_color':'white','text_wrap':True})
        money=wb.add_format({'num_format':'#,##0'})
        def sheet(name,cols,rows):
            s=wb.add_worksheet(name);s.freeze_panes(1,0);s.write_row(0,0,cols,h);s.set_row(0,30)
            for j,k in enumerate(cols):s.set_column(j,j,48 if any(x in k for x in ('title','url','reason','scope','evidence','conflicts','specification','params')) else 20)
            i=0
            for i,row in enumerate(rows,1):
                if i>=1048576:raise ValueError('Excel row limit exceeded; use SQLite')
                for j,v in enumerate(row):
                    if v is not None:s.write(i,j,dump(v)[:32767] if isinstance(v,(dict,list)) else v[:32767] if isinstance(v,str) else v,money if cols[j].endswith('_toman') else None)
            s.autofilter(0,0,i,len(cols)-1)
        metrics=status(db);sheet('Summary',['metric','value'],list(metrics.items())+[('policy',POLICY),('scope',SCOPE)])
        cols=['nob_url','sku','nob_title','brand','vehicle','nob_listed_price_toman','price_basis','status','selected_dkp','dk_url','reason','top_hits','details_available','dk_title','dk_at',*PRICE_COLS,'search_scope','has_other_brand','has_related_version','alternative_count','sample_origin','match_basis','market_status','nob_type','nob_type_alias','result_policy']
        def products(wanted=None,with_alternatives=False):
            for url,body,state,pid,reason in db.execute('SELECT s.url,s.body,r.status,r.pid,r.reason FROM source s LEFT JOIN v8_results r ON r.url=s.url ORDER BY s.rowid'):
                if wanted is not None and state not in wanted:continue
                alts=[x[0] for x in db.execute('SELECT kind FROM v81_alternatives WHERE url=?',(url,))]
                if with_alternatives and (state=='MATCHED' or not alts):continue
                n=json.loads(body);ct=db.execute('SELECT count(*) FROM candidates WHERE url=?',(url,)).fetchone()[0];dt=db.execute('SELECT count(*) FROM candidates c JOIN details d ON c.pid=d.pid WHERE c.url=?',(url,)).fetchone()[0]
                p={};at=None
                if pid:
                    r=db.execute('SELECT body,at FROM details WHERE pid=?',(pid,)).fetchone()
                    if r:p=json.loads(r[0]);at=r[1]
                yield [url,n.get('sku'),n.get('title'),n.get('brand'),n.get('vehicle_model') or n.get('compatibility'),n.get('listed_price_toman'),n.get('price_basis'),state or 'PENDING',pid,'https://www.digikala.com/product/dkp-'+pid+'/' if pid else None,reason,ct,dt,p.get('title_fa'),at,*(price_row(p) if p else [None]*9),SCOPE,any(k.startswith('OTHER_BRAND') for k in alts),'RELATED_VERSION' in alts,len(alts),'replay' if db.execute('SELECT 1 FROM v82_replay_sources WHERE url=?',(url,)).fetchone() else 'new',(saved(db,url,pid,'detail') or {}).get('match_basis') if pid else None,'EXACT_PRODUCT_FOUND' if state=='MATCHED' else 'NO_RELEVANT_PRODUCT' if state=='NO_SIMILAR_FOUND' else 'ALTERNATIVES_FOUND' if alts else 'UNCERTAIN',*classify(n.get('title')),cs.policy_for(db,url)]
        sheet('Products',cols,products());sheet('Matches',cols,products({'MATCHED'}));sheet('Review',cols,products({'REVIEW','NOT_FOUND'}));sheet('No_similar_found',cols,products({'NO_SIMILAR_FOUND'}));sheet('No_exact_match',cols,products({'REVIEW','NOT_FOUND','NO_SIMILAR_FOUND','ALTERNATIVES_ONLY'}))
        sheet('Alternatives_only',cols,products(with_alternatives=True))
        sheet('Brand_diagnostics',BRAND_DIAGNOSTIC_COLS,brand_diagnostics(db,POLICY,canonical_brand))
        if db.execute('SELECT 1 FROM config WHERE k=?',('v89_recent_scope:'+POLICY,)).fetchone():
            sheet('Rematch_changes',['nob_url','sku','nob_title','old_policy','old_status','old_dkp','new_status','new_dkp','change','new_reason'],recent_changes(db,POLICY))
        def identity_only():
            for url,pid,result in db.execute("SELECT d.url,d.pid,d.result FROM v8_decisions d JOIN v8_results r ON r.url=d.url WHERE d.stage='detail' AND r.status<>'MATCHED' ORDER BY d.url,d.pid"):
                d=json.loads(result)
                if not d.get('identity_confirmed') or d.get('package_comparable'):continue
                n=json.loads(db.execute('SELECT body FROM source WHERE url=?',(url,)).fetchone()[0])
                raw=db.execute('SELECT body,at FROM details WHERE pid=?',(pid,)).fetchone()
                if not raw:continue
                p=json.loads(raw[0])
                yield [url,n.get('sku'),n.get('title'),n.get('brand'),n.get('listed_price_toman'),n.get('price_basis'),pid,'https://www.digikala.com/product/dkp-'+pid+'/',p.get('title_fa'),d.get('identity_basis'),d.get('brand_basis'),d.get('pack'),d.get('nob_pack'),d.get('dk_pack'),raw[1],*price_row(p),'Identity only; package/price basis not verified. Do not compare directly.']
        sheet('Identity_only',['nob_url','sku','nob_title','brand','nob_listed_price_toman','price_basis','dkp','dk_url','dk_title','identity_basis','brand_basis','pack_status','nob_pack','dk_pack','dk_at',*PRICE_COLS,'price_scope'],identity_only())
        def alternatives():
            for url,pid,kind,result,body,at,state in db.execute("SELECT a.url,a.pid,a.kind,a.result,d.body,d.at,r.status FROM v81_alternatives a LEFT JOIN details d ON d.pid=a.pid LEFT JOIN v8_results r ON r.url=a.url WHERE r.status<>'MATCHED' ORDER BY a.url,a.pid"):
                n=json.loads(db.execute('SELECT body FROM source WHERE url=?',(url,)).fetchone()[0]);d=json.loads(result)
                card=db.execute("SELECT card FROM pilot_hits WHERE url=? AND pid=? AND method='title'",(url,pid)).fetchone()[0];p=json.loads(body or card)
                yield [url,n.get('sku'),n.get('title'),n.get('brand'),state,pid,'https://www.digikala.com/product/dkp-'+pid+'/',p.get('title_fa'),d.get('dk_brand'),kind,d.get('pack'),d.get('nob_pack'),d.get('dk_pack'),d.get('conflicts'),d.get('unknown_qualifiers'),d.get('shared_qualifiers'),at,*(price_row(p) if body else [None]*9),num(nested(json.loads(card),'default_variant','price','selling_price'))/10 if num(nested(json.loads(card),'default_variant','price','selling_price')) else None,'Observed prices of this alternative DKP only; not exact-product prices. No extra detail request.']
        sheet('Alternative_prices',['nob_url','sku','nob_title','nob_brand','source_status','dkp','dk_url','dk_title','dk_brand','alternative_kind','pack_status','nob_pack','dk_pack','conflicts','unknown_qualifiers','shared_qualifiers','dk_at',*PRICE_COLS,'search_display_price_toman','price_scope'],alternatives())
        # Aggregate observed alternative listing/seller prices only within a known package count.
        # Keep distinct configurations out of the same range: related versions are per DKP only.
        def alternative_ranges():
            groups=defaultdict(list)
            for url,pid,kind,result,body,at in db.execute("SELECT a.url,a.pid,a.kind,a.result,d.body,d.at FROM v81_alternatives a JOIN details d ON d.pid=a.pid JOIN v8_results r ON r.url=a.url WHERE r.status<>'MATCHED'"):
                d=json.loads(result);p=json.loads(body);counts=d.get('dk_pack',[])
                if kind!='OTHER_BRAND' or d.get('pack_basis') not in ('explicit','inferred_single_component') or len(counts)!=1 or price_row(p)[2] is None:continue
                by={}
                for o in get_offers(p):by[o['seller_id']]=min(by.get(o['seller_id'],float('inf')),o['price'])
                groups[(url,counts[0],dump(d.get('dk_features') or {}))].append((pid,at,list(by.values()),d.get('pack_basis')))
            for (url,count,signature),records in sorted(groups.items()):
                n=json.loads(db.execute('SELECT body FROM source WHERE url=?',(url,)).fetchone()[0]);values=[v for _,_,vs,_ in records for v in vs]
                if values:yield [url,n.get('sku'),n.get('title'),count,len(records),len(values),min(values),statistics.median(values),max(values),[pid for pid,_,_,_ in records],min(at for _,at,_,_ in records),max(at for _,at,_,_ in records),'Lowest per seller per DKP; observed other-brand listings, not exact equivalents or profit estimates.',signature,sorted({basis for _,_,_,basis in records})]
        sheet('Alternative_ranges',['nob_url','sku','nob_title','dk_pack_count','priced_dkps','listing_seller_pairs','min_toman','median_toman','max_toman','dkps','oldest_price_at','newest_price_at','price_scope','technical_signature','pack_evidence'],alternative_ranges())
        def candidates():
            for url,pid,rank,card,body,at in db.execute("SELECT h.url,h.pid,h.rank,h.card,d.body,d.at FROM pilot_hits h LEFT JOIN details d ON d.pid=h.pid WHERE h.method='title' ORDER BY h.url,h.rank"):
                n=json.loads(db.execute('SELECT body FROM source WHERE url=?',(url,)).fetchone()[0]);p=json.loads(body or card);s=saved(db,url,pid,'summary') or {};f=saved(db,url,pid,'detail') or {};d=f or s
                missing=db.execute('SELECT reason FROM pilot_missing WHERE pid=?',(pid,)).fetchone()
                selected=db.execute('SELECT 1 FROM v8_results WHERE url=? AND pid=?',(url,pid)).fetchone() is not None
                yield [url,n.get('title'),n.get('brand'),pid,rank,'https://www.digikala.com/product/dkp-'+pid+'/',p.get('title_fa'),s.get('label'),f.get('label'),d.get('label') or 'NOT_EVALUATED',d.get('brand'),d.get('dk_brand'),d.get('part_type'),d.get('code'),d.get('shared_codes'),d.get('vehicle'),d.get('nob_vehicles'),d.get('dk_vehicles'),d.get('pack'),d.get('nob_pack'),d.get('dk_pack'),d.get('conflicts'),d.get('unknown_qualifiers'),d.get('shared_qualifiers'),d.get('nob_codes'),d.get('dk_codes'),d.get('pack_basis'),d.get('alternative'),p.get('specifications'),bool(body),missing[0] if missing else None,at,selected,*(price_row(p) if body else [None]*9),'',d.get('match_basis'),d.get('target_only_qualifiers'),d.get('nob_features'),d.get('dk_features'),d.get('brand_title_hint'),*classify(n.get('title')),*classify(p.get('title_fa')),d.get('nob_component_name'),d.get('dk_component_name'),d.get('identity_confirmed'),d.get('identity_basis'),d.get('package_comparable'),d.get('brand_basis'),cs.policy_for(db,url),d.get('isaco_short_code_hint'),d.get('effective_vehicle'),d.get('fitment_notes')]
        sheet('Candidates',['nob_url','nob_title','nob_brand','dkp','rank','dk_url','dk_title','summary_label','detail_label','decision','brand_evidence','dk_brand','part_type','code','shared_codes','vehicle','nob_vehicles','dk_vehicles','pack','nob_pack','dk_pack','conflicts','unknown_qualifiers','shared_qualifiers','nob_codes','dk_codes','pack_basis','alternative_kind','dk_specifications','detail_available','detail_error','dk_at','selected',*PRICE_COLS,'manual_review','match_basis','target_only_qualifiers','nob_features','dk_features','brand_title_hint','nob_type','nob_type_alias','dk_type','dk_type_alias','nob_component_name','dk_component_name','identity_confirmed','identity_basis','package_comparable','brand_basis','result_policy','isaco_short_code_hint','effective_vehicle','fitment_notes'],candidates())
        sheet('Search_log',['nob_url','method','params','organic_count','total_pages','at'],db.execute('SELECT * FROM pilot_searches ORDER BY url'))
        def offers():
            for pid,body in db.execute('SELECT pid,body FROM details ORDER BY pid'):
                selected=db.execute('SELECT 1 FROM v8_results WHERE pid=?',(pid,)).fetchone() is not None
                for o in get_offers(json.loads(body)):yield [pid,selected,o.get('seller_id'),o.get('seller'),o.get('offer_id'),o.get('price'),o.get('attributes'),o.get('warranty')]
        sheet('Offers',['dkp','selected','seller_id','seller','offer_id','price_toman','attributes','warranty'],offers());sheet('Requests',['id','run_id','kind','nob_url','dkp','method','transport','state','at','finished_at'],db.execute('SELECT * FROM pilot_requests ORDER BY id'));sheet('Errors',['at','stage','item','error'],db.execute('SELECT * FROM errors ORDER BY rowid'))
    tmp.replace(path);print('EXPORT '+str(path),flush=True)

def main():
    p=argparse.ArgumentParser(description='V8 title-only deterministic matching; no AI calls');p.add_argument('--nob-db',default='nob_available.sqlite');p.add_argument('--db',default='dk_catalog.sqlite');p.add_argument('--cache',default='dk_http_cache.sqlite');p.add_argument('--output',default='dk_catalog.xlsx');p.add_argument('--exclude-db',action='append',default=[],help='Exclude all source URLs in an earlier pilot database; repeatable');p.add_argument('--replay-db',action='append',default=[],help='Re-evaluate saved title hits offline; repeat for each prior pilot');p.add_argument('--fill-missing-details',action='store_true',help='During replay, fetch promising missing details; never repeat searches');p.add_argument('--add-new',type=int,default=0,help='Append this many unseen source URLs to replay; old URLs remain offline');p.add_argument('--limit',type=int,default=20);p.add_argument('--extend-to',type=int,default=None,help='Extend an existing same-policy database to this total source count; never redo completed products');p.add_argument('--delay',type=float,default=1);p.add_argument('--export-every',type=int,default=0,help='Export periodically; 0 exports only on exit (SQLite commits each product)');p.add_argument('--status',action='store_true');p.add_argument('--export-only',action='store_true');p.add_argument('--seed-only',action='store_true');p.add_argument('--adopt-db',help='Safely copy a previous V8 database once into the permanent catalog');m=p.add_mutually_exclusive_group();m.add_argument('--rematch-unmatched',action='store_true',help='Re-evaluate only non-matched results from older policies; resume safely');m.add_argument('--rematch-all',action='store_true',help='Re-evaluate all older-policy results including matched ones');m.add_argument('--rematch-last',type=int,help='Re-evaluate the last N imported sources, including matched ones, from stored data');m.add_argument('--rematch-affected',action='store_true',help='Re-evaluate only older-policy sources touched by evidence corrections, including affected matched rows; can extend catalog');m.add_argument('--resume-pending',action='store_true',help='Upgrade and finish only existing unfinished sources from saved searches');p.add_argument('--repair-known',action='store_true',help='With --resume-pending, additionally repair completed older matches blocked by V8.12 evidence');a=p.parse_args()
    mode='all' if a.rematch_all or a.rematch_last is not None or a.rematch_affected or a.resume_pending else 'unmatched' if a.rematch_unmatched else None
    if a.repair_known and not a.resume_pending:p.error('--repair-known requires --resume-pending')
    if a.resume_pending and (a.extend_to is not None or a.adopt_db or a.seed_only):p.error('--resume-pending never imports or extends sources')
    if a.rematch_affected and (a.adopt_db or a.seed_only):p.error('--rematch-affected requires an existing catalog, without adoption/seed-only')
    if a.rematch_last is not None and (a.rematch_last<=0 or a.extend_to is not None or a.adopt_db or a.seed_only):p.error('--rematch-last requires a positive count and an existing catalog, without adoption/extension/seed-only')
    if a.add_new<0 or (a.add_new and not a.replay_db and not (a.status or a.export_only)) or a.limit<0 or a.delay<1 or a.export_every<0:p.error('Invalid limit/delay/export interval (delay >= 1 second)')
    if a.fill_missing_details and not (a.replay_db or mode):p.error('--fill-missing-details requires replay or rematch')
    if (mode or a.adopt_db) and (a.replay_db or a.exclude_db or a.add_new or a.status or a.export_only):p.error('Adoption/rematch cannot be combined with replay/exclusions/add-new/status/export-only')
    if a.adopt_db and not mode:p.error('--adopt-db requires a rematch mode')
    if a.extend_to is not None:
        if a.extend_to<=0 or a.replay_db or a.exclude_db or a.add_new or a.status or a.export_only:
            p.error('--extend-to requires a positive total and cannot be combined with replay/exclusion/add-new/status/export-only')
        if not Path(a.db).is_file() and not a.adopt_db:p.error('--extend-to requires an existing database or --adopt-db')
    paths={Path(x).resolve() for x in (a.nob_db,a.db,a.cache,a.output)}
    if len(paths)!=4 or paths & {Path(x).resolve() for x in a.exclude_db+a.replay_db+([a.adopt_db] if a.adopt_db else [])}:p.error('Source, database, cache, output and import paths must be separate')
    if mode and not a.adopt_db and not Path(a.db).is_file():p.error('Rematch requires an existing database')
    adopted=False
    if a.adopt_db:
        try:adopted=cs.adopt_database(a.adopt_db,a.db)
        except (OSError,ValueError,sqlite3.Error) as e:p.error(str(e))
        if adopted:print('CATALOG adopted; original database retained as backup',flush=True)
    if (a.status or a.export_only) and not Path(a.db).is_file():p.error('Database does not exist')
    db=init(a.db);client=None;ready=False;rc=0
    try:
        prior=db.execute("SELECT v FROM config WHERE k='v8_policy'").fetchone()
        if not prior and db.execute('SELECT 1 FROM config LIMIT 1').fetchone():raise ValueError('Previous pipeline database: use a new --db')
        if prior and prior[0]!=POLICY and not mode:raise ValueError('Policy changed: use --rematch-unmatched or --rematch-all')
        if not prior and (a.status or a.export_only):raise ValueError('Not a V8 database')
        setup(db)
        if a.status:status(db);return 0
        if a.export_only:export(db,a.output);return 0
        if mode and not prior:raise ValueError('Rematch requires a V8 catalog')
        if prior and prior[0]!=POLICY and not adopted:
            print('BACKUP '+str(cs.backup_database(db,a.db)),flush=True)
        if a.resume_pending:
            repair=repair_candidates(db,POLICY,evaluate) if a.repair_known else []
            pending,corrected=prepare_resume(db,prior[0] if prior else None,POLICY,repair)
            print(f'RESUME pending={pending} repair_known={corrected} total={pending+corrected}; no new sources or title searches',flush=True)
        else:
            queued=cs.prepare(db,prior[0] if prior else None,POLICY,mode,recent_count=a.rematch_last,affected=a.rematch_affected)
            if mode:print(f'REMATCH queued_new={queued} mode={mode}; saved searches and details preserved',flush=True)
        if a.extend_to is not None:
            if not prior:raise ValueError('--extend-to requires a same-policy V8 database')
            existing=db.execute('SELECT count(*) FROM source').fetchone()[0]
            if a.extend_to<existing:raise ValueError('--extend-to cannot shrink the existing source set')
            snapshot=db.execute("SELECT v FROM config WHERE k='v8_snapshot'").fetchone()
            exclusions=json.loads(snapshot[0])['exclude'] if snapshot else []
            seed(db,a.nob_db,a.extend_to,exclusions,extend=True)
            total=db.execute('SELECT count(*) FROM source').fetchone()[0]
            if total<a.extend_to:print(f'WARNING: only {total} eligible sources available of requested {a.extend_to}',flush=True)
        elif a.replay_db:
            if a.exclude_db:raise ValueError('Replay cannot be combined with exclusions')
            replay_import(db,a.replay_db)
            base_count=db.execute('SELECT count(*) FROM v82_replay_sources').fetchone()[0]
            old_new=db.execute("SELECT v FROM config WHERE k='v82_add_new'").fetchone()
            if old_new and int(old_new[0])!=a.add_new:raise ValueError('Replay add-new count changed: use new database')
            with db:db.execute("INSERT OR IGNORE INTO config VALUES('v82_add_new',?)",(str(a.add_new),))
            if a.add_new:
                seed(db,a.nob_db,base_count+a.add_new,[])
                if db.execute('SELECT count(*) FROM source').fetchone()[0]!=base_count+a.add_new:print('WARNING: insufficient unseen available sources',flush=True)
        elif mode:pass
        elif db.execute("SELECT 1 FROM config WHERE k='v81_replay'").fetchone():raise ValueError('Replay database requires original --replay-db arguments or --extend-to')
        else:seed(db,a.nob_db,a.limit,a.exclude_db)
        ready=True
        if a.seed_only:export(db,a.output);return 0
        audit=Audit(db);client=None if (a.resume_pending or a.rematch_last is not None or (a.rematch_affected and a.extend_to is None) or (a.replay_db and not a.add_new)) and not a.fill_missing_details else Client(a.cache,a.delay,24*365,audit=audit.event);done=0
        def after():
            nonlocal done
            done+=1
            if a.export_every and done%a.export_every==0:export(db,a.output)
        run(db,client,audit,after,offline=bool(a.replay_db and not a.add_new) or a.rematch_last is not None or a.resume_pending,fill_missing_details=a.fill_missing_details,only_rematch=a.rematch_last is not None or a.resume_pending)
    except (Exception,KeyboardInterrupt) as e:
        rc=1;msg=str(e) or type(e).__name__;print('STOP: committed progress saved: '+msg,file=sys.stderr,flush=True)
        with db:db.execute('INSERT INTO errors VALUES(?,?,?,?)',(stamp(),'v8','run',msg))
    finally:
        if client is not None:
            client.s.close();client.db.close()
        if ready:
            try:export(db,a.output)
            except Exception as e:print('EXPORT FAILED: '+str(e),file=sys.stderr);rc=1
        db.close()
    return rc
