"""Technical evidence corrections; no new title searches or title similarity."""
import re

DIGITS=str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩يك','01234567890123456789یک')

def clean(x):
    return ' '.join(re.sub(r'[^\w]+',' ',str(x or '').translate(DIGITS).lower().replace('\u200c',' ')).split())

def values(spec,names):
    names={clean(x) for x in names}
    return [str(x) for k,v in spec.items() if clean(k) in names for x in (v if isinstance(v,list) else [v]) if x is not None]

BELT_TYPES={'belt','timing_belt'}

def belt_features(title,spec,part):
    if part not in BELT_TYPES:return {}
    out={}
    # Match the unit, not the car model, a model code, or a package count.
    tooth=set(re.findall(r'(?<!\w)([1-9]\d{1,2})\s*(?:دندانه|دنده)(?!\w)',clean(title)))
    for value in values(spec,{'تعداد دندانه','تعداد دندانه تسمه','تعداد دنده','تعداد دنده تسمه'}):
        m=re.fullmatch(r'([1-9]\d{1,2})(?:\s*(?:دندانه|دنده|عدد|عددی))?',clean(value))
        if m:tooth.add(m[1])
    if tooth:out['belt_teeth']=tooth
    # Width is optional: compare only explicit widths with a named unit.
    raw=[str(title or '')]+values(spec,{'عرض','عرض تسمه','پهنای تسمه'})
    width=set()
    for i,x in enumerate(raw):
        x=x.translate(DIGITS).lower().replace('٫','.').replace('\u200c',' ')
        pat=r'(?<![\w.])(?:عرض(?: تسمه)?|پهنای(?: تسمه)?)\s*[:：]?\s*(\d+(?:\.\d+)?)\s*(?:mm|میلی\s*متر)(?!\w)' if i==0 else r'^\s*(\d+(?:\.\d+)?)\s*(?:mm|میلی\s*متر)\s*$'
        for m in re.finditer(pat,x):width.add(str(float(m[1])))
    if width:out['belt_width_mm']=width
    return out


def missing_feature(field,source,target,conflict_only):
    if field in conflict_only:return False
    if field not in target:return True
    # Fitment is a list of compatible engines, not a set of required labels.
    if field in {'engine','fuel_type'}:return not bool(source[field]&target[field])
    return not source[field]<=target[field]


def strong_shared_code(brand,code,left,right,shared):
    """Only a full, explicit same-manufacturer identifier on both sides.

    Callers supply explicit MPN or labeled part-code tokens, not arbitrary title
    numbers. Exclude short model/quantity codes and unverified aliases.
    """
    if brand!='same' or code!='same':return False
    def canon(xs):return {re.sub(r'[-_]','',str(x).upper()) for x in xs}
    return any(re.fullmatch(r'(?=[A-Z0-9]*\d)[A-Z0-9]{7,50}',x) for x in canon(left)&canon(right)&canon(shared))


def reconcile_fitment(conflicts,missing,vehicle,source_engine,target_engine,trusted_code):
    """A shared full MPN may outweigh inference, not explicit contradictions."""
    conflicts=list(conflicts);missing=list(missing)
    ae,ai=source_engine;be,bi=target_engine
    notes=[]
    if trusted_code and 'engine' in conflicts and not (ae and be):
        conflicts.remove('engine');missing=[x for x in missing if x!='engine']
        notes.append('inferred_engine_conflict_overridden_by_full_mpn')
    # The vehicle evaluator's disjoint means no overlap in positive lists,
    # not explicit incompatibility. An explicit negative is never overridden.
    effective=vehicle
    if trusted_code and vehicle=='disjoint' and 'engine' not in conflicts:
        effective='unknown';notes.append('nonoverlapping_fitment_lists_full_mpn')
    return conflicts,missing,effective,notes
