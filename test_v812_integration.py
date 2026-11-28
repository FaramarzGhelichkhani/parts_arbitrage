import unittest,tempfile
from pathlib import Path
from digikala_crawler import init,dump
from dk_search_pilot import Audit,search
from test_v7 import FakeClient,prod
from product_matcher import evaluate,distinctive
from v89_evidence import engine_codes,is_engine_code
from v812_resume import prepare_resume
import v8_pipeline as v

class V812Integration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=init(Path(self.tmp.name)/'test.sqlite');v.setup(self.db)
    def tearDown(self):
        self.db.close();self.tmp.cleanup()
    def test_explicit_conflicts(self):
        for left,right,key in [('لامپ H3 امکو','لامپ H7 امکو','bulb_base'),('منیفولد هوا دوگانه سوز','منیفولد هوا بنزینی','fuel_type'),('غلتک هرزگرد نوع B','غلتک هرزگرد نوع A','part_variant_ab'),('پمپ ترمز 9 اینچی','پمپ ترمز 10 اینچی','brake_size_inches')]:
            with self.subTest(key=key):
                n=dict(title=left,brand='امکو');p=prod(1,right,'امکو')
                self.assertIn(key,evaluate(self.db,n,p)['conflicts'])
    def test_engine(self):
        self.assertEqual(engine_codes('EF7P EF7TC M15TC'),{'ef7p','ef7tc','m15tc'})
        self.assertTrue(is_engine_code('EF7P'))
        self.assertIn('engine',distinctive(dict(title='غلتک هرزگرد EF7P'),dict(title_fa='غلتک هرزگرد EF7'),{})[0])
    def test_resume_only_no_new_search(self):
        n=dict(title='لامپ H3 امکو',brand='امکو');p=prod(1,'لامپ H7 امکو','امکو')
        a=Audit(self.db);c=FakeClient(a,[p],products={1:p})
        with self.db:
            self.db.execute("INSERT INTO config VALUES('v8_policy','old')")
            self.db.executemany('INSERT INTO source VALUES(?,?)',[(u,dump(n)) for u in ('pending','keep')])
            self.db.execute("INSERT INTO v8_results VALUES('keep','MATCHED','1','old','old')")
            self.db.execute("INSERT INTO pilot_done VALUES('keep','old')")
            self.db.execute("INSERT INTO v88_result_policy VALUES('keep','old')")
        for u in ('pending','keep'):search(self.db,c,a,u,'title',{'q':n['title'],'page':1})
        with self.db:self.db.execute('INSERT INTO details VALUES(?,?,?)',('1',dump(p),'old'))
        self.assertEqual(prepare_resume(self.db,'old',v.POLICY),(1,0))
        v.run(self.db,None,a,offline=True,only_rematch=True)
        self.assertEqual(len(c.searches),2);self.assertEqual(c.details,[])
        self.assertEqual(self.db.execute("SELECT status FROM v8_results WHERE url='keep'").fetchone()[0],'MATCHED')
        self.assertNotEqual(self.db.execute("SELECT status FROM v8_results WHERE url='pending'").fetchone()[0],'MATCHED')
        self.assertEqual(prepare_resume(self.db,v.POLICY,v.POLICY),(0,0))
