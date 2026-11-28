"""Select only stale results touched by the current/previous evidence corrections."""
import json,re
from v811_evidence import clean

# Old cohorts never received V8.9/V8.10. Include their relevant part families
# and manufacturer aliases as well as V8.11 belt/engine corrections.
LEGACY_TYPES={'thermostat','radiator_cap','coil','wiper','fan_motor','fan_assembly','fuel_pump','fuel_pump_head','starter_solenoid','crankshaft_sensor','oxygen_sensor','map_sensor','tmap_sensor'}
LEGACY_BRANDS={'iremco','emco','امکو','ایارامکو','ایارامکوiremco','اتحادموتور','ibbc','ایبیبیسی','یاتاقانبوشایران','یاتاقانبوشایرانibbc','بوشایران','psn','پایاصنعتنهاد','پایاصنعتنهادpsn'}
ENGINE=re.compile(r'(?<!\w)(?:tu\s*[35](?:\s*(?:p|a|plus|پلاس))?|xu\s*7(?:\s*(?:p|plus|پلاس))?|ef\s*7|m\s*15|xum)(?!\w)|(?<!\w)206\s+(?:تیپ|type)\s*[1-6](?!\w)')

def affected_scope(db,policy):
    key='v89_recent_scope:'+policy
    saved=db.execute('SELECT v FROM config WHERE k=?',(key,)).fetchone()
    if saved:
        data=json.loads(saved[0])
        if data.get('kind')!='affected':raise ValueError('Different rematch scope already fixed for this policy')
        return set(data['urls'])
    # A new affected upgrade starts from a completed catalog. On a restart the
    # saved scope is reused, including when fresh products are now pending.
    if db.execute('SELECT 1 FROM source WHERE url NOT IN (SELECT url FROM v8_results) LIMIT 1').fetchone():
        raise ValueError('Finish existing pending sources before starting an affected upgrade')
    selected=[]
    for url,body,state,old in db.execute('SELECT s.url,s.body,r.status,p.policy FROM source s JOIN v8_results r ON r.url=s.url JOIN v88_result_policy p ON p.url=s.url ORDER BY s.rowid'):
        if old==policy:continue
        n=json.loads(body);title=clean(n.get('title'));brand=clean(n.get('filter_brand') or n.get('brand')).replace(' ','').replace('آ','ا')
        legacy=not old.startswith('v8.10-')
        include=bool(ENGINE.search(title) or re.search(r'(?<!\w)تسمه(?!\w)',title))
        if legacy and brand in LEGACY_BRANDS:include=True
        for stage,raw,has_detail in db.execute("SELECT d.stage,d.result,EXISTS(SELECT 1 FROM details x WHERE x.pid=d.pid) FROM v8_decisions d WHERE d.url=?",(url,)):
            d=json.loads(raw);types={d.get('nob_type'),d.get('dk_type')}
            if types&{'belt','timing_belt'}:include=True
            if legacy and types&LEGACY_TYPES:include=True
            if 'engine' in (d.get('nob_features') or {}) or 'engine' in (d.get('dk_features') or {}):include=True
            if state!='MATCHED' and stage=='summary' and not has_detail and d.get('brand')=='same' and d.get('part_type')=='same' and d.get('vehicle')=='compatible' and not d.get('conflicts'):include=True
        if include:
            if not db.execute("SELECT 1 FROM pilot_searches WHERE url=? AND method='title'",(url,)).fetchone():raise ValueError('Missing stored title search for '+url)
            selected.append(url)
    db.execute('INSERT INTO config VALUES(?,?)',(key,json.dumps({'kind':'affected','count':len(selected),'urls':selected},ensure_ascii=False)))
    return set(selected)
