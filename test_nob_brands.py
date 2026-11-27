import json, sqlite3, tempfile, unittest
from pathlib import Path
from nob_available_crawler import resolve_part_brand, repair_brands, parse
from nob_source import normalize

class BrandTests(unittest.TestCase):
    def test_title_over_vehicle(self):
        d=resolve_part_brand('بوش اکسل پژو 206 برند امیرنیا', {'برند خودرو':'ایران خودرو, پژو','مدل خودرو':'206'}, legacy_raw='ایران خودرو, پژو')
        self.assertEqual((d['brand'],d['filter_brand'],d['vehicle_brand'],d['brand_raw']),('امیرنیا','امیرنیا','ایران خودرو, پژو','ایران خودرو, پژو'))
    def test_explicit_and_unknown(self):
        self.assertEqual(resolve_part_brand('قطعه',{'برند خودرو':'سایپا','برند قطعه':'عظام'})['brand'],'عظام')
        self.assertEqual(resolve_part_brand('قطعه',{'برند خودرو':'سایپا'},'سایپا','سایپا','سایپا')['brand'],'')
        self.assertEqual(resolve_part_brand('قطعه',{},legacy_raw='سایپا')['brand'],'')
        self.assertEqual(resolve_part_brand('قطعه',{},manufacturer='عظام')['brand'],'عظام')
    def test_conflict_kept_downstream(self):
        d=resolve_part_brand('قطعه برند:عظام',{'برند قطعه':'ایساکو','برند خودرو':'پژو'})
        self.assertTrue(d['brand_conflict']); self.assertEqual(d['filter_brand'],'')
        d.update(title='قطعه برند:عظام',specifications={'برند قطعه':'ایساکو','برند خودرو':'پژو'})
        self.assertEqual(normalize(d)['filter_brand'],'')
    def test_explicit_genuine_label(self):
        d=resolve_part_brand('شمع موتور خودرو اصل چری A11-3707110CA (Genuine Parts)',{'برند خودرو':'چری'})
        self.assertEqual(d['brand'],'چری')
    def test_html(self):
        h='''<div class="product-details-page"><h1>قطعه برند عظام</h1><div class="overview"><div class="stock">موجود</div><div class="product-price">100 تومان</div></div><div class="product-specs-box"><table><tr><th>برند خودرو</th><td>سایپا</td></tr></table></div></div>'''
        d=parse(h,'https://www.nobparts.com/example',{})
        self.assertEqual((d['brand'],d['stock'],d['listed_price_toman']),('عظام','available',100))
    def test_migration_backup_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'nob.sqlite'; db=sqlite3.connect(path)
            db.execute('CREATE TABLE results(url TEXT PRIMARY KEY,status TEXT,data TEXT)')
            d={'title':'قطعه برند ایساکو','brand':'پژو','specifications':{'برند خودرو':'پژو'},'listed_price_toman':200,'stock':'available','checked_at':'old','status':'available'}
            db.execute('INSERT INTO results VALUES(?,?,?)',('a','available',json.dumps(d)));db.commit()
            self.assertEqual(repair_brands(db,path),1)
            fixed=json.loads(db.execute('SELECT data FROM results').fetchone()[0]);self.assertEqual(fixed['brand'],'ایساکو')
            for k in ('listed_price_toman','stock','checked_at','status'):self.assertEqual(fixed[k],d[k])
            self.assertEqual(repair_brands(db,path),0)
            backups=list(Path(tmp).glob('*.before-brand-fix-*.sqlite'));self.assertEqual(len(backups),1)
            with sqlite3.connect(backups[0]) as backup:self.assertEqual(json.loads(backup.execute('SELECT data FROM results').fetchone()[0])['brand'],'پژو')
            db.close()
if __name__=='__main__':unittest.main()
