import unittest
from v813_evidence import engine_codes,description_engines,supplemental_engines

class EvidenceTests(unittest.TestCase):
    def test_persian_adjacency(self):
        self.assertEqual(engine_codes('سمندEF7 موتورXU7'),{'ef7','xu7'})
        self.assertEqual(engine_codes('EF7Pریرا'),{'ef7p'})
    def test_no_embedded_ascii(self):
        self.assertEqual(engine_codes('ABCXU7EF7 M15TC123 CRXU7'),set())
    def test_preserve_variants(self):
        self.assertEqual(engine_codes('TU3A TU5P XU7P EF7TC M15TC'),{'tu3','tu5p','xu7p','ef7tc','m15tc'})
    def test_positive_description(self):
        self.assertEqual(description_engines({'سایر توضیحات':['مناسب برای موتور XU7 ']}),{'xu7'})
    def test_negative_description(self):
        for s in ['مناسب برای موتور XU7 نیست','نامناسب برای موتور XU7','مناسب برای موتور XU7 به جز EF7','کد XU7 نمونه اولیه']:
            self.assertEqual(description_engines({'سایر توضیحات':s}),set())
    def test_multiple_engines(self):
        self.assertEqual(description_engines({'توضیحات تکمیلی':'سازگار با موتور EF7 و XU7'}),{'ef7','xu7'})
    def test_primary_precedence(self):
        self.assertEqual(supplemental_engines({'tu5'},{'سایر توضیحات':'مناسب برای موتور XU7'}),{'tu5'})
    def test_unrelated_fields(self):
        self.assertEqual(description_engines({'نام سازنده':'مناسب برای موتور XU7'}),set())
if __name__=='__main__':unittest.main()
