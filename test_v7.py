import json, sqlite3, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
import requests
import v7_pipeline as v
from dk_api import Client
from digikala_crawler import init,dump


def listing(products):
    return {'widgets':[{'type':'vertical_product_listing','data':{'pager':{'total_pages':3,'total_items':len(products)},'widgets':[{'type':'product','data':p} for p in products]}}]}

def prod(pid,title='شمع NGK کد 6962 چهار عددی سمند',brand='NGK',ad=False):
    return {'id':pid,'title_fa':title,'title_en':'NGK 6962','brand':{'title_fa':brand,'title_en':brand},'properties':{'is_ad':ad},'rating':{'rate':90,'count':4},'comments_count':3,'variants':[{'id':pid*10,'seller':{'id':1,'title':'S1'},'price':{'selling_price':9900000}},{'id':pid*10+1,'seller':{'id':2,'title':'S2'},'price':{'selling_price':12000000}}]}

class FakeClient:
    def __init__(self,audit,primary,fallback=None,products=None):self.audit=audit;self.primary=primary;self.fallback=fallback or [];self.products=products or {};self.searches=[];self.details=[]
    def api(self,path,params):
        token=self.audit.event('start');self.audit.event('finish',token,'HTTP 200')
        if path=='search/':
            self.searches.append(params);return listing(self.fallback if len(params)>2 else self.primary),'offline'
        pid=int(path.strip('/'));self.details.append(pid);return {'product':self.products.get(pid,prod(pid))},'offline'

class V7(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.db=init(self.root/'d.sqlite');v.setup(self.db);self.audit=v.Audit(self.db)
        self.n={'title':'شمع NGK کد 6962 چهار عددی دنا','brand':'NGK','filter_brand':'NGK','title_piece_count':4,'manufacturer_code':'6962','vehicle_model':'دنا','sku':'123','listed_price_toman':100000,'price_basis':'unknown'}
        with self.db:self.db.execute('INSERT INTO source VALUES(?,?)',('source1',dump(self.n)))
        self.calls=[]
    def tearDown(self):self.db.close();self.tmp.cleanup()
    def caller(self,model,key,payload,prompt):
        self.calls.append((payload,prompt));rows=[]
        for p in payload['candidates']:
            pid=int(p['id']);d=v.decision(pid,'DIFFERENT','Different part',['type']) if pid==1 else dict(id=str(pid),label='EXACT_MATCH',confidence='high',nob_count=4,dk_count=4,reason='same brand, part number and compatible configuration',conflicts=[])
            rows.append(d)
        return {'results':rows},{'totalTokenCount':10}
    def run_fake(self,c,caller=None):v.run(self.db,c,self.audit,'test','not-real',caller or self.caller)
    def test_primary_stop_and_ad_cap(self):
        c=FakeClient(self.audit,[prod(999,ad=True),prod(1,brand='Other'),prod(2),prod(3),prod(4),prod(5),prod(6)])
        self.run_fake(c);self.assertEqual(c.details,[2]);self.assertEqual(len(c.searches),1);self.assertEqual(len(self.calls),2)
        self.assertEqual(self.db.execute('SELECT count(*) FROM candidates').fetchone()[0],5)
        self.assertEqual(tuple(self.db.execute('SELECT status,pid FROM v7_results').fetchone()),('MATCHED','2'))
        self.assertIn('Different vehicle names',self.calls[1][1]);self.assertNotIn('price',self.calls[0][0]['candidates'][0])
        metrics=v.status(self.db);self.assertEqual(metrics['digikala_http_attempts'],2);self.assertEqual(metrics['gemini_http_attempts'],2)
        self.run_fake(c);self.assertEqual(len(c.searches),1);self.assertEqual(len(self.calls),2)
        v.export(self.db,self.root/'result.xlsx')
        with zipfile.ZipFile(self.root/'result.xlsx') as z:
            self.assertIsNone(z.testzip());self.assertIn(b'Offers',z.read('xl/workbook.xml'));self.assertIn(b'1095000',z.read('xl/worksheets/sheet2.xml'))
    def test_fallback_dedup(self):
        c=FakeClient(self.audit,[prod(1,brand='Other')],[prod(1,brand='Other'),prod(2)])
        self.run_fake(c);self.assertEqual(len(c.searches),2);self.assertEqual(c.searches[1]['attribute_1008[0]'],3062);self.assertNotIn('brands[0]',c.searches[1]);self.assertEqual(c.details,[2]);self.assertEqual(len(self.calls),3)
        self.assertEqual([x['id'] for x in self.calls[1][0]['candidates']],['2'])
    def test_resume_after_model_failure(self):
        c=FakeClient(self.audit,[prod(2)])
        def fail(model,key,payload,prompt):
            if prompt==v.FINAL_PROMPT:raise ConnectionError('stop')
            return self.caller(model,key,payload,prompt)
        with self.assertRaises(ConnectionError):self.run_fake(c,fail)
        self.assertEqual(c.details,[2]);self.assertEqual(self.db.execute('SELECT count(*) FROM details').fetchone()[0],1)
        self.run_fake(c);self.assertEqual(c.details,[2]);self.assertEqual(len(c.searches),1);self.assertEqual(len(self.calls),2)
        self.assertEqual(v.status(self.db)['gemini_http_attempts'],3)
    def test_pack_reject_and_brand_guard(self):
        c=FakeClient(self.audit,[prod(7,title='شمع NGK دو عددی'),prod(2,brand='different')],products={2:prod(2,brand='different')})
        self.run_fake(c);self.assertNotIn(7,c.details);self.assertEqual(self.db.execute('SELECT status FROM v7_results').fetchone()[0],'REVIEW')
        self.assertEqual(v.saved_decision(self.db,'source1','2','final')['label'],'PROBABLE_MATCH')
    def test_shared_code_override(self):
        c=FakeClient(self.audit,[prod(1)])
        self.run_fake(c);self.assertEqual(c.details,[1]);self.assertEqual(v.saved_decision(self.db,'source1','1','final')['label'],'DIFFERENT')
    def test_no_filters(self):
        self.n.update(title='unknown item',brand='',filter_brand='',vehicle_model='')
        with self.db:self.db.execute('UPDATE source SET body=?',(dump(self.n),))
        c=FakeClient(self.audit,[prod(1)]);self.run_fake(c);self.assertEqual(len(c.searches),1)
    def test_actual_http_counter_cache(self):
        c=Client(self.root/'http.sqlite',1,24,audit=self.audit.event)
        class R:
            status_code=200;is_redirect=False;text='{}';encoding='utf-8'
            def raise_for_status(self):pass
        with patch.object(c.s,'get',return_value=R()) as m:
            c.get('https://api.digikala.com/test');c.get('https://api.digikala.com/test');self.assertEqual(m.call_count,1)
        self.assertEqual(v.status(self.db)['search_network'],1);self.assertEqual(v.status(self.db)['search_http_cache'],1);c.s.close();c.db.close()

if __name__=='__main__':unittest.main()
