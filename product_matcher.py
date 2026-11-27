"""Conservative deterministic identity rules. Unknown evidence is not a mismatch.
No price, popularity or AI inputs. Labels are hypotheses, not certified identities.
"""
import json,re
from dk_api import norm,compact,pack,nested
from brand_filter import key,keys,resolve_ids,ALIASES
from nob_source import specs_dict
import vehicle_filter as vf

# Specific components precede broader families. Do not equate complete units and components.
TYPES={
 'spark_plug':['شمع موتور','شمع خودرو','شمع'], 'spark_wire':['وایر شمع','وایر موتور','وایر'],
 'fan_motor':['موتور فن','موتور پروانه فن'],'fan_blade':['پروانه فن','پروانه خنک کننده'],'fan_assembly':['مجموعه فن','فن کامل','فن رادیاتور'],
 'injector_clip':['خار سوزن انژکتور','خار فلزی قفل سوزن انژکتور','خار فلزی سوزن انژکتور','خار انژکتور'],'injector':['سوزن انژکتور','انژکتور'],
 'fuel_pump_motor':['مغزی پمپ بنزین','موتور پمپ بنزین'],'fuel_pump':['پمپ بنزین','پمپ سوخت'],'fuel_cap':['درب باک','درپوش باک','پیچ باک'],
 'stepper':['استپر موتور','استپر دریچه گاز','استپر'],'map_sensor':['سنسور مپ','سنسور فشار منیفولد'],
 'roller_bearing':['رولبرینگ'],'ball_bearing':['بلبرینگ'],'gearbox_guide':['قیفی گیربکس','قیفی بلبرینگ کلاچ','قیفی کلاچ'],
 'stabilizer_link':['سیبک تعادل','سیبک میل موجگیر','میل موجگیر'],'steering_joint':['سیبک فرمان','سیبک مفصل فرمان'],'ball_joint':['سیبک طبق','سیبک زیر کمک'],
 'fog_light':['چراغ مه شکن','مه شکن','چراغ مهشکن'],'headlight':['چراغ جلو','چراغ اصلی جلو'],'taillight':['چراغ عقب','چراغ خطر عقب'],
 'belt':['تسمه دینام و کولر','تسمه دینام','تسمه کمپرسور کولر','تسمه کولر','تسمه'],'timing_belt':['تسمه تایم','تسمه تایمینگ'],
 'window_motor':['موتور شیشه بالابر','موتور شیشه بالا بر'],'window_regulator':['شیشه بالابر','شیشه بالا بر','مکانیزم شیشه بالابر'],
 'throttle_cable':['کابل گاز','کابل سیم گاز','سیم گاز'],'clutch_cable':['کابل کلاچ','سیم کلاچ'],'bearing_set':['ست یاتاقان','یاتاقان ثابت','یاتاقان متحرک','یاتاقان'],
 'engine_mount':['دسته موتور'],'head_gasket':['واشر سرسیلندر','واشر سر سیلندر'],'brake_disc':['دیسک ترمز','دیسک چرخ'],
 'brake_pad':['لنت ترمز','لنت'],'brake_shoe':['لنت کفشکی','کفشک ترمز'],'speed_sensor':['سنسور سرعت','سنسور کیلومتر'],
 'oil_filter':['فیلتر روغن'],'air_filter':['فیلتر هوا'],'fuel_filter':['فیلتر بنزین'],'cabin_filter':['فیلتر کابین'],
 'shock':['کمک فنر'],'spring':['فنر لول'],'radiator':['رادیاتور آب','رادیاتور'],'thermostat':['ترموستات'],'water_pump':['واتر پمپ','پمپ آب'],
 'alternator':['دینام'],'starter':['استارت خودرو','استارت'],'coil':['کوئل','کویل'],'oxygen_sensor':['سنسور اکسیژن'],
 'clutch_kit':['دیسک و صفحه','کیت کلاچ'],'clutch_disc':['صفحه کلاچ'],'clutch_release':['بلبرینگ کلاچ'],
 'mirror':['آینه بغل','آینه جانبی'],'wiper':['تیغه برف پاک کن','تیغه برف پاککن'],'bleed_screw':['پیچ هواگیری','پیچ هوا گیر'],
}
TYPE_PATTERNS=sorted([(norm(a),k) for k,aa in TYPES.items() for a in aa],key=lambda x:-len(x[0]))
def words(s):return norm(s).replace('آ','ا')
def contains(text,term):return bool(term and re.search(r'(?<!\w)'+re.escape(term)+r'(?!\w)',text))
def typ(t):
    t=norm(t)
    # Product type is normally at the front. Avoid an accessory mentioned later.
    found=[]
    for a,k in TYPE_PATTERNS:
        m=re.search(r'(?<!\w)'+re.escape(a)+r'(?!\w)',t)
        if m and m.start()<=24:found.append((m.start(),-len(a),k))
    return min(found)[2] if found else None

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
    if not source or n.get('brand_conflict') or not name or key(name) in generic:return 'unknown',name
    bids,_=resolve_ids(db,source)
    target_ids,_=resolve_ids(db,name)
    if key(source) in keys(b) or b.get('id') in bids or set(bids)&set(target_ids):return 'same',name
    # Reverse aliases only when explicitly defined (no prefix/fuzzy equivalence).
    for canon,aa in ALIASES.items():
        group={key(x) for x in [canon,*aa]}
        if key(source) in group and group & keys(b):return 'same',name
    # Unknown aliases or a conflicting explicit title are review, not hard rejection.
    if contains(words(p.get('title_fa')),words(source)) or key(source) in key(name) or key(name) in key(source):return 'unknown',name
    return ('different' if bids and (b.get('id') or b.get('title_en')) else 'unknown'),name

CODE_FIELDS={'شماره فنی','کد فنی','شماره قطعه','کد سازنده','manufacturer part number','mpn'}
CODE_TOKEN=r'[A-Za-z0-9][A-Za-z0-9./_-]{2,49}'
DIG=str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩','01234567890123456789')
def code_tokens(s):
    return {x.upper().strip('./_-') for x in re.findall(CODE_TOKEN,str(s or '').translate(DIG)) if re.search(r'\d',x) and len(x.strip('./_-'))>=3}
def labeled(t):
    return {x.upper().strip('./_-') for x in re.findall(r'(?:کد|شماره فنی|مدل)\s*[:：]?\s*('+CODE_TOKEN+')',str(t or '').translate(DIG)) if re.search(r'\d',x) and x not in {'206','207','405','111','131','132','141','151','1800','1600','2000','TU3','TU5','EF7','XU7','M15','L90'}}
def codes(n,p,spec):
    ns=specs_dict(n.get('specifications'))
    a=code_tokens(n.get('manufacturer_code'))|set().union(*(code_tokens(x) for x in vals(ns,CODE_FIELDS)))
    b=set().union(*(code_tokens(x) for x in vals(spec,CODE_FIELDS)))
    na=a|code_tokens(n.get('title_code'))|labeled(n.get('title'))
    da=b|labeled(p.get('title_fa'))|labeled(p.get('title_en'))
    # Full token only, not a substring; preserve punctuation.
    dtext=code_tokens(str(p.get('title_fa') or '')+' '+str(p.get('title_en') or ''))
    shared=(a or na) & (da|dtext)
    if a and b and not a&b:return 'different',sorted(na),sorted(da),sorted(shared)
    # A conflicting explicit target code cannot be resolved by a stale English title.
    explicit=labeled(p.get('title_fa'))
    fa_codes=code_tokens(p.get('title_fa'))
    if shared and explicit and not fa_codes & (a or na) and not (b & (a or na)):
        return 'unknown',sorted(na),sorted(da),sorted(shared)
    if shared:return 'same',sorted(na),sorted(da),sorted(shared)
    # Different title codes can have different namespaces, so do not equate a mismatch with proof.
    return 'unknown',sorted(na),sorted(da),[]

def count_values(t,spec,explicit=None):
    counts=set()
    if explicit and str(explicit).isdigit():counts.add(int(explicit))
    q=pack(t)
    if q:counts.add(int(q))
    for v in vals(spec,{'تعداد در بسته بندی','تعداد در بسته','تعداد قطعات','تعداد'}):
        if re.fullmatch(r'\d+',norm(v)):counts.add(int(norm(v)))
        elif pack(v):counts.add(int(pack(v)))
    # A pair is not equivalent to one unit; parse only explicit wording.
    m=re.search(r'\b(یک|دو|سه|چهار|\d+)\s*جفت\b',norm(t))
    if m:counts.add(2*({'یک':1,'دو':2,'سه':3,'چهار':4}.get(m[1],int(m[1]) if m[1].isdigit() else 0)))
    return counts

def vehicle_ids(db,texts):
    out=set()
    for s in texts:
        t=norm(s)
        if not t or re.search(r'\b(?:نیست|نیستند|نمی باشد|عدم سازگاری|به جز|بجز|غیر از|نامناسب)\b',t):continue
        t=re.sub(r'\bکد\s+[a-z0-9]+',' ',t)
        out.update(h[2] for h in vf.matches(db,t))
    return out

def vehicle_status(db,n,p,spec):
    ns=specs_dict(n.get('specifications')); fields={'مدل خودرو','مناسب برای خودرو','توضیحات مدل خودرو','سازگاری','مناسب برای'}
    # The structured model fields and explicit compatibility clauses are positive evidence.
    def clauses(t):return re.findall(r'(?:مناسب برای|مناسب با|سازگار با|قابل نصب روی|قابل استفاده در)\s+([^.!؛\n]+)',str(t or ''))
    nt=re.split(r'\s+برند\s+',str(n.get('title') or ''))[0]
    a=vehicle_ids(db,[nt,n.get('vehicle_model'),n.get('compatibility'),*vals(ns,fields),*clauses(n.get('short_description')),*clauses(n.get('description'))])
    b=vehicle_ids(db,[p.get('title_fa'),*vals(spec,fields),*clauses(nested(p,'review','description'))])
    # Explicit negative fitment anywhere in an identity/fitment field requires review.
    neg=r'\b(?:نیست|نیستند|نمی باشد|عدم سازگاری|به جز|بجز|غیر از|نامناسب)\b'
    conflicting=any(re.search(neg,norm(t)) for t in [nt,n.get('short_description'),n.get('description'),p.get('title_fa'),*vals(spec,fields),nested(p,'review','description')])
    return ('compatible' if a&b and not conflicting else 'unknown'),sorted(a),sorted(b)

QUALIFIERS={
 'side':('چپ','راست'), 'position':('جلو','عقب'), 'version':('طرح قدیم','طرح جدید'),
 'engine':('tu3','tu5','ef7','xu7','m15','xum'), 'gearbox':('ma5','be'),
 'steering':('فرمان برقی','فرمان هیدرولیک'),'temperature':('پایه کوتاه','پایه بلند'),
 'electrode':('تک پلاتین','دو پلاتین','چهار پلاتین'), 'fan_mount':('خاری','پیچی'),
 'transmission':('اتوماتیک','دستی'), 'degree':('صفر درجه','90 درجه','45 درجه'),
}
def qualifiers(n,p,spec):
    a=norm(n.get('title')); b=norm(p.get('title_fa')); conflicts=[];missing=[]
    extra=norm(' '.join(vals(spec,{'محل نصب','نوع موتور','نوع گیربکس','نوع پایه','ویژگی های شمع خودرو','مدل خودرو','توضیحات مدل خودرو'})))
    for field,items in QUALIFIERS.items():
        aa={x for x in items if contains(a,x)};bb={x for x in items if contains(b+' '+extra,x)}
        if aa and bb and not aa&bb:conflicts.append(field)
        elif aa and not aa<=bb:missing.append(field)
    return conflicts,missing

def exact_signature(n,p,nc,dc):
    if nc or dc:return False
    a=norm(n.get('title'));b=norm(p.get('title_fa'))
    # No broad fuzzy scores or assumed model equivalences. Only identical normalized title
    # (ignoring the literal label 'brand') plus two distinguishing qualifier families.
    a=re.sub(r'\bبرند\b','',a);b=re.sub(r'\bبرند\b','',b)
    if ' '.join(a.split())!=' '.join(b.split()):return False
    return sum(any(contains(a,x) for x in xs) for xs in QUALIFIERS.values())>=2

def evaluate(db,n,p,stage='detail'):
    spec=dk_specs(p); a=typ(n.get('title')); b=typ(p.get('title_fa'))
    # Generic bearing wording may describe a roller bearing: require detail, not a hard type reject.
    ts='same' if a and a==b else 'unknown' if {a,b}=={'roller_bearing','ball_bearing'} else 'different' if a and b else 'unknown'
    brand,name=brand_status(db,n,p);code,nc,dc,shared=codes(n,p,spec)
    av,bv=count_values(n.get('title'),specs_dict(n.get('specifications')),n.get('title_piece_count')),count_values(p.get('title_fa'),spec)
    ps='same' if len(av)==len(bv)==1 and av==bv else 'different' if len(av)==len(bv)==1 else 'unknown'
    car,ca,cb=vehicle_status(db,n,p,spec);conf,missing=qualifiers(n,p,spec)
    reasons=[]
    # At summary stage, only highly explicit conflicts justify skipping detail.
    if ts=='different':reasons.append('part_type')
    if ps=='different':reasons.append('package_count')
    if code=='different':reasons.append('manufacturer_number')
    if conf:
        # Shared code/brand can identify a part used across engines or vehicles.
        # Inspect detailed fitment before rejecting a summary-level engine conflict.
        reasons.extend(x for x in conf if not (stage=='summary' and brand==code=='same' and x in ('engine','gearbox','transmission')))
    if nested(p,'properties','is_fake') is True or p.get('is_fake') is True:reasons.append('marked_fake')
    if brand=='different':reasons.append('brand')
    # No automatic cross-vehicle equivalence; lack of overlap is uncertainty.
    if reasons:
        label='EQUIVALENT' if reasons==['brand'] and ts=='same' and code=='same' and car=='compatible' and ps=='same' and not missing else 'REJECTED'
    elif stage=='detail' and brand==ts==ps=='same' and car=='compatible' and not missing and (code=='same' or exact_signature(n,p,nc,dc)):
        label='MATCHED'
    else:label='PROBABLE_MATCH' if ts=='same' or code=='same' else 'UNKNOWN'
    # No-code acceptance is restricted to an exact normalized title and multiple explicit distinguishing features.
    return dict(label=label,brand=brand,dk_brand=name,part_type=ts,nob_type=a,dk_type=b,code=code,nob_codes=nc,dk_codes=dc,shared_codes=shared,vehicle=car,nob_vehicles=ca,dk_vehicles=cb,pack=ps,nob_pack=sorted(av),dk_pack=sorted(bv),conflicts=reasons,unknown_qualifiers=missing,stage=stage)
