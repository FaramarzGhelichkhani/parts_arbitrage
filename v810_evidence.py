"""Extract targeted, explicit evidence from already collected specifications."""
import re
from v89_evidence import clean, values

NUMBERS={'تک':'1','یک':'1','دو':'2','سه':'3','چهار':'4','پنج':'5','شش':'6'}
EXTRA_FIELDS={'سایر توضیحات','توضیحات تکمیلی','توضیحات مدل خودرو'}
BRAND_FIELDS={'برند قطعه','برند سازنده','نام سازنده','برند','manufacturer','brand'}
GENERIC={'متفرقه','بدون برند','ناشناس','other','generic','miscellaneous'}


def manufacturer_fields(spec):
    return [v.strip() for v in values(spec,BRAND_FIELDS) if clean(v) and clean(v) not in GENERIC]


def extra_features(title,spec,part):
    """Use explicit phrases only; descriptive or missing fields never invent a value."""
    t=clean(title); out={}
    texts=[t]+[clean(v) for v in values(spec,EXTRA_FIELDS)]
    def capture(field,pattern,inputs,transform=lambda v:v):
        found={transform(m[1]) for x in inputs for m in re.finditer(pattern,x)}
        if found:out[field]=found
    if part in {'fuel_pump','fuel_pump_head'}:
        capture('pump_head',r'(?<!\w)(?:هد|سر)\s*(بزرگ|کوچک)(?!\w)',texts,lambda v:'سر '+v)
        capture('pump_regulator',r'(?<!\w)(با|بدون)\s+رگلاتور(?!\w)',texts,lambda v:v+' رگلاتور')
        capture('pump_outlets',r'(?<!\w)([1-6]|تک|یک|دو|سه|چهار|پنج|شش)\s*(?:خروجی|لول|لوله)(?!\w)',texts,lambda v:NUMBERS.get(v,v))
        capture('degree',r'(?<!\w)(0|7|45|90|صفر|هفت)\s*درجه(?!\w)',texts,lambda v: {'صفر':'0','هفت':'7'}.get(v,v)+' درجه')
        for v in values(spec,{'تعداد خروجی','تعداد لوله'}):
            m=re.fullmatch(r'([1-6])(?:\s*(?:عدد|خروجی|لوله))?',clean(v))
            if m:out.setdefault('pump_outlets',set()).add(m[1])
    if part=='starter_solenoid':
        capture('starter_screws',r'(?<!\w)([2-4]|دو|سه|چهار)\s*پیچ(?!\w)',texts,lambda v:NUMBERS.get(v,v))
        for v in values(spec,{'تعداد پیچ','تعداد پیچ اتصال'}):
            m=re.fullmatch(r'([2-4])(?:\s*(?:عدد|پیچ))?',clean(v))
            if m:out.setdefault('starter_screws',set()).add(m[1])
    if part in {'crankshaft_sensor','oxygen_sensor','coil','map_sensor','tmap_sensor'}:
        # A system mentioned in the title or explicit electrical-system field,
        # not arbitrary mentions of manufacturers in marketing copy.
        ss=[clean(v) for v in values(spec,{'سیستم برقی خودرو','نوع سیستم برقی','سیستم انژکتور','نوع سیستم انژکتور'})]
        # Avoid treating the source's explicit manufacturer suffix as an ECU system.
        tt=re.split(r'(?<!\w)برند(?!\w)',t,maxsplit=1)[0]
        if part!='coil' or re.search(r'(?<!\w)(?:طرح|سیستم|مدل)(?!\w)',tt):ss.append(tt)
        capture('electrical_system',r'(?<!\w)(زیمنس|بوش|والئو|ساژم|siemens|bosch|valeo|sagem)(?!\w)',ss,lambda v:{'siemens':'زیمنس','bosch':'بوش','valeo':'والئو','sagem':'ساژم'}.get(v,v))
    if part in {'fan_motor','fan_assembly'}:
        ss=[t]+[clean(v) for v in values(spec,{'نوع موتور فن و تهویه','تعداد دور','نوع فن'})]
        capture('fan_speed',r'(?<!\w)(یک|تک|دو|1|2)\s*دور(?!\w)',ss,lambda v:'two' if v in ('دو','2') else 'one')
        # Maximum RPM is not a speed-stage count. Store only plausible exact RPM
        # as audit evidence; ranges/ambiguous values are not contradictions.
        for v in values(spec,{'حداکثر دور','حداکثر سرعت دوران'}):
            m=re.fullmatch(r'(\d{3,5})(?:\s*(?:rpm|دور در دقیقه))?',clean(v))
            if m and 100<=int(m[1])<=20000:out.setdefault('fan_max_rpm',set()).add(m[1])
    return out

# New discriminators only reject actual conflicting values. RPM is audit-only.
CONFLICT_ONLY={'pump_outlets','starter_screws','electrical_system'}
AUDIT_ONLY={'fan_max_rpm'}
