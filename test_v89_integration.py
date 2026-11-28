"""Regression cases from the 2,000-source pilot and the public rematch CLI."""
import tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from digikala_crawler import init,dump
from dk_search_pilot import Audit,search
from product_matcher import evaluate
from test_v7 import FakeClient,prod
import v8_pipeline as v
import catalog_state as cs

class MatchingRegression(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.db=init(self.root/'d.sqlite');v.setup(self.db)
    def tearDown(self):self.db.close();self.tmp.cleanup()
    def pair(self,left,right,brand,spec=None):
        n=dict(title=left,brand=brand,filter_brand=brand)
        p=prod(1,right,brand);p['specifications']=spec or {}
        return evaluate(self.db,n,p)
    def test_explicit_temperature_conflict(self):
        d=self.pair('ترموستات 71 درجه پراید برند عظام','ترموستات عظام کد 8003 مناسب برای پراید','عظام',{'دما':['82 درجه سانتی‌گراد']})
        self.assertIn('thermostat_temperature',d['conflicts']);self.assertNotEqual(d['label'],'MATCHED')
    def test_cap_material_conflict(self):
        d=self.pair('درب رادیاتور پلیمری پراید برند عظام','درب رادیاتور عظام مدل فلزی مناسب برای پراید','عظام')
        self.assertIn('cap_material',d['conflicts']);self.assertNotEqual(d['label'],'MATCHED')
    def test_coil_channel_conflict(self):
        d=self.pair('کویل دوبل 1 و 4 کانکتور مشکی تیبا برند کروز','کوئل 2و3 خودرو کروز پلاس مناسب برای تیبا','کروز')
        self.assertIn('coil_channel',d['conflicts']);self.assertNotEqual(d['label'],'MATCHED')
    def test_engine_version_conflict(self):
        d=self.pair('کویل TU5P تارا برند ایساکو','کویل TU5 ایساکو مناسب برای تارا','ایساکو')
        self.assertIn('engine',d['conflicts']);self.assertNotEqual(d['label'],'MATCHED')
    def test_engine_inference_and_code_hint(self):
        d=self.pair('منیفولد دود TU5 رانا کد 1670201599 برند ایساکو','منیفولد دود ایساکو کد 16702015 مناسب برای پژو 206 تیپ 5','ایساکو',{'مناسب برای خودرو':['پژو 206','رانا']})
        self.assertIn('engine',d['shared_qualifiers']);self.assertNotIn('engine',d['unknown_qualifiers'])
        self.assertEqual(d['isaco_short_code_hint'],['1670201599/16702015']);self.assertNotEqual(d['code'],'same')
    def test_wiper_position(self):
        d=self.pair('تیغه برف پاک کن جلو پراید برند IREMCO','تیغه برف پاک کن IREMCO مناسب برای پراید','IREMCO',{'ویژگی‌های تیغه برف پاک‌کن':['مناسب برای شیشه جلو ']})
        self.assertIn('position',d['shared_qualifiers']);self.assertNotIn('position',d['unknown_qualifiers'])
    def test_only_recent_scope_runs(self):
        old='v8.8-component-brand-package-evidence-top5'
        n=dict(title='شمع NGK کد 6962 چهار عددی دنا',brand='NGK',filter_brand='NGK',title_code='6962',title_piece_count=4,listed_price_toman=1000)
        p=prod(1,n['title']);a=Audit(self.db);c=FakeClient(a,[p],products={1:p})
        with self.db:
            self.db.execute("INSERT INTO config VALUES('v8_policy',?)",(old,))
            self.db.executemany('INSERT INTO source VALUES(?,?)',[(str(i),dump(n)) for i in range(1,5)])
        for url in ('1','2','3','4'):search(self.db,c,a,url,'title',{'q':n['title'],'page':1})
        with self.db:
            self.db.executemany('INSERT INTO v8_results VALUES(?,?,?,?,?)',[(str(i),'REVIEW',None,'old','old') for i in range(1,5)])
            self.db.executemany('INSERT INTO pilot_done VALUES(?,?)',[(str(i),'old') for i in range(1,5)])
            self.db.execute('INSERT INTO details VALUES(?,?,?)',('1',dump(p),'old'))
        before=[tuple(r) for r in self.db.execute("SELECT * FROM v8_results WHERE url IN ('1','2') ORDER BY url")]
        self.assertEqual(cs.prepare(self.db,old,v.POLICY,'all',recent_count=2),2)
        v.run(self.db,None,a,offline=True,only_rematch=True)
        self.assertEqual([tuple(r) for r in self.db.execute("SELECT * FROM v8_results WHERE url IN ('1','2') ORDER BY url")],before)
        self.assertEqual(self.db.execute('SELECT count(*) FROM v8_results').fetchone()[0],4)
        self.assertEqual(cs.policy_for(self.db,'3'),v.POLICY)
        self.assertEqual(cs.policy_for(self.db,'1'),old)
        self.assertEqual(self.db.execute("SELECT count(*) FROM pilot_requests WHERE transport='network'").fetchone()[0],4)
        out=self.root/'catalog.xlsx';v.export(self.db,out)
        with zipfile.ZipFile(out) as z:self.assertIn(b'Rematch_changes',z.read('xl/workbook.xml'))
