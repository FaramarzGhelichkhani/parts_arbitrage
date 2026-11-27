import json,tempfile,unittest,sqlite3,zipfile
from pathlib import Path
from unittest.mock import patch
from digikala_crawler import init,dump
from test_v7 import FakeClient,prod
from dk_search_pilot import Audit
import v8_pipeline as v
from product_matcher import evaluate

class V8(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.db=init(self.root/'d.sqlite');v.setup(self.db);self.audit=Audit(self.db)
        self.n={'title':'شمع NGK کد 6962 چهار عددی دنا','brand':'NGK','filter_brand':'NGK','title_piece_count':4,'title_code':'6962','vehicle_model':'دنا','sku':'123','listed_price_toman':100000,'price_basis':'unknown'}
        with self.db:self.db.execute('INSERT INTO source VALUES(?,?)',('source1',dump(self.n)))
    def tearDown(self):self.db.close();self.tmp.cleanup()
    def product(self,i,title=None,brand='NGK',**kw):
        p=prod(i,title=title or self.n['title'],brand=brand);p.update(kw);return p
    def test_one_search_early_stop_and_ad_cap(self):
        c=FakeClient(self.audit,[prod(999,ad=True),self.product(1,'شمع NGK کد 6962 دو عددی دنا'),self.product(2),self.product(3),self.product(4),self.product(5),self.product(6)],products={2:self.product(2)})
        v.run(self.db,c,self.audit);self.assertEqual(len(c.searches),1);self.assertEqual(c.searches[0],{'q':self.n['title'],'page':1});self.assertEqual(c.details,[2]);self.assertEqual(self.db.execute('SELECT count(*) FROM candidates').fetchone()[0],5);self.assertEqual(tuple(self.db.execute('SELECT status,pid FROM v8_results').fetchone()),('MATCHED','2'))
        v.run(self.db,c,self.audit);self.assertEqual(len(c.searches),1);self.assertEqual(c.details,[2]);self.assertEqual(v.status(self.db)['gemini_http_attempts'],0)
        v.export(self.db,self.root/'r.xlsx');self.check_export()
    def check_export(self):
        with zipfile.ZipFile(self.root/'r.xlsx') as z:
            self.assertIsNone(z.testzip());self.assertIn(b'No_similar_found',z.read('xl/workbook.xml'));self.assertIn(b'No_exact_match',z.read('xl/workbook.xml'))
    def test_shared_fitment(self):
        n=dict(self.n,short_description='مناسب برای دنا و سمند');p=self.product(2,'شمع NGK کد 6962 چهار عددی سمند')
        self.assertEqual(evaluate(self.db,n,p)['label'],'MATCHED');self.assertEqual(evaluate(self.db,self.n,p)['label'],'PROBABLE_MATCH')
    def test_generic_brand_and_no_code(self):
        p=self.product(1,'شمع کد 6962 چهار عددی دنا',brand='متفرقه');self.assertEqual(evaluate(self.db,self.n,p)['brand'],'unknown');self.assertNotEqual(evaluate(self.db,self.n,p)['label'],'MATCHED')
        n=dict(self.n,title='شمع NGK چهار عددی دنا',title_code='');p=self.product(2,n['title']);self.assertEqual(evaluate(self.db,n,p)['label'],'MATCHED')
    def test_no_similar_vs_unknown(self):
        c=FakeClient(self.audit,[self.product(1,'فیلتر روغن دنا'),self.product(2,'تسمه تایم دنا')]);v.run(self.db,c,self.audit)
        self.assertEqual(c.details,[]);self.assertEqual(self.db.execute('SELECT status FROM v8_results').fetchone()[0],'NO_SIMILAR_FOUND');v.export(self.db,self.root/'r.xlsx');self.check_export()
    def test_similar_not_absent(self):
        p=self.product(1,'شمع NGK کد 6962 دو عددی دنا');c=FakeClient(self.audit,[p]);v.run(self.db,c,self.audit);self.assertEqual(self.db.execute('SELECT status FROM v8_results').fetchone()[0],'ALTERNATIVES_ONLY')
    def test_resume(self):
        a=self.product(1,'شمع چهار عددی دنا',brand='متفرقه',title_en='');b=self.product(2);c=FakeClient(self.audit,[a,b],products={1:a,2:b});original=c.api
        def fail(path,params):
            if path=='2/':raise ConnectionError('stop')
            return original(path,params)
        with patch.object(c,'api',side_effect=fail):
            with self.assertRaises(ConnectionError):v.run(self.db,c,self.audit)
        self.assertEqual(c.details,[1]);v.run(self.db,c,self.audit);self.assertEqual(c.details,[1,2]);self.assertEqual(len(c.searches),1)
    def test_exclude(self):
        old=self.root/'old.sqlite';src=self.root/'n.sqlite';d=sqlite3.connect(old);d.execute('CREATE TABLE source(url TEXT)');d.execute('INSERT INTO source VALUES(?)',('old',));d.commit();d.close();src.touch()
        rows=[('old',self.n),('new',dict(self.n,sku='456')),('new2',dict(self.n,sku='789'))]
        with self.db:self.db.execute('DELETE FROM source')
        with patch.object(v,'read_source',return_value=iter(rows)):v.seed(self.db,src,1,[old])
        self.assertEqual(self.db.execute('SELECT url FROM source').fetchone()[0],'new')
        with patch.object(v,'read_source',return_value=iter(rows)):v.seed(self.db,src,1,[old])
        self.assertEqual(self.db.execute('SELECT count(*) FROM source').fetchone()[0],1)
    def test_exact_code_token_and_conflicting_mpn(self):
        p=self.product(1,'شمع NGK کد 69621 چهار عددی دنا');self.assertNotEqual(evaluate(self.db,self.n,p)['label'],'MATCHED')
        n=dict(self.n,manufacturer_code='6962');p=self.product(1,specifications=[{'attributes':[{'title':'شماره فنی','values':['69621']}]}]);self.assertEqual(evaluate(self.db,n,p)['code'],'different')
    def test_negated_compatibility(self):
        n=dict(self.n,description='برای دنا مناسب نیست');self.assertNotEqual(evaluate(self.db,n,self.product(1))['label'],'MATCHED')

if __name__=='__main__':unittest.main()
