import unittest
from product_matcher import distinctive,count_values
from v89_evidence import engine_evidence
from v810_evidence import extra_features
from v812_evidence import features

class V813Integration(unittest.TestCase):
    def test_description_engine(self):
        n={'title':'سنسور ضربه با سیم موتور XU7 پژو 405 برند کروز'}
        p={'title_fa':'سنسور ضربه کروز پلاس مناسب برای پژو 405'}
        conf,missing,shared,_,_,_=distinctive(n,p,{'سایر توضیحات':['مناسب برای موتور XU7']})
        self.assertNotIn('engine',missing)
        self.assertIn('engine',shared)
        self.assertNotIn('engine',conf)
        n['title']='سنسور ضربه موتور EF7 سمند برند کروز'
        self.assertIn('engine',distinctive(n,p,{'سایر توضیحات':['مناسب برای موتور XU7']})[0])
    def test_idler_type(self):
        n={'title':'غلتک هرزگرد کامل دینام نوع B موتور EF7 سمند'}
        p={'title_fa':'غلتک هرزگرد آلترناتور ایساکو مدل A مناسب برای سمندEF7'}
        conf,missing,shared,_,_,_=distinctive(n,p,{})
        self.assertIn('part_variant_ab',conf)
        self.assertIn('engine',shared)
    def test_pad_count(self):
        self.assertEqual(count_values('لنت ترمز جلو تکستار مناسب پراید',{'تعداد لنت':['دو جفت']}),{4})
        self.assertEqual(count_values('لنت ترمز جلو پراید برند تکستار',{}),set())
        self.assertEqual(count_values('پمپ ترمز',{'تعداد لنت':['دو جفت']}),set())
    def test_pump_outlets(self):
        self.assertEqual(extra_features('پمپ بنزین تک لوله خروجی',{},'fuel_pump')['pump_outlets'],{'1'})
        self.assertEqual(extra_features('پمپ بنزین',{'سایر توضیحات':'دو لول'},'fuel_pump')['pump_outlets'],{'2'})
    def test_cylinder_head_fuel(self):
        self.assertEqual(features('سرسیلندر کامل ایساکو',{'نوع سرسیلندر':['بنزینی']},'cylinder_head')['fuel_type'],{'petrol'})
