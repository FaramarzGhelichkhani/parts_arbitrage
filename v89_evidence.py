"""Extract explicit technical evidence; do not score or compare whole titles."""
import re

TRANS=str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩يك','01234567890123456789یک')


def clean(value):
    return ' '.join(re.sub(r'[^\w]+',' ',str(value or '').translate(TRANS).lower().replace('\u200c',' ')).split())


def values(spec,fields):
    names={clean(x) for x in fields}
    return [str(x) for k,v in spec.items() if clean(k) in names for x in (v if isinstance(v,list) else [v]) if x is not None]


ENGINE_FIELDS={'نوع موتور','موتور','مدل موتور','کد موتور','مدل خودرو','توضیحات مدل خودرو','مناسب برای خودرو','مناسب برای','سازگاری'}
ENGINE_RE=re.compile(r'(?<!\w)(tu\s*[35](?:\s*(?:plus|پلاس|p|a))?|xu\s*7(?:\s*(?:plus|پلاس|p))?|ef\s*7(?:\s*(?:tc|p))?|m\s*15(?:\s*(?:tc|t))?|xum)(?!\w)')


def engine_codes(text):
    out=set()
    for m in ENGINE_RE.finditer(clean(text)):
        code=m[1].replace(' ','').replace('پلاس','p').replace('plus','p')
        if code=='tu3a':code='tu3' # same engine family for trim inference
        out.add(code)
    return out


def is_engine_code(code):
    t=clean(code).replace(' ','')
    return bool(re.fullmatch(r'tu[35](?:p|a|plus)?|xu7(?:p|plus)?|ef7(?:tc|p)?|m15(?:tc|t)?|xum',t))


def engine_evidence(title,spec):
    text=' '.join([str(title or ''),*values(spec,ENGINE_FIELDS)])
    explicit=engine_codes(text)
    inferred=set()
    # Only infer for explicitly named Peugeot 206 trim, never for a generic 206.
    for m in re.finditer(r'(?<!\w)206\s+(?:تیپ|type)\s*([1-6])(?!\w)',clean(text)):
        inferred.add('tu3' if int(m[1])<=3 else 'tu5')
    return explicit,inferred


def align_engine(a,b,source,target):
    """Use trim inference to compare an existing explicit engine requirement.

    Do not invent new engine requirements for two otherwise engine-neutral titles.
    An explicit engine always takes precedence over inference on that side.
    """
    ae,ai=source;be,bi=target
    a.pop('engine',None);b.pop('engine',None)
    if ae:a['engine']=ae
    if be:b['engine']=be
    if ae and not be and bi:b['engine']=bi
    if be and not ae and ai:a['engine']=ai


def additional_features(title,spec,part):
    out={}; t=clean(title)
    if part=='thermostat':
        temps=set(re.findall(r'(?<!\w)(\d{2,3})\s*درجه(?!\w)',t))
        for v in values(spec,{'دما','دمای ترموستات','دمای باز شدن','دمای عملکرد'}):
            m=re.fullmatch(r'\s*(\d{2,3})(?:\s*(?:درجه(?:\s*سانتی\s*گراد)?|c))?\s*',clean(v))
            if m:temps.add(m[1])
        if temps:out['thermostat_temperature']=temps
    if part=='radiator_cap':
        material=set()
        for x in [t,*[clean(v) for v in values(spec,{'جنس کالا','جنس قطعه','جنس بدنه','جنس'})]]:
            if re.search(r'(?<!\w)(?:پلیمری|پلیمر|پلاستیکی|پلاستیک)(?!\w)',x):material.add('polymer')
            if re.search(r'(?<!\w)(?:فلزی|فلز|فولاد|فولادی|آلومینیوم|آلومینیومی)(?!\w)',x):material.add('metal')
        if material:out['cap_material']=material
    if part=='coil':
        x=' '.join([t,*[clean(v) for v in values(spec,{'نوع کویل','نوع کوئل','کانال کویل','شماره کانال','شماره سیلندر','نوع کانکتور','رنگ کانکتور'})]])
        channels=set()
        # Anchor channel numbers to a coil label or an explicitly named field;
        # a vehicle's trim list (206 type 2 and 3) is not a coil channel.
        patterns=[(t,r'(?:کویل|کوئل)(?:\s+(?:دوبل|دوگانه|کانال|سیلندر|شماره)){0,3}\s+([1-4])\s*و\s*([1-4])(?!\w)')]
        patterns.extend((clean(v),r'(?<!\w)([1-4])\s*و\s*([1-4])(?!\w)') for v in values(spec,{'کانال کویل','شماره کانال','شماره سیلندر','نوع کویل','نوع کوئل'}))
        for text,pattern in patterns:
            for m in re.finditer(pattern,text):
                pair='-'.join(sorted((m[1],m[2])))
                if pair in ('1-4','2-3'):channels.add(pair)
        if re.search(r'(?:کویل|کوئل)\s+(?:دوبل\s+)?کامل(?!\w)',x):channels.add('complete')
        if channels:out['coil_channel']=channels
        colors=set(re.findall(r'(?:کانکتور|سوکت)\s*(مشکی|سیاه|طوسی|خاکستری)(?!\w)',x))
        if colors:out['coil_connector_color']={'black' if c in ('مشکی','سیاه') else 'gray' for c in colors}
    if part=='wiper':
        x=' '.join(clean(v) for v in values(spec,{'ویژگی های تیغه برف پاک کن','محل نصب','جهت نصب','مناسب برای','نوع تیغه برف پاک کن'}))
        pos=set(re.findall(r'(?<!\w)(?:شیشه\s+)?(جلو|عقب)(?!\w)',x))
        if pos:out['position']=pos
    return out


# These fields reject actual contradictions, not absent detail.
CONFLICT_ONLY={'thermostat_temperature','cap_material','coil_channel','coil_connector_color'}


def short_isaco_codes(source_brand,brand_status,left,right):
    """Audit hint only: never treats a short numeric code as a confirmed MPN."""
    if brand_status!='same' or clean(source_brand).replace(' ','') not in ('ایساکو','isaco','ایساکوisaco','isacoایساکو'):
        return []
    return sorted({f'{a}/{b}' for a in left for b in right if re.fullmatch(r'\d{8}99',a) and a[:-2]==b})
