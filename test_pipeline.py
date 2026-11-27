import unittest, tempfile, sqlite3, json
from pathlib import Path
from digikala_crawler import init,seed,collect,collect_details,dump
from gemini_matcher import *
class Pipeline(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.n={'title':'شمع NGK 6962 چهار عددی','brand':'NGK','manufacturer_code':'BKR6E','title_piece_count':4,'min_order':4,'listed_price_toman':460900,'price_basis':'per_piece_user_confirmed_ngk_rule','title_pack_cost_toman':1843600,'stock':'available','description':'قیمت 460900 تومان'}
        ndb=sqlite3.connect(self.root/'n.sqlite');ndb.executescript('CREATE TABLE inventory(url TEXT,detail TEXT); CREATE TABLE tasks(url TEXT,kind TEXT,status TEXT);');ndb.execute('INSERT INTO inventory VALUES(?,?)',('n1',dump(self.n)));ndb.execute("INSERT INTO tasks VALUES('n1','product','done')");ndb.commit();ndb.close()
        self.db=init(self.root/'dk.sqlite');seed(self.db,self.root/'n.sqlite',0,1);self.out=open_matches(self.root/'m.sqlite')
        self.p={'id':1,'title_fa':'شمع NGK 6962 چهار عددی','brand':{'title_fa':'NGK'},'rating':{'rate':84,'count':4},'comments_count':3,'variants':[{'id':11,'seller':{'id':1},'price':{'selling_price':9900000}}]}
    def tearDown(self):self.db.close();self.out.close();self.tmp.cleanup()
    def populate(self):
        with self.db:
            self.db.execute('INSERT INTO candidates VALUES(?,?,?,?)',('n1','1',dump(self.p),'11'));self.db.execute('INSERT INTO details VALUES(?,?,?)',('1',dump(self.p),'offline'));self.db.execute("INSERT INTO search_done VALUES('n1',1,'[]')")
    def decision(self):return {'id':'1','label':'EXACT_MATCH','confidence':'high','nob_count':4,'dk_count':4,'reason':'same code and package','conflicts':[]}
    def test_loss(self):
        r=report_row('n1',self.n,'1',self.p,'offline',1,self.decision());self.assertEqual(r['gap_min'],-853600);self.assertFalse(r['candidate_opportunity'])
    def test_unknown_price(self):
        self.n['price_basis']='unknown';self.assertIsNone(cost_for(self.n,self.decision()))
    def test_bad_pack(self):
        d=self.decision();d['dk_count']=1;self.assertEqual(validate({'results':[d]},{'1'})[0]['label'],'PROBABLE_MATCH')
    def test_wrong_id(self):
        with self.assertRaises(ValueError):validate({'results':[self.decision()]},{'2'})
    def test_resume_and_export(self):
        self.populate();calls=[]
        def mock(model,key,payload):
            calls.append(payload);self.assertNotIn('460900',dump(payload));return {'results':[self.decision()]},{}
        self.assertEqual(process(self.db,self.out,'test','',10,1,0,caller=mock),(1,1));self.assertEqual(process(self.db,self.out,'test','',10,1,0,caller=mock),(0,0));self.assertEqual(len(calls),1)
        export(self.db,self.out,'test',self.root/'test.xlsx');self.assertTrue((self.root/'test.xlsx').stat().st_size>0)
    def test_collect_real_schema_and_resume(self):
        root=Path(__file__).resolve().parent.parent; fixture=root/'Pasted text(1).txt'
        if not fixture.exists():self.skipTest('Original user-provided search response not bundled')
        data=json.loads(fixture.read_text())['data']; calls=[]
        class Fake:
            def api(_,path,params):calls.append(params);return data,'offline'
        collect(self.db,Fake(),1);self.assertEqual(self.db.execute('SELECT count(*) FROM candidates').fetchone()[0],10);n=len(calls);collect(self.db,Fake(),1);self.assertEqual(len(calls),n)
        from dk_api import parse_search
        expected=[str(p['id']) for p in parse_search(data)[0][:10]]
        actual=[r[0] for r in self.db.execute('SELECT pid FROM candidates ORDER BY rowid')]
        self.assertEqual(actual,expected)
        self.assertEqual(self.db.execute('SELECT truncated FROM search_done').fetchone()[0],1)
        self.assertEqual(len(json.loads(self.db.execute('SELECT ids FROM query_pages LIMIT 1').fetchone()[0])),20)
        with self.assertRaises(ValueError):seed(self.db,self.root/'n.sqlite',0,1,20)
    def test_brand_resolution(self):
        from brand_filter import resolve
        self.assertEqual(resolve(self.db,'آی آر امکو IREMCO')[0],39976)
        self.assertEqual(resolve(self.db,'آی آر امکو')[0],39976)
        self.assertEqual(resolve(self.db,'ایساکو (ISACO)')[0],15548)
        self.assertEqual(resolve(self.db,'هانتر'),(0,'ambiguous'))
        self.assertEqual(resolve(self.db,'متفرقه')[0],0)
        self.assertEqual(resolve(self.db,'سایپا یدک')[0],0)
    def test_filtered_search_real_response_resume(self):
        root=Path(__file__).resolve().parent.parent
        if not all((root/f).exists() for f in ['Pasted text(1).txt','Pasted text(2).txt']):self.skipTest('Original search fixtures not bundled')
        plain=json.loads((root/'Pasted text(1).txt').read_text())['data']; filtered=json.loads((root/'Pasted text(2).txt').read_text())['data']
        n=dict(self.n,title='دیسک ترمز ال 90 برند ایساکو',brand='ایساکو',manufacturer_code='06702078',title_code='')
        with self.db:self.db.execute('UPDATE source SET body=?',(dump(n),))
        calls=[]
        class Fake:
            def api(_,path,params):
                calls.append(params)
                if 'brands[0]' in params:
                    assert params['brands[0]']==15548
                    return filtered,'offline'
                return plain,'offline'
        from dk_api import parse_search
        collect(self.db,Fake(),1)
        self.assertEqual([x.get('brands[0]',0) for x in calls],[0,15548,15548])
        self.assertEqual(self.db.execute('SELECT brand_id FROM brand_plan').fetchone()[0],15548)
        self.assertEqual({r[0] for r in self.db.execute('SELECT pid FROM candidates')},{str(p['id']) for data in [plain,filtered] for p in parse_search(data)[0][:10]})
        self.assertEqual(self.db.execute('SELECT count(*) FROM query_pages WHERE brand_id=15548').fetchone()[0],2)
        collect(self.db,Fake(),1);self.assertEqual(len(calls),3)
    def test_interrupted_brand_search(self):
        n=dict(self.n,title='دیسک ترمز ال 90 برند ایساکو',brand='ایساکو',manufacturer_code='06702078',title_code='')
        with self.db:self.db.execute('UPDATE source SET body=?',(dump(n),))
        payload={'widgets':[{'type':'vertical_product_listing','data':{'pager':{'total_pages':1,'total_items':1},'widgets':[{'type':'product','data':self.p}]}}]}
        calls=[]
        class Fake:
            def api(_,path,params):
                calls.append(params)
                if len(calls)==2:raise ConnectionError('interrupted')
                return payload,'offline'
        with self.assertRaises(ConnectionError):collect(self.db,Fake(),1)
        self.assertEqual(self.db.execute('SELECT count(*) FROM query_pages').fetchone()[0],1)
        collect(self.db,Fake(),1)
        self.assertEqual([x.get('brands[0]',0) for x in calls],[0,15548,15548,15548])
        self.assertEqual(self.db.execute('SELECT count(*) FROM search_done').fetchone()[0],1)
    def test_actual_detail(self):
        fixture=Path(__file__).resolve().parent.parent/'Pasted text.txt'
        if not fixture.exists():self.skipTest('Original user-provided detail response not bundled')
        p=json.loads(fixture.read_text())['data']['product'];r=report_row('n1',self.n,str(p['id']),p,'offline',0,{})
        self.assertEqual((r['dk_min'],r['dk_median'],r['dk_max'],r['sellers']),(29900000,31000000,32100000,2))
    def test_vehicle_resolution(self):
        import vehicle_filter as vf
        for name,expected in [('شمع موتور EF7 دنا برند NGK',3062),('شمع دنا پلاس',3063),('دیسک ترمز تندر ال L90',2963),('لنت پژو 206 تیپ 2',74011),('شمع کد 206',0),('شمع موتور EF7',0),('شمع دنا و سمند',0)]:
            self.assertEqual(vf.resolve(self.db,{'title':name})[0],expected,name)
        self.assertEqual(vf.resolve(self.db,{'title':'قطعه موتور','compatibility':'مناسب برای خودرو دنا'})[0],3062)
    def test_combined_actual(self):
        fixture=Path(__file__).resolve().parent.parent/'Pasted text(3).txt'
        if not fixture.exists():self.skipTest('Original response not bundled')
        data=json.loads(fixture.read_text())['data']
        from dk_api import parse_search
        self.assertEqual([x['id'] for x in parse_search(data)[0]],[23294135,23315152])
        n=dict(self.n,title='شمع NGK کد 6962 موتور EF7 دنا برند NGK',brand='NGK')
        with self.db:self.db.execute('UPDATE source SET body=?',(dump(n),))
        calls=[]
        def fake_data(count):
            return {'widgets':[{'type':'vertical_product_listing','data':{'pager':{'total_pages':1,'total_items':count},'widgets':[{'type':'product','data':dict(self.p,id=100+i)} for i in range(count)]}}]}
        class Fake:
            def api(_,path,params):
                calls.append(params)
                if 'attribute_1008[0]' in params:return data,'offline'
                return fake_data(12),'offline'
        collect(self.db,Fake(),1)
        self.assertEqual([(x.get('brands[0]',0),x.get('attribute_1008[0]',0)) for x in calls],[(0,0),(3075,3062),(3075,0),(57636,3062),(57636,0)])
        self.assertEqual(self.db.execute('SELECT count(*) FROM candidates').fetchone()[0],12)
        collect(self.db,Fake(),1);self.assertEqual(len(calls),5)
    def test_five_organic_cap(self):
        n=dict(self.n,title='شمع NGK موتور EF7 دنا برند NGK')
        with self.db:self.db.execute('UPDATE source SET body=?',(dump(n),))
        class Fake:
            def api(_,path,params):
                both='attribute_1008[0]' in params
                widgets=[{'type':'product','data':dict(self.p,id=999,properties={'is_ad':True})}]+[{'type':'product','data':dict(self.p,id=100+i+(100 if both else 0))} for i in range(12)]
                return {'widgets':[{'type':'vertical_product_listing','data':{'pager':{'total_pages':1,'total_items':12},'widgets':widgets}}]},'offline'
        collect(self.db,Fake(),1)
        ids={int(r[0]) for r in self.db.execute('SELECT pid FROM candidates')}
        self.assertEqual(ids,set(range(100,110))|set(range(200,205)))
    def test_new_unfiltered_response(self):
        fixture=Path(__file__).resolve().parent.parent/'Pasted text(4).txt'
        if not fixture.exists():self.skipTest('Original response not bundled')
        from dk_api import parse_search
        from brand_filter import resolve_ids,harvest
        data=json.loads(fixture.read_text())['data']; ps,pages=parse_search(data)
        self.assertEqual(len(ps),20);self.assertEqual(pages,36)
        self.assertEqual([x['id'] for x in ps[:5]],[1577951,17637059,19991601,18058800,7470886])
        with self.db:harvest(self.db,data)
        self.assertEqual(resolve_ids(self.db,'NGK')[0],[3075,57636])
        self.assertEqual(resolve_ids(self.db,'ان جی کی NGK')[0],[3075,57636])
    def test_multiple_brand_plan(self):
        from brand_filter import resolve_ids
        self.assertEqual(resolve_ids(self.db,'ایساکو')[0],[15548])
        self.assertEqual(resolve_ids(self.db,'متفرقه')[0],[])
        self.assertEqual(resolve_ids(self.db,'NGK')[0],[3075,57636])
        import vehicle_filter as vf
        self.assertEqual(vf.resolve(self.db,{'title':'شمع موتور EF7 دنا'})[0],3062)
        self.assertEqual(vf.resolve(self.db,{'title':'شمع موتور EF7'})[0],0)

class Phase2(unittest.TestCase):
    def test_normalize_actual_shape(self):
        from nob_source import normalize
        n=normalize({'title':'بوش اکسل پژو 206 تیپ 5 برند امیرنیا','brand':'ایران خودرو, پژو','compatibility':'206 تیپ 5','specifications':'{"مدل خودرو":"206 تیپ 5","برند خودرو":"ایران خودرو, پژو"}','price_basis':'unknown'})
        self.assertEqual((n['brand'],n['filter_brand'],n['vehicle_model'],n['brand_raw']),('امیرنیا','امیرنیا','206 تیپ 5','ایران خودرو, پژو'))
        self.assertEqual(n['price_basis'],'unknown')
    def test_no_brand_guess(self):
        from nob_source import normalize
        n=normalize({'title':'قطعه موتور','brand':'ایران خودرو','compatibility':'ایران خودرو','specifications':'{"برند خودرو":"ایران خودرو"}'})
        self.assertEqual(n['filter_brand'],'');self.assertEqual(n['compatibility'],'')
    def test_append_resume_phase2(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'nob.sqlite'; src=sqlite3.connect(path)
            src.execute('CREATE TABLE results(url TEXT PRIMARY KEY,status TEXT,data TEXT)')
            def add(url,status,price=100):
                n={'title':'لنت پژو 206 برند ایساکو','brand':'پژو','stock':status,'status':status,'listed_price_toman':price}
                with src:src.execute('INSERT INTO results VALUES(?,?,?)',(url,status,dump(n)))
            add('n1','available');add('n2','unavailable');add('n3','available',0)
            db=init(Path(td)/'dk.sqlite');seed(db,path,0,1)
            with db:db.execute("INSERT INTO search_done VALUES('n1',0,'[]')")
            add('n4','available');seed(db,path,0,1)
            self.assertEqual(db.execute('SELECT count(*) FROM source').fetchone()[0],2)
            self.assertEqual(db.execute('SELECT count(*) FROM search_done').fetchone()[0],1)
            seed(db,path,0,1);self.assertEqual(db.execute('SELECT count(*) FROM source').fetchone()[0],2)
            self.assertEqual(json.loads(db.execute("SELECT body FROM source WHERE url='n4'").fetchone()[0])['brand'],'ایساکو')
            db.close();src.close()
    def test_vehicle_structured_and_conflict(self):
        import vehicle_filter as vf
        db=init(':memory:')
        self.assertEqual(vf.resolve(db,{'title':'قطعه بدنه','specifications':{'مدل خودرو':'405'}})[0],2764)
        self.assertEqual(vf.resolve(db,{'title':'لنت سمند','specifications':{'مدل خودرو':'405'}})[0],0)
        self.assertEqual(vf.resolve(db,{'title':'لنت پژو 206 تیپ 3','specifications':{'مدل خودرو':'206 تیپ 3'}})[0],0)
        db.close()
    def test_payload_phase2(self):
        n={'title':'قطعه','brand':'امیرنیا','vehicle_model':'206','short_description':'مناسب برای 206','listed_price_toman':100000,'brand_raw':'ایران خودرو'}
        p=nob_payload(n);self.assertIn('206',p['short_description']);self.assertNotIn('listed_price_toman',p);self.assertNotIn('brand_raw',p)

if __name__=="__main__":unittest.main()
