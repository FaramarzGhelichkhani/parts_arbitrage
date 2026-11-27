import json, tempfile, unittest, sqlite3, zipfile
from pathlib import Path
from unittest.mock import patch
from digikala_crawler import init, dump
from dk_search_pilot import Audit, search, setup
from test_v7 import FakeClient, prod
from product_matcher import evaluate, single_allowed
import v8_pipeline as v

class V82(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.db=init(self.root/'new.sqlite');v.setup(self.db)
    def tearDown(self):self.db.close();self.tmp.cleanup()
    def n(self,title,brand,**kw):
        return dict(title=title,brand=brand,filter_brand=brand,title_piece_count=None,listed_price_toman=1000,price_basis='unknown',**kw)
    def p(self,title,brand,spec=None):
        p=prod(1,title,brand);p['specifications']=[{'attributes':[{'title':k,'values':vs if isinstance(vs,list) else [vs]} for k,vs in (spec or {}).items()]}];return p
    def test_fan_no_code(self):
        n=self.n('موتور فن رادیاتور خاری آردی برند آی آر امکو IREMCO','آی آر امکو IREMCO',short_description='مناسب برای پژو 405 و آردی')
        p=self.p('موتور فن آی آر امکو مدل خاری مناسب برای پژو 405','آی آر امکو',{'تعداد در بسته بندی':'1'})
        d=evaluate(self.db,n,p);self.assertEqual(d['label'],'MATCHED');self.assertEqual(d['match_basis'],'title_attribute_evidence')
        self.assertNotEqual(evaluate(self.db,n,self.p('موتور فن آی آر امکو مدل خاری دو دور مناسب برای پژو 405','آی آر امکو'))['label'],'MATCHED')
        self.assertEqual(evaluate(self.db,n,self.p('موتور فن آی آر امکو مدل پیچی مناسب برای پژو 405','آی آر امکو'))['label'],'REJECTED')
    def test_right_not_set_and_cable(self):
        self.assertTrue(single_allowed('سیبک تعادل راست تیبا برند امیرنیا','stabilizer_link'))
        self.assertFalse(single_allowed('سیبک تعادل ست دو عددی تیبا','stabilizer_link'))
        n=self.n('سیبک تعادل راست تیبا برند امیرنیا','امیرنیا')
        p=self.p('سیبک تعادل راست امیرنیا کد 1210 مناسب برای تیبا','امیرنیا',{'تعداد در بسته بندی':'۱'})
        self.assertEqual(evaluate(self.db,n,p)['label'],'MATCHED')
        self.assertEqual(evaluate(self.db,n,self.p('سیبک تعادل چپ امیرنیا مناسب برای تیبا','امیرنیا'))['label'],'REJECTED')
        n=self.n('کابل (سیم) گاز پراید 111 برند کابل خودرو سبزوار','کابل خودرو سبزوار')
        p=self.p('کابل گاز کابل خودرو سبزوار کد 0711 مناسب برای پراید','کابل خودرو سبزوار')
        self.assertEqual(evaluate(self.db,n,p)['label'],'MATCHED')
        n['title_code']='0712';self.assertNotEqual(evaluate(self.db,n,p)['label'],'MATCHED')
    def test_generic_brand_and_lens(self):
        n=self.n('چراغ جلو با لنز شیشه ای چپ پژو 405 برند مدرن','مدرن')
        p=self.p('چراغ جلو چپ شیشه خارجی گروه پژوهش صنعت مدرن مناسب برای پژو 405','گروه پژوهش صنعت مدرن')
        d=evaluate(self.db,n,p);self.assertEqual(d['brand'],'same');self.assertNotEqual(d['label'],'MATCHED');self.assertIn('lens_origin',d['target_only_qualifiers'])
        n=self.n('شیشه بالابر برقی جلو راست پژو 405 برند ابری','ابری')
        p=self.p('شیشه بالابر جلو راست مدل ابری مناسب برای پژو 405','متفرقه')
        d=evaluate(self.db,n,p);self.assertEqual(d['brand'],'unknown');self.assertTrue(d['brand_title_hint']);self.assertNotEqual(d['label'],'MATCHED')
    def test_structured_fields(self):
        n=self.n('ست یاتاقانهای ثابت و متحرک استاندارد پراید برند یاتاقان بوش ایران (IBBC)','یاتاقان بوش ایران (IBBC)')
        p=self.p('یاتاقان بوش ایران مدل STD مناسب برای پراید بسته 18 عددی','متفرقه',{'سایر توضیحات':'یاتاقان ثابت و متحرک - سایز استاندارد'})
        d=evaluate(self.db,n,p);self.assertIn('bearing_kind',d['shared_qualifiers']);self.assertIn('bearing_size',d['shared_qualifiers']);self.assertNotEqual(d['label'],'MATCHED')
    def test_alloy_not_assumed_and_brand_scoped(self):
        n=self.n('شمع NGK کد 6962 تک پلاتین چهار عددی دنا','NGK',title_code='6962')
        p=self.p('شمع NGK کد 6962 تک پلاتین چهار عددی دنا','NGK',{'آلیاژ جرقه زن':'نیکل'})
        self.assertEqual(evaluate(self.db,n,p)['label'],'MATCHED')
        n['specifications']={'آلیاژ جرقه زن':'ایریدیوم'};self.assertEqual(evaluate(self.db,n,p)['label'],'REJECTED')
        n=self.n('تسمه دینام 6PK2148 دنا برند اتوهاب','اتوهاب')
        p=self.p('تسمه دینام 6PK2148 دنا برند دانگیل','دانگیل')
        d=evaluate(self.db,n,p);self.assertEqual(d['code'],'not_comparable');self.assertIn('belt_size',d['shared_qualifiers']);self.assertNotEqual(d['label'],'MATCHED')
    def test_no_similar_bolt(self):
        n=self.n('پیچ باک پراید برند پویا قطعه','پویا قطعه');url='u'
        with self.db:self.db.execute('INSERT INTO source VALUES(?,?)',(url,dump(n)))
        c=FakeClient(Audit(self.db),[self.p('درب باک پراید','کار جی'),self.p('وایرشو مجموعه 100 عددی','ارس پویا'),self.p('دستگیره درب باک پراید','متفرقه')]);v.run(self.db,c,c.audit)
        self.assertEqual(c.details,[]);self.assertEqual(self.db.execute('SELECT status FROM v8_results').fetchone()[0],'NO_SIMILAR_FOUND')
    def test_mixed_replay_and_new_resume(self):
        oldpath=self.root/'old.sqlite';old=init(oldpath);setup(old)
        n=self.n('شمع NGK کد 6962 چهار عددی دنا','NGK',title_code='6962')
        # Prior URL has an unresolved candidate without details. It must remain network-free.
        with old:old.execute('INSERT INTO source VALUES(?,?)',('old',dump(n)))
        a=Audit(old);c=FakeClient(a,[prod(9,n['title'])]);search(old,c,a,'old','title',{'q':n['title'],'page':1});old.close()
        v.replay_import(self.db,[oldpath]);fresh=[('old',n),('new',dict(n,sku='new')),('new2',dict(n,sku='new2'))]
        with patch.object(v,'read_source',return_value=iter(fresh)):v.seed(self.db,self.root/'n.sqlite',2,[])
        a=Audit(self.db);c=FakeClient(a,[prod(10,n['title'])],products={10:prod(10,n['title'])});v.run(self.db,c,a)
        self.assertEqual(c.details,[10]);self.assertEqual(len(c.searches),1);self.assertEqual(v.status(self.db)['replay_sources'],1);self.assertEqual(v.status(self.db)['new_sources'],1)
        self.assertEqual(self.db.execute("SELECT status FROM v8_results WHERE url='old'").fetchone()[0],'REVIEW')
        v.replay_import(self.db,[oldpath]);v.run(self.db,c,a);self.assertEqual(len(c.searches),1);v.export(self.db,self.root/'mixed.xlsx')
        with zipfile.ZipFile(self.root/'mixed.xlsx') as z:self.assertIsNone(z.testzip())
    def test_alternative_visibility_and_ranges(self):
        n=self.n('موتور فن خاری دنا برند عظام','عظام');p=self.p('موتور فن خاری دنا برند ایساکو','ایساکو')
        url='u';a=Audit(self.db);c=FakeClient(a,[p,prod(2,'موتور فن خاری دنا','متفرقه')],products={2:prod(2,'موتور فن خاری دنا','متفرقه')});
        with self.db:
            self.db.execute('INSERT INTO source VALUES(?,?)',(url,dump(n)))
            self.db.execute('INSERT INTO details VALUES(?,?,?)',('1',dump(p),'2026-11-26T00:00:00Z'))
        v.run(self.db,c,a)
        self.assertEqual(c.details,[2]);self.assertEqual(self.db.execute('SELECT status FROM v8_results').fetchone()[0],'REVIEW')
        v.export(self.db,self.root/'r.xlsx')
        with zipfile.ZipFile(self.root/'r.xlsx') as z:
            import xml.etree.ElementTree as ET
            names=ET.fromstring(z.read('xl/workbook.xml'));ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
            ids={r.get('name'):r.get('sheetId') for r in names.findall('m:sheets/m:sheet',ns)}
            for k in ('Alternatives_only','Alternative_ranges'):
                root=ET.fromstring(z.read(f'xl/worksheets/sheet{ids[k]}.xml'));self.assertGreaterEqual(len(root.findall('m:sheetData/m:row',ns)),2,k)
