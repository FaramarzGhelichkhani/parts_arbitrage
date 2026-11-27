import tempfile,unittest
from pathlib import Path
from digikala_crawler import init,dump
from product_matcher import evaluate,count_values
from evidence_extract import pair_counts,quantity_numbers,title_manufacturer
from test_v7 import prod,FakeClient
from dk_search_pilot import Audit,search
import v8_pipeline as v

class V87Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=init(Path(self.tmp.name)/'test.sqlite');v.setup(self.db)
    def tearDown(self):self.db.close();self.tmp.cleanup()
    def test_pair_counts(self):
        for model in ['پژو 405','پراید 111','پراید 131','پراید 132','پراید 141','پراید 151','تیبا 2']:
            self.assertEqual(count_values('تیغه برف پاک کن '+model+' (جفت)',{}),{2})
        self.assertEqual(pair_counts('تیغه دو جفت'),{4})
        self.assertEqual(pair_counts('تیغه 2 جفت'),{4})
        self.assertEqual(pair_counts('تیغه تیبا 2 جفت'),{2})
        self.assertEqual(pair_counts('تیغه جفت'),{2})
    def test_quantities_not_codes(self):
        n=dict(title='تسمه تایم 104 دندانه دنا برند IREMCO',title_code='104',brand='IREMCO')
        p=prod(1,'تسمه تایم مدل 104 IREMCO مناسب برای دنا','IREMCO')
        p['specifications']={'تعداد دندانه':'104'}
        d=evaluate(self.db,n,p)
        self.assertNotIn('104',d['shared_codes'])
        self.assertEqual(quantity_numbers('104 دندانه 12 ولت'),{'104','12'})
    def test_brand_title_fallback(self):
        n=dict(title='یاتاقان ثابت و متحرک استاندارد پراید برند یاتاقان بوش ایران (IBBC)',brand='یاتاقان بوش ایران (IBBC)')
        p=prod(1,'یاتاقان بوش ایران ثابت و متحرک پراید','متفرقه')
        d=evaluate(self.db,n,p)
        self.assertEqual(d['brand'],'same');self.assertEqual(d['brand_basis'],'title_manufacturer')
        self.assertFalse(title_manufacturer('شیشه بالابر مدل ابری',['ابری']))
        self.assertFalse(title_manufacturer('قطعه طرح کروز',['کروز']))
    def test_crouse_alias(self):
        n=dict(title='چراغ جلو راست پژو 206 برند کروز',brand='کروز')
        p=prod(1,'چراغ جلو راست کروز پلاس مناسب برای پژو 206','کروز پلاس')
        self.assertEqual(evaluate(self.db,n,p)['brand'],'same')
    def test_selective_fill_no_repeat_search(self):
        n=dict(title='شمع NGK کد 6962 چهار عددی دنا',brand='NGK',title_code='6962',title_piece_count=4)
        p=prod(1,n['title']);a=Audit(self.db);c=FakeClient(a,[p],products={1:p})
        with self.db:
            self.db.execute('INSERT INTO source VALUES(?,?)',('old',dump(n)))
            self.db.execute('INSERT INTO v82_replay_sources VALUES(?)',('old',))
        search(self.db,c,a,'old','title',{'q':n['title'],'page':1})
        self.assertEqual(len(c.searches),1)
        v.run(self.db,c,a,offline=True,fill_missing_details=True)
        self.assertEqual(len(c.searches),1);self.assertEqual(c.details,[1])
        self.assertEqual(self.db.execute('SELECT status FROM v8_results').fetchone()[0],'MATCHED')
