import unittest
from part_taxonomy import classify,typ,TYPES

class TaxonomyTests(unittest.TestCase):
    def test_components_not_assemblies(self):
        pairs=[('قاب پروانه فن رادیاتور','fan_shroud','پروانه فن رادیاتور','fan_blade'),('اتوماتیک (سلونویید) استارت','starter_solenoid','استارت خودرو','starter'),('بغل یاتاقان','thrust_bearing','ست یاتاقانهای ثابت و متحرک','bearing_set'),('غلتک هرزگرد تسمه دینام','belt_idler','تسمه دینام','belt'),('غلتک تسمه سفت کن دینام','belt_tensioner','تسمه دینام','belt'),('لامپ چراغ جلو H7','bulb','چراغ جلو','headlight'),('درب رادیاتور','radiator_cap','رادیاتور آب','radiator'),('شیلنگ خروجی آب از رادیاتور','coolant_hose','رادیاتور','radiator'),('قاب روی تسمه تایمینگ','timing_belt_cover','تسمه تایم','timing_belt'),('پیچ دسته موتور','engine_mount_bolt','دسته موتور','engine_mount'),('واشر گلویی کامل (کیت لوازم نگهدارنده) اگزوز','exhaust_gasket_kit','واشر گلویی اگزوز','exhaust_gasket'),('موتور فن کامل رادیاتور دو دور با پروانه و دیاق','fan_assembly','موتور فن رادیاتور خاری','fan_motor'),('موتور فن بخاری','heater_blower_motor','موتور فن رادیاتور','fan_motor'),('لنت ترمز کفشکی عقب','brake_shoe','لنت ترمز دیسکی جلو','brake_pad'),('قرقری فرمان (سیبک مفصل)','inner_tie_rod','سیبک فرمان','steering_joint'),('سنسور تی مپ TMAP','tmap_sensor','سنسور مپ','map_sensor'),('هد پمپ بنزین','fuel_pump_head','پمپ بنزین','fuel_pump')]
        for a,ak,b,bk in pairs:
            with self.subTest(a=a,b=b):self.assertEqual((typ(a),typ(b)),(ak,bk));self.assertNotEqual(ak,bk)
    def test_synonyms(self):
        for a,b,k in [('کابل (سیم) ترمزدستی','کابل ترمز دست','parking_brake_cable'),('پیچ چرخ','پیچ رینگ چرخ','wheel_bolt'),('لرزه گیر دسته موتور','ضربه گیر دسته موتور','engine_mount_damper'),('رینگی (مهره) باک','مهره درپوش پمپ بنزین','fuel_tank_lock_ring'),('شیشه بالابر','دستگاه شیشه بالابر','window_regulator'),('خار فلزی (قفل) سوزن انژکتور','خار نگهدارنده سوزن انژکتور','injector_clip'),('واشر گلویی','واشر گلوئی','exhaust_gasket')]:
            with self.subTest(a=a,b=b):self.assertEqual((typ(a),typ(b)),(k,k))
    def test_no_embedded_type(self):
        for t in ('آچار تست استارت','جعبه پیچ چرخ','روکش محافظ پمپ بنزین','واشر منیفولد خودرو','ضربه گیر','میل موجگیر',''):
            with self.subTest(t=t):self.assertIsNone(typ(t))
    def test_normalization_and_audit(self):
        self.assertEqual(classify('قطعه آرمیچر استارت طرح قدیم'),('starter_armature','ارمیچر استارت'))
        self.assertEqual(typ('كابل ترمز دستي چپ'),'parking_brake_cable')
        self.assertTrue(len(TYPES)>=116)
    def test_no_new_codeless_acceptance(self):
        from product_matcher import REQUIRED,no_code_rule
        for k in ('wheel_bolt','parking_brake_cable','engine_mount_damper','relay','fuse','fan_shroud'):
            self.assertNotIn(k,REQUIRED)
            self.assertFalse(no_code_rule({}, {}, k, ['side','engine'], [], [], [], [], 'compatible'))
