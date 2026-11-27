import tempfile,unittest
from pathlib import Path
from digikala_crawler import init
from product_matcher import evaluate,typ
from test_v7 import prod
import v8_pipeline as v

class V86Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=init(Path(self.tmp.name)/'test.sqlite');v.setup(self.db)
    def tearDown(self):self.db.close();self.tmp.cleanup()
    def n(self,title,**kw):return dict(title=title,brand='امیرنیا',filter_brand='امیرنیا',**kw)
    def p(self,title,**kw):return dict(prod(1,title,'امیرنیا'),**kw)
    def test_different_titles_same_component(self):
        n=self.n('سیبک تعادل (رابط میل موجگیر) راست (شاگرد) تیبا برند امیرنیا')
        p=self.p('سیبک تعادل میل موجگیر راست امیرنیا کد 1210 مناسب برای تیبا',specifications={'تعداد در بسته بندی':'1'})
        d=evaluate(self.db,n,p)
        self.assertEqual(d['label'],'MATCHED');self.assertTrue(d['identity_confirmed'])
        self.assertNotIn('title_equal',d);self.assertNotIn('title_similarity',d)
    def test_opposite_side(self):
        n=self.n('سیبک تعادل راست تیبا برند امیرنیا')
        p=self.p('سیبک تعادل چپ امیرنیا مناسب برای تیبا')
        self.assertEqual(evaluate(self.db,n,p)['label'],'REJECTED')
    def test_identity_separate_from_quantity(self):
        n=self.n('سیبک تعادل راست تیبا برند امیرنیا',title_piece_count=1)
        p=self.p('سیبک تعادل راست امیرنیا مناسب برای تیبا',specifications={'تعداد در بسته بندی':'2'})
        d=evaluate(self.db,n,p)
        self.assertTrue(d['identity_confirmed']);self.assertFalse(d['package_comparable'])
        self.assertNotEqual(d['label'],'MATCHED')
    def test_unknown_component_with_code(self):
        n=self.n('بازوی تنظیم کننده کد 12456 دنا برند امیرنیا',title_piece_count=1)
        p=self.p('قطعه مکانیکی مدل 12456 امیرنیا مناسب برای دنا',specifications={'تعداد در بسته بندی':'1'})
        self.assertIsNone(typ(n['title']))
        self.assertEqual(evaluate(self.db,n,p)['label'],'MATCHED')
    def test_unknown_component_shared_feature(self):
        n=self.n('بازوی تنظیم کننده شیار بلند دنا برند امیرنیا')
        p=self.p('بازوی تنظیم کننده شیار بلند ویژه دنا امیرنیا',specifications={'تعداد در بسته بندی':'1'})
        self.assertEqual(evaluate(self.db,n,p)['label'],'MATCHED')
        p['title_fa']='بازوی تنظیم کننده شیار کوتاه ویژه دنا امیرنیا'
        self.assertEqual(evaluate(self.db,n,p)['label'],'REJECTED')
