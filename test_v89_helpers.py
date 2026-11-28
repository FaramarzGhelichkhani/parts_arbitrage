import sqlite3,unittest
from v89_evidence import *
from v89_scope import recent_scope

class EvidenceTests(unittest.TestCase):
    def test_engines(self):
        self.assertEqual(engine_codes('TU5P و XU7P و TU3A و TU5 پلاس'),{'tu5p','xu7p','tu3'})
        self.assertEqual(engine_codes('TU5 و XU7'),{'tu5','xu7'})
        self.assertTrue(is_engine_code('TU5P'))
    def test_trim_inference(self):
        a={};b={};align_engine(a,b,engine_evidence('منیفولد دود TU5 رانا',{}),engine_evidence('منیفولد دود پژو ۲۰۶ تیپ ۵',{}))
        self.assertEqual(a,b);self.assertEqual(a['engine'],{'tu5'})
        self.assertEqual(engine_evidence('پژو ۲۰۶ تیپ ۲',{})[1],{'tu3'})
        a={};b={};align_engine(a,b,engine_evidence('چراغ 206 تیپ 2',{}),engine_evidence('چراغ 206 تیپ 5',{}));self.assertEqual((a,b),({},{}))
    def test_temperature(self):
        self.assertEqual(additional_features('ترموستات 71 درجه پراید',{},'thermostat'),{'thermostat_temperature':{'71'}})
        self.assertEqual(additional_features('ترموستات عظام',{'دما':['82 درجه سانتی‌گراد']},'thermostat'),{'thermostat_temperature':{'82'}})
    def test_material(self):
        self.assertEqual(additional_features('درب رادیاتور پلیمری',{},'radiator_cap'),{'cap_material':{'polymer'}})
        self.assertEqual(additional_features('درب رادیاتور مدل فلزی',{},'radiator_cap'),{'cap_material':{'metal'}})
    def test_coil(self):
        self.assertEqual(additional_features('کویل دوبل 1 و 4 کانکتور مشکی',{},'coil'),{'coil_channel':{'1-4'},'coil_connector_color':{'black'}})
        self.assertEqual(additional_features('کوئل 2و3 خودرو',{},'coil'),{'coil_channel':{'2-3'}})
        self.assertEqual(additional_features('کویل دوبل کامل موتور تیبا',{},'coil'),{'coil_channel':{'complete'}})
        self.assertNotIn('coil_channel',additional_features('کویل دوبل پژو 206 تیپ 2 و 3',{},'coil'))
    def test_wiper(self):
        self.assertEqual(additional_features('تیغه برف پاک کن',{'ویژگی‌های تیغه برف پاک‌کن':['مناسب برای شیشه جلو ']},'wiper'),{'position':{'جلو'}})
    def test_code_hint(self):
        self.assertEqual(short_isaco_codes('ایساکو','same',['1160101399'],['11601013']),['1160101399/11601013'])
        self.assertEqual(short_isaco_codes('عظام','same',['1160101399'],['11601013']),[])
        self.assertEqual(short_isaco_codes('ایساکو','different',['1160101399'],['11601013']),[])
    def test_no_repair_grade_gate(self):
        self.assertEqual(additional_features('واشر سرسیلندر تعمیر اول',{},'head_gasket'),{})

class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.executescript('CREATE TABLE config(k PRIMARY KEY,v);CREATE TABLE source(url PRIMARY KEY);CREATE TABLE v8_results(url PRIMARY KEY);CREATE TABLE v88_rematch_queue(url PRIMARY KEY);CREATE TABLE pilot_searches(url,method);')
        self.db.executemany('INSERT INTO source VALUES(?)',[(str(i),) for i in range(1,5)])
        self.db.execute('INSERT INTO v8_results SELECT url FROM source');self.db.execute("INSERT INTO pilot_searches SELECT url,'title' FROM source");self.db.commit()
    def tearDown(self):self.db.close()
    def test_recent_and_resume(self):
        with self.db:self.assertEqual(recent_scope(self.db,'v89',2),{'3','4'})
        with self.db:self.db.execute("DELETE FROM v8_results WHERE url='4'");self.db.execute("INSERT INTO v88_rematch_queue VALUES('4')")
        with self.db:self.assertEqual(recent_scope(self.db,'v89',2),{'3','4'})
    def test_reject_outside_pending(self):
        self.db.execute("DELETE FROM v8_results WHERE url='1'")
        with self.assertRaises(ValueError):recent_scope(self.db,'v89',2)
    def test_missing_search(self):
        self.db.execute("DELETE FROM pilot_searches WHERE url='4'")
        with self.assertRaises(ValueError):recent_scope(self.db,'v89',2)
    def test_frozen_after_append(self):
        with self.db:self.assertEqual(recent_scope(self.db,'v89',2),{'3','4'})
        with self.db:self.db.execute("INSERT INTO source VALUES('5')");self.db.execute("INSERT INTO v8_results VALUES('5')")
        self.assertEqual(recent_scope(self.db,'v89',2),{'3','4'})
        with self.assertRaises(ValueError):recent_scope(self.db,'v89',3)
