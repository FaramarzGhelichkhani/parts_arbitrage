import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from digikala_crawler import init,dump
from dk_search_pilot import Audit
from test_v7 import FakeClient,prod
import v8_pipeline as v

class ExtendTests(unittest.TestCase):
    def test_completed_replay_products_are_not_reprocessed(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);db=init(root/'existing.sqlite')
            try:
                v.setup(db)
                n=dict(title='شمع NGK کد 6962 چهار عددی دنا',brand='NGK',filter_brand='NGK',title_code='6962',title_piece_count=4,listed_price_toman=1000)
                with db:
                    db.execute('INSERT INTO source VALUES(?,?)',('old',dump(n)))
                    db.execute('INSERT INTO v82_replay_sources VALUES(?)',('old',))
                    db.execute('INSERT INTO v8_results VALUES(?,?,?,?,?)',('old','MATCHED','9','preserved','2026-11-26'))
                before=tuple(db.execute("SELECT * FROM v8_results WHERE url='old'").fetchone())
                fresh=[('old',n),('new',dict(n,sku='new'))]
                with patch.object(v,'read_source',return_value=iter(fresh)):
                    v.seed(db,root/'source.sqlite',2,[],extend=True)
                a=Audit(db);c=FakeClient(a,[prod(1,n['title'])],products={1:prod(1,n['title'])})
                v.run(db,c,a)
                self.assertEqual(len(c.searches),1)
                self.assertEqual(tuple(db.execute("SELECT * FROM v8_results WHERE url='old'").fetchone()),before)
                self.assertEqual(db.execute('SELECT count(*) FROM v8_results').fetchone()[0],2)
                with patch.object(v,'read_source',return_value=iter(fresh)):
                    v.seed(db,root/'source.sqlite',2,[],extend=True)
                v.run(db,c,a)
                self.assertEqual(len(c.searches),1)
                with patch.object(v,'read_source',return_value=iter(fresh+[('third',n)])):
                    v.seed(db,root/'source.sqlite',3,[],extend=True)
                self.assertEqual(db.execute('SELECT count(*) FROM source').fetchone()[0],3)
                self.assertEqual(db.execute('SELECT count(*) FROM v8_results').fetchone()[0],2)
            finally:db.close()
