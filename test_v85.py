import tempfile,unittest
from pathlib import Path
from digikala_crawler import init
from product_matcher import evaluate,typ
from test_v7 import prod
import v8_pipeline as v

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=init(Path(self.tmp.name)/'test.sqlite');v.setup(self.db)
    def tearDown(self):self.db.close();self.tmp.cleanup()
    def n(self,title,**kw):return dict(title=title,brand='عظام',filter_brand='عظام',**kw)
    def p(self,title,**kw):return dict(prod(1,title,'عظام'),**kw)
    def test_unknown_type_can_match(self):
        n=self.n('بازوی تنظیم کننده شیار بلند دنا برند عظام');p=self.p('بازوی تنظیم کننده شیار بلند عظام مناسب برای دنا',specifications={'تعداد در بسته بندی':'1 عدد'})
        self.assertIsNone(typ(n['title']));self.assertEqual(evaluate(self.db,n,p)['label'],'MATCHED')
    def test_general_cable(self):
        n=self.n('کابل ترمز دستی شاخه چپ پژو 405 برند عظام');p=self.p('کابل ترمز دست شاخه چپ عظام مناسب برای پژو 405',specifications={'تعداد در بسته بندی':'1 عدد'})
        self.assertEqual(evaluate(self.db,n,p)['label'],'MATCHED')
        p['title_fa']='کابل ترمز دست شاخه راست عظام مناسب برای پژو 405';self.assertEqual(evaluate(self.db,n,p)['label'],'REJECTED')
    def test_technical_field_conflict(self):
        n=self.n('پیچ چرخ پژو 405 برند عظام',specifications={'طول':'25 mm'});p=self.p('پیچ چرخ عظام مناسب برای پژو 405',specifications={'طول':'30 mm','تعداد در بسته بندی':'1'})
        self.assertEqual(evaluate(self.db,n,p)['label'],'REJECTED')
        p['specifications']['طول']='25 mm';self.assertEqual(evaluate(self.db,n,p)['label'],'MATCHED')
    def test_group_not_inferred(self):
        n=self.n('ست یاتاقان ثابت و متحرک استاندارد پراید برند عظام');p=self.p('ست یاتاقان ثابت و متحرک استاندارد عظام مناسب برای پراید',specifications={'تعداد در بسته بندی':'18'})
        self.assertNotEqual(evaluate(self.db,n,p)['label'],'MATCHED')
    def test_unrelated_negative_word(self):
        n=self.n('لنت ترمز کفشکی عقب سمند برند عظام',description='مناسب برای سمند و جلوگیری از عملکرد نامناسب لنت.');p=self.p('لنت ترمز عقب کفشکی عظام مناسب برای سمند',specifications={'تعداد در بسته بندی':'4'})
        d=evaluate(self.db,n,p);self.assertEqual(d['vehicle'],'compatible');self.assertEqual(d['part_type'],'same');self.assertNotEqual(d['label'],'MATCHED')
    def test_different_variants_not_ignored(self):
        n=self.n('بازوی تنظیم کننده شیار بلند دنا برند عظام');p=self.p('بازوی تنظیم کننده شیار کوتاه عظام مناسب برای دنا',specifications={'تعداد در بسته بندی':'1'})
        self.assertNotEqual(evaluate(self.db,n,p)['label'],'MATCHED')
    def test_code_and_brand_local(self):
        n=self.n('بازوی تنظیم کننده کد 12456 دنا برند عظام');p=self.p('بازوی تنظیم کننده کد 12456 ایساکو مناسب برای دنا',brand={'title_fa':'ایساکو'})
        self.assertNotEqual(evaluate(self.db,n,p)['label'],'MATCHED')
    def test_no_extra_feature_required_for_named_component(self):
        n=self.n('شمع چهار عددی دنا برند عظام');p=self.p('شمع چهار عددی عظام مناسب برای دنا')
        self.assertEqual(evaluate(self.db,n,p)['label'],'MATCHED')
