import json, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
from digikala_crawler import init,dump
from dk_search_pilot import Audit, search, setup
from test_v7 import FakeClient,prod
from product_matcher import evaluate
import v8_pipeline as v

class V81(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.db=init(self.root/'new.sqlite');v.setup(self.db)
        self.n=dict(title='شمع NGK کد 6962 چهار عددی دنا',brand='NGK',filter_brand='NGK',title_code='6962',title_piece_count=4,sku='1',listed_price_toman=1000,price_basis='unknown')
    def tearDown(self):self.db.close();self.tmp.cleanup()
    def test_brand_local_codes(self):
        p=prod(1,'شمع ACME کد 6962 چهار عددی دنا','ACME');d=evaluate(self.db,self.n,p)
        self.assertEqual(d['brand'],'different');self.assertEqual(d['code'],'not_comparable');self.assertNotEqual(d['label'],'MATCHED');self.assertEqual(d['shared_codes'],[])
        self.assertEqual(evaluate(self.db,self.n,prod(1,'شمع ACME کد 9999 چهار عددی دنا','ACME'))['code'],'not_comparable')
    def test_same_brand_model(self):
        self.assertEqual(evaluate(self.db,self.n,prod(1,'شمع NGK مدل BKR6E11 چهار عددی دنا'))['code'],'different')
        self.assertEqual(evaluate(self.db,self.n,prod(1,'شمع NGK مدل BKR6E چهار عددی دنا'))['label'],'MATCHED')
    def test_alphanumeric_code(self):
        n=dict(self.n,title='شمع چری A11-3707110CA چهار عددی ام وی ام 530',brand='چری',filter_brand='چری',title_code='')
        p=prod(2,'شمع چری مدل A11_3707110CA چهار عددی ام وی ام 530','چری')
        self.assertEqual(evaluate(self.db,n,p)['code'],'same')
    def test_negation_not_global(self):
        n=dict(self.n,description='مناسب برای دنا. این محصول قابل استفاده برای پراید نیست.')
        p=prod(1,self.n['title']);self.assertEqual(evaluate(self.db,n,p)['label'],'MATCHED')
        n['description']='مناسب برای دنا نیست.';self.assertNotEqual(evaluate(self.db,n,p)['label'],'MATCHED')
    def test_single_does_not_change_price_basis(self):
        n=dict(self.n,title='قیفی گیربکس MA5 پژو 206 کد 0304800197 برند ایساکو',brand='ایساکو',filter_brand='ایساکو',title_code='0304800197',title_piece_count=None)
        p=prod(1,'قیفی گیربکس ایساکو کد 0304800197 مناسب برای پژو 206','ایساکو');d=evaluate(self.db,n,p)
        self.assertEqual(d['pack_basis'],'inferred_single_component');self.assertEqual(d['label'],'MATCHED');self.assertEqual(n['price_basis'],'unknown')
    def test_alternative_no_extra_request(self):
        n=dict(self.n,title='خار سوزن انژکتور پراید دو عددی برند کروز',brand='کروز',filter_brand='کروز',title_code='',title_piece_count=2)
        p=prod(1,'خار سوزن انژکتور پراید دو عددی برند یدک چی','یدک چی')
        with self.db:self.db.execute('INSERT INTO source VALUES(?,?)',('u',dump(n)))
        a=Audit(self.db);c=FakeClient(a,[p]);v.run(self.db,c,a)
        self.assertEqual(c.details,[]);self.assertEqual(self.db.execute('SELECT status FROM v8_results').fetchone()[0],'ALTERNATIVES_ONLY')
        v.export(self.db,self.root/'r.xlsx')
        with zipfile.ZipFile(self.root/'r.xlsx') as z:self.assertIn(b'Alternative_prices',z.read('xl/workbook.xml'))
    def test_replay_two_sources_zero_network(self):
        files=[]
        for i in (1,2):
            path=self.root/f'old{i}.sqlite';old=init(path);setup(old);files.append(path);url=f'u{i}';p=prod(i,self.n['title'])
            with old:old.execute('INSERT INTO source VALUES(?,?)',(url,dump(dict(self.n,sku=str(i)))))
            audit=Audit(old);c=FakeClient(audit,[p]);search(old,c,audit,url,'title',{'q':self.n['title'],'page':1});search(old,c,audit,url,'filtered',{'q':self.n['title'],'page':1,'brands[0]':1})
            with old:old.execute('INSERT INTO details VALUES(?,?,?)',(str(i),dump(p),'2026-11-26T00:00:00+00:00'))
            old.close()
        v.replay_import(self.db,files);v.run(self.db,None,Audit(self.db),offline=True)
        self.assertEqual(self.db.execute('SELECT count(*) FROM source').fetchone()[0],2);self.assertEqual(self.db.execute('SELECT count(*) FROM pilot_searches').fetchone()[0],2)
        self.assertEqual(v.status(self.db)['digikala_http_attempts'],0);self.assertEqual(v.status(self.db)['MATCHED'],2)
        v.replay_import(self.db,files);v.run(self.db,None,Audit(self.db),offline=True)
    def test_pack_not_inferred_for_spark_plug(self):
        n=dict(self.n,title='شمع NGK کد 6962 دنا',title_piece_count=None)
        self.assertNotEqual(evaluate(self.db,n,prod(1,n['title']))['label'],'MATCHED')
