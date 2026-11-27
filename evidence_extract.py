"""Independent parsers for package counts, identifiers and manufacturer names."""
import re
DIGITS=str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩','01234567890123456789')
NUMBER_WORDS={'یک':1,'دو':2,'سه':3,'چهار':4,'پنج':5,'شش':6,'هفت':7,'هشت':8,'نه':9,'ده':10}

def pair_counts(title):
    t=str(title or '').translate(DIGITS).replace('\u200c',' ')
    if re.search(r'(?<!\w)جفت(?!\w)',t) is None:return set()
    if re.search(r'[\(\[\{]\s*جفت\s*[\)\]\}]',t):return {2}
    counts=set()
    for m in re.finditer(r'(?<!\w)(?:(یک|دو|سه|چهار|پنج|شش|هفت|هشت|نه|ده|\d+)\s+)?جفت(?!\w)',t):
        raw=m[1]
        if raw is None:counts.add(2)
        elif raw in NUMBER_WORDS:counts.add(2*NUMBER_WORDS[raw])
        elif re.search(r'(?:پژو|پراید|تیبا|مزدا|ام وی ام|جک|لیفان|بسترن|مدل|تیپ)\s*$',t[:m.start()]) or int(raw)>20:counts.add(2)
        elif int(raw)>0:counts.add(2*int(raw))
    return counts

def quantity_numbers(title):
    t=str(title or '').translate(DIGITS).lower().replace('\u200c',' ')
    return set(re.findall(r'(?<![\w.])(\d+(?:[.٫]\d+)?)\s*(?:دندانه|دنده|شیار|خار|سوراخ|لایه|پین|سیم|ولت|وات|آمپر|امپر|درجه|اینچ|میلی\s*متر|سانتی\s*متر|عدد(?:ی)?|تایی|قطعه|mm|cm|v|w)(?!\w)',t))

def title_manufacturer(title,names):
    t=str(title or '').lower().replace('\u200c',' ').replace('آ','ا').replace('ي','ی').replace('ك','ک')
    for raw in names:
        x=str(raw or '').lower().replace('\u200c',' ').replace('آ','ا').replace('ي','ی').replace('ك','ک').strip()
        if not x:continue
        pattern=r'(?<!\w)'+r'\s*'.join(re.escape(y) for y in x.split())+r'(?!\w)'
        for m in re.finditer(pattern,t):
            if re.search(r'(?:مدل|طرح|مناسب برای|سازگار با|برای|جایگزین)\s*[:：]?\s*$',t[:m.start()]):continue
            return True
    return False
