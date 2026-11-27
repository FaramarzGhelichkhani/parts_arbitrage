#!/usr/bin/env python3
"""Read-only NobParts → Digikala comparison. Python 3.10+; see README."""
import argparse, csv, json, re, sqlite3, statistics, time, sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, parse_qs
import requests
from bs4 import BeautifulSoup
from rapidfuzz import fuzz
import xlsxwriter
from xlsxwriter.utility import xl_col_to_name

NOB='https://www.nobparts.com/'
DK='https://www.digikala.com/'
API='https://api.digikala.com/product/v1/products/'
SEARCH_API='https://api.digikala.com/discovery/api/v2/search'
DK_HEADERS={'Accept':'application/json, text/plain, */*','Origin':'https://www.digikala.com','Referer':'https://www.digikala.com/','x-web-client':'mobile','x-web-client-id':'web','x-web-optimize-response':'1'}
PROBE_QUERY='دیسک ترمز چرخ جلو تندر ال L90 (دو عددی) کد 245851 برند سایپا یدک'
CATEGORIES='engine-parts fuel-delivery-system brake-system power-transmission suspension-system steering-system exhaust lighting-and-lamps air-conditioning body-and-cabin electronic'.split()
TRANS=str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩يك','01234567890123456789یک')
def norm(s):
    s=re.sub(r'[\u064b-\u065f\u0670]','',str(s or ''))
    return ' '.join(re.sub(r'[^\w]+',' ',str(s or '').translate(TRANS).lower().replace('\u200c',' ')).split())
def compact(s): return re.sub(r'[^a-z0-9آ-ی]','',norm(s))
def stamp(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def num(x):
    try:
        v=float(str(x).translate(TRANS).replace(',','').replace('٬',''))
        return int(v) if v.is_integer() else v
    except (ValueError,TypeError): return None

def prices(text):
    return [int(re.sub(r'\D','',m)) for m in re.findall(r'([0-9][0-9,٬\s]*?)\s*تومان',text.translate(TRANS)) if re.sub(r'\D','',m)]

def title_brand(t):
    m=re.search(r'برند\s+(.+)$',t)
    return m.group(1).strip() if m else ''

def title_code(t):
    m=re.search(r'\bکد\s*[:：]?\s*([A-Za-z0-9۰-۹٠-٩][A-Za-z0-9۰-۹٠-٩\-_/]{3,})',t)
    return m.group(1).translate(TRANS) if m else ''

WORDS={'یک':1,'دو':2,'سه':3,'چهار':4,'پنج':5,'شش':6,'هشت':8,'ده':10}
def pack(t):
    m=re.search(r'\b(\d+|یک|دو|سه|چهار|پنج|شش|هشت|ده)\s*(?:عددی|عدد|تایی|تاییه)\b',norm(t))
    if m: return WORDS.get(m.group(1),num(m.group(1)))
    return None

def brand_key(s):
    b=compact(s)
    for key, aliases in {'ngk':['ngk','انجیکی'],'isaco':['isaco','ایساکو'],'izam':['عظام','ezam'],'iremco':['iremco','ایارامکو','آیارامکو'],'autohub':['autohub','اتوهاب'],'speedy':['speedy','اسپیدی'],'chery':['chery','چری']}.items():
        if any(compact(a) in b for a in aliases): return key
    return b

def nested(d,*keys):
    for k in keys:
        if not isinstance(d,dict): return None
        d=d.get(k)
    return d

def first(*xs): return next((x for x in xs if x is not None and x!=''),None)
def asdict(x): return x if isinstance(x,dict) else {}
def jsonstr(x): return json.dumps(x,ensure_ascii=False,separators=(',',':'))

class Blocked(RuntimeError): pass
class SearchUnavailable(RuntimeError): pass
class Client:
    def __init__(self,path,delay,ttl,audit=None):
        self.audit=audit
        self.db=sqlite3.connect(path); self.delay=delay; self.ttl=ttl*3600
        self.db.execute('CREATE TABLE IF NOT EXISTS cache(url TEXT PRIMARY KEY, ts REAL, body TEXT)'); self.db.commit()
        self.s=requests.Session(); self.s.headers.update({'User-Agent':'PartsComparison/1.0 (read-only research)','Accept':'*/*','Accept-Language':'fa,en;q=0.8'})
        self.last=0
    def get(self,url,params=None):
        full=requests.Request('GET',url,params=params).prepare().url
        hit=self.db.execute('SELECT ts,body FROM cache WHERE url=?',(full,)).fetchone()
        if hit and time.time()-hit[0]<=self.ttl:
            if self.audit: self.audit('cache',None,'hit')
            return hit[1],datetime.fromtimestamp(hit[0],timezone.utc).isoformat(timespec='seconds')
        for attempt in range(3):
            time.sleep(max(0,self.delay-(time.monotonic()-self.last)))
            try:
                self.last=time.monotonic()
                token=self.audit('start',None,'') if self.audit else None
                try:
                    r=self.s.get(full,timeout=30,headers=DK_HEADERS if urlsplit(full).hostname=='api.digikala.com' else None,allow_redirects=not bool(self.audit))
                except BaseException as e:
                    if self.audit: self.audit('finish',token,type(e).__name__)
                    raise
                if self.audit:
                    self.audit('finish',token,'HTTP '+str(r.status_code))
                    if r.is_redirect: raise Blocked('Unexpected API redirect; stop and inspect endpoint')
                if r.status_code in (401,403,429): raise Blocked(f'HTTP {r.status_code}: {full}; stop and check access rules / Retry-After={r.headers.get("Retry-After")}')
                if r.status_code>=500: raise requests.HTTPError(str(r.status_code))
                r.raise_for_status(); r.encoding='utf-8'; body=r.text
                ts=time.time(); self.db.execute('INSERT OR REPLACE INTO cache VALUES(?,?,?)',(full,ts,body)); self.db.commit()
                return body,datetime.fromtimestamp(ts,timezone.utc).isoformat(timespec='seconds')
            except Blocked: raise
            except requests.RequestException as e:
                if isinstance(e,requests.HTTPError) and e.response is not None and 400<=e.response.status_code<500: raise
                if attempt==2: raise
                time.sleep(2**(attempt+1))
    def api(self,path,params=None):
        url=SEARCH_API if path=='search/' else urljoin(API,path)
        if path=='search/': params={'columns_per_page':1,**(params or {})}
        try: body,ts=self.get(url,params)
        except requests.HTTPError as e:
            if path=='search/' and e.response is not None and e.response.status_code in (400,404,405,410):
                raise SearchUnavailable(f'Search endpoint HTTP {e.response.status_code}: {e.response.url}') from e
            raise
        try: obj=json.loads(body)
        except (ValueError,TypeError) as e:
            if path=='search/': raise SearchUnavailable('Search returned invalid JSON') from e
            raise
        if not isinstance(obj,dict) or not isinstance(obj.get('data'),dict): raise SearchUnavailable('Unexpected Digikala search schema') if path=='search/' else ValueError('Unexpected Digikala response: '+path)
        if obj.get('status') not in (None,200,'200'): raise SearchUnavailable('Digikala API status: '+str(obj.get('status')))
        return obj['data'],ts


def card_rows(html,url,ts):
    soup=BeautifulSoup(html,'html.parser'); rows={}
    # Standard nopCommerce product card selectors, plus heading/ancestor fallback.
    links=soup.select('.product-title a[href], h4 a[href]')
    for a in links:
        title=a.get_text(' ',strip=True); u=urljoin(url,a['href']).split('?')[0]
        if not title or urlsplit(u).netloc!=urlsplit(NOB).netloc: continue
        card=a.find_parent(class_=lambda c:c and ('product-item' in c.split() or 'item-box' in c.split()))
        if card is None or not (prices(card.get_text(' ',strip=True)) or 'ناموجود' in card.get_text(' ',strip=True)):
            card=None
            for p in list(a.parents)[:8]:
                txt=p.get_text(' ',strip=True)
                if (prices(txt) or 'ناموجود' in txt) and len({x.get('href') for x in p.select('h4 a[href],.product-title a[href]')})<=1:
                    card=p; break
        if card is None: continue
        text=card.get_text(' ',strip=True); pp=prices(text)
        actual=card.select_one('.actual-price, .price.actual-price')
        ap=prices(actual.get_text(' ',strip=True)) if actual else []
        unavailable=bool(re.search('ناموجود|اتمام موجودی|موجود نیست',text))
        sku=card.select_one('.sku, .product-sku, [itemprop=sku]')
        sku=sku.get_text(' ',strip=True) if sku else ''
        if not sku:
            m=re.search(re.escape(title)+r'\s+([0-9۰-۹]{4,8})\b',text); sku=m.group(1) if m else ''
        rows[u]={'nob_title':title,'nob_url':u,'sku':sku,'brand':title_brand(title),'code':title_code(title),'pack':pack(title),'nob_price':None if unavailable else (ap[-1] if ap else (pp[-1] if pp else None)), 'nob_list_price':max(pp) if len(pp)>1 else None,'stock':'unavailable' if unavailable else ('listed_price' if pp else 'unknown'),'category':urlsplit(url).path.strip('/'),'nob_at':ts}
    pages=[]
    for a in soup.select('a[href]'):
        p=parse_qs(urlsplit(urljoin(url,a['href'])).query).get('pagenumber',[])
        if p and p[0].isdigit() and urlsplit(urljoin(url,a['href'])).path==urlsplit(url).path: pages.append(int(p[0]))
    return list(rows.values()),max(pages,default=1)


def enrich(c,n):
    html,ts=c.get(n['nob_url']); soup=BeautifulSoup(html,'html.parser')
    h=soup.select_one('h1'); title=h.get_text(' ',strip=True) if h else n['nob_title']
    text=soup.get_text(' ',strip=True); n['nob_title']=title; n['nob_at']=ts
    m=re.search(r'کد\s*محصول\s*سازنده\s*[:：]?\s*([A-Za-z0-9۰-۹٠-٩][A-Za-z0-9۰-۹٠-٩_./-]*(?:\s+[A-Za-z0-9۰-۹٠-٩][A-Za-z0-9۰-۹٠-٩_./-]*)*)',text)
    if m: n['code']=m.group(1).translate(TRANS)
    brand_link=soup.select_one('.manufacturers a, .manufacturer a, [itemprop=brand]')
    n['brand']=title_brand(title) or (brand_link.get_text(' ',strip=True) if brand_link else '') or n['brand']; n['pack']=pack(title)
    # Restrict price to seller section; avoid related products or installment prices.
    seller=re.search(r'فروشنده\s*[:：]\s*ناب\s*پارتس(.{0,180}?)(?=ارسال|امکان پرداخت|تعداد|$)',text)
    if seller:
        pp=prices(seller.group(1));
        if pp: n['nob_price']=pp[-1]; n['nob_list_price']=max(pp) if len(pp)>1 else n['nob_list_price']
    if 'افزودن به سبد' in text or soup.select_one('.add-to-cart-button:not([disabled])'):
        n['stock']='available' if n['nob_price'] else 'unknown'
    elif n['stock']!='unavailable': n['stock']='unconfirmed'
    if n['stock']=='unavailable': n['nob_price']=None
    m=re.search(r'(مناسب (?:با|برای).{1,220}?)(?=گارانتی|فروشنده|برند\s*:|$)',text)
    n['compatibility']=m.group(1).strip() if m else ''
    n['warranty']='گارانتی شرکتی' if 'گارانتی شرکتی' in text else ''
    return n


def queries(n):
    code=n['code']; brand=n['brand']; t=n['nob_title']; short=re.split(r'\s+برند\s+',t)[0]
    q=[f'{code} {brand}'.strip(),code] if code else []
    alias=title_code(t)
    if alias and compact(alias)!=compact(code): q += [f'{alias} {brand}'.strip(),alias]
    q += [t, short]
    return list(dict.fromkeys(x for x in q if x.strip()))


def parse_search(data):
    widgets=data.get('widgets')
    if not isinstance(widgets,list): raise SearchUnavailable('Missing data.widgets')
    listings=[w.get('data') for w in widgets if isinstance(w,dict) and w.get('type')=='vertical_product_listing']
    if not listings: raise SearchUnavailable('No vertical_product_listing; cannot distinguish empty results from schema change')
    found={}; pages=[]
    for listing in listings:
        if not isinstance(listing,dict) or not isinstance(listing.get('widgets'),list): raise SearchUnavailable('Missing listing widgets')
        pager=asdict(listing.get('pager')); total=num(pager.get('total_pages'))
        if total is not None: pages.append(total)
        for w in listing['widgets']:
            if not isinstance(w,dict) or w.get('type')!='product': continue
            p=w.get('data')
            if not isinstance(p,dict) or not p.get('id'): raise SearchUnavailable('Malformed product widget')
            if asdict(p.get('properties')).get('is_ad') is True: continue
            found.setdefault(str(p['id']),p)
        if not found and num(pager.get('total_items')) not in (0,None): raise SearchUnavailable('Nonzero total but no product widgets')
    return list(found.values()),max(pages) if pages else None


def search_variant(p):
    params=nested(p,'url','params') or []
    for item in params if isinstance(params,list) else [params]:
        if isinstance(item,dict) and str(item.get('product_id'))==str(p.get('id')) and item.get('variant_id'): return item['variant_id']
    return nested(p,'default_variant','id')


def search(c,n,depth):
    found={}; used=[]; truncated=False
    for q in queries(n):
        used.append(q); page_ids=set()
        for page in range(1,depth+1):
            data,ts=c.api('search/',{'q':q,'page':page})
            ps,total=parse_search(data)
            ids=tuple(str(p['id']) for p in ps)
            if ids and ids in page_ids: truncated=True; break
            page_ids.add(ids)
            for p in ps:
                key=str(p['id'])
                if key not in found or not search_variant(found[key]): found[key]=p
            if not ps or (total is not None and page>=total): break
            if page==depth and (total is None or total>page): truncated=True
    return list(found.values()),' | '.join(used),truncated


def code_match(code,txt):
    if not code: return False
    p=r'(?<![A-Za-z0-9])'+r'[\s\-_/]*'.join(re.escape(x) for x in re.sub(r'[^a-z0-9]','',norm(code)))+r'(?![A-Za-z0-9])'
    return bool(re.search(p,str(txt).translate(TRANS),re.I)) if re.search(r'[a-z0-9]',norm(code)) else False


def compare(n,p):
    t=p.get('title_fa') or p.get('title_en') or ''; b=first(nested(p,'brand','title_fa'),nested(p,'brand','title_en'),title_brand(t)) or ''
    nb=brand_key(n['brand']); db=brand_key(b)
    bm=bool(nb and db and nb==db)
    # Only use actual title / specifications, not descriptions or recommendations.
    specs=p.get('specifications') or []
    spec_values=[]
    for group in specs if isinstance(specs,list) else []:
        for attr in group.get('attributes',[]) if isinstance(group,dict) else []:
            label=norm(attr.get('title',''))
            if any(w in label for w in ('کد','مدل','شماره فنی','شناسه')): spec_values.extend(attr.get('values') or [])
    code_text=t+' '+str(p.get('title_en') or '')+' '+' '.join(map(str,spec_values))
    codes=[n['code']] if n.get('code') else []
    if title_code(n['nob_title']): codes.append(title_code(n['nob_title']))
    cm=any(code_match(code,code_text) for code in codes)
    dp=pack(t); np=n['pack']; conflicts=[]
    if nested(p,'properties','is_fake') is True: conflicts.append('dk_fake_flag')
    if nb and db and not bm: conflicts.append('brand_conflict')
    if np and dp and np!=dp: conflicts.append('pack_conflict')
    if bool(np)!=bool(dp): conflicts.append('pack_unknown')
    for group in [('چپ','راست'),('جلو','عقب'),('کوچک','بزرگ'),('بالا','پایین')]:
        nt=set(norm(n['nob_title']).split()); dt=set(norm(t).split())
        if any(x in nt and y in dt and x not in dt and y not in nt for x,y in (group,group[::-1])): conflicts.append('side_or_size_conflict')
    for bad in ('طرح اصلی','طرح اصل','غیر اصلی','غیراصل','های کپی','تقلبی','کارکرده','استوک'):
        if (bad in norm(n['nob_title'])) != (bad in norm(t)): conflicts.append('authenticity_or_condition_conflict')
    def volume(x):
        m=re.search(r'(\d+(?:[.٫]\d+)?)\s*(میلی\s*لیتر|لیتر)',str(x).translate(TRANS))
        return float(m.group(1).replace('٫','.'))*(1 if 'میلی' in m.group(2) else 1000) if m else None
    nv,dv=volume(n['nob_title']),volume(t)
    if nv is not None and dv is not None and nv!=dv: conflicts.append('volume_conflict')
    if (nv is None)!=(dv is None): conflicts.append('volume_unknown')
    dcode=title_code(t)
    if n['code'] and dcode and not cm and compact(n['code'])!=compact(dcode): conflicts.append('code_conflict')
    score=round(fuzz.token_set_ratio(norm(n['nob_title']),norm(t)),1)
    # Exact title still requires manual review without exact manufacturer code.
    status='strong_candidate' if cm and bm and np is not None and np==dp and not conflicts and score>=55 else 'review'
    if cm and bm and np is None and dp is None and not conflicts and score>=70: status='review_exact_code_pack_unknown'
    if any(x!='pack_unknown' for x in conflicts): status='conflict'
    return status,score,cm,bm,';'.join(conflicts),dp,b


def get_offers(p):
    out=[]; seen=set(); variants=p.get('variants')
    if not isinstance(variants,list): variants=[]
    if p.get('status') in ('out_of_stock','unavailable','not_available','stop_production'): return out
    for v in variants:
        s=asdict(v.get('seller')); sid=s.get('id'); price=num(nested(v,'price','selling_price'))
        if not sid or not price or price<=0: continue
        if v.get('is_available') is False or v.get('is_marketplace_available') is False or v.get('status') in ('out_of_stock','unavailable','not_available'): continue
        if num(v.get('stock'))==0 or num(first(nested(v,'price','marketable_stock'),v.get('marketable_stock')))==0: continue
        vid=v.get('id'); key=(sid,vid,price)
        if key in seen: continue
        seen.add(key)
        attrs={k:v[k] for k in ('color','size','attributes','variant_type') if v.get(k)}
        out.append({'dk_id':p.get('id'),'seller_id':sid,'seller':s.get('title'),'offer_id':vid,'price':price/10,'warranty':first(nested(v,'warranty','title_fa'),nested(v,'warranty','title')),'attributes':jsonstr(attrs) if attrs else '', 'lead_days':first(v.get('lead_time'),nested(v,'shipment_methods','description'),nested(v,'shipment_methods','lead_time')),'seller_rating':first(nested(s,'rating','total_rate'),s.get('rating') if isinstance(s.get('rating'),(int,float)) else None),'seller_grade':nested(s,'grade','label'),'seller_stars':s.get('stars'),'seller_url':s.get('url'),'seller_on_time_pct':nested(s,'rating','on_time_shipping'),'seller_total_ratings':nested(s,'rating','total_count'),'stock_reported':first(nested(v,'price','marketable_stock'),v.get('marketable_stock')),'order_limit':nested(v,'price','order_limit'),'promotion':nested(v,'price','is_promotion'),'incredible':nested(v,'price','is_incredible'),'seller_shipping':nested(v,'properties','is_ship_by_seller'),'dk_warehouse':nested(v,'properties','in_digikala_warehouse')})
    return out


def detail(c,pid,vid=None):
    params={'product_id':pid}
    if vid is not None: params['variant_id']=vid
    data,ts=c.api(f'{pid}/',params); p=data.get('product')
    if not isinstance(p,dict) or str(p.get('id'))!=str(pid): raise ValueError('Missing or mismatched product in details')
    if p.get('status')=='marketable' and not isinstance(p.get('variants'),list): raise ValueError('Missing variants list in marketable product')
    p['_comments_count']=first(data.get('comments_count'),nested(data,'comments','count'),nested(data,'rating','comments_count'))
    return p,ts


def make_pair(n,p,ts,query,trunc):
    status,score,cm,bm,conf,dp,b=compare(n,p); offers=get_offers(p)
    # Different selectable attributes (not warranty) must not be mixed for pricing.
    attrsets={o['attributes'] for o in offers}; variant_conflict=len(attrsets)>1 or bool(p.get('colors') and len(p['colors'])>1)
    if variant_conflict and status=='strong_candidate': status='review'
    if variant_conflict: conf=(conf+';multiple_variant_attributes').strip(';')
    byseller={}
    for o in offers: byseller[o['seller_id']]=min(byseller.get(o['seller_id'],float('inf')),o['price'])
    ps=list(byseller.values()) if not variant_conflict else []
    rate=num(nested(p,'rating','rate')); rc=num(nested(p,'rating','count'))
    stars=rate/20 if rate is not None and 0<rate<=100 and rc!=0 else None
    comments=num(first(p.get('comments_count'),nested(p,'comments','count'),nested(p,'rating','comments_count'),nested(p,'review','comments_count'),nested(p,'review','comments','count'),p.get('_comments_count')))
    r=dict(n,dk_id=p.get('id'),dk_title=p.get('title_fa'),dk_url=DK+'product/dkp-'+str(p.get('id'))+'/',dk_brand=b,dk_pack=dp,dk_category=first(nested(p,'category','title_fa'),nested(p,'category','title_en')),match=status,score=score,code_match=cm,brand_match=bm,conflicts=conf,dk_min=min(ps) if ps else None,dk_median=statistics.median(ps) if ps else None,dk_max=max(ps) if ps else None,sellers=len(byseller) if offers else None,offers=len(offers),comments=comments,stars=stars,rating_count=rc,dk_at=ts,search_query=query,search_truncated=trunc,dk_stock=p.get('status'),buybox=num(nested(p,'default_variant','price','selling_price')),offer_coverage='observed_variants_only' if offers else 'no_observed_offers')
    if r['buybox'] is not None: r['buybox']/=10
    r['price_spread']=(max(ps)-min(ps))/min(ps) if ps else None
    r['second_lowest']=sorted(ps)[1] if len(ps)>1 else None
    r['dk_review_recommend_pct']=num(nested(p,'suggestion','percentage')) if (num(nested(p,'suggestion','count')) or 0)>0 else None
    last=num(nested(p,'properties','min_price_in_last_month'))
    r.update(dk_min_last_month=last/10 if last and last>0 else None, dk_direct_seller=any(str(o['seller_id'])=='1' for o in offers) if isinstance(p.get('variants'),list) else None, dk_questions=p.get('questions_count'), dk_fake=nested(p,'properties','is_fake'), buybox_incredible=nested(p,'default_variant','price','is_incredible'), price_chart_url=nested(p,'meta','price_chart_url'), dk_variant_id=nested(p,'default_variant','id'), dk_recommend_count=nested(p,'suggestion','count'))
    r['physical_key']=physical(n)
    return r,offers


def candidate_rank(n,p):
    t=p.get('title_fa',''); b=first(nested(p,'data_layer','brand'),nested(p,'brand','title_fa')) or ''; text=t+' '+str(p.get('title_en',''))
    cm=any(code_match(code,text) for code in (n.get('code'),title_code(n['nob_title'])) if code)
    bm=bool(b and n['brand'] and brand_key(b)==brand_key(n['brand']))
    return (cm and bm, bm, cm, fuzz.token_set_ratio(norm(n['nob_title']),norm(t)))


# Excel sheets use English field keys plus a Persian guide. Every price is TOMAN.
COLS=['nob_title','nob_url','sku','brand','code','pack','category','stock','nob_price','nob_list_price','compatibility','warranty','dk_id','dk_title','dk_url','dk_brand','dk_pack','dk_category','match','score','code_match','brand_match','conflicts','dk_min','dk_median','dk_max','sellers','offers','comments','stars','rating_count','buybox','dk_stock','offer_coverage','search_truncated','search_query','physical_key','nob_at','dk_at','gap_min','gap_median','gap_max','roi_min','roi_median','roi_max','net_min','net_median','net_max','net_roi_min','break_even','discount_vs_dk_min','price_spread','second_lowest','dk_review_recommend_pct','dk_min_last_month','dk_direct_seller','dk_questions','dk_fake','buybox_incredible','price_chart_url','dk_variant_id','dk_recommend_count']
NOB_COLS=COLS[:12]+['physical_key','nob_at']
OFFER_COLS=['dk_id','seller_id','seller','offer_id','price','warranty','attributes','lead_days','seller_rating','seller_grade','dk_at','seller_stars','seller_url','seller_on_time_pct','seller_total_ratings','stock_reported','order_limit','promotion','incredible','seller_shipping','dk_warehouse']
STATUSES={'strong_candidate','manual_confirmed'}

def physical(n):
    return '|'.join([brand_key(n['brand']),compact(n['code']),str(n['pack'] or '?')]) if n['code'] and n['brand'] and n['pack'] is not None else n['nob_url']

def margin(r):
    return r['dk_min']-r['nob_price'] if r.get('dk_min') and r.get('nob_price') else float('-inf')


def export(path, inventory, pairs, offers, logs, args, complete):
    w=xlsxwriter.Workbook(str(path),{'strings_to_formulas':False,'strings_to_urls':False})
    header=w.add_format({'bold':True,'bg_color':'#173B50','font_color':'white','text_wrap':True,'valign':'vcenter'})
    money=w.add_format({'num_format':'#,##0.0;[Red](#,##0.0);0'})
    pct=w.add_format({'num_format':'0.0%;[Red](0.0%);0.0%'})
    integer=w.add_format({'num_format':'0'})
    green=w.add_format({'bg_color':'#D8EEDF','font_color':'#155B35'})
    red=w.add_format({'bg_color':'#FCE2DF','font_color':'#A12820'})
    editable=w.add_format({'font_color':'#174EA6','bg_color':'#FFF3D1','num_format':'0.00'})
    editable_pct=w.add_format({'font_color':'#174EA6','bg_color':'#FFF3D1','num_format':'0.0%'})
    guide=w.add_worksheet('Guide'); guide.right_to_left(); guide.set_column('A:A',42); guide.set_column('B:B',96)
    guide.write_row(0,0,['پارامتر / شاخص','مقدار یا توضیح'],header)
    guide.write(1,0,'کارمزد کل درصدی فروش'); guide.write_blank(1,1,None,editable_pct) if args.fee is None else guide.write_number(1,1,args.fee/100,editable_pct)
    guide.write(2,0,'هزینه ثابت هر واحد (تومان)'); guide.write_blank(2,1,None,editable) if args.cost is None else guide.write_number(2,1,args.cost,editable)
    guide.data_validation('B2',{'validate':'decimal','criteria':'between','minimum':0,'maximum':0.99})
    guide.data_validation('B3',{'validate':'decimal','criteria':'>=','value':0})
    notes=[('وضعیت اجرا','completed configured scope' if complete else 'PARTIAL / interrupted or error'),('زمان خروجی UTC',stamp()),('تعداد صفحات محصول ناب پارتس',len(inventory)),('تعداد ردیف‌های تطبیق',len(pairs)),('تعداد پیشنهادهای یکتای مشاهده‌شده',len(offers)),('مبنای آمار قیمت','کمترین پیشنهاد هر فروشنده یکتا؛ سپس کمینه، میانه و بیشینه. فقط پیشنهادهای مشاهده‌شده در API.'),('واحد','تومان؛ قیمت API دیجی‌کالا از ریال تقسیم بر ۱۰ شده است.'),('roi_min / median / max','(قیمت فروش دیجی‌کالا - قیمت خرید ناب پارتس) / قیمت خرید ناب پارتس؛ قبل از هزینه‌ها.'),('discount_vs_dk_min','(کمترین قیمت دیجی‌کالا - قیمت ناب پارتس) / کمترین قیمت دیجی‌کالا.'),('net_min / median / max','قیمت فروش × (۱ - کارمزد) - قیمت خرید - هزینه ثابت؛ تا ورود هر دو هزینه خالی است.'),('break_even','(قیمت خرید + هزینه ثابت) / (۱ - کارمزد).'),('فرصت‌ها','فقط strong_candidate یا manual_confirmed با موجودی تاییدشده و اختلاف ناخالص مثبت در کمینه. یک ردیف برای هر شناسه فیزیکی احتمالی.'),('strong_candidate','کد سازنده و برند و تعداد بسته یکسان، بدون تعارض شناخته‌شده. همچنان نیازمند بررسی اصالت/مدل/گارانتی قبل از خرید.'),('review / conflict','تطبیق قطعی نیست؛ حتی اگر اختلاف قیمت زیاد باشد. اعداد صرفاً برای بررسی.'),('search_truncated','سقف صفحات جستجو یا سقف کاندیداهای بررسی‌شده باعث پوشش ناقص شده است.'),('تعداد نظرات و امتیازها','مستقل؛ اگر شمارش نظرات در پاسخ نباشد خالی می‌ماند. امتیاز ۰ تا ۱۰۰ تقسیم بر ۲۰ می‌شود.'),('تقاضا','نظرات و تعداد امتیازها نماینده تقریبی توجه تاریخی هستند؛ نه فروش ماهانه.'),('موجودی','available یعنی دکمه خرید روی صفحه جزئیات دیده شد؛ تعداد قابل خرید مشخص نیست.'),('پیشنهادهای فروشندگان','اگر تنوع انتخابی متفاوت باشد آمار قیمت در مقایسه خالی می‌ماند. جزئیات در Offers.'),('محدودیت پوشش','۱۱ دسته اصلی؛ صفحات و API عمومی؛ هیچ تضمینی برای همه SKU های خارج از دسته‌ها، همه فروشندگان یا تمام نتیجه‌های جستجو نیست.'),('تنظیمات اجرا',jsonstr(vars(args))),('منبع ناب پارتس',NOB),('منبع API دیجی‌کالا',API),('منبع API جستجو',SEARCH_API),('داده‌های کش','زمان دریافت هر منبع در nob_at و dk_at؛ قیمت‌ها هم‌زمان تضمین نشده‌اند.')]
    for i,(k,v) in enumerate(notes,3): guide.write(i,0,k); guide.write(i,1,v)
    guide.freeze_panes(1,0)
    monetary={'nob_price','nob_list_price','dk_min','dk_median','dk_max','buybox','price','gap_min','gap_median','gap_max','net_min','net_median','net_max','break_even','second_lowest','dk_min_last_month'}
    perc={'roi_min','roi_median','roi_max','net_roi_min','discount_vs_dk_min','price_spread'}
    def sheet(name,cols,rows,formulas=False):
        s=w.add_worksheet(name); s.right_to_left(); s.freeze_panes(1,2); s.set_row(0,34); s.write_row(0,0,cols,header)
        idx={k:i for i,k in enumerate(cols)}
        for k,j in idx.items(): s.set_column(j,j,44 if 'title' in k or k in ('compatibility','search_query','conflicts','attributes') else 34 if 'url' in k else 23 if k in ('match','physical_key','nob_at','dk_at') else 16, pct if k in perc else money if k in monetary else None)
        for i,r in enumerate(rows,1):
            for k,j in idx.items():
                v=r.get(k)
                if v is None: continue
                if isinstance(v,(dict,list)): v=jsonstr(v)
                if isinstance(v,str): v=v[:32767]
                if k.endswith('_url') and isinstance(v,str) and v.startswith('https://') and len(v)<=2079 and i<65530:
                    try: s.write_url(i,j,v,string=v)
                    except Exception: s.write_string(i,j,v)
                else: s.write(i,j,v)
            if formulas:
                def cell(k): return xl_col_to_name(idx[k])+str(i+1)
                cost=cell('nob_price'); minp=cell('dk_min'); fee='Guide!$B$2'; fixed='Guide!$B$3'; valid=f'AND(ISNUMBER({cost}),{cost}>0)'; costs=f'AND(ISNUMBER({fee}),ISNUMBER({fixed}),{fee}>=0,{fee}<1,{fixed}>=0)'
                for name in ('min','median','max'):
                    p=cell('dk_'+name); ok=f'AND({valid},ISNUMBER({p}),{p}>0)'
                    s.write_formula(i,idx['gap_'+name],f'=IF({ok},{p}-{cost},"")',money, r['dk_'+name]-r['nob_price'] if r.get('dk_'+name) and r.get('nob_price') else '')
                    s.write_formula(i,idx['roi_'+name],f'=IF({ok},{p}/{cost}-1,"")',pct,(r['dk_'+name]/r['nob_price']-1) if r.get('dk_'+name) and r.get('nob_price') else '')
                    net=(r['dk_'+name]*(1-args.fee/100)-r['nob_price']-args.cost) if r.get('dk_'+name) and r.get('nob_price') and args.fee is not None and args.cost is not None else ''
                    s.write_formula(i,idx['net_'+name],f'=IF(AND({ok},{costs}),{p}*(1-{fee})-{cost}-{fixed},"")',money,net)
                s.write_formula(i,idx['net_roi_min'],f'=IF(ISNUMBER({cell("net_min")}),{cell("net_min")}/({cost}+{fixed}),"")',pct, (r['dk_min']*(1-args.fee/100)-r['nob_price']-args.cost)/(r['nob_price']+args.cost) if r.get('dk_min') and r.get('nob_price') and args.fee is not None and args.cost is not None else '')
                s.write_formula(i,idx['break_even'],f'=IF(AND({valid},{costs}),({cost}+{fixed})/(1-{fee}),"")',money,(r['nob_price']+args.cost)/(1-args.fee/100) if r.get('nob_price') and args.fee is not None and args.cost is not None else '')
                s.write_formula(i,idx['discount_vs_dk_min'],f'=IF(AND({valid},ISNUMBER({minp}),{minp}>0),1-{cost}/{minp},"")',pct,1-r['nob_price']/r['dk_min'] if r.get('dk_min') and r.get('nob_price') else '')
        if rows:
            s.autofilter(0,0,len(rows),len(cols)-1)
            for k in ('roi_min','roi_median','roi_max','net_min','net_roi_min'):
                if k in idx:
                    j=idx[k]; s.conditional_format(1,j,len(rows),j,{'type':'cell','criteria':'>','value':0,'format':green}); s.conditional_format(1,j,len(rows),j,{'type':'cell','criteria':'<','value':0,'format':red})
        return s
    # Keep the lowest observed competing price across comparable DK product pages.
    opp={}
    for r in sorted(pairs,key=lambda x:(x.get('dk_min') or float('inf'),x.get('nob_price') or float('inf'))):
        if r.get('match') in STATUSES and r.get('stock')=='available' and r.get('dk_min') and r.get('nob_price'): opp.setdefault(r['physical_key'],r)
    sheet('Opportunities',COLS,sorted((r for r in opp.values() if margin(r)>0),key=margin,reverse=True),True)
    sheet('All_matches',COLS,pairs,True)
    sheet('Review',COLS,[r for r in pairs if r.get('match') not in STATUSES],True)
    sheet('Nob_inventory',NOB_COLS,inventory)
    sheet('Offers',OFFER_COLS,list(offers.values()))
    sheet('Log',['time','stage','target','message'],logs)
    w.close()


def pilot_sample(rows):
    # Sampling only: avoid consecutive copies of a coded product, or the same
    # uncoded product family. Never use the uncoded heuristic for final matching.
    seen=set(); selected=[]
    for n in rows:
        key=(brand_key(n['brand']),compact(n['code']),n['pack']) if n['code'] else (brand_key(n['brand']),n['category'],' '.join(norm(n['nob_title']).split()[:3]))
        if key in seen: continue
        seen.add(key); selected.append(n)
    return selected


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output',default='arbitrage.xlsx'); ap.add_argument('--cache',default='cache.sqlite3'); ap.add_argument('--delay',type=float,default=2.0); ap.add_argument('--cache-hours',type=float,default=24)
    ap.add_argument('--categories',nargs='+',choices=CATEGORIES,default=CATEGORIES); ap.add_argument('--max-pages',type=int,default=0,help='0 = all observed category pages'); ap.add_argument('--limit',type=int,default=0,help='0 = all discovered products'); ap.add_argument('--offset',type=int,default=0,help='start comparison at this inventory offset'); ap.add_argument('--search-pages',type=int,default=2); ap.add_argument('--max-candidates',type=int,default=12); ap.add_argument('--available-only',action='store_true',help='skip Digikala comparison for out-of-stock source products'); ap.add_argument('--fee',type=float,help='aggregate percentage fee e.g. 12; not assumed'); ap.add_argument('--cost',type=float,help='fixed total cost per unit, toman; not assumed'); ap.add_argument('--manual',help='CSV columns nob_url,dk_id,decision (confirm/reject)')
    ap.add_argument('--check-api',action='store_true',help='check search API only; no crawl')
    ap.add_argument('--pilot-diverse',action='store_true',help='sample one per apparent product group for pilot only')
    a=ap.parse_args()
    if a.delay<1 or a.search_pages<1 or a.max_candidates<1 or min(a.max_pages,a.limit,a.cache_hours,a.offset)<0 or (a.fee is not None and not 0<=a.fee<100) or (a.cost is not None and a.cost<0): ap.error('Invalid bounds; delay >= 1, nonnegative costs and limits, positive search limits')
    c=Client(a.cache,a.delay,a.cache_hours); inventory={}; pairs=[]; offers={}; logs=[]; complete=False; manual={}
    if a.check_api:
        try:
            data,ts=c.api('search/',{'q':PROBE_QUERY,'page':1})
            products,total=parse_search(data)
            print('SEARCH API OK:',len(products),'products on page 1; total pages:',total,ts)
            if not products: raise ValueError('Probe returned no products; detail not tested')
            sample=products[0]; pid=sample['id']; vid=search_variant(sample); p,_=detail(c,pid,vid)
            print('DETAIL API OK:',pid,'variant:',vid,'; observed offers:',len(get_offers(p)),'; comments:',p.get('comments_count'))
            if not get_offers(p): raise ValueError('Probe returned no active offers')
            return 0
        except Exception as e:
            print('API CHECK FAILED:',repr(e),file=sys.stderr); return 1
    if a.manual:
        with open(a.manual,encoding='utf-8-sig',newline='') as f:
            for r in csv.DictReader(f): manual[(r['nob_url'],str(r['dk_id']))]=r['decision'].lower()
    def log(stage,target,msg): logs.append(dict(time=stamp(),stage=stage,target=target,message=str(msg))); print(stage,target,str(msg)[:180],flush=True)
    try:
        probe,_=c.api('search/',{'q':PROBE_QUERY,'page':1}); probe_products,_=parse_search(probe)
        if not probe_products: raise SearchUnavailable('Probe returned no products')
        sample=probe_products[0]; probe_detail,_=detail(c,sample['id'],search_variant(sample))
        if not get_offers(probe_detail): raise SearchUnavailable('Probe detail has no active offers')
        log('preflight','digikala','Search and detail OK')
        for cat in a.categories:
            page=1; last=1; fingerprints=set()
            while page<=last and (not a.max_pages or page<=a.max_pages):
                u=urljoin(NOB,cat); html,ts=c.get(u,{'pagenumber':page} if page>1 else None); rows,last_observed=card_rows(html,u,ts); last=max(last,last_observed)
                if not rows: raise ValueError(f'No product cards parsed: {cat} page {page}')
                fp=tuple(sorted(r['nob_url'] for r in rows))
                if fp in fingerprints: raise ValueError(f'Repeated page: {cat} {page}; check pagination')
                fingerprints.add(fp)
                for r in rows: inventory.setdefault(r['nob_url'],r)
                log('catalog',f'{cat} {page}/{last}',f'{len(rows)} cards; unique total {len(inventory)}'); page+=1
        pool=list(inventory.values())
        if a.pilot_diverse: pool=pilot_sample(pool)
        selected=pool[a.offset:(a.offset+a.limit) if a.limit else None]
        for i,n in enumerate(selected,1):
            print(f'[{i}/{len(selected)}] {n["nob_title"]}',flush=True)
            try:
                if n['stock']=='unavailable' and a.available_only:
                    pairs.append(dict(n,match='nob_unavailable',physical_key=physical(n))); continue
                enrich(c,n); n['physical_key']=physical(n)
                if n['stock']=='unavailable' and a.available_only:
                    pairs.append(dict(n,match='nob_unavailable')); continue
                candidates,query,trunc=search(c,n,a.search_pages)
                ranked=sorted(candidates,key=lambda p:candidate_rank(n,p),reverse=True)
                trunc=trunc or len(ranked)>a.max_candidates
                # Explicit manual choices are fetched even when missing in search results.
                ids=list(dict.fromkeys([pid for (u,pid),d in manual.items() if u==n['nob_url'] and d=='confirm']+[str(p['id']) for p in ranked[:a.max_candidates]]))
                count=0
                for pid in ids:
                    try:
                        candidate=next((x for x in ranked if str(x['id'])==str(pid)),{}); p,ts=detail(c,pid,search_variant(candidate)); p.setdefault('id',pid); r,oo=make_pair(n,p,ts,query,trunc)
                        d=manual.get((n['nob_url'],str(pid)))
                        if d=='confirm' and set(filter(None,r['conflicts'].split(';'))) <= {'pack_unknown'} and r['dk_min'] is not None: r['match']='manual_confirmed'
                        elif d=='confirm': r['match']='manual_confirmation_needs_variant_or_conflict_resolution'
                        elif d=='reject': r['match']='manual_rejected'
                        pairs.append(r); count+=1
                        for o in oo: o['dk_at']=ts; offers[(str(o['dk_id']),o['seller_id'],o['offer_id'],o['price'])]=o
                    except (Blocked,SearchUnavailable): raise
                    except Exception as e: log('detail_error',pid,e); pairs.append(dict(n,dk_id=pid,dk_url=DK+'product/dkp-'+pid+'/',match='detail_error',search_query=query,search_truncated=trunc))
                if not ids: pairs.append(dict(n,match='not_found_in_search',search_query=query,search_truncated=trunc))
            except (Blocked,SearchUnavailable): raise
            except Exception as e: log('product_error',n['nob_url'],e); pairs.append(dict(n,match='product_error'))
        complete=not any('error' in l['stage'] for l in logs)
    except (Exception,KeyboardInterrupt) as e: log('stopped','run',repr(e))
    finally:
        for n in inventory.values(): n.setdefault('physical_key',physical(n))
        # Include every discovered source product, even if comparison did not execute.
        processed={r['nob_url'] for r in pairs}
        for n in inventory.values():
            if n['nob_url'] not in processed: pairs.append(dict(n,match='not_processed'))
        export(a.output,list(inventory.values()),pairs,offers,logs,a,complete)
        print('Saved:',a.output,'complete configured scope:',complete,flush=True)
    return 0 if complete else 1

if __name__=='__main__': sys.exit(main())
