"""Conservative vehicle facet resolution; unknown/ambiguous inputs never guessed."""
import json,re
from functools import lru_cache
from pathlib import Path
from dk_api import norm

# Explicit synonyms only; not interchangeable models or engines.
ALIASES={'Renault-L90':['ال 90','ال90','ال ۹۰','L90','L 90','تندر 90','تندر90','تندر ال 90','تندر ال L90','رنو تندر 90'], 'Peugeot-206':['پژو206','206'], 'Peugeot-405':['پژو405','405'], 'Peugeot-207':['پژو207','207'], 'Dongfeng-H30-Cross':['H30 کراس','اچ 30 کراس'], 'Dongfeng-HC-Cross':['HC کراس'], 'samand-LX':['سمند ال ایکس'], 'dena-plus':['دناپلاس'], 'Peugeot-206-sedan':['پژو 206 صندوقدار']}
# Do not match bare numerical tokens (may be part numbers), general vehicle classes or makes.
GENERIC={'EF7','TU5','XU7','TU3','M15','تمام خودروها','تمامی خودروها','خودروهای سواری','خودروهای سایپا','خودروهای ایران خودرو','خودروهای دوگانه سوز انژکتوری','ام وی ام','cars','all cars','mvm','saipa','iran khodro','پژو','رنو','سایپا','ایران خودرو','تویوتا','نیسان','هیوندای','کیا','مزدا','وانت پیکاپ'}

ALIASES.update({'Rd':['آردی','آر دی','RD'],'Roa':['روآ','روا'],'samand-soren':['سورن'],'Saipa-Pride-111':['پراید 111'],'Saipa-Pride-131':['پراید 131'],'Saipa-Pride-132':['پراید 132'],'Saipa-Pride-141':['پراید 141'],'saipa-pride-151-pickup':['پراید 151'],'Pride-Van':['پراید وانت'],'Peugeot-206-sedan':['پژو 206 صندوقدار','206 صندوقدار','206 صندوق دار'],'Peugeot-ELX':['پارس ELX']})

def normalized(s):return norm(s).replace('آ','ا')
def store(db,items):
    for x in items:
        if not isinstance(x,dict) or not isinstance(x.get('id'),int) or not x.get('title_fa'):continue
        clean={k:x.get(k) for k in ('id','title_fa','title_en')}
        db.execute('INSERT INTO vehicles VALUES(?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body',(x['id'],json.dumps(clean,ensure_ascii=False)))

def initialize(db):
    db.executescript('''CREATE TABLE IF NOT EXISTS vehicles(id INTEGER PRIMARY KEY,body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS vehicle_plan(url TEXT PRIMARY KEY,vehicle_id INTEGER NOT NULL,reason TEXT NOT NULL,evidence TEXT NOT NULL);''')
    if not db.execute('SELECT 1 FROM vehicles LIMIT 1').fetchone():
        with db:store(db,json.loads(Path(__file__).with_name('vehicle_seed.json').read_text(encoding='utf-8')))

def harvest(db,data):
    for w in data.get('widgets',[]):
        if w.get('type')!='vertical_product_listing':continue
        f=(w.get('data') or {}).get('filters',{}).get('attribute_1008') or {}
        for k in ('options','top_options'):store(db,f.get(k) or [])

@lru_cache(maxsize=4096)
def patterns(vid,body):
    b=json.loads(body); fa=normalized(b.get('title_fa')); en=b.get('title_en') or ''
    generic={normalized(x) for x in GENERIC}
    if fa in generic or fa.startswith('خودروهای ') or not fa:return []
    names={normalized(x) for x in [b.get('title_fa'),en,*ALIASES.get(en,[]),*({74011:['206 تیپ 2'],74012:['206 تیپ 5']}.get(vid,[]))] if x}
    return [(name,re.compile(r'(?<!\w)'+re.escape(name)+r'(?!\w)')) for name in sorted(names) if name and name not in generic and not name.isdigit() and len(name)>=3]

def matches(db,text):
    text=normalized(text); hits=[]
    if not text:return hits
    for vid,body in db.execute('SELECT id,body FROM vehicles'):
        for name,pattern in patterns(vid,body):
            for m in pattern.finditer(text):hits.append((m.start(),m.end(),vid,name))
    return [h for h in hits if not any(j[0]<=h[0] and j[1]>=h[1] and j[1]-j[0]>h[1]-h[0] for j in hits)]

def resolve(db,n):
    from nob_source import specs_dict
    title=re.split(r'\s+برند\s*[:：]?\s+',str(n.get('title') or ''),maxsplit=1)[0]
    # Avoid treating explicit part codes as car model names.
    title=re.sub(r'\bکد\s*[:：]?\s*[A-Za-z0-9./-]+',' ',title)
    specs=specs_dict(n.get('specifications'))
    model=str(n.get('vehicle_model') or next((v for k,v in specs.items() if norm(k)=='مدل خودرو'),''))
    compat=str(n.get('compatibility') or '')
    # Only structured model field permits bare Peugeot model numbers.
    def structured(v):
        v=normalized(v)
        v=re.sub(r'(?<!\w)(206|207|405)(?!\w)',lambda m: m.group(0) if v[:m.start()].rstrip().endswith('پژو') else 'پژو '+m.group(0),v)
        return v
    if re.search(r'(?<!\w)206\s+تیپ\s*[36](?!\w)',normalized(title+' '+model)):return 0,'unsupported_specific_trim',title+' | '+model
    th=matches(db,title); ti={h[2] for h in th}
    mh=matches(db,structured(model)) if model else []
    mi={h[2] for h in mh}
    # An explicit title can narrow a broader compatibility list, but not contradict a single model.
    if len(ti)==1:
        vid=next(iter(ti))
        if mi and vid not in mi:return 0,'title_model_conflict',title+' | '+model
        return vid,'explicit_title',', '.join(sorted({h[3] for h in th}))
    if len(ti)>1:return 0,'ambiguous_title',title
    if len(mi)==1:return next(iter(mi)),'structured_model',model
    if len(mi)>1:return 0,'ambiguous_model',model
    # Unrecognized specific structured model should not be guessed from broader compatibility.
    if model:return 0,'unresolved_structured_model',model
    ch=matches(db,compat); ci={h[2] for h in ch}
    if len(ci)==1:return next(iter(ci)),'explicit_compatibility',compat
    return 0,'ambiguous_compatibility' if ci else 'unknown',compat
