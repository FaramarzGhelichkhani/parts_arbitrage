import unittest
from part_taxonomy import classify,typ,TYPES

class FullCatalogTaxonomyTests(unittest.TestCase):
    def test_component_pairs(self):
        pairs = [
          ('سنسور ترمز ABS (ای بی اس) دیسکی عقب','abs_sensor','سیلندر ترمز چرخ عقب','brake_wheel_cylinder'),
          ('میل بادامک (میل سوپاپ)','camshaft','سنسور موقعیت میل سوپاپ','camshaft_sensor'),
          ('فلاپ (روکش) آینه راست','mirror_cover','آینه کامل برقی راست','mirror'),
          ('سرگیربکس(مشعلی پلوس) 21 خار','inner_cv_joint','سرچرخ(سر پلوس) 24 خار','outer_cv_joint'),
          ('پلوس کامل کوتاه','cv_axle','نیم پلوس چپ','cv_half_shaft'),
          ('کله (براکت) استارت','starter_nose','پوسته (یوک) استارت','starter_housing'),
          ('آفتامات دینام (رگلاتور)','alternator_regulator','دیود دینام (رکتی فایر)','alternator_rectifier'),
          ('کالیپر کامل با سیلندر ترمز و لنت','brake_caliper_with_pads','کالیپر و سیلندر ترمز','brake_caliper'),
          ('بوستر کامل 9 اینچ با پمپ (سیلندر) ترمز','brake_booster_master_assembly','بوستر ترمز 9 اینچ','brake_booster'),
          ('کیت لوازم تعمیری پمپ ترمز','brake_master_cylinder_kit','پمپ ترمز (مستر سیلندر)','brake_master_cylinder'),
          ('کابل (سیم) کلاچ تنظیم دستی','clutch_cable','کابل (سیم) و دستگیره رهاکننده درب موتور','hood_release_cable_handle'),
          ('موتور دی سی 12 ولت با قرقره شیشه بالابر','window_motor','شیشه بالابر برقی جلو','window_regulator'),
          ('قاب دور چراغ مه شکن','fog_light_trim','چراغ مه شکن','fog_light'),
          ('درب منبع انبساط آب','coolant_tank_cap','منبع انبساط آب','coolant_expansion_tank'),
          ('واشر درپوش قالپاق سوپاپ','valve_cover_gasket','درپوش قالپاق سوپاپ','valve_cover'),
          ('توپی و بلبرینگ دو ردیفه چرخ','wheel_hub_bearing_assembly','توپی چرخ جلو','wheel_hub'),
          ('خار نگهدارنده پروانه فن','fan_blade_clip','پروانه فن','fan_blade'),
          ('کیت لوازم گردگیر سرگیربکس','inner_cv_boot_kit','گردگیر سرگیربکس مشعلی','inner_cv_boot'),
          ('کابل سیم رها کننده درب باک','fuel_door_release_cable','کابل سیم و دستگیره رها کننده درب باک','fuel_door_release_cable_handle'),
        ]
        for a,ak,b,bk in pairs:
            with self.subTest(a=a,b=b):
                self.assertEqual((typ(a),typ(b)),(ak,bk));self.assertNotEqual(ak,bk)
    def test_unknown_not_forced(self):
        for t in ('موتور دی سی 12 ولت','بسته قطعات خودرو','واشر','قطعه نامعلوم','قاب','کابل','پیچ','سنسور',''):
            with self.subTest(t=t):self.assertIsNone(typ(t))
    def test_no_codeless_new_types(self):
        from product_matcher import REQUIRED,no_code_rule
        for k in ('abs_sensor','brake_caliper','cv_axle','alternator_regulator','hood_release_cable_handle'):
            self.assertNotIn(k,REQUIRED)
            self.assertFalse(no_code_rule({}, {}, k, ['side','engine'], [], [], [], [], 'compatible'))
    def test_aliases_and_size(self):
        self.assertEqual(typ('كابل (سيم) كلاچ'),'clutch_cable')
        self.assertGreaterEqual(len(TYPES),531)
