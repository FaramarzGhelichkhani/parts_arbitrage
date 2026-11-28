"""Conservative improvements from the third catalog cohort; no new search."""
import re

TRANS=str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩يك','01234567890123456789یک')
ENGINE_RE=re.compile(r'(?<![a-z0-9_])(tu\s*[35](?:\s*(?:plus|پلاس|p|a))?|xu\s*7(?:\s*(?:plus|پلاس|p))?|ef\s*7(?:\s*(?:tc|p))?|m\s*15(?:\s*(?:tc|t))?|xum)(?![a-z0-9_])')

def clean(x):
    return ' '.join(re.sub(r'[^\w]+',' ',str(x or '').translate(TRANS).lower().replace('\u200c',' ')).split())

def engine_codes(text):
    out=set()
    for m in ENGINE_RE.finditer(clean(text)):
        code=m[1].replace(' ','').replace('پلاس','p').replace('plus','p')
        if code=='tu3a':code='tu3'
        out.add(code)
    return out

# Descriptions are supplementary, not arbitrary title/MPN matches. Require an
# affirmative fitment statement and a directly following engine identifier.
DESC_FIELDS={'سایر توضیحات','توضیحات تکمیلی'}
POSITIVE=re.compile(r'(?<!\w)(?:مناسب\s+برای|سازگار\s+با|قابل\s+نصب\s+(?:روی|بر\s+روی)|قابل\s+استفاده\s+برای)\s+(?:انواع\s+)?(?:موتور(?:های)?\s*)?')
NEGATIVE=re.compile(r'نیست|نمی\s*(?:باشد|شود|خورد)|نامناسب|عدم\s+سازگاری|به\s*جز|بجز|غیر\s+از|بدون|(?:نه|فقط\s+نه)(?!\w)')

def description_engines(spec):
    result=set()
    for k,v in spec.items():
        if clean(k) not in DESC_FIELDS:continue
        for value in (v if isinstance(v,list) else [v]):
            for clause in re.split(r'[.!؛;\n]+',str(value or '')):
                t=clean(clause)
                if NEGATIVE.search(t):continue
                for m in POSITIVE.finditer(t):
                    # Do not infer the engine from unrelated later prose.
                    rest=t[m.end():];first=ENGINE_RE.match(rest)
                    if not first:continue
                    result.update(engine_codes(first[0]))
                    tail=rest[first.end():]
                    while True:
                        join=re.match(r'\s+و\s+',tail)
                        if not join:break
                        nxt=ENGINE_RE.match(tail[join.end():])
                        if not nxt:break
                        result.update(engine_codes(nxt[0]));tail=tail[join.end()+nxt.end():]
    return result

def supplemental_engines(primary,spec):
    # Explicit title and structured engine fields take precedence. Do not widen
    # their compatibility set with a weaker description that may be generic.
    return set(primary) if primary else description_engines(spec)
