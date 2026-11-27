#!/usr/bin/env python3
"""Read-only, resumable NobParts public catalogue crawler. Python 3.10+."""
import argparse, collections, gzip, hashlib, json, os, re, sqlite3, sys, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, parse_qs, quote, unquote
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
import xlsxwriter

BASE='https://www.nobparts.com/'
ROOTS='engine-parts fuel-delivery-system brake-system power-transmission suspension-system steering-system exhaust lighting-and-lamps air-conditioning body-and-cabin electronic interior-cabin'.split()
UA='NobCatalogueResearch/1.0'
TRANS=str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩يك','01234567890123456789یک')
WORDS=dict(zip('یک دو سه چهار پنج شش هفت هشت نه ده'.split(),range(1,11)))
OUT=r'ناموجود|ناموجود است|اتمام موجودی|موجود نیست'
BUY=r'افزودن به سبد|اضافه (?:کردن|شدن) به سبد|افزودن به سبد خرید'
# Prefer explicit digit groups; do not treat quantity or a discount percentage as price.
PRICE=re.compile(r'(?<!\d)([0-9]+(?:[٬,][0-9]{3})*(?:\s[0-9]{3})*)\s*تومان')
def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def clean(x): return ' '.join(str(x or '').translate(TRANS).replace('\u200c',' ').split())
def money(x): return [int(re.sub(r'\D','',m)) for m in PRICE.findall(clean(x))]
def dump(x): return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def text(el): return clean(el.get_text(' ',strip=True)) if el else ''
def canon(url,base=BASE):
    p=urlsplit(urljoin(base,url))
    if p.scheme not in ('http','https') or p.hostname not in ('www.nobparts.com','nobparts.com'): return None
    path=quote(unquote(p.path).rstrip('/') or '/',safe='/!$&\'()+,-.:;=@_~')
    return BASE.rstrip('/')+path

def pageurl(category,n): return category if n==1 else category+'?pagenumber='+str(n)
def qty(s):
    m=re.search(r'(\d+|یک|دو|سه|چهار|پنج|شش|هفت|هشت|نه|ده)\s*(عددی|عدد|تایی|جفت)(?!\w)',clean(s))
    if not m:return None
    n=WORDS.get(m[1],int(m[1]) if m[1].isdigit() else 0)
    return n*(2 if m[2]=='جفت' else 1)
def titlebrand(s):
    m=re.search(r'برند\s+(.+)$',s); return m[1].strip() if m else ''
def titlecode(s):
    m=re.search(r'\bکد\s*[:：]?\s*([A-Za-z0-9][A-Za-z0-9_./-]{2,})',clean(s)); return m[1] if m else ''
class ParseError(RuntimeError): pass
class StopCrawl(RuntimeError): pass

def parse_listing(html,url):
    soup=BeautifulSoup(html,'html.parser'); found={}
    anchors=soup.select('.product-title a[href], h4 a[href]')
    for a in anchors:
        u=canon(a['href'],url); title=text(a)
        if not u or not title or u==canon(url): continue
        card=a.find_parent(class_=lambda c:c and ('product-item' in c.split() or 'item-box' in c.split()))
        if card is None:
            for p in list(a.parents)[:8]:
                tx=text(p)
                if (money(tx) or re.search(OUT,tx)) and len({x.get('href') for x in p.select('h4 a[href],.product-title a[href]')})==1:
                    card=p;break
        if card is None:
            # A product-title link is itself strong discovery evidence; price is not required.
            if not a.find_parent(class_='product-title'):continue
            card=a.parent
        tx=text(card); pp=money(tx); actual=card.select_one('.actual-price'); ap=money(text(actual))
        unavailable=bool(re.search(OUT,tx)); sku=text(card.select_one('.sku,.product-sku,[itemprop=sku]'))
        if not sku:
            m=re.search(re.escape(title)+r'\s+([0-9]{4,8})\b',tx);sku=m[1] if m else ''
        found[u]={'url':u,'listing_title':title,'sku':sku,'listing_stock':'unavailable' if unavailable else ('priced' if pp else 'unknown'),'listing_price':None if unavailable else (ap[-1] if ap else (pp[-1] if pp else None)), 'listing_text':tx}
    cat=canon(url); pages={1}; children=set()
    for a in soup.select('a[href]'):
        full=urljoin(url,a['href']); p=urlsplit(full); n=parse_qs(p.query).get('pagenumber',[])
        if canon(full)==cat and n and n[0].isdigit():
            pn=int(n[0])
            if pn>10000:raise ParseError('Unexpected pagination > 10000; verify link')
            if pn>0:pages.add(pn)
    for a in soup.select('.sub-category-grid a[href],.sub-category-item a[href],.category-grid .category-item a[href],h2 a[href]'):
        u=canon(a['href'],url)
        # h2 category heading links in NobParts are separate from h4 product cards.
        if u and u!=cat and u not in found and u!=BASE and not a.find_parent(['header','footer','nav']):children.add(u)
    if not found and not children and not re.search(r'هیچ محصولی یافت نشد|هیچ محصولی وجود ندارد|محصولی یافت نشد|no products',text(soup),re.I):
        raise ParseError('No product cards or recognized empty category; inspect HTML')
    # No silently dropping a product card just because its price/status is absent.
    raw_cards=soup.select('.product-item')
    if raw_cards and any(not c.select_one('.product-title a[href],h4 a[href]') for c in raw_cards):
        raise ParseError('Product card without recognizable product link')
    return list(found.values()),max(pages),children

def parse_product(html,listing):
    soup=BeautifulSoup(html,'html.parser'); h=soup.select_one('.product-name h1,h1')
    if not h: raise ParseError('Missing product H1')
    title=text(h); full=text(soup)
    # Seller sections are duplicated for desktop/mobile on this site. Never use prices or buy buttons from related products.
    product_text=full[full.find(title):] if title in full else full
    product_text=re.split(r'قطعات مرتبط|محصولات مرتبط|کالاهای مرتبط|محصولات مشابه',product_text,maxsplit=1)[0]
    sections=[]
    for m in re.finditer(r'فروشنده\s*[:：]\s*ناب\s*پارتس',product_text):
        tail=product_text[m.end():]
        tail=re.split(r'امکان پرداخت قسطی|پرداخت در \d+ قسط|## توضیحات|مشخصات محصول|فروشنده\s*[:：]',tail,maxsplit=1)[0][:1200]
        sections.append(tail)
    if not sections: raise ParseError('No NobParts seller section found')
    prices_seen=[]; old_seen=[]; minimums=[]; buy=False; unavailable=False; evidence=[]
    for sec in sections:
        pp=money(sec)
        if pp: prices_seen.append(pp[-1]); old_seen.extend(pp[:-1])
        if re.search(OUT,sec):unavailable=True
        if re.search(BUY,sec):buy=True
        for m in re.finditer(r'حداقل\s*(?:تعداد\s*)?سفارش\s*[:：]?\s*(\d+)',sec): minimums.append(int(m[1]))
        evidence.append(sec)
    # DOM buy buttons can be icon-only. Restrict to primary product controls, not related card buttons.
    for b in soup.select('.add-to-cart-button,button[id^=add-to-cart-button],input[id^=add-to-cart-button]'):
        if b.find_parent(class_=lambda c:c and any(x in c.split() for x in ('product-item','item-box','related-products-grid','also-purchased-products-grid'))):continue
        if b.has_attr('disabled') or b.get('aria-disabled')=='true' or 'disabled' in b.get('class',[]):continue
        if b.find_parent(class_=lambda c:c and 'add-to-cart' in c.split()) or re.search(BUY,text(b)+' '+str(b.get('value',''))):buy=True
    if len(set(prices_seen))>1:raise ParseError('Conflicting current prices in seller sections')
    if len(set(minimums))>1:raise ParseError('Conflicting minimum order quantities')
    price=prices_seen[0] if prices_seen else None
    if unavailable and buy: raise ParseError('Conflicting availability markers in product seller/control')
    if unavailable: stock='unavailable';price=None
    elif buy and price and price>0:stock='available'
    else: raise ParseError('Cannot verify availability and seller price; listing price alone is not proof')
    min_order=minimums[0] if minimums else None
    if min_order is None and buy:
        # Quantity default != minimum. Only explicit min attribute is used.
        vals=[]
        for el in soup.select('.add-to-cart input.qty-input[min],input[id$=EnteredQuantity][min]'):
            if str(el.get('min','')).isdigit():vals.append(int(el['min']))
        if len(set(vals))==1:min_order=vals[0]
    brand=titlebrand(title) or text(soup.select_one('.manufacturers a,.manufacturer a,[itemprop=brand]'))
    codes=list(dict.fromkeys(re.findall(r'کد\s*محصول\s*سازنده\s*[:：]?\s*([A-Za-z0-9][A-Za-z0-9_./-]*(?:\s+[A-Za-z0-9_./-]+)*)',product_text)))
    compatibility=list(dict.fromkeys(m[0].strip() for m in re.finditer(r'مناسب (?:با|برای).{1,350}?(?=گارانتی|برند\s*:|فروشنده|$)',product_text)))
    n=qty(title); basis='unknown'; unit=None; pack_cost=None
    seller_text=' | '.join(evidence)
    explicit_single=bool(re.search(r'قیمت\s*(?:برای\s*)?(?:هر\s*عدد|یک\s*عدد|1\s*عدد)',seller_text))
    explicit_pack=bool(re.search(r'قیمت\s*(?:برای\s*)?(?:کل\s*بسته|هر\s*بسته|بسته\s*\d+\s*عددی)',seller_text))
    known_ngk=(bool(re.search(r'\bNGK\b|ان جی کی',title,re.I)) and ('6962' in title or 'BKR6E' in codes) and n==4 and min_order==4 and 'شمع' in title)
    if explicit_single and explicit_pack: basis='conflicting_price_basis'
    elif explicit_single or known_ngk:
        basis='per_piece_explicit' if explicit_single else 'per_piece_user_confirmed_ngk_rule';unit=price
        if price is not None and n:pack_cost=price*n
    elif explicit_pack and n:
        basis='per_pack_explicit';pack_cost=price;unit=price/n if price is not None else None
    elif n and min_order==n and n>1:basis='possible_per_piece_needs_review'
    elif not n:basis='listed_selling_unit_contents_unknown'
    # Minimum spend conditional on confirmed price per order quantity; NobParts NGK is confirmed by user.
    minimum_cost=price*min_order if price is not None and min_order and basis.startswith('per_piece_') else None
    specs=[]
    for tr in soup.select('.product-specs-box tr,.product-specs tr,.specification-table tr,table tr'):
        v=[text(x) for x in tr.select('td,th')];
        if len(v)>=2 and any(v):specs.append(v)
    description=text(soup.select_one('.full-description,.product-description,.short-description,[itemprop=description]'))
    images=[]
    for im in soup.select('.gallery img,.picture img,[itemprop=image],meta[property="og:image"]'):
        src=im.get('content') or im.get('data-src') or im.get('src');
        if src:images.append(urljoin(listing['url'],src))
    # Candidate grouping only: never collapse rows based on unverified codes.
    bkey=re.sub(r'[^\w]','',brand.lower()); ckey='|'.join(codes).lower()
    candidate_group=(bkey+'::'+ckey+'::'+str(n or 'unknown')) if bkey and ckey else ''
    return dict(listing, candidate_group=candidate_group, title=title,brand=brand,manufacturer_code=' | '.join(codes),title_code=titlecode(title),title_piece_count=n,min_order=min_order,listed_price_toman=price,list_price_toman=max(old_seen) if old_seen and price and max(old_seen)>price else None,stock=stock,price_basis=basis,piece_price_toman=unit,title_pack_cost_toman=pack_cost,min_order_cost_toman=minimum_cost,warranty='گارانتی شرکتی' if 'گارانتی شرکتی' in product_text else '',compatibility=' | '.join(compatibility),specifications=dump(specs),description=description,product_text=product_text,images=' | '.join(dict.fromkeys(images)),seller_evidence=seller_text,checked_at=now())

SCHEMA='''CREATE TABLE IF NOT EXISTS tasks(kind TEXT,url TEXT,category TEXT,page INTEGER,status TEXT NOT NULL DEFAULT 'pending',attempts INTEGER NOT NULL DEFAULT 0,error TEXT,checked_at TEXT,PRIMARY KEY(kind,url));
CREATE TABLE IF NOT EXISTS inventory(url TEXT PRIMARY KEY,listing TEXT NOT NULL,detail TEXT,discovered_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sources(url TEXT,category TEXT,page INTEGER,PRIMARY KEY(url,category,page));
CREATE TABLE IF NOT EXISTS pages(url TEXT PRIMARY KEY,category TEXT,page INTEGER,n INTEGER,fingerprint TEXT,max_page INTEGER,checked_at TEXT);
CREATE TABLE IF NOT EXISTS raw(kind TEXT,url TEXT,body BLOB,PRIMARY KEY(kind,url));
CREATE TABLE IF NOT EXISTS events(ts TEXT,kind TEXT,url TEXT,message TEXT);'''
class Store:
    def __init__(self,path):
        self.db=sqlite3.connect(path,timeout=30);self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL');self.db.execute('PRAGMA synchronous=FULL');self.db.executescript(SCHEMA)
    def seed(self,cats):
        with self.db:
            for cat in cats:self.enqueue('category',cat,cat,1)
    def enqueue(self,kind,url,category=None,page=None):self.db.execute('INSERT OR IGNORE INTO tasks(kind,url,category,page) VALUES(?,?,?,?)',(kind,url,category,page))
    def next(self,kind):return self.db.execute("SELECT * FROM tasks WHERE kind=? AND status='pending' ORDER BY rowid LIMIT 1",(kind,)).fetchone()
    def retry_failed(self):
        with self.db:self.db.execute("UPDATE tasks SET status='pending' WHERE status='failed'")
    def raw(self,t,html):
        self.db.execute('INSERT OR REPLACE INTO raw VALUES(?,?,?)',(t['kind'],t['url'],gzip.compress(html.encode('utf-8'),compresslevel=3)))
    def done(self,t):self.db.execute("UPDATE tasks SET status='done',attempts=attempts+1,error=NULL,checked_at=? WHERE kind=? AND url=?",(now(),t['kind'],t['url']))
    def fail(self,t,e,html=None):
        with self.db:
            if html is not None:self.raw(t,html)
            self.db.execute("UPDATE tasks SET status='failed',attempts=attempts+1,error=?,checked_at=? WHERE kind=? AND url=?",(str(e),now(),t['kind'],t['url']))
            self.db.execute('INSERT INTO events VALUES(?,?,?,?)',(now(),t['kind'],t['url'],str(e)))
    def category(self,t,html):
        rows,last,children=parse_listing(html,t['url']); fingerprint=hashlib.sha256('\n'.join(sorted(x['url'] for x in rows)).encode()).hexdigest()
        if rows and self.db.execute('SELECT 1 FROM pages WHERE category=? AND fingerprint=? AND url<>?',(t['category'],fingerprint,t['url'])).fetchone():raise ParseError('Repeated page fingerprint; pagination may be ignored')
        if t['page']>1 and not rows:raise ParseError('Advertised pagination page has no products')
        if t['page']==1 and len(rows)>=40 and last==1:raise ParseError('Full first page but no pagination links; verify before declaring complete')
        # All discoveries and checkpoint are one transaction: no lost URLs on crash.
        with self.db:
            self.raw(t,html)
            self.db.execute('INSERT OR REPLACE INTO pages VALUES(?,?,?,?,?,?,?)',(t['url'],t['category'],t['page'],len(rows),fingerprint,last,now()))
            if t['page']==1:
                for c in sorted(children):self.enqueue('category',c,c,1)
            for p in range(2,last+1):self.enqueue('category',pageurl(t['category'],p),t['category'],p)
            for r in rows:
                self.db.execute('INSERT OR IGNORE INTO inventory(url,listing,discovered_at) VALUES(?,?,?)',(r['url'],dump(r),now()))
                self.db.execute('INSERT OR IGNORE INTO sources VALUES(?,?,?)',(r['url'],t['category'],t['page']))
                self.enqueue('product',r['url'])
            self.done(t)
    def product(self,t,html):
        r=self.db.execute('SELECT listing FROM inventory WHERE url=?',(t['url'],)).fetchone();detail=parse_product(html,json.loads(r['listing']))
        with self.db:
            self.raw(t,html);self.db.execute('UPDATE inventory SET detail=? WHERE url=?',(dump(detail),t['url']));self.done(t)
    def stats(self):return {f'{r[0]}_{r[1]}':r[2] for r in self.db.execute('SELECT kind,status,count(*) FROM tasks GROUP BY kind,status')}

class Client:
    def __init__(self,delay,retries):
        self.s=requests.Session(); self.s.headers.update({'User-Agent':UA,'Accept':'text/html,application/xhtml+xml','Accept-Language':'fa,en;q=0.8'})
        self.delay=delay;self.retries=retries;self.last=0;self.robots=None
    def check_robots(self):
        try:r=self.s.get(BASE+'robots.txt',timeout=(15,35));self.last=time.monotonic()
        except requests.RequestException as e:raise StopCrawl(f'robots.txt network error: {e}')
        if r.status_code==404:return
        if r.status_code!=200:raise StopCrawl(f'robots.txt HTTP {r.status_code}; check site policy before continuing')
        if '<html' in r.text[:500].lower():raise StopCrawl('robots.txt returned HTML, cannot verify crawl policy')
        self.robots=RobotFileParser();self.robots.parse(r.text.splitlines());self.delay=max(self.delay,self.robots.crawl_delay(UA) or 0)
    def get(self,url):
        if self.robots and not self.robots.can_fetch(UA,url):raise StopCrawl('robots.txt disallows '+url)
        for i in range(self.retries):
            time.sleep(max(0,self.delay-(time.monotonic()-self.last)))
            try:
                self.last=time.monotonic();r=self.s.get(url,timeout=(15,45))
                if r.status_code in (401,403,429):raise StopCrawl(f'HTTP {r.status_code}; retry later per site policy; Retry-After={r.headers.get("Retry-After")}')
                if r.status_code in (404,410):raise ParseError(f'HTTP {r.status_code}; URL not verified')
                r.raise_for_status()
                if canon(r.url)!=canon(url):raise ParseError(f'Unexpected redirect to {r.url}')
                if parse_qs(urlsplit(url).query).get('pagenumber') and parse_qs(urlsplit(r.url).query).get('pagenumber')!=parse_qs(urlsplit(url).query).get('pagenumber'):raise ParseError('Pagination parameter removed by redirect')
                r.encoding='utf-8';return r.text
            except requests.RequestException as e:
                if i+1==self.retries:raise StopCrawl(f'Network/server failure after {self.retries} tries: {e}') from e
                time.sleep(min(60,2**(i+1)))

FIELDS='url title sku brand manufacturer_code title_code candidate_group stock listed_price_toman list_price_toman title_piece_count min_order price_basis piece_price_toman title_pack_cost_toman min_order_cost_toman warranty compatibility specifications description product_text images seller_evidence checked_at listing_title listing_stock listing_price listing_text categories discovered_at task_status error'.split()
def export(store,path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_name(path.stem+'.tmp.xlsx')
    wb=xlsxwriter.Workbook(str(tmp),{'constant_memory':True,'strings_to_formulas':False,'strings_to_urls':False})
    head=wb.add_format({'bold':True,'bg_color':'#173B50','font_color':'white','text_wrap':True,'valign':'vcenter'}); moneyfmt=wb.add_format({'num_format':'#,##0.##'})
    def sheet(name,cols,rows):
        s=wb.add_worksheet(name);s.right_to_left();s.freeze_panes(1,0);s.set_row(0,30);s.write_row(0,0,cols,head);n=0
        for i,k in enumerate(cols):s.set_column(i,i,55 if k in ('title','url','listing_title','error','description','product_text','seller_evidence','images','compatibility','listing_text','specifications') else 23)
        for n,r in enumerate(rows,1):
            for j,k in enumerate(cols):
                val=r.get(k)
                if val is None:continue
                if isinstance(val,str):s.write_string(n,j,val[:32767])
                else:s.write(n,j,val,moneyfmt if 'toman' in k or k=='listing_price' else None)
        s.autofilter(0,0,n,len(cols)-1)
    db=store.db
    def rows(filter_stock=None):
        for r in db.execute('SELECT i.*,t.status,t.error,(SELECT group_concat(DISTINCT category) FROM sources WHERE url=i.url) categories FROM inventory i JOIN tasks t ON t.url=i.url AND t.kind=\'product\' ORDER BY i.rowid'):
            a=json.loads(r['detail'] or r['listing']);a.update(categories=r['categories'],discovered_at=r['discovered_at'],task_status=r['status'],error=r['error'])
            if filter_stock is None or a.get('stock')==filter_stock and r['status']=='done':yield a
    stats=store.stats(); unresolved=sum(v for k,v in stats.items() if not k.endswith('_done'))
    counts=collections.Counter(r.get('stock','unverified') for r in rows())
    summary=[{'metric':'crawl_queue_complete','value':'YES' if unresolved==0 and stats.get('category_done',0)>0 else 'NO'},{'metric':'scope','value':'Public category URLs; not proof of hidden catalogue completeness; prices collected over time'},{'metric':'exported_at_utc','value':now()},{'metric':'unique_product_urls','value':db.execute('SELECT count(*) FROM inventory').fetchone()[0]}]
    brand_counts=collections.Counter();category_counts=collections.Counter();groups=collections.Counter()
    for r in rows('available'):
        brand_counts[r.get('brand') or '(unknown)']+=1
        for c in (r.get('categories') or '').split(','):
            if c:category_counts[c]+=1
        if r.get('candidate_group'):groups[r['candidate_group']]+=1
    summary += [{'metric':k,'value':v} for k,v in sorted({**stats,**counts}.items())]
    summary += [{'metric':'available_with_group_key','value':sum(groups.values())},{'metric':'distinct_group_keys_not_verified_physical_count','value':len(groups)},{'metric':'available_without_group_key','value':counts['available']-sum(groups.values())}]

    sheet('Summary',['metric','value'],summary)
    sheet('Available',FIELDS,rows('available'));sheet('All_inventory',FIELDS,rows())
    sheet('Needs_price_review',FIELDS,(r for r in rows('available') if r.get('price_basis') not in ('per_piece_explicit','per_piece_user_confirmed_ngk_rule','per_pack_explicit')))
    sheet('Brands',['brand','available_urls'],({'brand':k,'available_urls':v} for k,v in brand_counts.most_common()))
    sheet('Categories',['category','available_urls'],({'category':k,'available_urls':v} for k,v in category_counts.most_common()))
    sheet('Candidate_groups',['candidate_group','available_urls'],({'candidate_group':k,'available_urls':v} for k,v in groups.most_common()))
    sheet('Category_pages','url category page n max_page checked_at'.split(),(dict(r) for r in db.execute('SELECT * FROM pages ORDER BY category,page')))
    sheet('Unresolved','kind url category page status attempts error checked_at'.split(),(dict(r) for r in db.execute("SELECT * FROM tasks WHERE status<>'done'")))
    sheet('Events','ts kind url message'.split(),(dict(r) for r in db.execute('SELECT * FROM events')))
    wb.close();os.replace(tmp,path)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',default='nob_catalog.sqlite');p.add_argument('--output',default='nob_catalog.xlsx');p.add_argument('--delay',type=float,default=2);p.add_argument('--retries',type=int,default=5);p.add_argument('--export-every',type=int,default=500);p.add_argument('--max-tasks',type=int,default=0,help='Optional pause after N attempted tasks; subsequent run resumes');p.add_argument('--categories',nargs='+',default=ROOTS);p.add_argument('--export-only',action='store_true');p.add_argument('--status',action='store_true');p.add_argument('--discover-only',action='store_true');a=p.parse_args()
    if a.delay<1 or a.retries<1 or a.export_every<1 or a.max_tasks<0:p.error('delay >= 1, retries/export-every >= 1, max-tasks >= 0')
    st=Store(a.db);count=0;rc=0
    try:
        if a.status:print(dump(st.stats()));return 0
        if a.export_only:export(st,a.output);return 0
        cats=[canon(x) for x in a.categories]
        if not all(cats):p.error('Only NobParts category URLs allowed')
        st.seed(cats);st.retry_failed();client=Client(a.delay,a.retries)
        if st.next('category') or (not a.discover_only and st.next('product')):client.check_robots()
        for kind in (['category'] if a.discover_only else ['category','product']):
            while (t:=st.next(kind)) is not None:
                if a.max_tasks and count>=a.max_tasks:break
                html=None
                try:
                    html=client.get(t['url']);getattr(st,kind)(t,html)
                except StopCrawl as e:st.fail(t,e,html);raise
                except ParseError as e:st.fail(t,e,html);print('UNRESOLVED',t['url'],e,flush=True)
                count+=1
                if count%25==0:print(now(),dump(st.stats()),flush=True)
                if count%a.export_every==0:export(st,a.output)
            if a.max_tasks and count>=a.max_tasks:break
    except KeyboardInterrupt:print('Interrupted. Committed tasks retained.',flush=True);rc=130
    except StopCrawl as e:print('Stopped safely:',e,flush=True);rc=2
    finally:
        if not (a.status or a.export_only):
            export(st,a.output);print('CHECKPOINT',dump(st.stats()),flush=True)
        st.db.close()
    if rc:return rc
    return 3 if any(not k.endswith('_done') for k in StoreStats(a.db)) else 0

def StoreStats(path):
    st=Store(path)
    try:return st.stats()
    finally:st.db.close()
if __name__=='__main__':sys.exit(main())
