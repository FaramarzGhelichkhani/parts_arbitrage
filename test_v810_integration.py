import tempfile,unittest
from pathlib import Path
from digikala_crawler import init
from product_matcher import evaluate,brand_status
from brand_filter import same_manufacturer,canonical_brand
from test_v7 import prod
import v8_pipeline as v

class V810Integration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=init(Path(self.tmp.name)/'test.sqlite');v.setup(self.db)
    def tearDown(self):
        self.db.close();self.tmp.cleanup()
    def test_exact_brand_aliases(self):
        for a,b in [('IREMCO','امکو'),('آی آر امکو IREMCO','اتحاد موتور'),('یاتاقان بوش ایران (IBBC)','آی بی بی سی'),('پایا صنعت نهاد','PSN')]:
            self.assertTrue(same_manufacturer(a,b))
            self.assertEqual(canonical_brand(a),canonical_brand(b))
        self.assertFalse(same_manufacturer('یاتاقان بوش ایران','بوش'))
        self.assertFalse(same_manufacturer('اتوهاب','امکو'))
    def test_generic_manufacturer(self):
        n={'title':'تسمه تایم دنا برند IREMCO','brand':'IREMCO'}
        p=prod(1,'تسمه تایم دنا','متفرقه')
        p['specifications']={'برند قطعه':'امکو'}
        self.assertEqual(brand_status(self.db,n,p)[0],'same')
        self.assertEqual(evaluate(self.db,n,p)['brand_basis'],'spec_manufacturer')
        p['title_fa']='تسمه تایم امکو دنا';p['specifications']={'برند قطعه':'عظام'}
        self.assertNotEqual(brand_status(self.db,n,p)[0],'same')
        p['brand']={'title_fa':'عظام'};p['specifications']={}
        self.assertNotEqual(brand_status(self.db,n,p)[0],'same')
    def test_explicit_screw_conflict(self):
        n={'title':'اتوماتیک استارت پراید سه پیچ برند عظام','brand':'عظام'}
        p=prod(1,'اتوماتیک استارت عظام مناسب برای پراید','عظام')
        p['specifications']={'سایر توضیحات':'توجه کنید 2 پیچ است'}
        self.assertIn('starter_screws',evaluate(self.db,n,p)['conflicts'])
    def test_pump_detail(self):
        n={'title':'پمپ بنزین سر کوچک با رگلاتور پژو 405 برند ماد پارت','brand':'ماد پارت'}
        p=prod(1,'پمپ بنزین ماد پارت مناسب برای پژو 405','ماد پارت')
        p['specifications']={'سایر توضیحات':'پمپ بنزین بدون رگلاتور دو لول هد کوچک'}
        d=evaluate(self.db,n,p)
        self.assertIn('pump_regulator',d['conflicts'])
        self.assertEqual(d['dk_features']['pump_head'],['سر کوچک'])
