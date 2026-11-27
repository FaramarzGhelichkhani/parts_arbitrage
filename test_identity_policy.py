import unittest
from identity_policy import identity_basis

class IdentityPolicyTests(unittest.TestCase):
    def basis(self, **kw):
        evidence=dict(brand='same', code='unknown', vehicle='compatible', component_same=True,
                      component_conflict=False, conflicts=[], missing=[], target_only=[],
                      shared_features=['side'], both_codes=False, group_risk=False)
        evidence.update(kw)
        return identity_basis(**evidence)
    def test_feature_evidence(self):
        self.assertEqual(self.basis(), 'title_attribute_evidence')
    def test_no_taxonomy_needed_with_code(self):
        self.assertEqual(self.basis(code='same', component_same=False, vehicle='unknown'), 'brand_scoped_code')
    def test_conflicts(self):
        for kw in [dict(brand='different'),dict(code='different'),dict(component_conflict=True),dict(conflicts=['side']),dict(vehicle='incompatible'),dict(vehicle='disjoint'),dict(missing=['length']),dict(target_only=['version']),dict(both_codes=True)]:
            with self.subTest(kw=kw):self.assertIsNone(self.basis(**kw))
    def test_extra_feature_not_required(self):
        self.assertEqual(self.basis(shared_features=[],group_risk=True),'title_attribute_evidence')
    def test_component_required_without_code(self):
        self.assertIsNone(self.basis(component_same=False))
    def test_missing_features_not_conflict_with_identifier(self):
        self.assertEqual(self.basis(code='same',missing=['version']), 'brand_scoped_code')
