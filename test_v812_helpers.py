import sqlite3,json,unittest
from v812_evidence import features,ambiguous,new_blockers
from v812_resume import prepare_resume,repair_candidates

class Evidence(unittest.TestCase):
    def test_bulb(self):
        self.assertEqual(features('لامپ H3 امکو',{},'bulb'),{'bulb_base':{'H3'}})
        self.assertEqual(features('لامپ خودرو',{'نوع پایه':'H7'},'bulb'),{'bulb_base':{'H7'}})
        self.assertEqual(features('لامپ H11',{'نوع پایه':'H7'},'bulb')['bulb_base'],{'H7','H11'})
        self.assertIn('bulb_base_ambiguous',ambiguous(features('لامپ H11',{'نوع پایه':'H7'},'bulb'),{}))
        self.assertEqual(features('چراغ جلو H7',{},'headlight'),{})
    def test_fuel(self):
        self.assertEqual(features('منیفولد هوا دوگانه‌سوز',{},'intake_manifold')['fuel_type'],{'dual_or_cng'})
        self.assertEqual(features('منیفولد هوا',{'نوع سوخت':'بنزینی'},'intake_manifold')['fuel_type'],{'petrol'})
        self.assertEqual(features('پمپ بنزین پژو 405',{},'fuel_pump'),{})
    def test_variant(self):
        self.assertEqual(features('غلتک هرزگرد نوع B موتور EF7P',{},'belt_idler')['part_variant_ab'],{'B'})
        self.assertEqual(features('غلتک هرزگرد',{'نوع غلتک':'A'},'belt_idler')['part_variant_ab'],{'A'})
    def test_inches(self):
        self.assertEqual(features('پمپ ترمز ۹ اینچی',{},'brake_master_cylinder')['brake_size_inches'],{'9'})
        self.assertEqual(features('پمپ ترمز',{'سایز':'10 inch'},'brake_master_cylinder')['brake_size_inches'],{'10'})
        self.assertEqual(features('پمپ ترمز 405',{'ابعاد بسته بندی':'9 inch'},'brake_master_cylinder'),{})
        self.assertEqual(features('پمپ ترمز',{'قطر پمپ ترمز':'2.54 cm'},'brake_master_cylinder')['brake_diameter_mm'],{'25.4'})
    def test_flags(self):
        self.assertTrue(new_blockers({'conflicts':['bulb_base']}))
        self.assertTrue(new_blockers({'conflicts':['engine'],'nob_features':{'engine':['ef7p']}}))
        self.assertFalse(new_blockers({'conflicts':['engine'],'nob_features':{'engine':['tu5']}}))

class Resume(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.executescript('''
        CREATE TABLE source(url TEXT PRIMARY KEY,body TEXT);
        CREATE TABLE config(k TEXT PRIMARY KEY,v TEXT);
        CREATE TABLE v8_results(url TEXT PRIMARY KEY,status TEXT,pid TEXT,reason TEXT,at TEXT);
        CREATE TABLE v88_result_policy(url TEXT PRIMARY KEY,policy TEXT);
        CREATE TABLE v88_rematch_queue(url TEXT PRIMARY KEY);
        CREATE TABLE v88_history(url TEXT,policy TEXT,archived_at TEXT,result TEXT,decisions TEXT,alternatives TEXT,PRIMARY KEY(url,policy));
        CREATE TABLE v8_decisions(url TEXT,pid TEXT,stage TEXT,result TEXT,at TEXT);
        CREATE TABLE v81_alternatives(url TEXT,pid TEXT,kind TEXT,result TEXT,at TEXT);
        CREATE TABLE pilot_done(url TEXT PRIMARY KEY,at TEXT);
        CREATE TABLE search_done(url TEXT PRIMARY KEY,truncated INT,body TEXT);
        CREATE TABLE pilot_searches(url TEXT,method TEXT);
        CREATE TABLE details(pid TEXT PRIMARY KEY,body TEXT,at TEXT);
        ''')
        with self.db:
            self.db.executemany('INSERT INTO source VALUES(?,?)',[(u,'{}') for u in ('pending','keep','repair')]);self.db.executemany('INSERT INTO pilot_searches VALUES(?,?)',[(u,'title') for u in ('pending','keep','repair')]);self.db.executemany('INSERT INTO v8_results VALUES(?,?,?,?,?)',[(u,'MATCHED',u,'old','old') for u in ('keep','repair')]);self.db.executemany('INSERT INTO v88_result_policy VALUES(?,?)',[(u,'old') for u in ('keep','repair')]);self.db.execute("INSERT INTO v88_rematch_queue VALUES('pending')");self.db.execute("INSERT INTO v8_decisions VALUES('pending','1','summary','{}','old')");self.db.execute("INSERT INTO details VALUES('repair','{}','old')")
    def tearDown(self):self.db.close()
    def test_pending_only(self):
        self.assertEqual(prepare_resume(self.db,'old','new'),(1,0));self.assertEqual(self.db.execute('SELECT count(*) FROM v8_results').fetchone()[0],2);self.assertEqual(self.db.execute('SELECT count(*) FROM v8_decisions').fetchone()[0],0);self.assertEqual(self.db.execute('SELECT count(*) FROM pilot_searches').fetchone()[0],3)
    def test_resume_keeps_partial(self):
        prepare_resume(self.db,'old','new')
        with self.db:self.db.execute("INSERT INTO v8_decisions VALUES('pending','1','summary','{}','new')")
        self.assertEqual(prepare_resume(self.db,'new','new'),(1,0));self.assertEqual(self.db.execute('SELECT count(*) FROM v8_decisions').fetchone()[0],1)
    def test_selective_repair(self):
        urls=repair_candidates(self.db,'new',lambda *a:{'label':'REJECTED','conflicts':['bulb_base']});self.assertEqual(urls,['repair'])
        self.assertEqual(prepare_resume(self.db,'old','new',urls),(1,1));self.assertEqual(self.db.execute('SELECT url FROM v8_results').fetchall(),[('keep',)]);self.assertEqual(self.db.execute('SELECT count(*) FROM v88_rematch_queue').fetchone()[0],2)
        with self.db:
            self.db.execute("INSERT INTO v8_results VALUES('repair','REVIEW',NULL,'new','new')");self.db.execute("INSERT INTO v88_result_policy VALUES('repair','new')");self.db.execute("DELETE FROM v88_rematch_queue WHERE url='repair'")
        self.assertEqual(prepare_resume(self.db,'new','new',urls),(1,0));self.assertEqual(self.db.execute('SELECT count(*) FROM v8_results').fetchone()[0],2)
    def test_missing_search_rolls_back(self):
        with self.db:self.db.execute("DELETE FROM pilot_searches WHERE url='pending'")
        with self.assertRaises(ValueError):prepare_resume(self.db,'old','new',['repair'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM v8_results').fetchone()[0],2);self.assertEqual(self.db.execute('SELECT count(*) FROM v8_decisions').fetchone()[0],1)
if __name__=='__main__':unittest.main()
