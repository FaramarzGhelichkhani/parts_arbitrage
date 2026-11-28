"""Explicit discriminators discovered in catalog audit. No arbitrary title numbers."""
import re
from decimal import Decimal
from v89_evidence import clean, values

NEW_FIELDS={'bulb_base','fuel_type','part_variant_ab','brake_size_inches','brake_diameter_mm'}
EXCLUSIVE_FIELDS=NEW_FIELDS-{'fuel_type'}
FUEL_PARTS={'intake_manifold','intake_manifold_gasket','intake_manifold_oring','injector','fuel_pump','fuel_pump_head','fuel_pump_motor','fuel_level_sender','fuel_filter','fuel_rail','throttle_body','head_gasket','cylinder_head'}
VARIANT_PARTS={'belt_idler','belt_tensioner'}
BRAKE_PARTS={'brake_master_cylinder','brake_booster','brake_booster_master_assembly','brake_wheel_cylinder','brake_drum','brake_disc'}
BULB_RE=r'(?<!\w)(h\s*(?:1[0-9]|2[0147]|[134789])|hb\s*[345]|h\s*11b|900[4567]|901[12]|d[1-4][sr]|psx24w|py21w|p21w|w5w)(?!\w)'

def features(title,spec,part):
    out={}; t=clean(title)
    def texts(fields):return [t]+[clean(v) for v in values(spec,fields)]
    if part=='bulb':
        bases={m[1].replace(' ','').upper() for x in texts({'نوع پایه','پایه لامپ','نوع پایه لامپ','نوع لامپ','مدل لامپ','نوع چراغ خودرو','نوع چراغ','مدل'}) for m in re.finditer(BULB_RE,x)}
        if bases:out['bulb_base']=bases
    if part in FUEL_PARTS:
        fuel=set()
        for x in texts({'نوع سوخت','سوخت','نوع سوخت خودرو','سیستم سوخت رسانی','نوع موتور','توضیحات مدل خودرو','مناسب برای خودرو','نوع سرسیلندر','ویژگی های سرسیلندر'}):
            if re.search(r'(?<!\w)(?:دوگانه\s*سوز|دوگانه|گاز\s*سوز|cng)(?!\w)',x):fuel.add('dual_or_cng')
            if re.search(r'(?<!\w)(?:بنزینی|بنزین\s*سوز|petrol|gasoline)(?!\w)',x):fuel.add('petrol')
            if re.search(r'(?<!\w)(?:دیزلی|گازوئیلی|diesel)(?!\w)',x):fuel.add('diesel')
        if fuel:out['fuel_type']=fuel
    if part in VARIANT_PARTS:
        vv={m[1].upper() for m in re.finditer(r'(?<!\w)(?:نوع|تیپ|طرح|مدل)\s+([ab])(?!\w)',t)}
        for v in values(spec,{'نوع غلتک','نوع غلطک','نوع قطعه','تیپ قطعه','طرح قطعه','نوع','مدل'}):
            m=re.fullmatch(r'(?:(?:نوع|تیپ|طرح|مدل)\s+)?([ab])',clean(v))
            if m:vv.add(m[1].upper())
        if vv:out['part_variant_ab']=vv
    if part in BRAKE_PARTS:
        raw=[str(title or '')]+values(spec,{'سایز','اندازه','سایز بوستر','اندازه بوستر','سایز پمپ ترمز','قطر بوستر','قطر','قطر داخلی','قطر خارجی'})
        def normalize(x):return str(x).translate(str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩','01234567890123456789')).lower().replace('٫','.').replace('\u200c',' ')
        size=set()
        for x in raw:
            for m in re.finditer(r'(?<![\w.])(\d+(?:\.\d+)?)\s*[- ]?\s*(?:اینچ(?:ی)?|inches|inch|in\b|["″])(?!\w)',normalize(x)):
                size.add(format(Decimal(m[1]).normalize(),'f'))
        if size:out['brake_size_inches']=size
        # Do not confuse packing dimensions with a named component diameter.
        diam=set()
        for x in values(spec,{'قطر بوستر','قطر پمپ ترمز','قطر قطعه','قطر دیسک ترمز','قطر کاسه ترمز'}):
            m=re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*(mm|cm|میلی\s*متر|سانتی\s*متر)\s*',normalize(x))
            if m:diam.add(format((Decimal(m[1])*(10 if m[2]=='cm' or 'سانتی' in m[2] else 1)).normalize(),'f'))
        if diam:out['brake_diameter_mm']=diam
    return out


def ambiguous(a,b):
    return [k+'_ambiguous' for k in EXCLUSIVE_FIELDS if len(a.get(k,set()))>1 or len(b.get(k,set()))>1]


def new_blockers(decision):
    flags=set(decision.get('conflicts',[]))|set(decision.get('unknown_qualifiers',[]))|set(decision.get('target_only_qualifiers',[]))
    if flags & (NEW_FIELDS|{k+'_ambiguous' for k in EXCLUSIVE_FIELDS}):return True
    engines=set((decision.get('nob_features') or {}).get('engine',[]))|set((decision.get('dk_features') or {}).get('engine',[]))
    return 'engine' in flags and bool(engines&{'ef7p','ef7tc','m15tc','m15t'})
