"""Conservative DK brand mapping from observed API facets; no fuzzy cross-brand aliases."""
import json
from functools import lru_cache
from pathlib import Path
from dk_api import compact

# Explicit spelling aliases, not interchangeable manufacturers/distributors.
ALIASES = {
    'iremco': ['آی آر امکو','ای ار امکو','آی ار امکو','ای آر امکو','امکو','EMCO','اتحاد موتور','آی آر امکو IREMCO','ای ار امکو IREMCO','امکو IREMCO'],
    'ibbc': ['آی بی بی سی','ای بی بی سی','یاتاقان بوش ایران','بوش ایران','یاتاقان بوش ایران (IBBC)','آی بی بی سی (IBBC)','یاتاقان بوش ایران IBBC'],
    'psn': ['پایا صنعت نهاد','پایا صنعت نهاد (PSN)','پایا صنعت نهاد PSN','پی اس ان'],
    'ngk': ['ان جی کی', 'ان جی کا'],
    'isaco': ['ایساکو'],
    'eyquem': ['اکیوم', 'ایکیوم'],
    'ezam': ['عظام'],
    'crouse': ['کروز','کروز پلاس','کروز +','crouse plus','crouse+'],
}

def key(s):
    k=compact(s).replace('آ','ا')
    return k

def brand_names(name):
    """Expand only an explicitly registered manufacturer name; never fuzzy prefixes."""
    raw=str(name or '').strip()
    if not raw:return set()
    k=key(raw)
    for canon,aa in ALIASES.items():
        group={canon,*aa}
        if k in {key(x) for x in group}:return group|{raw}
    return {raw}

def same_manufacturer(a,b):
    return bool({key(x) for x in brand_names(a)} & {key(x) for x in brand_names(b)})

def canonical_brand(name):
    k=key(name)
    for canon,aa in ALIASES.items():
        if k in {key(x) for x in [canon,*aa]}:return canon.upper()
    return str(name or '').strip()

def keys(b):
    fields=[b.get('title_fa'),b.get('title_en'),b.get('code')]
    fa,en=fields[:2]
    if fa and en: fields.extend([fa+' '+en,en+' '+fa])
    for canon, aliases in ALIASES.items():
        if {key(x) for x in [canon,*aliases]} & {key(x) for x in fields if x}:
            fields.extend(aliases)
            if en: fields.extend(a+' '+en for a in aliases)
    return {key(x) for x in fields if x}

@lru_cache(maxsize=4096)
def cached_keys(body):return keys(json.loads(body))

def store(db,items):
    for b in items:
        if not isinstance(b,dict) or not isinstance(b.get('id'),int) or not b.get('title_fa'):continue
        clean={k:b.get(k) for k in ('id','title_fa','title_en','code')}
        db.execute('INSERT INTO brands VALUES(?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body',(b['id'],json.dumps(clean,ensure_ascii=False)))

def initialize(db):
    db.executescript('''CREATE TABLE IF NOT EXISTS brands(id INTEGER PRIMARY KEY,body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS brand_plan(url TEXT PRIMARY KEY,brand_id INTEGER NOT NULL,reason TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS brand_ids_plan(url TEXT PRIMARY KEY,ids TEXT NOT NULL);''')
    if not db.execute('SELECT 1 FROM brands LIMIT 1').fetchone():
        with db:store(db,json.loads(Path(__file__).with_name('brand_seed.json').read_text(encoding='utf-8')))

def harvest(db,data):
    for w in data.get('widgets',[]):
        if w.get('type')!='vertical_product_listing': continue
        b=(w.get('data') or {}).get('filters',{}).get('brands') or {}
        for field in ('options','top_options'):store(db,b.get(field) or [])

def resolve(db,brand):
    k=key(brand)
    if not k or k in {key('متفرقه'),key('miscellaneous'),key('بدون برند')}:return 0,'unknown_or_generic'
    hits=[id for id,body in db.execute('SELECT id,body FROM brands') if k in cached_keys(body) and id!=719]
    if len(hits)==1:return hits[0],'exact_brand_alias'
    return 0,'ambiguous' if hits else 'not_in_registry'


def resolve_ids(db,brand):
    k=key(brand)
    if not k or k in {key('متفرقه'),key('miscellaneous'),key('بدون برند')}:return [],'unknown_or_generic'
    hits=[json.loads(body) for _,body in db.execute('SELECT id,body FROM brands ORDER BY id') if k in cached_keys(body) and json.loads(body)['id']!=719]
    if len(hits)==1:return [hits[0]['id']],'exact_brand_alias'
    identities={(key(x.get('title_fa')),key(x.get('title_en'))) for x in hits}
    if len(hits)>1 and len(identities)==1 and all(next(iter(identities))):
        return [x['id'] for x in hits],'same_bilingual_name_multiple_ids'
    return [],'ambiguous' if hits else 'not_in_registry'
