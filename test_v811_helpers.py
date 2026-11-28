import unittest,sqlite3,json
from v811_evidence import belt_features,missing_feature,strong_shared_code,reconcile_fitment
from v811_scope import affected_scope

class EvidenceTests(unittest.TestCase):
    def test_teeth(self):
        self.assertEqual(belt_features('تسمه تایم ۱۲۷ دندانه دنا',{},'timing_belt')['belt_teeth'],{'127'})
        self.assertEqual(belt_features('تسمه تایم دنا مدل 127',{'تعداد دندانه':'۱۱۴ عدد'},'timing_belt')['belt_teeth'],{'114'})
        self.assertNotIn('belt_teeth',belt_features('تسمه تایم پژو 206 مدل 127',{},'timing_belt'))
        self.assertEqual(belt_features('غلتک 127 دندانه',{},'idler'),{})
    def test_width(self):
        self.assertEqual(belt_features('تسمه تایم عرض ۲۵ میلی متر',{},'timing_belt')['belt_width_mm'],{'25.0'})
        self.assertEqual(belt_features('تسمه تایم',{'عرض تسمه':'25 mm'},'timing_belt')['belt_width_mm'],{'25.0'})
    def test_engine_overlap(self):
        a={'engine':{'xu7','xu7p'}};b={'engine':{'xu7p'}}
        self.assertFalse(missing_feature('engine',a,b,set()))
        self.assertTrue(missing_feature('engine',a,{},set()))
        self.assertTrue(missing_feature('engine',a,{'engine':{'tu5'}},set()))
        self.assertTrue(missing_feature('side',{'side':{'چپ','راست'}},{'side':{'چپ'}},set()))
    def test_full_mpn(self):
        self.assertTrue(strong_shared_code('same','same',['1160700499'],['1160700499'],['1160700499']))
        self.assertFalse(strong_shared_code('same','same',['104'],['104'],['104']))
        self.assertFalse(strong_shared_code('different','same',['1160700499'],['1160700499'],['1160700499']))
        self.assertFalse(strong_shared_code('same','unknown',['1160700499'],['11607004'],['11607004']))
    def test_inference_override(self):
        c,m,v,n=reconcile_fitment(['engine'],['engine'],'disjoint',({'tu5p'},set()),(set(),{'tu5'}),True)
        self.assertEqual((c,m,v),([],[],'unknown'));self.assertEqual(len(n),2)
    def test_explicit_conflict_stays(self):
        c,m,v,n=reconcile_fitment(['engine','belt_teeth'],['engine'],'incompatible',({'tu5p'},set()),({'tu5'},set()),True)
        self.assertEqual(c,['engine','belt_teeth']);self.assertEqual(v,'incompatible')
    def test_no_override_without_code(self):
        self.assertEqual(reconcile_fitment(['engine'],[],'disjoint',({'tu5p'},set()),(set(),{'tu5'}),False)[0],['engine'])

class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.executescript('''CREATE TABLE config(k TEXT PRIMARY KEY,v TEXT);CREATE TABLE source(url TEXT PRIMARY KEY,body TEXT);CREATE TABLE v8_results(url TEXT PRIMARY KEY,status TEXT);CREATE TABLE v88_result_policy(url TEXT PRIMARY KEY,policy TEXT);CREATE TABLE v8_decisions(url TEXT,pid TEXT,stage TEXT,result TEXT);CREATE TABLE details(pid TEXT PRIMARY KEY);CREATE TABLE pilot_searches(url TEXT,method TEXT);''')
    def add(self,url,title,old='v8.10-old',state='MATCHED',d=None,brand='foo'):
        self.db.execute('INSERT INTO source VALUES(?,?)',(url,json.dumps(dict(title=title,brand=brand))))
        self.db.execute('INSERT INTO v8_results VALUES(?,?)',(url,state));self.db.execute('INSERT INTO v88_result_policy VALUES(?,?)',(url,old));self.db.execute("INSERT INTO pilot_searches VALUES(?,'title')",(url,))
        if d:self.db.execute('INSERT INTO v8_decisions VALUES(?,?,?,?)',(url,url,'summary',json.dumps(d)))
    def test_scope_and_resume(self):
        self.add('belt','تسمه تایم 127 دندانه');self.add('engine','استکان تایپیت XU7P');self.add('unchanged','چراغ جلو');self.add('legacy','ترموستات',old='v8.8-old',d={'nob_type':'thermostat'});self.add('missing','یاتاقان',state='REVIEW',d={'brand':'same','part_type':'same','vehicle':'compatible','conflicts':[]});self.add('already','تسمه تایم',old='new')
        expected={'belt','engine','legacy','missing'}
        self.assertEqual(affected_scope(self.db,'new'),expected)
        self.db.execute('INSERT INTO source VALUES(?,?)',('fresh','{}'))
        self.assertEqual(affected_scope(self.db,'new'),expected)
    def test_no_unrelated_pending(self):
        self.db.execute('INSERT INTO source VALUES(?,?)',('pending','{}'))
        with self.assertRaises(ValueError):affected_scope(self.db,'new')
    def tearDown(self):self.db.close()
