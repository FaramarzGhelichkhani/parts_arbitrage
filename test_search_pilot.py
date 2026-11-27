import json, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
from digikala_crawler import init,dump
from test_v7 import FakeClient,prod
import dk_search_pilot as p

class SearchPilot(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.db=init(self.root/'d.sqlite');p.setup(self.db);self.audit=p.Audit(self.db)
        self.n={'title':'شمع NGK کد 6962 چهار عددی دنا','brand':'NGK','filter_brand':'NGK','title_piece_count':4,'title_code':'6962','vehicle_model':'دنا','sku':'123','listed_price_toman':100000}
        with self.db:self.db.execute('INSERT INTO source VALUES(?,?)',('source1',dump(self.n)))
    def tearDown(self):self.db.close();self.tmp.cleanup()
    def test_compare_dedup_and_export(self):
        c=FakeClient(self.audit,[prod(999,ad=True)]+[prod(i) for i in range(1,7)],[prod(i) for i in range(4,10)])
        p.run(self.db,c,self.audit)
        self.assertEqual(len(c.searches),2);self.assertEqual(c.details,list(range(1,9)))
        self.assertEqual(self.db.execute('SELECT count(*) FROM pilot_hits').fetchone()[0],10)
        self.assertEqual(p.status(self.db)['gemini_http_attempts'],0)
        p.run(self.db,c,self.audit);self.assertEqual(len(c.searches),2);self.assertEqual(len(c.details),8)
        p.export(self.db,self.root/'r.xlsx')
        with zipfile.ZipFile(self.root/'r.xlsx') as z:
            self.assertIsNone(z.testzip());self.assertIn(b'UNVERIFIED',z.read('xl/worksheets/sheet3.xml'))
    def test_resume_and_title_only(self):
        c=FakeClient(self.audit,[prod(1),prod(2)])
        real=c.api
        def fail(path,params):
            if path=='2/':raise ConnectionError('stop')
            return real(path,params)
        with patch.object(c,'api',side_effect=fail):
            with self.assertRaises(ConnectionError):p.run(self.db,c,self.audit,method='title')
        self.assertEqual(c.details,[1]);p.run(self.db,c,self.audit,method='title')
        self.assertEqual(c.details,[1,2]);self.assertEqual(len(c.searches),1)
    def test_no_filter(self):
        self.n.update(title='unknown item',brand='',filter_brand='',vehicle_model='')
        with self.db:self.db.execute('UPDATE source SET body=?',(dump(self.n),))
        c=FakeClient(self.audit,[prod(1)]);p.run(self.db,c,self.audit)
        self.assertEqual(len(c.searches),1)
    def test_seller_stats(self):
        x=prod(1);x['variants'].append({'id':999,'seller':{'id':1},'price':{'selling_price':15000000}})
        self.assertEqual(p.price_stats(x)[:5],[2,3,990000,1095000,1200000])

if __name__=='__main__':unittest.main()
