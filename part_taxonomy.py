"""Deterministic, catalog-derived component taxonomy. Classification is not identity."""
import re
from dk_api import norm

# Specific components precede broader families. Do not equate complete units and components.
TYPES={
 'spark_plug':['شمع موتور','شمع خودرو','شمع'], 'spark_wire':['وایر شمع','وایر موتور','وایر'],
 'fan_motor':['موتور فن رادیاتور','موتور فن','موتور پروانه فن'],'fan_blade':['پروانه فن','پروانه خنک کننده'],'fan_assembly':['مجموعه فن','فن کامل','فن رادیاتور'],
 'injector_clip':['خار سوزن انژکتور','خار فلزی قفل سوزن انژکتور','خار فلزی سوزن انژکتور','خار انژکتور'],'injector':['سوزن انژکتور','انژکتور'],
 'fuel_pump_motor':['مغزی پمپ بنزین','موتور پمپ بنزین'],'fuel_pump':['پمپ بنزین','پمپ سوخت'],'fuel_cap':['درب باک','درپوش باک','در باک'],'fuel_door_handle':['دستگیره درب باک','دستگیره در باک'],'wire_terminal':['وایرشو','سرسیم'],'fuel_tank_bolt':['پیچ باک','پیچ مخزن سوخت'],
 'stepper':['استپر موتور','استپر دریچه گاز','استپر'],'map_sensor':['سنسور مپ','سنسور فشار منیفولد'],
 'roller_bearing':['رولبرینگ'],'ball_bearing':['بلبرینگ'],'gearbox_guide':['قیفی گیربکس','قیفی بلبرینگ کلاچ','قیفی کلاچ'],
 'stabilizer_link':['سیبک تعادل','سیبک میل موجگیر','میل موجگیر'],'steering_joint':['سیبک فرمان','سیبک چپقی فرمان','سیبک مفصل فرمان'],'ball_joint':['سیبک طبق','سیبک زیر کمک'],
 'fog_light':['چراغ مه شکن','مه شکن','چراغ مهشکن'],'headlight':['چراغ جلو','چراغ اصلی جلو'],'taillight':['چراغ عقب','چراغ خطر عقب'],
 'belt':['تسمه دینام و کولر','تسمه دینام','تسمه کمپرسور کولر','تسمه کولر','تسمه'],'timing_belt':['تسمه تایم','تسمه تایمینگ'],
 'window_motor':['موتور شیشه بالابر','موتور شیشه بالا بر'],'window_regulator':['شیشه بالابر','شیشه بالا بر','مکانیزم شیشه بالابر'],
 'throttle_cable':['کابل گاز','کابل سیم گاز','سیم گاز'],'clutch_cable':['کابل کلاچ','سیم کلاچ'],'bump_stop':['ضربه گیر قارچی','ضربه گیر ستاره ای','ضربه گیر کمک فنر','ضربه گیر'], 'bearing_set':['ست یاتاقانهای','ست یاتاقان ها','ست یاتاقان','یاتاقان ثابت','یاتاقان متحرک','یاتاقان'],
 'engine_mount':['دسته موتور'],'head_gasket':['واشر سرسیلندر','واشر سر سیلندر'],'brake_disc':['دیسک ترمز','دیسک چرخ'],
 'brake_pad':['لنت ترمز','لنت'],'brake_shoe':['لنت کفشکی','کفشک ترمز'],'speed_sensor':['سنسور سرعت','سنسور کیلومتر'],
 'oil_filter':['فیلتر روغن'],'air_filter':['فیلتر هوا'],'fuel_filter':['فیلتر بنزین'],'cabin_filter':['فیلتر کابین'],
 'shock':['کمک فنر'],'spring':['فنر لول'],'radiator':['رادیاتور آب','رادیاتور'],'thermostat':['ترموستات'],'water_pump':['واتر پمپ','پمپ آب'],
 'alternator':['دینام'],'starter':['استارت خودرو','استارت'],'coil':['کوئل','کویل'],'oxygen_sensor':['سنسور اکسیژن'],
 'clutch_kit':['دیسک و صفحه','کیت کلاچ'],'clutch_disc':['صفحه کلاچ'],'clutch_release':['بلبرینگ کلاچ'],
 'mirror':['آینه بغل','آینه جانبی'],'wiper':['تیغه برف پاک کن','تیغه برف پاککن'],'bleed_screw':['پیچ هواگیری','پیچ هوا گیر'],
}
# Catalog-driven taxonomy additions. Specific components must not be conflated
# with their complete assemblies. New types do not automatically enable a no-code rule.
TYPES.update({
 'starter_armature':['آرمیچر استارت'],
 'starter_solenoid':['اتوماتیک سلونویید استارت','اتوماتیک سلونوئید استارت','اتوماتیک استارت','سلونویید استارت','سلونوئید استارت'],
 'starter_brush':['ذغال استارت','زغال استارت'],
 'starter_fork':['لور دوشاخه استارت','دوشاخه استارت','لور استارت'],
 'wiper_linkage':['اهرم برف پاک کن','اهرم برف پاکن','اهرم برف پاککن','مکانیزم برف پاک کن'],
 'heater_hose_clamp':['بست فشاری خاردار شیلنگ بخاری','بست شیلنگ بخاری'],
 'subframe_bushing':['بوش دو شاخ رام','بوش دوشاخه رام','بوش رام'],
 'rear_axle_bushing':['بوش لاستیکی بازویی ثابت اکسل','بوش مندل','بوش اکسل عقب'],
 'door_trim_clip':['خار رودری','خار تودری'],
 'wiring_clip':['خار سیم گیر','خار سیمگیر','خار سیم کشی'],
 'fuel_tank_shield_clip':['خار پلاستیکی نگهدارنده سینی محافظ باک','خار سینی محافظ باک'],
 'glovebox_door':['درب جعبه داشبورد','در جعبه داشبورد'],
 'oil_filler_cap':['درب روغن ریز','درپوش روغن ریز','درب روغن موتور'],
 'fuse_box_cover':['درپوش جعبه فیوز','درب جعبه فیوز','قاب جعبه فیوز'],
 'dashboard_vent':['دریچه هوای کولر','دریچه کولر داشبورد','دریچه هوا داشبورد'],
 'mirror_indicator':['چراغ راهنما آینه','چراغ راهنمای آینه'],
 'relay':['رله الترا','رله'],
 'fuel_tank_lock_ring':['رینگی مهره باک','رینگی باک','مهره باک','مهره قفل پمپ بنزین'],
 'tmap_sensor':['سنسور تی مپ','سنسور تی مپ tmap','سنسور tmap'],
 'connecting_rod':['شاتون'],
 'oil_vapor_hose':['شیلنگ دو قلو بخارات روغن','شیلنگ دوقلو بخارات روغن','لوله بخارات روغن','شیلنگ بخارات روغن'],
 'coolant':['ضدیخ و ضدجوش','ضد یخ و ضد جوش','ضدیخ','ضد یخ'],
 'coolant_temp_sensor':['فشنگی سنسور دمای آب','فشنگی دمای آب','سنسور دمای آب','سنسور درجه آب'],
 'oil_pressure_sensor':['فشنگی سنسور فشار روغن','فشنگی فشار روغن','سنسور فشار روغن'],
 'steering_pressure_sensor':['فشنگی سنسور فشار روغن هیدرولیک فرمان','فشنگی فشار روغن هیدرولیک فرمان','سنسور فشار روغن هیدرولیک فرمان'],
 'fuse':['فیوز sb','مینی فیوز','فیوز'],
 'display_trim':['قاب کاور بالایی صفحه نمایشگر دیجیتال','قاب نمایشگر دیجیتال ساعت داشبورد','قاب ساعت داشبورد'],
 'inner_tie_rod':['قرقری فرمان','سیبک مفصل فرمان','قرقری سیبک مفصل فرمان'],
 'exhaust_hanger':['لاستیک منجید اگزوز','منجید اگزوز','لاستیک آویز اگزوز'],
 'bulb':['لامپ چراغ جلو','لامپ چراغ مه شکن','لامپ چراغ خودرو','لامپ'],
 'throttle_body_gasket':['واشر دریچه گاز'],
 'exhaust_manifold_gasket':['واشر منیفولد دود','واشر بغل اگزوز'],
 'intake_manifold_gasket':['واشر منیفولد هوا'],
 'exhaust_gasket_kit':['واشر گلویی کامل کیت لوازم نگهدارنده','کیت واشر گلویی اگزوز'],
 'exhaust_gasket':['واشر گلویی','واشر گلویی اگزوز'],
 'connecting_rod_bolt':['پیچ شاتون','پیج شاتون'],
 'piston':['پیستون'],
 'valve_cover_bolt':['پیچ درپوش قالپاق سوپاپ','پیچ قالپاق سوپاپ','پیچ درب سوپاپ'],
 'head_bolt':['پیچ سرسیلندر','پیچ سر سیلندر'],
 'wheel_bolt':['پیچ چرخ'],
 'dashboard_light':['چراغ داخل داشبورد','چراغ داشبورد'],
 'parking_brake_cable':['کابل سیم ترمزدستی','کابل سیم ترمز دستی','کابل ترمزدستی','کابل ترمز دستی','سیم ترمز دستی','سیم ترمزدستی','کابل ترمز دست'],
 'cruise_switch':['کلیدهای on و canc کروز کنترل','کلیدهای set و res کروز کنترل','کلید کروز کنترل فرمان'],
 'ac_pressure_switch':['کلید سه کاره فشار گاز کولر','سنسور فشار گاز کولر','فشنگی فشار گاز کولر'],
 'dipstick':['گیج روغن','میل گیج روغن'],
 'console':['کنسول وسط اهرم ترمز دستی','کنسول وسط'],
 'engine_mount_bushing':['بوش دسته موتور'],
 'engine_mount_bolt':['پیچ دسته موتور'],
 'engine_mount_damper':['لرزه گیر دسته موتور','ضربه گیر دسته موتور','ضربه گیر دو طرفه u شکل دسته موتور','ضربه گیر ستاره ای قارچی دسته موتور'],
 'timing_belt_cover':['قاب روی تسمه تایمینگ','قاب تسمه تایم','کاور تسمه تایم'],
 'belt_tensioner':['غلتک تسمه سفت کن','غلطک تسمه سفت کن','تسمه سفت کن دینام'],
 'belt_idler':['غلتک هرزگرد تسمه','غلطک هرزگرد تسمه','هرزگرد تسمه دینام'],
 'radiator_cap':['درب رادیاتور','درپوش رادیاتور'],
 'coolant_hose':['شیلنگ خروجی آب از رادیاتور','شیلنگ ورودی بالا آب به رادیاتور','شیلنگ رادیاتور','شیلنگ آب رادیاتور'],
 'spark_cover_pin':['پیم کاور محفظه شمع','پین کاور محفظه شمع'],
 'fan_shroud':['قاب پروانه فن','قاب فن رادیاتور','قاب فن'],
 'heater_blower_motor':['موتور فن بخاری','موتور بخاری','موتور فن کولر و بخاری'],
 'thrust_bearing':['بغل یاتاقان'],
 'thrust_bearing_seal':['چکمه ای بغل یاتاقان','چکمه بغل یاتاقان'],
})
TYPES['wiper'].extend(['تیغه برف پاکن','تیغه برف پاک کن'])
TYPES['cabin_filter'].extend(['فیلتر اتاق کابین','فیلتر اتاق'])
TYPES['bearing_set'].extend(['یاتاقانهای ثابت و متحرک','یاتاقان های ثابت و متحرک'])
TYPES['brake_shoe'].extend(['لنت ترمز کفشکی'])
# An inner tie rod is not an outer tie-rod end.
TYPES['steering_joint'].remove('سیبک مفصل فرمان')

# Additional title variants found in saved destination results; ambiguous terms
# remain unclassified rather than guessing which assembly they refer to.
TYPES.update({
    'fuel_cap_spring':['فنر درب باک'],
    'fuel_cap_cover':['قاب درب باک'],
    'fuel_level_sender':['درجه داخل باک','درجه باک','شناور باک'],
    'fuel_pump_head':['هد پمپ بنزین','سر پمپ بنزین'],
    'injector_filter':['صافی سوزن انژکتور','فیلتر سوزن انژکتور'],
    'piston_bushing':['بوش پیستون'],
    'control_arm_bushing':['بوش طبق'],
    'window_switch':['کلید بالابر شیشه','کلید شیشه بالابر'],
    'window_regulator_booster':['تقویت کننده شیشه بالابر'],
    'headlight_lens':['شیشه چراغ جلو','طلق چراغ جلو'],
    'water_pump_gasket':['واشر واتر پمپ','واشر پمپ آب'],
    'oil_pump_gasket':['واشر اویل پمپ','واشر پمپ روغن'],
    'valve_cover_gasket':['واشر درب سوپاپ','واشر قالپاق سوپاپ'],
    'intake_manifold_oring':['اورینگ منیفولد هوا'],
    'intake_manifold':['منیفولد هوا'],
    'exhaust_manifold':['منیفولد دود','منیفولد اگزوز'],
    'crankshaft':['میل لنگ'],
    'camshaft':['میل سوپاپ'],
    'crankshaft_sensor':['سنسور دور موتور','سنسور موقعیت میل لنگ'],
    'gearbox_synchro':['دنده برنجی'],
    'airbag_cover':['قاب ایربگ'],
    'wheel_valve_cap':['سروالف خودرو','سر والف خودرو'],
    'exhaust_fastener':['پیچ و مهره دوسر رزوه و گلویی اگزوز','پیچ ومهره دوسر رزوه و گلویی اگزوز'],
    'fuel_cap_tool':['آچار درب باک و پمپ بنزین'],
    'suspension_kit':['مجموعه جلوبندی','کیت جلوبندی'],
    'stabilizer_bar':['میل موجگیر کامل','میل موج گیر کامل','میل تعادل کامل'],
})
TYPES['stabilizer_link'].remove('میل موجگیر')
TYPES['stabilizer_link'] += ['میل موج گیر سیبک تعادل','رابط میل موجگیر','رابط میل موج گیر','سیبک میل موج گیر']
TYPES['fuel_tank_lock_ring'] += ['مهره درجه باک','مهره درپوش پمپ بنزین']
TYPES['injector_clip'] += ['خار نگهدارنده سوزن انژکتور']
TYPES['wiring_clip'] += ['خار نگهدارنده سیم کشی','خار و بست سیم کشی']
TYPES['rear_axle_bushing'] += ['بوش لاستیکی اکسل عقب','بوش گرد ضربه گیر لاستیک پلاستیک اکسل عقب']
TYPES['engine_mount_bushing'] += ['بوش فلزی نصب دسته موتور']
TYPES['window_regulator'] += ['دستگاه شیشه بالابر','مجموعه شیشه بالابر','دستگاه شیشه بالا بر','مجموعه شیشه بالا بر']
TYPES['wheel_bolt'] += ['پیچ رینگ چرخ']
TYPES['exhaust_gasket'] += ['واشر گلوئی','واشر گلویی اگزوز','واشر گلوئی اگزوز']
TYPES['engine_mount_damper'] += ['ضربه گیر دسته موتور','ضربه گیر لاستیکی دسته موتور']
# A generic damper, gasket or anti-roll bar title without its component/shape is
# not sufficient evidence for a specific type. Preserve unknown for such titles.
TYPES['bump_stop'].remove('ضربه گیر')
# Full assembly stated explicitly in the title, not a mere compatibility phrase.


from catalog_taxonomy import extend
extend(TYPES)

def taxonomy_norm(value):
    return norm(value).replace('آ','ا')

_alias_map={}
for kind,aliases in TYPES.items():
    for alias in aliases:
        a=taxonomy_norm(alias)
        if a in _alias_map and _alias_map[a]!=kind:
            raise ValueError(f'Conflicting part type alias: {alias}')
        _alias_map[a]=kind
TYPE_PATTERNS=sorted(_alias_map.items(),key=lambda x:(-len(x[0]),x[0]))
_PATTERN=re.compile(r'^(?:قطعه\s+)?('+ '|'.join(re.escape(a) for a,_ in TYPE_PATTERNS) + r')(?!\w)')


def classify(title):
    """Return (part_type, matched_alias); unknown is a valid result.

    Match the leading component noun phrase, never a part merely mentioned later.
    Longer aliases take precedence over their parent assembly.
    """
    t=taxonomy_norm(title)
    t=re.sub(r"^لنت ترمز (عقب|جلو) کفشکی(?=\s|$)",r"لنت ترمز کفشکی \1",t)
    m=_PATTERN.match(t)
    if not m:return None,None
    a=m[1];kind=_alias_map[a]
    if kind=='brake_booster' and re.search(r'\bبا پمپ\b',t):
        return 'brake_booster_master_assembly',a+' + با پمپ'
    if kind=='fan_motor' and re.search(r'\bبا\s+پروانه\b',t) and ('دیاق' in t or 'قاب' in t or 'کامل' in t):
        return 'fan_assembly',a+' + با پروانه'
    return kind,a


def typ(title):
    return classify(title)[0]
