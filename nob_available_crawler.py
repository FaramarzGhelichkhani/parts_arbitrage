#!/usr/bin/env python3
"""Phase 2: read nob_catalog.xlsx, fetch candidate product pages, resume via SQLite.
No category crawl. Only confirmed available products with explicit toman price enter Available.
"""
import argparse, json, re, sqlite3, time, os
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import urlparse, urljoin
from pathlib import Path
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup
from openpyxl import load_workbook, Workbook
from openpyxl.utils import get_column_letter

DIGITS = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')
HOSTS = {'nobparts.com','www.nobparts.com'}

def clean(x):
    return re.sub(r'\s+', ' ', str(x or '').replace('\u200c',' ').replace('ي','ی').replace('ك','ک')).strip()
def norm(x): return clean(x).translate(DIGITS)
def utc(): return datetime.now(timezone.utc).isoformat()
def valid_url(url):
    u=urlparse(url); return u.scheme=='https' and u.hostname in HOSTS and not u.username and not u.password

BRAND_SCHEMA_VERSION = 1
PART_BRAND_KEYS = {'برند قطعه','برند محصول','برند سازنده','سازنده قطعه','برند','سازنده','نام سازنده','تولید کننده','تولیدکننده'}

def resolve_part_brand(title, specs, manufacturer='', jsonld_brand='', legacy_raw=''):
    """Never promote vehicle metadata to part brand; preserve provenance."""
    if isinstance(specs,str):
        try: specs=json.loads(specs)
        except (ValueError,TypeError): specs={}
    specs=specs if isinstance(specs,dict) else {}
    def key(v): return norm(v).rstrip(':：').strip()
    vehicle=next((clean(v) for k,v in specs.items() if key(k)=='برند خودرو'),'')
    model=next((clean(v) for k,v in specs.items() if key(k)=='مدل خودرو'),'')
    def single(v):
        if not isinstance(v,str): return ''
        v=clean(v)
        return v if v and not re.search(r'[,،;؛]|^\[',v) and norm(v).lower() not in {'نامشخص','متفرقه','unknown','none','-'} else ''
    vehicle_keys={norm(x).casefold() for x in re.split(r'[,،;؛]',vehicle) if clean(x)}
    vehicle_keys.add(norm(vehicle).casefold())
    explicit=[single(v) for k,v in specs.items() if key(k) in PART_BRAND_KEYS]
    explicit=list(dict.fromkeys(v for v in explicit if v))
    m=re.search(r'(?:^|\s)برند(?:\s*[:：]\s*|\s+)(.+)$',clean(title))
    suffix=single(m.group(1)) if m else ''
    # Explicit brand suffix is stronger than vehicle metadata. Do not infer a
    # brand from a car name or the old broad-regex value.
    genuine=re.search(r'\bاصل\s+([^()]+?)\s+([A-Za-z0-9-]*\d[A-Za-z0-9-]*)\s*\(Genuine Parts\)\s*$',norm(title),re.I)
    branded=single(genuine.group(1)) if genuine else ''
    brand=''; evidence='unknown'; conflict=False
    if suffix or branded:
        brand=suffix or branded; evidence='title_brand_suffix' if suffix else 'title_explicit_genuine_brand'
        conflict=any(norm(v).casefold()!=norm(brand).casefold() for v in explicit)
    elif len(explicit)==1: brand=explicit[0]; evidence='explicit_part_spec'
    elif len(explicit)>1: conflict=True; evidence='conflicting_part_specs'
    else:
        candidates=[(single(manufacturer),'manufacturer_markup'),(single(jsonld_brand),'jsonld_brand')]
        candidates=[(v,e) for v,e in candidates if v and norm(v).casefold() not in vehicle_keys]
        if candidates:
            brand,evidence=candidates[0]
            conflict=any(norm(v).casefold()!=norm(brand).casefold() for v,e in candidates[1:])
    return dict(brand=brand,brand_raw=legacy_raw,brand_evidence=evidence,
                brand_conflict=conflict,filter_brand=brand if not conflict else '',
                vehicle_brand=vehicle,vehicle_model=model,brand_schema_version=BRAND_SCHEMA_VERSION)

def repair_brands(db, db_path):
    """Upgrade saved rows in one transaction, without re-crawling or changing prices."""
    changes=[]; counts=Counter()
    for url,body in db.execute("SELECT url,data FROM results WHERE status!='error'"):
        d=json.loads(body)
        if d.get('brand_schema_version')==BRAND_SCHEMA_VERSION: continue
        fixed=resolve_part_brand(d.get('title',''),d.get('specifications',{}),legacy_raw=d.get('brand_raw',d.get('brand','')))
        d.update(fixed); changes.append((json.dumps(d,ensure_ascii=False),url))
        counts['resolved' if fixed['filter_brand'] else 'needs_review']+=1
    if changes:
        import tempfile
        fd,name=tempfile.mkstemp(prefix=Path(db_path).name+'.before-brand-fix-',suffix='.sqlite',dir=Path(db_path).resolve().parent)
        os.close(fd)
        backup=sqlite3.connect(name)
        try: db.backup(backup)
        finally: backup.close()
        with db: db.executemany('UPDATE results SET data=? WHERE url=?',changes)
        print('Backup:',name,flush=True)
    print('Brand repair:',len(changes),dict(counts),flush=True)
    return len(changes)

def candidates(path, include_unknown=True):
    wb=load_workbook(path,read_only=True,data_only=True)
    try:
        rows=wb['All_inventory'].values
        keys=list(next(rows)); required={'url','listing_stock','listing_title','listing_price','sku'}
        if not required.issubset(keys): raise ValueError(f'Missing columns: {required-set(keys)}')
        counts=Counter(); out={}
        allowed={'priced','unknown'} if include_unknown else {'priced'}
        for vals in rows:
            r=dict(zip(keys,vals)); state=clean(r['listing_stock']); counts[state]+=1
            url=clean(r['url'])
            if state in allowed and valid_url(url): out.setdefault(url,r)
        return list(out.values()),counts
    finally: wb.close()

def text(node): return clean(node.get_text(' ',strip=True)) if node else ''
def visible(node):
    if node is None: return False
    for p in [node,*node.parents]:
        if not getattr(p,'attrs',None): continue
        style=re.sub(r'\s+','',p.get('style','').lower())
        if p.has_attr('hidden') or p.get('aria-hidden')=='true' or 'display:none' in style or 'visibility:hidden' in style or set(p.get('class',[])) & {'hidden','d-none','hide'}: return False
    return True

def first(root, selectors):
    for sel in selectors:
        for n in root.select(sel):
            if visible(n) and text(n): return text(n)
    return ''

def amount(value):
    s=norm(value); m=re.search(r'(?<![\d.])([0-9][0-9,٬،\s]*)(?:\.0+)?\s*(تومان|تومن|ریال|IRR|IRT)\b',s,re.I)
    if not m: return None
    n=int(re.sub(r'[^0-9]','',m.group(1)))
    if m.group(2).upper() in {'ریال','IRR'}: return n//10 if n%10==0 and n>0 else None
    return n if n>0 else None

def json_products(soup):
    def walk(v):
        if isinstance(v,dict):
            typ=v.get('@type',[]); typ=[typ] if isinstance(typ,str) else typ
            if 'Product' in typ: yield v
            for k in ('@graph','mainEntity','itemListElement','item'): yield from walk(v.get(k))
        elif isinstance(v,list):
            for i in v: yield from walk(i)
    for tag in soup.select('script[type="application/ld+json"]'):
        try: yield from walk(json.loads(tag.string or tag.get_text()))
        except (ValueError,TypeError): continue

def parse(html,url,row):
    soup=BeautifulSoup(html,'html.parser')
    root=soup.select_one('.product-details-page, .product-details, [itemtype$="/Product"]')
    ld=list(json_products(soup)); prod=ld[0] if len(ld)==1 else {}
    if root is None and not prod: raise ValueError('Product page container/JSON-LD not found')
    root=root or soup
    title=first(root,['.product-name h1','h1']) or clean(prod.get('name'))
    if not title: raise ValueError('Product title not found')
    overview=root.select_one('.overview, .product-essential') or root
    # Product-local evidence only; never scan recommendations or full page for stock/price.
    stock_txt=first(overview,['.stock .value','.availability .value','.stock','.availability','.stock-status'])
    offers=prod.get('offers',{}); offers=offers if isinstance(offers,list) else [offers]
    offers=[o for o in offers if isinstance(o,dict)]
    statuses={str(o.get('availability','')).rsplit('/',1)[-1].lower() for o in offers if o.get('availability')}
    neg=bool(re.search(r'ناموجود|عدم موجودی|موجود نیست|اتمام موجودی|out of stock|sold out',stock_txt,re.I)) or bool(statuses & {'outofstock','soldout','discontinued','preorder','backorder','presale'})
    pos=(not bool(re.search(r'ناموجود|عدم موجودی|موجود نیست|اتمام موجودی|out of stock|sold out',stock_txt,re.I)) and bool(re.search(r'(?<!نا)موجود(?:\s|$|:)|in stock',stock_txt,re.I))) or 'instock' in statuses
    buttons=overview.select('button.add-to-cart-button,input.add-to-cart-button,button[id^="add-to-cart-button"],input[id^="add-to-cart-button"]')
    cart=any(visible(b) and not b.has_attr('disabled') and b.get('aria-disabled')!='true' and 'disabled' not in b.get('class',[]) for b in buttons)
    if neg and (pos or cart): stock='unknown'
    elif neg: stock='unavailable'
    elif pos or cart: stock='available'
    else: stock='unknown'
    price_text=first(overview,['.product-price .price-value','.product-price span[id^="price-value"]','.product-price','.actual-price'])
    price=amount(price_text)
    if price is None:
        parent_price=first(overview,['.product-price'])
        if parent_price and amount(parent_price) is not None:
            price_text=parent_price; price=amount(parent_price)
    old_text=first(overview,['.old-product-price','.old-price'])
    old=amount(old_text)
    # Explicit JSON-LD currency only; never assume rial/toman from a bare number.
    if price is None and len(offers)==1:
        o=offers[0]; currency=clean(o.get('priceCurrency')).upper()
        try:
            from decimal import Decimal
            p=Decimal(str(o.get('price'))); p=p/10 if currency=='IRR' else p
            if currency in {'IRR','IRT'} and p>0 and p==p.to_integral_value(): price=int(p)
        except Exception: pass
    sku=first(overview,['.sku .value']) or clean(prod.get('sku'))
    expected=clean(row.get('sku'))
    if sku and expected and norm(sku)!=norm(expected): raise ValueError(f'SKU mismatch: {sku} != {expected}')
    specs={}
    for tr in root.select('.product-specs-box tr,.product-specification tr,.product-specs tr,.specification-table tr'):
        cells=tr.select('th,td')
        if len(cells)>=2 and text(cells[0]): specs[text(cells[0])]=text(cells[1])
    for li in root.select('.product-specs-box .specification-item'):
        k=first(li,['.name','.label']); v=first(li,['.value']);
        if k and v: specs[k]=v
    def spec(pattern): return next((v for k,v in specs.items() if re.search(pattern,k,re.I)), '')
    manufacturer=first(overview,['.manufacturers .value','.manufacturer .value','[itemprop="brand"]'])
    b=prod.get('brand'); jsonld_brand=clean(b.get('name')) if isinstance(b,dict) else clean(b)
    brand_fields=resolve_part_brand(title,specs,manufacturer,jsonld_brand,manufacturer or spec(r'برند|سازنده') or jsonld_brand)
    code=first(overview,['.manufacturer-part-number .value']) or clean(prod.get('mpn')) or spec(r'کد فنی|شماره فنی|کد سازنده|شماره قطعه')
    title_code=''; m=re.search(r'\bکد\s*[:：]?\s*([A-Za-z0-9][A-Za-z0-9./-]{2,})',norm(title));
    if m: title_code=m.group(1)
    short=first(root,['.short-description']); desc=first(root,['.full-description','[itemprop="description"]']) or clean(prod.get('description'))
    compat=spec(r'خودرو|سازگاری|مناسب برای|مناسب با')
    if not compat:
        m=re.search(r'مناسب\s*(?:برای|با)\s*([^\n]+?)(?=\s+گارانتی|\s+نمایش محصول|$)',short or clean(row.get('listing_text')))
        if m: compat=m.group(1).strip()
    qty=None; m=re.search(r'(\d+)\s*(?:عددی|عدد\s+در\s+بسته)',norm(title));
    if m: qty=int(m.group(1))
    elif re.search(r'چهار\s*عددی',title): qty=4
    elif re.search(r'دو\s*عددی',title): qty=2
    elif re.search(r'سه\s*عددی',title): qty=3
    elif re.search(r'شش\s*عددی',title): qty=6
    images=prod.get('image',[]); images=[images] if isinstance(images,str) else images if isinstance(images,list) else []
    images=[urljoin(url,i) for i in images if isinstance(i,str)]
    for img in root.select('.gallery img,.picture img'):
        src=img.get('data-src') or img.get('src');
        if src: images.append(urljoin(url,src))
    status='available' if stock=='available' and price else 'unavailable' if stock=='unavailable' else 'review'
    return dict(url=url,title=title,sku=sku or expected,**brand_fields,manufacturer_code=code,title_code=title_code,stock=stock,listed_price_toman=price,list_price_toman=old,title_piece_count=qty,price_basis='unknown',piece_price_toman=None,compatibility=compat,warranty=spec(r'گارانتی|ضمانت'),specifications=json.dumps(specs,ensure_ascii=False),description=desc,short_description=short,images='\n'.join(dict.fromkeys(images)),stock_evidence=f'{stock_txt} | JSON-LD: {sorted(statuses)} | active_cart={cart}',price_evidence=price_text,listing_price=row.get('listing_price'),listing_stock=row.get('listing_stock'),categories=row.get('categories'),checked_at=utc(),status=status,error='')

FIELDS=['url','title','sku','brand','brand_raw','brand_evidence','brand_conflict','filter_brand','vehicle_brand','vehicle_model','brand_schema_version','manufacturer_code','title_code','stock','listed_price_toman','list_price_toman','title_piece_count','price_basis','piece_price_toman','compatibility','warranty','specifications','description','short_description','images','stock_evidence','price_evidence','listing_price','listing_stock','categories','checked_at','status','error']
def export(db,path,urls):
    wb=Workbook(); summary=wb.active; summary.title='Summary'; summary.append(['status','count']); counts=Counter()
    sheets={k:wb.create_sheet(v) for k,v in [('available','Available'),('review','Needs_review'),('unavailable','Unavailable'),('error','Errors')]}
    for ws in sheets.values(): ws.append(FIELDS); ws.freeze_panes='B2'
    for url,data in db.execute('SELECT url,data FROM results ORDER BY url'):
        if url not in urls: continue
        d=json.loads(data); s=d['status']; counts[s]+=1
        vals=[]
        for k in FIELDS:
            v=d.get(k)
            if isinstance(v,str):
                v=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',v)[:32760]
                if v.startswith(('=','+','-','@')): v="'"+v
            vals.append(v)
        sheets[s].append(vals)
    for k in sheets: summary.append([k,counts[k]])
    summary.append(['pending',len(urls)-sum(counts.values())]); summary.append(['candidates',len(urls)])
    for ws in sheets.values():
        ws.auto_filter.ref=ws.dimensions
        for i,k in enumerate(FIELDS,1): ws.column_dimensions[get_column_letter(i)].width=55 if k in {'title','url','description','specifications','compatibility'} else 23
    tmp=Path(path).with_suffix('.tmp.xlsx'); wb.save(tmp); os.replace(tmp,path)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--input',default='nob_catalog.xlsx'); p.add_argument('--output',default='nob_available.xlsx'); p.add_argument('--db',default='nob_available.sqlite'); p.add_argument('--delay',type=float,default=1.5); p.add_argument('--limit',type=int); p.add_argument('--priced-only',action='store_true'); p.add_argument('--retry-errors',action='store_true'); p.add_argument('--dry-run',action='store_true'); p.add_argument('--repair-brands',action='store_true',help='Repair saved brands offline, back up database, regenerate Excel and exit'); args=p.parse_args()
    rows,counts=candidates(args.input,not args.priced_only); print('Listing:',dict(counts),'Candidates:',len(rows),flush=True)
    if args.dry_run: return
    if Path(args.input).resolve()==Path(args.output).resolve(): p.error('Output must differ from input')
    urls={r['url'] for r in rows}; db=sqlite3.connect(args.db); db.execute('CREATE TABLE IF NOT EXISTS results(url TEXT PRIMARY KEY,status TEXT NOT NULL,data TEXT NOT NULL)'); db.commit()
    repair_brands(db,args.db)
    if args.repair_brands:
        try: export(db,args.output,urls)
        finally: db.close()
        print('Output:',args.output,flush=True); return
    saved=dict(db.execute('SELECT url,status FROM results')); todo=[r for r in rows if r['url'] not in saved or (args.retry_errors and saved[r['url']]=='error')]
    if args.limit is not None: todo=todo[:max(0,args.limit)]
    session=requests.Session(); session.headers.update({'User-Agent':'NobCatalogResearch/1.0','Accept-Language':'fa-IR,fa;q=0.9,en;q=0.5'}); session.mount('https://',HTTPAdapter(max_retries=Retry(total=2,backoff_factor=2,status_forcelist=[429,500,502,503,504],respect_retry_after_header=True,allowed_methods=['GET'],raise_on_status=False)))
    streak=0
    try:
        for i,r in enumerate(todo,1):
            url=r['url']; stop=False
            try:
                resp=session.get(url,timeout=(10,35),allow_redirects=False)
                if resp.is_redirect:
                    dest=urljoin(url,resp.headers.get('Location',''))
                    if not valid_url(dest): raise ValueError('Unexpected redirect')
                    resp=session.get(dest,timeout=(10,35),allow_redirects=False)
                if resp.status_code in {403,429}: stop=True
                resp.raise_for_status()
                if resp.status_code!=200: raise ValueError(f'Unexpected HTTP {resp.status_code}')
                d=parse(resp.text,url,r); streak=0
            except (requests.RequestException,ValueError) as e:
                streak+=1; d=dict(url=url,title=r.get('listing_title'),sku=r.get('sku'),listing_stock=r.get('listing_stock'),listing_price=r.get('listing_price'),categories=r.get('categories'),checked_at=utc(),status='error',error=str(e)); print('ERROR',url,str(e),flush=True)
            db.execute('INSERT OR REPLACE INTO results VALUES(?,?,?)',(url,d['status'],json.dumps(d,ensure_ascii=False))); db.commit()
            if i%25==0 or i==len(todo):
                print(f'{i}/{len(todo)}',dict(db.execute('SELECT status,COUNT(*) FROM results GROUP BY status')),flush=True)
            if i%250==0: export(db,args.output,urls)
            if stop or streak>=5:
                print('Stopped: rate limit/access denied or five consecutive errors. Inspect Errors before continuing.',flush=True); break
            if i<len(todo): time.sleep(max(1,args.delay))
    except KeyboardInterrupt: print('Interrupted; saved progress.',flush=True)
    finally: export(db,args.output,urls); session.close(); db.close()
    print('Output:',args.output,flush=True)
if __name__=='__main__': main()
