"""Read and normalize the actual phase-2 Nob database, without modifying it."""
import json, re, sqlite3, math, ast
from pathlib import Path
from dk_api import norm, compact

VERSION=6

def specs_dict(value):
    if isinstance(value,str):
        try:value=json.loads(value)
        except (ValueError,TypeError):return {}
    if isinstance(value,dict):return value
    if isinstance(value,list):return {str(x[0]):x[1] for x in value if isinstance(x,(list,tuple)) and len(x)>=2}
    return {}

def clean_brand(v):
    s=str(v or '').strip()
    if s.startswith('['):
        try:
            a=ast.literal_eval(s)
            if isinstance(a,list) and len(a)==1:s=str(a[0])
            else:return ''
        except (SyntaxError,ValueError):return ''
    return s.strip()

def normalize(n):
    n=dict(n); specs=specs_dict(n.get('specifications')); title=str(n.get('title') or '')
    raw=clean_brand(n.get('brand')); n.setdefault('brand_raw',n.get('brand')); n['compatibility_raw']=n.get('compatibility')
    vehicle_brand=next((str(v) for k,v in specs.items() if norm(k)=='برند خودرو'),'')
    vehicle_model=next((str(v) for k,v in specs.items() if norm(k)=='مدل خودرو'),'')
    n['vehicle_brand']=vehicle_brand; n['vehicle_model']=vehicle_model
    if n.get('brand_schema_version')==1:
        # Upstream has resolved the part brand; never undo its conflict guard.
        if vehicle_model:n['compatibility']=vehicle_model
        elif vehicle_brand and norm(n.get('compatibility'))==norm(vehicle_brand):n['compatibility']=''
        if n.get('brand_conflict'):n['filter_brand']=''
        if not n.get('price_basis'):n['price_basis']='unknown'
        return n
    explicit=re.split(r'\s+برند\s*[:：]?\s+',title)
    brand=''; evidence='unknown'
    if len(explicit)>1 and explicit[-1].strip():brand=explicit[-1].strip(); evidence='title_brand_suffix'
    else:
        part=next((clean_brand(v) for k,v in specs.items() if norm(k) in ('برند قطعه','برند محصول','برند سازنده','سازنده قطعه','برند','سازنده')), '')
        if part:brand=part;evidence='explicit_part_spec'
        elif raw and vehicle_brand and norm(raw)!=norm(vehicle_brand) and not re.search(r'[,،]',raw):brand=raw;evidence='catalog_brand_not_vehicle_brand'
        elif raw and not vehicle_brand and not re.search(r'[,،]',raw):brand=raw;evidence='catalog_brand_unverified'
    n['brand']=brand; n['brand_evidence']=evidence
    # Catalog brand without independent evidence is never used as hard filter.
    n['filter_brand']=brand if evidence in ('title_brand_suffix','explicit_part_spec','catalog_brand_not_vehicle_brand') else ''
    if vehicle_model:n['compatibility']=vehicle_model
    elif vehicle_brand and norm(n.get('compatibility'))==norm(vehicle_brand):n['compatibility']=''
    # Never assume that the site quotes per piece. Preserve only actual recorded evidence.
    if not n.get('price_basis'):n['price_basis']='unknown'
    return n

def read_source(path):
    """Support phase 2 results table and older V1 catalog schema; read committed rows only."""
    path=Path(path).resolve()
    if not path.is_file():raise FileNotFoundError(f'Nob database not found: {path}')
    db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=30)
    try:
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'results' in tables:
            rows=db.execute("SELECT url,data FROM results WHERE status='available' ORDER BY rowid")
        elif {'inventory','tasks'}<=tables:
            rows=db.execute("SELECT i.url,i.detail FROM inventory i JOIN tasks t ON t.url=i.url AND t.kind='product' WHERE t.status='done' AND i.detail IS NOT NULL ORDER BY i.rowid")
        else:raise ValueError('Unsupported Nob database: expected phase-2 results(url,status,data)')
        for url,body in rows:
            n=json.loads(body)
            p=n.get('listed_price_toman')
            if n.get('stock')!='available' or n.get('status','available')!='available' or not isinstance(p,(int,float)) or isinstance(p,bool) or not math.isfinite(p) or p<=0 or not n.get('title'):continue
            n['url']=url
            yield url,normalize(n)
    finally:db.close()
