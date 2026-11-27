"""Component noun phrases derived from the full 11,781-title catalog snapshot.
No SKU/vehicle/brand lookup overrides. Unclear titles remain unknown.
"""
# Format: canonical component | aliases. Aliases denote parts, not fitment.
DATA = '''
abs_sensor|سنسور ترمز abs|سنسور abs|سنسور ای بی اس|سنسور ضد قفل ترمز
clutch_cable|کابل سیم کلاچ
camshaft|میل بادامک|میل بادامک میل سوپاپ
mirror_cover|فلاپ روکش آینه|فلاپ آینه|قاب آینه|روکش آینه
inner_cv_joint|سرگیربکس مشعلی پلوس|مشعلی ته پلوس|مشعلی پلوس|سر گیربکس مشعلی پلوس
outer_cv_joint|سرچرخ سر پلوس|سر چرخ سر پلوس|سر پلوس|سرچرخ
outer_door_handle|دستگیره بیرونی درب|دستگیره دربازکن بیرونی|دستگیره خارجی درب|دستگیره در باز کن بیرونی
valve_cover_gasket|واشر درپوش قالپاق سوپاپ|واشرصفحه ایی درپوش قالپاق سوپاپ|واشر صفحه ای درپوش قالپاق سوپاپ
starter_nose|کله براکت استارت|کله استارت|براکت جلوی استارت
brake_caliper|کالیپر و سیلندر ترمز|کالیپر با سیلندر ترمز|کالیپر ترمز|کالیپر کامل|کالیپر قرمز کامل
brake_caliper_with_pads|کالیپر کامل با سیلندر ترمز و لنت
valve_set|ست سوپاپ دود و هوا|ست برند سوپاپ دود و هوا|ست سوپاپ
axle_trailing_arm|میل رابط ژامبون|بازویی متحرک اکسل|بازویی متحرک چرخ|ژامبون
cv_axle|پلوس کامل|پلوس کوتاه|پلوس بلند|پلوس
crankshaft_pulley|پولی سر میل لنگ|پولی میل لنگ
fuel_trunk_release_cable_set|کابل سیم و دستگیره رها کننده درب باک و صندوق عقب|کابل سیم و دستگیره رهاکننده درب باک و صندوق عقب
brake_drum|کاسه چرخ عقب|کاسه چرخ جلو|کاسه ترمز چرخ|کاسه ترمز
starter_housing|پوسته یوک استارت|پوسته استارت
rocker_arm|انگشتی میل سوپاپ|اسبک سوپاپ|اسبک موتور
brake_master_cylinder|پمپ ترمز مستر سیلندر|پمپ ترمز|مستر سیلندر ترمز
cluster_upper_trim|قاب روکش بالا جلو آمپر
pillar_trim|قاب روکش پایین ستون|قاب روکش ستون|قاب روی ستون|قاب بالای ستون|قاب پایین ستون
steering_knuckle|سگدست بازویی چرخ|سگدست|سگ دست
strut_mount|توپی سرکمک فنر|توپی سرکمک|توپی سر کمک
brake_light_switch|سوییچ فشنگی استپ ترمز|سوئیچ فشنگی استپ ترمز|فشنگی استپ ترمز|کلید استپ ترمز
wheel_hub|توپی چرخ جلو|توپی چرخ عقب|توپی چرخ
wheel_hub_bearing_assembly|توپی و بلبرینگ چرخ
airbag|کیسه هوا ایربگ|کیسه هوا|ایربگ
alternator_regulator|آفتامات دینام|رگلاتور دینام|رگولاتور دینام
throttle_body|دریچه گاز برقی|دریچه گاز مکانیکی|دریچه گاز
alternator_rectifier|دیود دینام|رکتی فایر دینام
wiper_motor|موتور برف پاک کن|موتور برف پاکن|موتور برف پاککن|موتور برف کن
engine_ecu|ایسیو ecu|ای سی یو|ایسیو|مجموعه ای سی یو|جعبه ماژول کنترل الکترونیکی ecmb
axle_fixed_arm|بازویی ثابت اکسل
clutch_fork_bushing|بوش بالای دوشاخه کلاچ|بوش پایین دوشاخه کلاچ|بوش دوشاخه کلاچ
gearbox_sliding_sleeve|دنده کشویی
mirror_glass|شیشه جام آینه|شیشه آینه|جام آینه
shift_linkage_rod|میل ماهک|میل رابط تعویض دنده
immobilizer_antenna|آنتن ایموبیلایزر|آنتن ایموبلایزر
inner_handle_trim|قاب دور دستگیره در باز کن|قاب دور دستگیره|قاب دور دستگیره دربازکن
wiper_arm|بازویی تیغه برف پاک کن|بازویی تیغه برف پاکن|بازویی برف پاک کن|بازویی برف پاکن
brake_booster|بوستر کامل|بوستر ترمز|بوستر
brake_booster_master_assembly|بوستر ترمز با پمپ مستر سیلندر
valve_cover|درپوش قالپاق سوپاپ|قالپاق سوپاپ|درب سوپاپ
inner_door_handle|دستگیره در باز کن داخلی|دستگیره درب بازکن داخلی|دستگیره داخلی درب
knock_sensor|سنسور ضربه|سنسور ناک
clock_spring|فنر ساعتی فرمان|فنر ساعتی|رابط چرخشی ایربگ
power_steering_pump|پمپ هیدرولیک جعبه فرمان|پمپ هیدرولیک فرمان
alternator_stator|استاتور بالشتک دینام|استاتور دینام|بالشتک دینام
control_arm|طبق جلو کامل|طبق جلو با سیبک|طبق بازویی مثلثی|طبق جلو|طبق عقب|طبق چرخ
window_motor|موتور دی سی 12 ولت چرخ دنده چهارگوش شیشه بالابر|موتور دی سی 12 ولت با قرقره شیشه بالابر|موتور دی سی 12 ولت با قرقره مارپیچ شیشه بالابر
bumper_cover|پوسته سپر عقب|پوسته سپر جلو
spark_plug_boot|بوت وایر شمع
shift_knob|سر دسته دنده|سردسته دنده
ac_hose|شیلنگ لوله رفت و برگشت گاز کولر|لوله رفت گاز کولر|لوله برگشت گاز کولر|لوله رفت و برگشت گاز کولر|لوله رفت با سوییچ فشار گاز کولر|لوله شیلنگ خروجی رادیاتور کولر|لوله شیلنگ گاز کولر|شیلنگهای برگشت گاز کولر
steering_intermediate_shaft|میل رابط چهار شاخ فرمان|میل رابط شافت پایین ستون فرمان|میل رابط شافت فرمان
engine_oil_pan|کارتل روغن موتور|کارتل موتور|کارتل روغن
cv_boot_kit|کیت لوازم گردگیر سرچرخ|کیت لوازم گردگیر پلوس
abs_module|مدولاتور بلوک کامل ترمز|مدولاتور ترمز|بلوک abs|یونیت abs
oil_pump|اویل پمپ|پمپ روغن موتور|پمپ روغن
piston_ring|رینگ پیستون
horn|بوق صدای زیر|بوق صدای بم|بوق خودرو|بوق
cv_half_shaft|نیم پلوس
outer_cv_boot|گردگیر سرچرخ|گردگیر سر چرخ|گردگیر سر پلوس
cv_tripod|سه شاخه پلوس|مجموعه سه شاخه
stabilizer_bushing|لاستیک چاکدار میل موجگیر|لاستیک چاکدار ژله ای میل موجگیر|لاستیک چاکدار ناودانی|لاستیک تعادل موجگیر|بوش میل موجگیر|بوش لاستیکی میل تعادل|بوش پایه لاستیکی میل موجگیر|بوش لاستیکی میل موج گیر
rear_axle_stub|میل توپی بازویی|میل توپی چرخ عقب
wiper_assembly|اهرم و موتور برف پاک کن|مجموعه موتور و اهرم برف پاک کن
cng_fuel_rail|ریل سوخت گاز
steering_column|ستون تلسکوپی فرمان|ستون فرمان
throttle_position_sensor|سنسور موقعیت دریچه گاز|پتانسیومتر دریچه گاز
valve_shim|شیم واشر تنظیم سوپاپ|شیم تنظیم سوپاپ
fan_resistor|مقاومت رزیستور فن|مقاومت فن رادیاتور|رزیستور فن
torsion_bar|میل پیچشی تورشن|میل تورشن
gearbox_shaft_seal|کاسه نمد شفت ورودی گیربکس|کاسه نمد شفت خروجی گیربکس|کاسه نمد شفت گیربکس
mirror|آینه کامل|آینه برقی|آینه دستی|آینه فولدینگ برقی|آینه راهنمادار برقی
engine_mount_bracket|دوشاخه رام دسته موتور|دو شاخ رام|دوشاخ رام
camshaft_sensor|سنسور موقعیت میل سوپاپ|سنسور میل سوپاپ|سنسور میل بادامک
flywheel|فلایویل و دنده استارت|فلایویل
fuel_filter|فیلتر صافی بنزین
cylinder_head|سرسیلندر کامل|سرسیلندر بنزینی|سرسیلندر موتور|سرسیلندر|مجموعه کامل سرسیلندر
coolant_hose|شیلنگ خروجی پایین آب از رادیاتور|شیلنگ ورودی آب|شیلنگ خروجی آب|شیلنگ آب از رادیاتور|شیلنگ و لوله خرچنگی آب رادیاتور
wiper_arm_cap|قاب کاور روی مهره بازویی برف پاک کن
fuel_rail|ریل سوخت بنزین
shift_shaft|شفت تعویض دنده
belt_idler|غلتک هرزگرد کامل دینام|غلتک هرزگرد بزرگ تسمه تایم|غلتک هرزگرد کوچک تسمه تایم|غلتک هرزگرد|غلطک هرزگرد
parking_sensor_trim|قاب دور سنسور هشدار موانع
brake_caliper_repair_kit|لوازم تعمیری سیلندر ترمز و کالیپر|کیت اتصالات کالیپر
fan_assembly|موتور و پروانه فن رادیاتور
inertia_switch|کلید قطع کن بنزین|سوییچ اینرسی
airbag_ecu|یونیت ایربگ|رایانه کیسه هوا
valve_collet|خار سوپاپ هلالی|خار سوپاپ
combination_switch|دسته راهنما و برف پاکن|دسته راهنما و برف پاک کن|دسته راهنما برف پاکن
cowl_trim|قاب زیر شیشه جلو|قاب حصیری زیر شیشه جلو|شبکه برف پاکن
mirror_frame|قاب فریم دور شیشه آینه
mirror_bracket|پایه براکت آینه
day_running_light|چراغ روشنایی روز|دی لایت|چراغ دی لایت
wiper_switch|دسته برف پاکن|دسته برف پاک کن
turn_signal_switch|دسته راهنما کلید چراغها|دسته راهنما
brake_wheel_cylinder|سیلندر ترمز چرخ|سیلندر ترمز کامل چرخ
clutch_fork|دوشاخه کلاچ گیربکس|دوشاخه کلاچ|اهرم دوشاخه کلاچ
shock_mount_bushing|بوش پایه کمک|بوش بالای پایه کمک|بوش پایین پایه کمک
heater_assembly|مجموعه کامل بخاری
rearview_mirror|آینه وسط داخل|آینه داخل اتاق
injector_harness|دسته سیم انژکتور
brake_fluid_reservoir|منبع روغن ترمز|منبع مخزن روغن ترمز
window_switch|کلیدهای شیشه بالابر|کلید اتوماتیک شیشه بالابر|کلید شیشه بالابرهای عقب
accelerator_pedal|پدال گاز برقی|پدال گاز
valve_tappet|استکان تایپیت|استکان تایپبت|تایپیت هیدرولیک
coolant_expansion_tank|منبع انبساط آب|منبع انبساط رادیاتور
brake_adjuster|اهرم رگلاژ ترمز
power_steering_ram|جک کمک هیدرولیک جعبه فرمان|جک کمک فرمان هیدرولیک|جک هیدرولیک فرمان
steering_rack|جعبه فرمان کامل|جعبه فرمان
parking_brake_lever|اهرم ترمز دستی
reverse_light_switch|سوییچ فشنگی دنده عقب|فشنگی دنده عقب
gearbox_sleeve_clip|خار موشکی کشویی
door_lock|قفل درب جلو|قفل درب عقب|قفل دربهای جانبی
hood_rod_clip|خار میل کاپوت
window_seal_clip|خار نوار آبگیر|خار زه شیشه
door_trim|فینیشر ابرویی درب|زه لاستیکی روی درب|زه پلاستیکی توخالی روی درب|زه روی درب
thermostat_housing|هوزینگ پوسته ترموستات|پوسته ترموستات|سه راهی آب بغل سرسیلندر درپوش ترموستات
water_pump_bolt|پیچ واتر پمپ
engine_harness|دسته سیم موتور
alternator_pulley|پولی دینام
starter_shaft|شفت استارت
oil_drain_plug|پیچ شیر تخلیه روغن|پیچ تخلیه روغن کارتل|پیچ کارتل روغن
alternator_bolt|پیچ دینام
alternator_rotor|آرمیچر دینام
shift_fork|ماهک تعویض دنده|ماهک تقسیم دنده|ماهک انتخاب دنده
hazard_switch|کلید هشدار فلاشر|کلید فلاشر
heater_housing|پوسته بخاری|مجموعه پوسته بخاری
hvac_control_panel|کنترل پنل کلیدهای بخاری|کنترل پنل مرکزی اتوماتیک کلیدهای بخاری|کنترل پنل مرکزی کلیدهای بخاری
hood_lock|قفل درب موتور|قفل کاپوت
door_lock_striker|زبانه قفل دربها|زبانه قفل درب
sill_trim|روکش قاب رکاب
shift_boot|گردگیر اهرم دسته دنده|گردگیر دسته دنده
seat_bolt|پیچ صندلی
wiper_arm_blade|تیغه و بازویی برف پاک کن
door_seal_clip|خار نوار دور درب
interior_light_console|کنسول قاب چراغ سقف
door_handle_clip|خار اتصال دستگیره
wiper_rubber|لاستیک تیغه برف پاک کن|لاستیک تیغه برف پاکن
ecu_cover|روکش محافظ ایسیو|جعبه محافظ ایسیو|درپوش جعبه ایسیو
universal_joint|چهار شاخه گاردان
steering_valve|شیر هیدرولیک جعبه فرمان|شیر هیدرولیک فرمان
door_lock_assembly|مجموعه کامل قفل درب
trunk_strut|جک درب صندوق
key_remote|ریموت کنترل مالتی پلکس|ریموت کنترل معمولی|ریموت کنترل
window_handle_clip|خار دستگیره شیشه
fuel_pump_seal|اورینگ بین باک با پمپ بنزین|واشر کایوچویی پمپ بنزین|واشر پمپ بنزین
cylinder_block_check_valve|سوپاپ یکطرفه بلوک سیلندر
booster_check_valve|سوپاپ یکطرفه خلا
rear_brake_backplate_assembly|طبق ترمز چرخ عقب|طبق ترمز چرخ
grille|جلو پنجره گریل|جلو پنجره
power_steering_reservoir_cap|درب منبع مخزن روغن هیدرولیک فرمان|درب منبع روغن هیدرولیک فرمان
door_harness|دسته سیم درب
bumper_harness|دسته سیم سپر
headlight_trim|زه ابرویی زیر چراغ جلو|ابرویی زیر چراغ جلو
taillight_trim|ابرویی زیر چراغ خطر عقب
bumper_guard|ضربگیر روی سپر
fan_shroud|قاب بادگیر فن
trunk_trim|قاب روکش داخلی درب صندوق عقب
roof_console_bracket|پایه نگهدارنده کنسول سقف|پایه نگهدارنده کنسول قاب سقف
trunk_hinge_stop|استپ نگهدارنده لولای درب صندوق
license_plate_light|چراغ پلاک نمره|چراغ پلاک
window_cable|کابل سیم کوتاه شیشه بالابر|کابل سیم بلند شیشه بالابر
door_ajar_switch|کلید سوییچ لادری|کلید لادری
shift_boot_knob|گردگیر و سردسته دنده
oil_module|اویل ماژول
steering_rack_plunger|بوش هلالی پلانجر
starter_brush_holder|جاذغالی با ذغال استارت|جاذغالی استارت
fuse_box|جعبه فیوز
seat_adjustment_handle|دستگیره اهرم تنظیم پشتی صندلی
washer_hose_nozzle_kit|شیلنگ و آب پاش شیشه شوی
dashboard_reinforcement|قطعه تقویتی داشبورد
brake_reservoir_grommet|لاستیک پایه منبع روغن ترمز
air_filter_housing|محفظه هواکش کامل|محفظه هواکش
seat_motor|موتور صندلی برقی
belt_tensioner|هرزگرد تسمه سفت کن دینام
dashboard_shell|پوسته داشبورد
interior_light|چراغ سقف|چراغ نقشه خوان سقف
fuel_door_release_cable|کابل سیم رها کننده درب باک|کابل سیم رهاکننده درب باک
battery_positive_cable|کابل مثبت باتری
crankshaft_seal|کاسه نمد جلو میل لنگ|کاسه نمد عقب میل لنگ|کاسه نمد میل لنگ
immobilizer_module|کنترل یونیت ایموبیلایزر
charcoal_canister|کنیستر منبع ذخیره بخارات بنزین|کنیستر
steering_rack_bushing|بوش جعبه فرمان
steering_rack_boot|گردگیر چپ جعبه فرمان|گردگیر راست جعبه فرمان|گردگیر جعبه فرمان
brake_caliper_bracket|براکت کالیپر ترمز
instrument_cluster|جلو آمپر|جلوآمپر
gearbox_sleeve_snap_ring|خار النگویی رینگ قفلی کشویی
hood_release_handle|دسته رها کننده قلاب درب موتور
rear_defroster_harness|دسته سیم رابط گرمکن شیشه عقب
parking_sensor|سنسور هشدار موانع|سنسور پارک
bumper_assembly|سپر عقب کامل|سپر جلو کامل
air_intake_hose|شیلنگ ورودی هوا به هواکش|لوله ورودی فیلتر هواکش|لوله گلویی هواکش
valve_spring|فنر سوپاپ
cargo_side_trim|قاب روکش جانبی عقب دیواره اتاق بار
cluster_trim|قاب روکش دور جلو آمپر|قاب دور جلو آمپر
mirror_sail_trim|قاب لچکی داخلی آینه
hvac_panel_trim|قاب کنترل پنل وسط داشبورد
fuel_vapor_hose|لوله بخارات بنزین
dipstick_tube|لوله گیج روغن
cng_regulator|مجموعه رگولاتور سیستم گاز
washer_reservoir|منبع آب شیشه شوی
strut_mount_plate|نعلبکی بالای توپی سرکمک
body_control_module|نود مالتی پلکس|کنترل یونیت مرکزی
stabilizer_washer|واشر میل تعادل
reverse_light|چراغ دنده عقب
crankshaft_timing_gear|چرخ دنده تایمینگ سر میل لنگ
trunk_light_switch|کلید چراغ صندوق عقب
mirror_switch|کلیدهای کنترل آینه برقی
parking_brake_boot|گردگیر اهرم ترمز دستی
heater_core_oring|اورینگ رادیاتور بخاری
cylinder_liner|بوش سیلندر
coolant_tank_cap|درب منبع انبساط آب
tow_hook_cover|درپوش قلاب بکسل
thermostat_bleed_plug|درپوش هواگیری پوسته ترموستات
speedometer_gear|دنده پینیون کیلومترشمار|دنده کیلومتر شمار|دنده کیلومترشمار
bumper_reinforcement|دیاق فلزی تقویت داخل سپر|دیاق سپر
car_radio|رادیو پخش ضبط|رادیو پخش
fuel_door_release_cable_handle|کابل سیم و دستگیره رها کننده درب باک|کابل سیم و دستگیره رهاکننده درب باک
pillar_trim|قاب روکش بالا ستون
dashboard_side_trim|قاب بغل جلو داشبورد
axle_bump_stop|ضربه گیر روی بازویی ثابت اکسل
multi_function_switch|کلید سوییچ چراغ صندوق عقب ترمز دستی و جعبه داشبورد
power_steering_reservoir|منبع مخزن روغن هیدرولیک فرمان
fog_light_trim|قاب دور چراغ مه شکن|پایه قاب چراغ مه شکن|پایه چراغ مه شکن|نگهدارنده چراغ مه شکن
ac_hose|لوله شیلنگ برگشت گاز کولر|لوله شیلنگ رفت گاز کولر|شیلنگ لوله رفت گاز کولر
engine_ecu|جعبه الکترونیکی یا ای سی یو
rocker_adjuster_screw|پیچ و مهره انگشتی میل سوپاپ
inner_cv_boot_kit|کیت لوازم گردگیر سرگیربکس
brake_reservoir_cap|درب منبع روغن پمپ ترمز|درب منبع روغن ترمز
gearbox_shaft_clip|خار شفت بزرگ گیربکس|خار شفت کوچک گیربکس|خار شفت متوسط گیربکس
door_seal_clip|خار نوار دور داخلی درب
steering_column_trim|قاب زیر و روی فرمان|قاب پایین زیر غربیلک فرمان
wiper_rubber|لاستیک تیغه برف باک کن
shift_linkage_bolt|پیچ بلند لیور دنده|پیچ دوسر رزوه لیور دنده
exhaust_fastener|پیچ دو سر رزوه اگزوز|پیچ دوسر رزوه اگزوز
exhaust_nut|مهره شش گوش واشردار 125 8 اتصال کاتالیست
clutch_fork_bolt|پیچ دو شاخه کلاچ
stabilizer_bolt|پیچ دیاق میل موج گیر
axle_bolt|پیچ سرچهار گوش اکسل
radiator_drain_plug|پیچ شیر تخلیه رادیاتور
steering_joint_bolt|پیچ چهار شاخ فرمان
trunk_release_cable|کابل سیم رهاکننده درب صندوق عقب|کابل سیم رها کننده درب صندوق عقب
hvac_actuator|عملگر موتور برقی تنظیم دریچه مسیر هوا
hvac_panel_trim|قاب زه تزیینی وسط کنترل پنل
stabilizer_bushing_kit|لاستیک چاکدار ژله ای با پک پیچ و بست
ignition_lock_set|مجموعه کامل قفل سوییچی
stabilizer_link|میل رابط میل موجگیر|میل موجگیر کوتاه تعادل
oil_pan_bolt|پیچ دور کارتل روغن
shift_lever|اهرم تعویض دنده|لیور دسته دنده
airbag_light_switch_panel|قاب و کلیدهای ایربگ و تنظیم نور
coolant_hose|شیلنگ خروجی پایین کلیپس دار آب از رادیاتور|شیلنگ ورودی بالا کلیپس دار آب به رادیاتور
brake_wheel_cylinder_kit|لوازم تعمیری سیلندر ترمز چرخ عقب
ac_pressure_switch|سوییچ فشار گاز کولر
pcv_check_valve|شیر سوپاپ یکطرفه سایکلون
power_steering_hose|شیلنگ برگشت فشار ضعیف پمپ هیدرولیک فرمان
crankshaft_seal_housing|قاب کاسه نمد عقب میل لنگ
fender_adjuster|قرقره تنظیم پایه پایینی نگهدارنده گلگیر
hood_hinge|لولا و پایه نگهدارنده درب موتور|لولای درب موتور
air_intake_hose|لوله اتصال هواکش به دریچه گاز|واسطه گلویی لوله ورودی فیلتر هواکش
brake_fluid_reservoir|منبع روغن بوستر ترمز
ac_fan_assembly|موتور و پروانه فن کندانسور کولر
carburetor_gasket|واشر زیر کف کاربراتور
coolant_outlet_gasket|واشر سه راهی آب بغل سیلندر
mirror_base_trim|پایه مثلثی بیرونی آینه
ecu_bracket|پایه نگهدارنده ایسیو
seat_belt_buckle|پریز کمربند ایمنی
trunk_release_cable_handle|کابل سیم بلند و دستگیره رهاکننده اضطراری درب صندوق عقب|کابل سیم کوتاه و دستگیره رهاکننده اضطراری درب صندوق عقب
headlight_level_switch|کلید تنظیم ارتفاع نور چراغ جلو
oil_module_repair_kit|کیت لوازم تعمیری اویل ماژول
piston_oil_jet|افشانک نازل روغن ریز پیستون
throttle_body_oring|اورینگ دریچه گاز
bumper_bracket|براکت کناری سپر|نگهدارنده دیاق سپر
hose_clamp|بست شیلنگ حلقه ای پیچی|بست شیلنگ
door_check_strap|ترمز جک بازویی وسط درب
wheel_hub_bearing_assembly|توپی و بلبرینگ دو ردیفه چرخ
glovebox|جعبه داشبورد|جعبه باکس داشبورد
headlight_trim_clip|خار زه ابرویی زیر چراغ جلو|خار ابرویی زیر چراغ جلو
bumper_clip|خار سپر کامل
wiper_linkage_clip|خار قفلی مکانیزم برف پاک کن
front_node_cover|درب جعبه محافظ نود جلو و فیوزها
seat_harness|دسته سیم سه فیش صندلی
coil_harness|دسته سیم کویل
glovebox_handle|دستگیره درب جعبه داشبورد
clutch_disc|دیسک کلاچ
ambient_temp_sensor|سنسور دمای هوای بیرون
suspension_ball_joint_side|سیبک بغل شاسی
fan_support|سینی فن رادیاتور
shift_lever_mount|صفحه نگهدارنده پایه اهرم تعویض دنده
steering_wheel|غربیلک فرمان
cigarette_lighter|فندک کامل
spring|فنرلول
brake_shoe_spring_kit|فنرهای طبق ترمز
window_mirror_switch_panel|قاب دستگیره و کلیدهای شیشه بالابر و تنظیم آینه
dashboard_center_trim|قاب دور دریچه هوا و نمایشگر وسط داشبورد
cargo_side_trim|قاب روکش جانبی جلو دیواره اتاق بار
interior_light_trim|قاب چراغ سقف
trunk_lock|قفل درب صندوق عقب|قفل درب صندوق
multimedia_display|مانیتور مالتی مدیا
brake_shoe_hardware|مجموعه اتصالات کفشک ترمز
outer_handle_bracket|نگهدارنده دستگیره بیرونی
main_bearing_half|نیم یاتاقان ثابت
intake_manifold_oring|واشر اورینگ منیفولد هوا
thermostat_gasket|واشر درب ترموستات|واشر اورینگ درب ترموستات
fan_blade|پروانه 5 پره رادیاتور
mudflap_fastener|پیچ با خار گلپخش کن
turn_signal_light|چراغ راهنما جلو
cv_axle_seal|کاسه نمد پلوس
outer_handle_cap|کلاهک دستگیره خارجی درب
trunk_release_switch|کلید صندوق پران
interior_light_switch|کلید چراغ نقشه خوان سقف
cruise_switch|کلیدهای کروز کنترل
central_lock_module|کنترل یونیت قفل مرکزی
stabilizer_kit|کیت لوازم موجگیر
radiator_water|آب رادیاتور
emblem|آرم لوگو
wheel_center_emblem|آرم وسط رینگ
keyless_antenna|آنتن درب صندوق عقب کی لس
ac_evaporator|اواپراتور رادیاتور کولر|مجموعه اواپراتور|اواپراتور
body_control_bracket|براکت نگهدارنده سیستم کنترل مرکزی
window_regulator_clip|بست شیشه بالابر
pillar_trim_clip|بست فشاری 3 7 قاب ستون جلو
single_hole_clamp|بست یک خانه
power_steering_ram_bushing|بوش جک کمک هیدرولیک جعبه فرمان
radiator_mount_bushing|بوش ضربگیر پایه رادیاتور و کندانسور
axle_arm_bushing|بوش کایوچویی داخل بازویی
battery_terminal|ترمینال کابل مثبت باتری
immobilizer_transponder|تگ ایموبیلایزر
ashtray|جا سیگاری
usb_console|جا موبایلی و پورت usb aux
body_control_module|جعبه کنترل یونیت جلو
sill_trim_clip|خار بزرگ نگهدارنده قاب رکاب|خار کوچک نگهدارنده قاب رکاب|خار قاب پا رکابی
trunk_switch_clip|خار دو شاخه سوییچ صندوق عقب
metal_clip|خار سوسکی فلزی
carpet_clip|خار موکت
fan_blade_clip|خار نگهدارنده پروانه فن
coolant_tank_cap|درب منبع انبساط
gearbox_cover|درپوش عقب گیربکس|قاب درپوش گیربکس
brake_wear_harness|دسته سیم اخطار لنت
seat_height_handle|دستگیره اهرم تنظیم ارتفاع تشک صندلی
cargo_door_handle|دستگیره درب بازکن اتاق بار
fuel_door_handle|دستگیره رهاکننده درب باک
camshaft_timing_gear|دنده تایمینگ سر میل سوپاپ
rear_camera|دوربین دنده عقب
door_lock_button|دکمه شاسی روی اهرم قفل کن درب|شاسی دکمه قفل کن درب
engine_oil|روغن موتور
harness_cover|روکش محافظ دسته سیم موتور
oil_pump_chain|زنجیر اویل پمپ
fender_trim|زه پلاستیکی توخالی روی گلگیر
oil_separator|سایکلون بخارات روغن
cabin_temp_sensor|سنسور دمای هوا داخل اتاق
cng_coolant_tee|سه راهی آب گرم رگولاتور
fan_connector|سوکت موتور فن
ignition_switch|سوییچ کلید استارت و فرمان
bumper_cover|سپر عقب ph2
bumper_grille|شبکه توری سپر
cng_fill_valve|شیر یکطرفه سوختگیری
pcv_hose|شیلنگ هوا از شیر یکطرفه به سایکلون
cng_hose|شیلنگ گاز سیلندر
battery_shield|صفحه محافظ باتری
steering_column_bracket|صفخه نگهدارنده فرمان|صفحه نگهدارنده فرمان
exhaust_heat_shield|عایق حرارتی منیفولد دود
dashboard_display|صفحه نمایشگر ساعت
grille_trim|قاب بالایی جلو پنجره|قاب بالایی شبکه جلو پنجره
timing_belt_cover|قاب بالایی پشت تسمه تایمینگ
shift_lever_trim|قاب دور دسته دنده|قاب کلاف گردگیر دسته دنده
door_lock_button_trim|قاب دور شاسی قفل کن
cargo_door_trim|قاب روکش درب اتاق بار
coil_cover|قاب روی کویل
rear_camera_trim|قاب محافظ دور دوربین دنده عقب
heater_core_cover|قاب محافظ رادیاتور بخاری
trunk_sensor_bracket|قاب نگهدارنده سنسور درب صندوق عقب
wheel_cover|قالپاق چرخ
fan_mount_bushing|لاستیک محل عبور پیچ نصب موتور فن رادیاتور
exhaust_hanger|لاستیک منجید منبع میانی اگزوز
trunk_hinge|لولای درب صندوق عقب
door_hinge|لولای پایین درب|لولای درب جانبی
oil_vapor_hose|لوله برگشت بخارات روغن
washer_reservoir_neck|لوله گلویی و درب منبع آب شیشه شوی
fuel_vapor_separator|مجموعه جدا کننده باک
engine_mount_nut|مهره قفسه ای دسته موتور
wheel_nut|مهره چرخ
camshaft_cap_nut|مهره کپی میل سوپاپ
heater_blower_motor|موتور بخارى
headlight_level_motor|موتور تنظیم ارتفاع نور چراغ جلو
door_seal|نوار لاستیکی دور دربهای عقب
grille_bracket|نگهدارنده تقویتی پشت جلو پنجره
fuse_box_bracket|نگهدارنده جعبه فیوز
oil_strainer_gasket|واشر صافی اویل پمپ
oil_pan_gasket|واشر فلزی کامپوزیتی کارتل روغن|واشر هلالی کارتل
exhaust_gasket|واشر مربعی منیفولد دود به کاتالیزور
spark_wire|وایرشمع
dashboard_display_bracket|پایه ساپورت صفحه نمایش وسط داشبورد
fuel_door_bracket|پایه نگهدارنده درب باک
rear_camera_bracket|پایه نگهدارنده دوربین دنده عقب
injector_connector_bracket|پایه نگهدارنده سوکت دسته سیم انژکتور
accelerator_pedal_bracket|پایه نگهدارنده پدال گاز
air_compressor|پمپ باد اکسور
window_switch_panel|پنل کلید شیشه بالابر
steering_rack_housing|پوسته ماشین کاری جعبه فرمان
cylinder_head_plug|پولک بغل و عقب سرسیلندر
head_gasket_kit|پک کامل واشر سرسیلندر|پک کامل واشر سرسیلندربا
main_bearing_cap_bolt|پیچ اتصال کپه یاتاقان ثابت
door_hinge_bolt|پیچ آلن محور لولای دربهای جانبی
brake_caliper_bolt|پیچ بلند کالیپر|پیچ کوتاه کالیپر
clutch_kit_bolt|پیچ دیسک و صفحه
spare_wheel_bolt|پیچ زاپاس بند
hex_bolt|پیچ سر شش گوش
crankshaft_pulley_bolt|پیچ سرشش گوش واشردار اتصال پولی میل لنگ
camshaft_bolt|پیچ میل بادامک
third_brake_light|چراغ ترمز سوم
battery_negative_cable|کابل منفی باتری
valve_stem_seal|کاسه نمد لاستیک گیت ساق سوپاپ
heater_air_duct|کانال ورودی هوا به بخاری
central_lock_switch|کلید قفل مرکزی
rear_defroster_switch|کلید گرمکن شیشه عقب
steering_wheel_phone_switch|کلیدهای کنترل تماس روی غربیلک فرمان
steering_wheel_switch_set|کلیدهای کنترلی فرمان
ac_compressor|کمپرسور کولر|کمپرسور کولر138|کمپرسورکولر|کمپرسولر کولر
window_control_module|کنترل یونیت شیشه بالابر
rear_camera_blank|کورکن دوربین عقب
inner_cv_boot|گردگیر سرگیربکس مشعلی|گردگیر مشعلی پلوس
starter_gearbox|گیربکس استارت
brake_master_cylinder_kit|کیت لوازم تعمیری پمپ ترمز
brake_reservoir_cap|درب منبع روغن بوستر ترمز
control_arm_bolt|پیچ و مهره بلند طبق|پیچ و مهره طبق
dashboard_trim|قاب زه تزیینی طرح چوب آوا جلو داشبورد
ac_hose|شیلنگ لوله رفت و برگشت از اواپراتور به کندانسور|شیلنگ لوله رفت و برگشت با سوییچ فشار گاز کولر|شیلنگ لوله رفت و برگشت با کلید سه کاره فشار گاز کولر|شیلنگ لوله رفت و برگشت سمت اواپراتور|شیلنگ لوله رفت و برگشت مافلردار
hvac_panel_trim|قاب زه تزیینی چپ راننده کنترل پنل|قاب زه تزیینی راست کنترل پنل|قاب زه تزیینی طرح چوب چپ راننده کنترل پنل|قاب زه تزیینی طرح چوب راست کنترل پنل|قاب زه تزیینی طرح چوب وسط کنترل پنل
hvac_actuator|عملگر موتور برقی تنظیم دمای هوا بخاری و کولر|عملگر موتور برقی تنظیم هوای ورودی
hood_release_cable_handle|کابل سیم و دستگیره رهاکننده درب موتور|کابل سیم و دستگیره رها کننده درب موتور
window_mirror_switch_panel|قاب دستگیره و کلیدهای شیشه بالابر جلو و آینه برقی
'''

def extend(types):
    for line in DATA.strip().splitlines():
        kind,*aliases=line.strip().split('|')
        types.setdefault(kind,[]).extend(aliases)
