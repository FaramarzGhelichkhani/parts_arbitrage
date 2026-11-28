import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from digikala_crawler import init,dump
from dk_search_pilot import Audit,search
from test_v7 import FakeClient,prod
from product_matcher import distinctive,evaluate
import catalog_state as cs
import v8_pipeline as v

class V811Integration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.db=init(self.root/'test.sqlite');v.setup(self.db)
    def tearDown(self):
        self.db.close();self.tmp.cleanup()
    def test_teeth_conflict(self):
        n=dict(title='تسمه تایم 127 دندانه دنا برند IREMCO',brand='IREMCO')
        p=prod(1,'تسمه تایم امکو 114 دندانه مناسب دنا','امکو')
        p['specifications']={'تعداد دندانه':'114'}
        self.assertIn('belt_teeth',evaluate(self.db,n,p)['conflicts'])
    def test_partial_engine_fitment(self):
        n=dict(title='استکان تایپیت XU7 XU7P پژو 405 برند عظام',brand='عظام')
        p=prod(1,'استکان تایپیت عظام مناسب موتور XU7P','عظام')
        self.assertNotIn('engine',distinctive(n,p,{})[1])
    def test_affected_upgrade_and_extend(self):
        old='v8.10-brand-and-structured-evidence-top5'
        n=dict(title='تسمه تایم 127 دندانه دنا برند IREMCO',brand='IREMCO',listed_price_toman=1000)
        q=dict(title='چراغ جلو خودرو برند کروز',brand='کروز')
        p=prod(1,'تسمه تایم امکو 114 دندانه دنا','امکو')
        a=Audit(self.db);c=FakeClient(a,[p],products={1:p})
        with self.db:
            self.db.execute("INSERT INTO config VALUES('v8_policy',?)",(old,))
            self.db.executemany('INSERT INTO source VALUES(?,?)',[('affected',dump(n)),('keep',dump(q))])
        for url,item in [('affected',n),('keep',q)]:
            search(self.db,c,a,url,'title',{'q':item['title'],'page':1})
        with self.db:
            self.db.executemany('INSERT INTO v8_results VALUES(?,?,?,?,?)',[('affected','MATCHED','1','old','old'),('keep','MATCHED','1','old','old')])
            self.db.executemany('INSERT INTO pilot_done VALUES(?,?)',[('affected','old'),('keep','old')])
            self.db.execute('INSERT INTO details VALUES(?,?,?)',('1',dump(p),'old'))
        self.assertEqual(cs.prepare(self.db,old,v.POLICY,'all',affected=True),1)
        with patch.object(v,'read_source',return_value=iter([('affected',n),('keep',q),('fresh',n)])):
            v.seed(self.db,self.root/'source.sqlite',3,[],extend=True)
        v.run(self.db,c,a,fill_missing_details=True)
        self.assertEqual(len(c.searches),3)
        self.assertEqual(c.details,[])
        self.assertEqual(cs.policy_for(self.db,'keep'),old)
        self.assertNotEqual(self.db.execute("SELECT status FROM v8_results WHERE url='affected'").fetchone()[0],'MATCHED')
        self.assertEqual(cs.prepare(self.db,v.POLICY,v.POLICY,'all',affected=True),0)
        self.assertEqual(self.db.execute('SELECT count(*) FROM v8_results').fetchone()[0],3)
