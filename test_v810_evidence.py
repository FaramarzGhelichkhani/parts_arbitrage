import unittest
from v810_evidence import extra_features, manufacturer_fields
class EvidenceTests(unittest.TestCase):
    def test_pump_detail(self):
        d=extra_features('پمپ بنزین مادپارت',{'سایر توضیحات':['پمپ بنزین بدون رگلاتور 4692 دو لول هد کوچک طرح قدیم']},'fuel_pump')
        self.assertEqual(d['pump_head'],{'سر کوچک'}); self.assertEqual(d['pump_regulator'],{'بدون رگلاتور'});self.assertEqual(d['pump_outlets'],{'2'})
    def test_pump_title(self):
        d=extra_features('پمپ بنزین صفر درجه (سربزرگ) با رگلاتور دنا',{},'fuel_pump');self.assertEqual(d['pump_head'],{'سر بزرگ'});self.assertEqual(d['degree'],{'0 درجه'})
    def test_starter(self):
        self.assertEqual(extra_features('اتوماتیک استارت (سه پیچ)',{},'starter_solenoid')['starter_screws'],{'3'})
        self.assertEqual(extra_features('اتوماتیک استارت',{'سایر توضیحات':'توجه کنید 3 پیچ است'},'starter_solenoid')['starter_screws'],{'3'})
    def test_electrical(self):
        self.assertEqual(extra_features('سنسور دور موتور',{'سیستم برقی خودرو':'زیمنس'},'crankshaft_sensor')['electrical_system'],{'زیمنس'})
    def test_rpm_not_stage(self):
        for v in ('1','بیش از ۳۵ هزار','2000'):
            self.assertNotIn('fan_speed',extra_features('موتور فن',{'حداکثر دور':v},'fan_motor'))
        self.assertEqual(extra_features('موتور فن',{'حداکثر دور':'2000'},'fan_motor')['fan_max_rpm'],{'2000'})
        self.assertEqual(extra_features('موتور فن دو دور',{},'fan_motor')['fan_speed'],{'two'})
    def test_explicit_brand_fields(self):
        self.assertEqual(manufacturer_fields({'برند قطعه':'امکو','برند خودرو':'پژو','برند':'متفرقه'}),['امکو'])
if __name__=='__main__':unittest.main()
