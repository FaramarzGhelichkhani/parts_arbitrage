"""Per-brand diagnostics from committed decisions; no matching or HTTP calls."""
import json
from collections import Counter, defaultdict

COLUMNS=['scope','brand','source_count','matched','match_rate_percent','unmatched','pending','identity_only','same_brand_candidate','same_brand_and_part','same_brand_part_fitment','no_recorded_conflict','package_comparable','unknown_brand_part_fitment','no_same_brand_candidate','promising_without_detail','result_policies']


def diagnostics(db,policy,brand_key):
    row=db.execute('SELECT v FROM config WHERE k=?',('v89_recent_scope:'+policy,)).fetchone()
    data=json.loads(row[0]) if row else {}
    recent=set(data.get('urls',[]))
    scoped_label={'affected':'AFFECTED','pending':'PENDING_UPGRADE'}.get(data.get('kind'),'RECENT')
    # Prefer the detail decision for each candidate; summary is used only if detail
    # has not been evaluated. These counters are source-level and overlap.
    candidates=defaultdict(list)
    for url,pid,stage,result in db.execute("SELECT d.url,d.pid,d.stage,d.result FROM v8_decisions d WHERE d.stage='detail' OR (d.stage='summary' AND NOT EXISTS (SELECT 1 FROM v8_decisions f WHERE f.url=d.url AND f.pid=d.pid AND f.stage='detail'))"):
        candidates[url].append((stage,json.loads(result)))
    groups=defaultdict(Counter); policies=defaultdict(Counter)
    for url,body,state,version in db.execute('SELECT s.url,s.body,r.status,p.policy FROM source s LEFT JOIN v8_results r ON r.url=s.url LEFT JOIN v88_result_policy p ON p.url=s.url'):
        n=json.loads(body); brand=brand_key(n.get('filter_brand') or n.get('brand') or '') or 'UNKNOWN'
        states=candidates.get(url,[]); ds=[d for _,d in states]
        same=[d for d in ds if d.get('brand')=='same']; part=[d for d in same if d.get('part_type')=='same']; fit=[d for d in part if d.get('vehicle')=='compatible']; clean=[d for d in fit if not d.get('conflicts')]
        flags={'source_count':1,'matched':state=='MATCHED','pending':state is None,'unmatched':state is not None and state!='MATCHED'}
        if flags['unmatched']:
            flags.update(identity_only=any(d.get('identity_confirmed') and not d.get('package_comparable') for d in ds),same_brand_candidate=bool(same),same_brand_and_part=bool(part),same_brand_part_fitment=bool(fit),no_recorded_conflict=bool(clean),package_comparable=any(d.get('package_comparable') or d.get('pack')=='same' for d in clean),unknown_brand_part_fitment=any(d.get('brand')=='unknown' and d.get('part_type')=='same' and d.get('vehicle')=='compatible' for d in ds),no_same_brand_candidate=not same,promising_without_detail=any(stage=='summary' and d.get('brand')=='same' and d.get('part_type')=='same' and d.get('vehicle')=='compatible' and not d.get('conflicts') for stage,d in states))
        for scope in ('ALL',scoped_label) if url in recent else ('ALL',):
            k=(scope,brand);groups[k].update({k:int(v) for k,v in flags.items()});policies[k][version or 'PENDING']+=1
    for k,c in sorted(groups.items(),key=lambda x:(x[0][0],-x[1]['source_count'],x[0][1])):
        yield [*k,c['source_count'],c['matched'],round(100*c['matched']/c['source_count'],2),*[c[col] for col in COLUMNS[5:-1]],dict(policies[k])]
