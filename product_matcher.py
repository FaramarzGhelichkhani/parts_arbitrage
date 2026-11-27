"""Conservative deterministic identity rules. Unknown evidence is not a mismatch.
No price, popularity or AI inputs. Labels are hypotheses, not certified identities.
"""
import json,re
from dk_api import norm,compact,pack,nested
from brand_filter import key,keys,resolve_ids,ALIASES
from nob_source import specs_dict
import vehicle_filter as vf

from part_taxonomy import TYPES, TYPE_PATTERNS, typ, classify
from identity_policy import identity_basis
from evidence_extract import pair_counts, quantity_numbers, title_manufacturer


def words(s):return norm(s).replace('آ','ا')
def contains(text,term):return bool(term and re.search(r'(?<!\w)'+re.escape(term)+r'(?!\w)',text))

def dk_specs(p):
    x=p.get('specifications') or []
    if isinstance(x,str):
        try:x=json.loads(x)
        except ValueError:return {}
    if isinstance(x,dict):return x
    out={}
    for group in x if isinstance(x,list) else []:
        if not isinstance(group,dict):continue
        for a in group.get('attributes',[]):
            if isinstance(a,dict) and a.get('title'):out.setdefault(norm(a['title']),[]).extend(a.get('values') if isinstance(a.get('values'),list) else [a.get('values')])
    return out

def vals(spec,names):
    out=[]
    names={norm(x) for x in names}
    for k,v in spec.items():
        if norm(k) in names:out.extend(str(x) for x in (v if isinstance(v,list) else [v]) if x is not None)
    return out

def brand_status(db,n,p):
    source=n.get('filter_brand',n.get('brand'))
    b=p.get('brand') or nested(p,'data_layer','brand')
    if isinstance(b,str):b={'title_fa':b}
    if not isinstance(b,dict):b={}
    name=b.get('title_fa') or b.get('title_en') or ''
    generic={key(x) for x in ('متفرقه','بدون برند','miscellaneous','other','generic','ناشناس')}
    if not source or n.get('brand_conflict'):return 'unknown',name
    if not name or key(name) in generic:
        return ('same',name) if manufacturer_title_evidence(n,p) else ('unknown',name)
    # Explicit bilingual names may be supplied by either catalog.
    source_keys={key(source)}
    # Full/short catalog names only; generic 'کابل خودرو' is not a manufacturer alias.
    catalog_names=[{'مدرن','گروه پژوهش صنعت مدرن'}, {'یاتاقان بوش ایران','یاتاقان بوش ایران (IBBC)','IBBC'}]
    for names in catalog_names:
        group={key(x) for x in names}
        if source_keys & group and group & keys(b):return 'same',name
    m=re.fullmatch(r'(.+?)\s*\(([A-Za-z][A-Za-z0-9 -]{1,30})\)\s*',str(source))
    if m:source_keys.update(key(x) for x in m.groups())
    if source_keys & keys(b):return 'same',name
    bids,_=resolve_ids(db,source)
    target_ids,_=resolve_ids(db,name)
    if key(source) in keys(b) or b.get('id') in bids or set(bids)&set(target_ids):return 'same',name
    # Reverse aliases only when explicitly defined (no prefix/fuzzy equivalence).
    for canon,aa in ALIASES.items():
        group={key(x) for x in [canon,*aa]}
        if source_keys & group and group & keys(b):return 'same',name
    # Unknown aliases or a conflicting explicit title are review, not hard rejection.
    if contains(words(p.get('title_fa')),words(source)) or key(source) in key(name) or key(name) in key(source):return 'unknown',name
    return 'different',name

CODE_FIELDS={'شماره فنی','کد فنی','شماره قطعه','کد سازنده','manufacturer part number','mpn'}
CODE_TOKEN=r'[A-Za-z0-9][A-Za-z0-9./_-]{2,49}'
DIG=str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩','01234567890123456789')
def code_tokens(s):
    return {x.upper().strip('./_-') for x in re.findall(CODE_TOKEN,str(s or '').translate(DIG)) if re.search(r'\d',x) and len(x.strip('./_-'))>=3}
def labeled(t):
    return {x.upper().strip('./_-') for x in re.findall(r'(?:کد|شماره فنی|مدل)\s*[:：]?\s*('+CODE_TOKEN+')',str(t or '').translate(DIG)) if re.search(r'\d',x) and x not in {'206','207','405','111','131','132','141','151','1800','1600','2000','TU3','TU5','EF7','XU7','M15','L90'}}
# Manufacturer numbers are brand-local. Preserve leading zeros and do not collapse decimal points.
NON_PART_CODES={'206','207','405','111','131','132','141','151','1800','1600','2000','TU3','TU5','EF7','XU7','M15','L90','H30','S30','XUM','MA5','BE','STD','ELX','530','550','315','110'}
def canonical_code(x):
    return re.sub(r'[-_]', '',x.upper())
def mixed_codes(t):
    return {x for x in code_tokens(t) if x not in NON_PART_CODES and re.search(r'[A-Z]',x) and re.search(r'\d',x) and (len(x)>=5 or re.fullmatch(r'\dPK\d+',x)) and not re.fullmatch(r'(?:TU|EF|XU|M|H|S|A|L|X)\d{1,3}|\d+(?:[.,]\d+)?(?:MM|CM|V|W|A|OHM)|\dPK\d+',x)}
def codes(n,p,spec,brand='unknown'):
    ns=specs_dict(n.get('specifications'))
    a=code_tokens(n.get('manufacturer_code'))|set().union(*(code_tokens(x) for x in vals(ns,CODE_FIELDS)))
    b=set().union(*(code_tokens(x) for x in vals(spec,CODE_FIELDS)))
    na=(a|code_tokens(n.get('title_code'))|labeled(n.get('title'))|mixed_codes(n.get('title')))-NON_PART_CODES
    da=(b|labeled(p.get('title_fa'))|mixed_codes(p.get('title_fa')))-NON_PART_CODES
    # Technical quantities are not manufacturer numbers; explicit MPN wins.
    def noncodes(title,fields):
        out=quantity_numbers(title)
        for value in vals(fields,{'تعداد دندانه','تعداد شیار','تعداد پین','تعداد خار','تعداد سوراخ','تعداد لایه','تعداد سیم'}):
            m=re.fullmatch(r'\s*(\d+)(?:\s+\S+)?\s*',str(value).translate(DIG))
            if m:out.add(m[1])
        return out
    na-=noncodes(n.get('title'),ns)-a
    da-=noncodes(p.get('title_fa'),spec)-b
    if typ(n.get('title')) in {'belt','timing_belt','roller_bearing','ball_bearing'}:
        standard=lambda x: bool(re.fullmatch(r'\dPK\d+|(?:(?:302|303|313|320|322|323|329|330|331|332)[0-9]{2}|6[0234][0-9]{2})',x))
        na={x for x in na if not standard(x) or x in a};da={x for x in da if not standard(x) or x in b}
    # English title corroborates, but cannot override a conflicting Persian title.
    raw_shared={canonical_code(x) for x in na}&{canonical_code(x) for x in da}
    # Never use cross-brand code equality as identity evidence (or inequality as a rejection).
    if brand!='same':return 'not_comparable',sorted(na),sorted(da),[]
    if a and b and not {canonical_code(x) for x in a}&{canonical_code(x) for x in b}:
        return 'different',sorted(na),sorted(da),[]
    # Same-brand spark plug model codes are specific. A numeric stock number and an
    # alphanumeric model may coexist; don't infer different namespaces are equal.
    # Conflicting explicit MPN/title evidence within one brand is not a match.
    if raw_shared:
        if a and da and not {canonical_code(x) for x in a}&{canonical_code(x) for x in da}:
            return 'unknown',sorted(na),sorted(da),sorted(raw_shared)
        if typ(n.get('title'))=='spark_plug' and '6962' in na and any(re.fullmatch(r'BKR6E[A-Z0-9]+',x) for x in da):
            return 'different',sorted(na),sorted(da),[]
        return 'same',sorted(na),sorted(da),sorted(raw_shared)
    if typ(n.get('title'))=='spark_plug' and na and da:
        numeric_a={x for x in na if x.isdigit() and len(x)>=4};numeric_b={x for x in da if x.isdigit() and len(x)>=4}
        mixed_a={x for x in na if re.search('[A-Z]',x)};mixed_b={x for x in da if re.search('[A-Z]',x)}
        if (numeric_a and numeric_b) or (mixed_a and mixed_b):return 'different',sorted(na),sorted(da),[]
        # NGK 6962/BKR6E documented pair; no broad prefix equivalence.
        if key(n.get('filter_brand',n.get('brand'))) in {key(x) for x in ('NGK','ان جی کی','ان جی کی (NGK)')} and '6962' in na and mixed_b:
            models={canonical_code(x) for x in mixed_b if re.fullmatch(r'[A-Z]{2,}[0-9][A-Z0-9-]+',x)}
            if 'BKR6E' in models and not numeric_b:return 'same',sorted(na),sorted(da),['6962/BKR6E']
            if models and 'BKR6E' not in models:return 'different',sorted(na),sorted(da),[]
    return 'unknown',sorted(na),sorted(da),[]

def count_values(t,spec,explicit=None):
    counts=set()
    if explicit and str(explicit).isdigit():counts.add(int(explicit))
    q=pack(t)
    if q:counts.add(int(q))
    for v in vals(spec,{'تعداد در بسته بندی','تعداد در بسته','تعداد قطعات','تعداد'}):
        if re.fullmatch(r'\d+(?:\s*(?:عدد|عددی|قطعه))?',norm(v)):counts.add(int(re.match(r'\d+',norm(v))[0]))
        elif pack(v):counts.add(int(pack(v)))
        counts.update(pair_counts(v))
    counts.update(pair_counts(t))
    return counts

NEG=r'(?:مناسب\s+(?:این خودرو\s+)?(?:نیست|نمی باشد)|سازگار\s+(?:نیست|نمی باشد)|قابل\s+(?:نصب|استفاده)\s+(?:نیست|نمی باشد)|عدم سازگاری|به جز|بجز|غیر از|نامناسب\s+برای|مناسب\s+برای.{0,70}?(?:نیست|نمی باشد))'
def vehicle_ids(db,texts):
    out=set()
    for s in texts:
        t=norm(s)
        if not t:continue
        t=re.sub(r'\bکد\s+[a-z0-9]+',' ',t)
        out.update(h[2] for h in vf.matches(db,t))
    return out

def vehicle_status(db,n,p,spec):
    ns=specs_dict(n.get('specifications')); fields={'مدل خودرو','مناسب برای خودرو','توضیحات مدل خودرو','سازگاری','مناسب برای'}
    def evidence(title,structured,descriptions):
        positive=set();negative=set()
        for t in [title,*structured]:
            for clause in re.split(r'[.!؛;\n]+',str(t or '')):
                ids=vehicle_ids(db,[clause]);(negative if re.search(NEG,norm(clause)) else positive).update(ids)
        for t in descriptions:
            for clause in re.split(r'[.!؛;\n]+',str(t or '')):
                if re.search(r'مناسب|سازگار|قابل نصب|قابل استفاده',clause):
                    ids=vehicle_ids(db,[clause]);(negative if re.search(NEG,norm(clause)) else positive).update(ids)
        return positive,negative
    model=str(n.get('vehicle_model') or '')
    if re.fullmatch(r'(206|207|405)',norm(model)) and 'پژو' in norm(n.get('vehicle_brand')):model='پژو '+model
    a,an=evidence(re.split(r'\s+برند\s+',str(n.get('title') or ''))[0],[model,n.get('compatibility'),*vals(ns,fields)],[n.get('short_description'),n.get('description')])
    b,bn=evidence(p.get('title_fa'),vals(spec,fields),[nested(p,'review','description'),*vals(spec,{'سایر توضیحات'})])
    if (a&bn) or (b&an):return 'incompatible',sorted(a),sorted(b)
    # Generic Pride vs a named Pride variant is a family-level compatibility clue,
    # not proof that two different specific trims are interchangeable.
    def pride(ids):
        out=set()
        for i in ids:
            row=db.execute('SELECT body FROM vehicles WHERE id=?',(i,)).fetchone()
            if row:
                d=json.loads(row[0]);f=norm(d.get('title_fa'));e=norm(d.get('title_en'))
                if 'پراید' in f or 'pride' in e:out.add('generic' if f=='پراید' or e=='pride' else 'specific')
        return out
    pa,pb=pride(a),pride(b)
    if a&b or (pa and pb and ('generic' in pa or 'generic' in pb)):
        return 'compatible',sorted(a),sorted(b)
    # No overlap alone is not proof of incompatibility: retain as review, not exact.
    return ('disjoint' if a and b else 'unknown'),sorted(a),sorted(b)

QUALIFIERS={
 'side':('چپ','راست'), 'position':('جلو','عقب'), 'version':('طرح قدیم','طرح جدید'),
 'engine':('tu3','tu5','ef7','xu7','m15','xum'), 'gearbox':('ma5','be'),
 'steering':('فرمان برقی','فرمان هیدرولیک'),'temperature':('پایه کوتاه','پایه بلند'),
 'electrode':('تک پلاتین','دو پلاتین','چهار پلاتین'), 'fan_mount':('خاری','پیچی'),
 'transmission':('اتوماتیک','دستی'), 'degree':('صفر درجه','0 درجه','هفت درجه','7 درجه','90 درجه','45 درجه'),
}
def qualifiers(n,p,spec):
    a=norm(n.get('title')); b=norm(p.get('title_fa')); conflicts=[];missing=[]
    extra=norm(' '.join(vals(spec,{'محل نصب','نوع موتور','نوع گیربکس','نوع پایه','ویژگی های شمع خودرو','مدل خودرو','توضیحات مدل خودرو'})))
    for field,items in QUALIFIERS.items():
        aa={x for x in items if contains(a,x)};bb={x for x in items if contains(b+' '+extra,x)}
        if aa and bb and not aa&bb:conflicts.append(field)
        elif aa and not aa<=bb:missing.append(field)
    return conflicts,missing

# Quantity evidence is based on explicit wording, not a component-type whitelist.
# Group/consumable names are ambiguous when quantity is unstated.
def single_allowed(t,typ=None):
    return not re.search(PACK_RISK,norm(t))
# Compare technical characteristics, not seller codes or words in generic marketing copy.
TECH_FIELDS={'محل نصب','جهت نصب','نوع موتور','نوع گیربکس','نوع پایه','ویژگی های شمع خودرو','مدل خودرو','توضیحات مدل خودرو','مدل','نوع','تعداد شیار','سایز','طول','ابعاد','آلیاژ جرقه زن','نوع چراغ خودرو','ویژگی های کابل','نوع شیشه بالابر','نوع اتصال','نوع موتور فن و تهویه','سایز یاتاقان','نوع یاتاقان','نوع رگلاتور','تعداد دور','تعداد سیم','توان','طول کابل','ضخامت','نوع چراغ','نوع لنز'}
def technical_props(title,spec,part):
    t=norm(str(title or '')+' '+' '.join(vals(spec,TECH_FIELDS)))
    out={}
    for field,items in QUALIFIERS.items():
        field_text=re.sub(r'(?<!\w)ترمز\s+دستی(?!\w)','ترمز',t) if field=='transmission' else t
        matches={x for x in items if contains(field_text,x)}
        if field=='degree':matches={{'صفر درجه':'0 درجه','هفت درجه':'7 درجه'}.get(x,x) for x in matches}
        if matches:out[field]=matches
    # Explicit, reusable size/version expressions are features, not title scores.
    for field,noun in [('slot_length','شیار'),('stem_length','پایه'),('shaft_length','محور')]:
        found=set(re.findall(r'(?<!\w)'+noun+r'\s+(بلند|کوتاه)(?!\w)',t))
        if found:out[field]=found
    # Gearbox / engine in a long fitment list can have multiple values. Never infer a unique version.
    if part=='fan_motor':
        speed={label for label,pat in [('one',r'(?<!\w)(?:یک|1|تک) دور(?!\w)'),('two',r'(?<!\w)(?:دو|2) دور(?!\w)')] if re.search(pat,t)}
        if speed:out['fan_speed']=speed
    if part=='fuel_pump':
        head={x for x in ('سر بزرگ','سر کوچک') if contains(t,x) or contains(t,x.replace(' ',''))}
        if head:out['pump_head']=head
        regulator={x for x in ('با رگلاتور','بدون رگلاتور') if contains(t,x)}
        if regulator:out['pump_regulator']=regulator
    if part in {'throttle_cable','clutch_cable','head_gasket'}:
        raw=str(title or '')+' '+' '.join(vals(spec,{'طول','طول کابل','ضخامت','ابعاد'}))
        raw=raw.translate(DIG).lower()
        for m in re.finditer(r'(?<![\d.])(\d+(?:[.٫]\d+)?)\s*(mm|cm|میلی\s*متر|سانتی\s*متر)(?!\w)',raw):
            value=float(m[1].replace('٫','.'))*(10 if m[2]=='cm' or 'سانتی' in m[2] else 1)
            out.setdefault('thickness_mm' if part=='head_gasket' else 'length_mm',set()).add(str(value))
    if part in {'headlight','taillight','fog_light'}:
        lens={x for x in ('شیشه ایرانی','شیشه خارجی','طلق','لنز پلاستیکی','لنز شیشه ای') if contains(t,x)}
        origin={x for x in lens if x in ('شیشه ایرانی','شیشه خارجی')}
        if origin:out['lens_origin']=origin
        if lens & {'شیشه ایرانی','شیشه خارجی','لنز شیشه ای'}:out['lens_material']={'glass'}
        elif lens & {'طلق','لنز پلاستیکی'}:out['lens_material']={'plastic'}
    if part in {'window_regulator','window_motor'}:
        drive={x for x in ('برقی','دستی') if contains(t,x)}
        if drive:out['window_drive']=drive
    if part=='engine_mount':
        m=re.search(r'\bشماره\s+(یک|دو|سه|چهار|[1-4])\b',t)
        if m:out['mount_number']={{'یک':'1','دو':'2','سه':'3','چهار':'4'}.get(m[1],m[1])}
    if part in {'belt','timing_belt'}:
        m=re.search(r'\b([345678])\s*pk\s*(\d{3,5})\b',t)
        if m:out['belt_size']={m[1]+'PK'+m[2]}
    if part in {'roller_bearing','ball_bearing'}:
        # Standard bearing size designation, not manufacturer-local MPN.
        z={x for x in re.findall(r'(?<!\d)(?:(?:302|303|313|320|322|323|329|330|331|332)[0-9]{2}|6[0234][0-9]{2})(?!\d)',t)}
        if z:out['bearing_standard']=z
    if part=='bearing_set':
        # Structured additional technical description can identify set composition.
        t+=' '+norm(' '.join(vals(spec,{'سایر توضیحات'})))
        kinds={x for x in ('ثابت','متحرک') if contains(t,x)}
        if kinds:out['bearing_kind']=kinds
        if contains(t,'std') or contains(t,'استاندارد'):out['bearing_size']={'STD'}
        m=re.search(r'(?<!\d)(0[.,](?:25|50|75)|1[.,]00)(?!\d)',str(title or '')+' '+' '.join(vals(spec,{'سایز','سایز یاتاقان'})))
        if m:out['bearing_size']={m[1].replace(',','.')}
    if part=='spark_plug':
        alloy=set()
        for v in vals(spec,{'آلیاژ جرقه زن'}):
            v=norm(v)
            if v:alloy.add(v)
        # 'تک پلاتین' often means single ground electrode, not necessarily platinum alloy.
        if re.search(r'(?:آلیاژ|جنس) (?:الکترود|جرقه زن) پلاتین',t):alloy.add('پلاتین')
        if contains(t,'ایریدیوم'):alloy.add('ایریدیوم')
        if alloy:out['spark_alloy']=alloy
    if 'شفت' in t:
        if re.search(r'شفت\s+(?:دوم|ثانویه)',t):out['shaft']={'second'}
        elif re.search(r'شفت\s+(?:اول|اولیه)',t):out['shaft']={'first'}
    return out

def distinctive(n,p,spec):
    a=typ(n.get('title'));b=typ(p.get('title_fa'))
    aa=technical_props(n.get('title'),specs_dict(n.get('specifications')),a)
    bb=technical_props(p.get('title_fa'),spec,b)
    conflict=[k for k in aa.keys()&bb.keys() if not aa[k]&bb[k] or (k in {'bearing_kind','spark_alloy'} and aa[k]!=bb[k])]
    missing=[k for k in aa if k not in bb or not aa[k]<=bb[k]]
    shared=[k for k in aa.keys()&bb.keys() if aa[k]==bb[k]]
    # Explicit target-only discriminators cannot silently resolve a code-less source.
    target_only=[k for k in bb if k not in aa and k in {'side','version','engine','gearbox','window_drive','mount_number','degree','belt_size','bearing_kind','bearing_size','shaft','transmission','steering','lens_origin','lens_material','spark_alloy','fan_speed','pump_head','pump_regulator','length_mm','thickness_mm','slot_length','stem_length','shaft_length'}]
    # Generic comparison of shared structured technical fields, independent of family.
    # Use exact normalized value or explicit units; do not compare free-form descriptions.
    def fields(spec):
        out={}
        for k,v in spec.items():
            k=norm(k)
            if not re.fullmatch(r'(?:ضخامت|طول(?: کابل)?|عرض|ارتفاع|قطر(?: داخلی| خارجی)?|ولتاژ|توان|امپر|آمپر|تعداد (?:پین|خار|شیار|سوراخ|لایه|سیم|دندانه)|سایز(?: یاتاقان)?|جنس(?: قطعه| بدنه)?)',k):continue
            values={str(x).translate(DIG).lower().strip().replace('٫','.').replace('،',',') for x in (v if isinstance(v,list) else [v]) if x is not None and str(x).strip()}
            if values:out['spec:'+k]=values
        return out
    sa,sb=fields(specs_dict(n.get('specifications'))),fields(spec)
    for k in sa.keys()&sb.keys():
        aa[k]=sa[k];bb[k]=sb[k]
        if sa[k]==sb[k]:shared.append(k)
        # Distinct unambiguous numeric values with matching units are conflicts.
        elif all(re.fullmatch(r'\d+(?:\.\d+)?(?:\s*(?:mm|cm|v|w|a|میلی متر|سانتی متر|ولت|وات|امپر|آمپر))?',x) for x in sa[k]|sb[k]):
            def unit(x):return re.sub(r'[\d.\s]','',x)
            if len({unit(x) for x in sa[k]|sb[k]})==1 and not sa[k]&sb[k]:conflict.append(k)
            else:missing.append(k)
        else:missing.append(k)
    # Repair/standard bearing grade is audit-only, not a match gate.
    ignored={'bearing_size','spec:سایز یاتاقان'}
    return sorted(set(conflict)-ignored),sorted(set(missing)-ignored),sorted(set(shared)),sorted(set(target_only)-ignored),aa,bb

# Common evidence instead of a mandatory per-family whitelist. Taxonomy only
# normalizes synonyms; it is not required for identity. No score is a probability.
PACK_RISK=r'(?<!\w)(?:بسته|جفت|ست|کیت|مجموعه|(?:یک|دو|[12]) دست|سری|یاتاقان|یاتاقانهای|لنت|شمع|واشرها|پیچها|خارها|فیلترها)(?!\w)'

def component_name(title,spec):
    """Extract the component name, not a normalized whole-title fingerprint.

    Prefer a recognized noun phrase or an explicit component-name field.
    For unknown names, accept a leading multiword noun phrase only when an
    independently recognizable technical modifier provides its boundary.
    Unknown is legitimate evidence; never infer a name from arbitrary overlap.
    """
    kind=typ(title)
    if kind:return kind
    for value in vals(spec,{'نام قطعه','نوع قطعه','نام محصول'}):
        name=words(value)
        k=typ(value)
        if k:return k
        if len(name.split())>=2 and not re.search(r'\d|برند|مناسب برای',name):
            return 'name:'+name
    m=re.match(r'^(.+?)\s+(?:شیار|پایه|محور)\s+(?:بلند|کوتاه)(?!\w)',words(title))
    if m and len(m[1].split())>=2:
        return 'name:'+m[1]
    return None

def generic_single(title,part,explicit):
    # A likely single item is NOT proof of the seller's purchase price basis.
    if explicit:return explicit=={1}
    return single_allowed(title,part)

def title_brand_hint(n,p):
    source=str(n.get('filter_brand',n.get('brand')) or '')
    if not source or n.get('brand_conflict'):return False
    if key(source) in {key('کابل خودرو'),key('متفرقه'),key('بدون برند')}:return False
    bare=re.sub(r'\s*\([A-Za-z0-9 -]+\)\s*$', '', source)
    return contains(words(p.get('title_fa')),words(bare))

def manufacturer_title_evidence(n,p):
    source=str(n.get('filter_brand',n.get('brand')) or '')
    if not source or n.get('brand_conflict') or key(source) in {key(x) for x in ('کابل خودرو','متفرقه','بدون برند','generic','other','miscellaneous')}:return False
    bare=re.sub(r'\s*\([A-Za-z0-9 -]+\)\s*
    spec=dk_specs(p); ns=specs_dict(n.get('specifications'))
    a=typ(n.get('title')); b=typ(p.get('title_fa'))
    an=component_name(n.get('title'),ns); bn=component_name(p.get('title_fa'),spec)
    component_same=bool(an and an==bn)
    # Different explicitly recognized component names are evidence of different
    # parts. Missing taxonomy is not a mismatch and cannot veto a shared MPN.
    component_conflict=bool(an and bn and an!=bn and {an,bn}!={'roller_bearing','ball_bearing'})
    ts='same' if component_same else 'different' if component_conflict else 'unknown'
    brand,name=brand_status(db,n,p);code,nc,dc,shared=codes(n,p,spec,brand)
    brand_basis='title_manufacturer' if brand=='same' and (not name or key(name) in {key(x) for x in ('متفرقه','بدون برند','miscellaneous','other','generic','ناشناس')}) else 'structured_brand' if brand=='same' else brand
    av,bv=count_values(n.get('title'),ns,n.get('title_piece_count')),count_values(p.get('title_fa'),spec)
    ps='same' if len(av)==len(bv)==1 and av==bv else 'different' if len(av)==len(bv)==1 else 'unknown'
    pack_basis='explicit' if ps!='unknown' else 'unknown'
    car,ca,cb=vehicle_status(db,n,p,spec)
    conf,missing,features,target_only,aa,bb=distinctive(n,p,spec)
    # Quantity inference uses component evidence, not equality or similarity of titles.
    if stage=='detail' and ps=='unknown' and (component_same or (code=='same' and not component_conflict)) and generic_single(n.get('title'),a,av) and generic_single(p.get('title_fa'),b,bv) and av<={1} and bv<={1}:
        ps='same';pack_basis='inferred_single_component';av={1};bv={1}
    unrelated=component_conflict and code!='same'
    identity_conflicts=[]
    if unrelated:identity_conflicts.append('part_type')
    if code=='different':identity_conflicts.append('manufacturer_number')
    if car=='incompatible':identity_conflicts.append('vehicle')
    identity_conflicts.extend(x for x in conf if not (stage=='summary' and brand==code=='same' and x in ('engine','gearbox','transmission')))
    if nested(p,'properties','is_fake') is True or p.get('is_fake') is True:identity_conflicts.append('marked_fake')
    if brand=='different':identity_conflicts.append('brand')
    reasons=list(identity_conflicts)
    if ps=='different':reasons.append('package_count')
    # No title equality, title similarity threshold, or family admission whitelist.
    basis=identity_basis(brand=brand,code=code,vehicle=car,component_same=component_same,
        component_conflict=component_conflict,conflicts=identity_conflicts,missing=missing,
        target_only=target_only,shared_features=features,both_codes=bool(nc and dc),
        group_risk=bool(re.search(PACK_RISK,norm(n.get('title'))) or re.search(PACK_RISK,norm(p.get('title_fa')))))
    identity_confirmed=bool(stage=='detail' and basis)
    # Retain exact-sale-unit semantics of MATCHED and the old alternative sheets.
    # An identified part with a different/unknown package is separately auditable.
    alternative=None
    if component_same and car=='compatible' and 'marked_fake' not in reasons:
        if brand=='different' and not conf and not missing and not target_only and (features or not re.search(PACK_RISK,norm(n.get('title')))):
            alternative='OTHER_BRAND' if ps=='same' else 'OTHER_BRAND_PACK_UNCERTAIN'
        elif conf or code=='different' or ps=='different':alternative='RELATED_VERSION'
    if reasons:label='EQUIVALENT' if alternative=='OTHER_BRAND' and reasons==['brand'] else 'REJECTED'
    elif identity_confirmed and ps=='same':label='MATCHED'
    else:label='PROBABLE_MATCH' if component_same or code=='same' else 'UNKNOWN'
    return dict(label=label,brand=brand,dk_brand=name,part_type=ts,nob_type=a,dk_type=b,code=code,nob_codes=nc,dk_codes=dc,shared_codes=shared,vehicle=car,nob_vehicles=ca,dk_vehicles=cb,pack=ps,nob_pack=sorted(av),dk_pack=sorted(bv),pack_basis=pack_basis,conflicts=reasons,unknown_qualifiers=missing,shared_qualifiers=features,target_only_qualifiers=target_only,nob_features={k:sorted(v) for k,v in aa.items()},dk_features={k:sorted(v) for k,v in bb.items()},brand_title_hint=title_brand_hint(n,p),brand_basis=brand_basis,match_basis=basis if label=='MATCHED' else None,alternative=alternative,stage=stage,unrelated=unrelated,nob_component_name=an,dk_component_name=bn,identity_confirmed=identity_confirmed,identity_basis=basis if identity_confirmed else None,package_comparable=ps=='same')
, '', source)
    names={source,bare}
    m=re.fullmatch(r'.+?\s*\(([A-Za-z][A-Za-z0-9 -]+)\)\s*',source)
    if m:names.add(m[1])
    for canon,aa in ALIASES.items():
        group={key(x) for x in [canon,*aa]}
        if {key(x) for x in names}&group:names.update([canon,*aa])
    if key(source) in {key(x) for x in ('یاتاقان بوش ایران','یاتاقان بوش ایران (IBBC)','IBBC')}:
        names.update(['یاتاقان بوش ایران','IBBC'])
    return title_manufacturer(p.get('title_fa'),names)

def evaluate(db,n,p,stage='detail'):
    spec=dk_specs(p); ns=specs_dict(n.get('specifications'))
    a=typ(n.get('title')); b=typ(p.get('title_fa'))
    an=component_name(n.get('title'),ns); bn=component_name(p.get('title_fa'),spec)
    component_same=bool(an and an==bn)
    # Different explicitly recognized component names are evidence of different
    # parts. Missing taxonomy is not a mismatch and cannot veto a shared MPN.
    component_conflict=bool(an and bn and an!=bn and {an,bn}!={'roller_bearing','ball_bearing'})
    ts='same' if component_same else 'different' if component_conflict else 'unknown'
    brand,name=brand_status(db,n,p);code,nc,dc,shared=codes(n,p,spec,brand)
    av,bv=count_values(n.get('title'),ns,n.get('title_piece_count')),count_values(p.get('title_fa'),spec)
    ps='same' if len(av)==len(bv)==1 and av==bv else 'different' if len(av)==len(bv)==1 else 'unknown'
    pack_basis='explicit' if ps!='unknown' else 'unknown'
    car,ca,cb=vehicle_status(db,n,p,spec)
    conf,missing,features,target_only,aa,bb=distinctive(n,p,spec)
    # Quantity inference uses component evidence, not equality or similarity of titles.
    if stage=='detail' and ps=='unknown' and (component_same or (code=='same' and not component_conflict)) and generic_single(n.get('title'),a,av) and generic_single(p.get('title_fa'),b,bv) and av<={1} and bv<={1}:
        ps='same';pack_basis='inferred_single_component';av={1};bv={1}
    unrelated=component_conflict and code!='same'
    identity_conflicts=[]
    if unrelated:identity_conflicts.append('part_type')
    if code=='different':identity_conflicts.append('manufacturer_number')
    if car=='incompatible':identity_conflicts.append('vehicle')
    identity_conflicts.extend(x for x in conf if not (stage=='summary' and brand==code=='same' and x in ('engine','gearbox','transmission')))
    if nested(p,'properties','is_fake') is True or p.get('is_fake') is True:identity_conflicts.append('marked_fake')
    if brand=='different':identity_conflicts.append('brand')
    reasons=list(identity_conflicts)
    if ps=='different':reasons.append('package_count')
    # No title equality, title similarity threshold, or family admission whitelist.
    basis=identity_basis(brand=brand,code=code,vehicle=car,component_same=component_same,
        component_conflict=component_conflict,conflicts=identity_conflicts,missing=missing,
        target_only=target_only,shared_features=features,both_codes=bool(nc and dc),
        group_risk=bool(re.search(PACK_RISK,norm(n.get('title'))) or re.search(PACK_RISK,norm(p.get('title_fa')))))
    identity_confirmed=bool(stage=='detail' and basis)
    # Retain exact-sale-unit semantics of MATCHED and the old alternative sheets.
    # An identified part with a different/unknown package is separately auditable.
    alternative=None
    if component_same and car=='compatible' and 'marked_fake' not in reasons:
        if brand=='different' and not conf and not missing and not target_only and (features or not re.search(PACK_RISK,norm(n.get('title')))):
            alternative='OTHER_BRAND' if ps=='same' else 'OTHER_BRAND_PACK_UNCERTAIN'
        elif conf or code=='different' or ps=='different':alternative='RELATED_VERSION'
    if reasons:label='EQUIVALENT' if alternative=='OTHER_BRAND' and reasons==['brand'] else 'REJECTED'
    elif identity_confirmed and ps=='same':label='MATCHED'
    else:label='PROBABLE_MATCH' if component_same or code=='same' else 'UNKNOWN'
    return dict(label=label,brand=brand,dk_brand=name,part_type=ts,nob_type=a,dk_type=b,code=code,nob_codes=nc,dk_codes=dc,shared_codes=shared,vehicle=car,nob_vehicles=ca,dk_vehicles=cb,pack=ps,nob_pack=sorted(av),dk_pack=sorted(bv),pack_basis=pack_basis,conflicts=reasons,unknown_qualifiers=missing,shared_qualifiers=features,target_only_qualifiers=target_only,nob_features={k:sorted(v) for k,v in aa.items()},dk_features={k:sorted(v) for k,v in bb.items()},brand_title_hint=title_brand_hint(n,p),match_basis=basis if label=='MATCHED' else None,alternative=alternative,stage=stage,unrelated=unrelated,nob_component_name=an,dk_component_name=bn,identity_confirmed=identity_confirmed,identity_basis=basis if identity_confirmed else None,package_comparable=ps=='same')
