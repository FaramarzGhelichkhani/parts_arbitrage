import tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from digikala_crawler import init,dump
from dk_search_pilot import Audit,search
from test_v7 import FakeClient,prod
import catalog_state as cs
import v8_pipeline as v

class PermanentCatalogIntegration(unittest.TestCase):
    def test_rematch_and_extend(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);db=init(root/'catalog.sqlite')
            try:
                v.setup(db)
                old='v8.6-component-attribute-evidence-top5'
                n=dict(title='شمع NGK کد 6962 چهار عددی دنا',brand='NGK',filter_brand='NGK',title_code='6962',title_piece_count=4,listed_price_toman=1000)
                p=prod(1,n['title']);a=Audit(db);c=FakeClient(a,[p],products={1:p})
                with db:
                    db.execute("INSERT INTO config VALUES('v8_policy',?)",(old,))
                    db.executemany('INSERT INTO source VALUES(?,?)',[('keep',dump(n)),('retry',dump(n))])
                for url in ('keep','retry'):
                    search(db,c,a,url,'title',{'q':n['title'],'page':1})
                with db:
                    db.executemany('INSERT INTO v8_results VALUES(?,?,?,?,?)',[('keep','MATCHED','1','preserved','old'),('retry','REVIEW',None,'old review','old')])
                    db.executemany('INSERT INTO pilot_done VALUES(?,?)',[('keep','old'),('retry','old')])
                    db.execute('INSERT INTO details VALUES(?,?,?)',('1',dump(p),'old'))
                before=tuple(db.execute("SELECT * FROM v8_results WHERE url='keep'").fetchone())
                self.assertEqual(cs.prepare(db,old,v.POLICY,'unmatched'),1)
                with patch.object(v,'read_source',return_value=iter([('keep',n),('retry',n),('fresh',n)])):
                    v.seed(db,root/'source.sqlite',3,[],extend=True)
                v.run(db,c,a,fill_missing_details=True)
                self.assertEqual(len(c.searches),3)
                self.assertEqual(c.details,[])
                self.assertEqual(tuple(db.execute("SELECT * FROM v8_results WHERE url='keep'").fetchone()),before)
                self.assertEqual(cs.policy_for(db,'keep'),old)
                self.assertEqual(cs.policy_for(db,'retry'),v.POLICY)
                self.assertEqual(cs.policy_for(db,'fresh'),v.POLICY)
                self.assertEqual(db.execute('SELECT count(*) FROM v8_results').fetchone()[0],3)
                self.assertEqual(cs.prepare(db,v.POLICY,v.POLICY,'unmatched'),0)
                v.run(db,c,a,fill_missing_details=True)
                self.assertEqual(len(c.searches),3)
                v.export(db,root/'catalog.xlsx')
                with zipfile.ZipFile(root/'catalog.xlsx') as z:self.assertIsNone(z.testzip())
            finally:db.close()
