"""Pairwise identity policy. Inputs are extracted evidence, never title similarity."""


def identity_basis(*, brand, code, vehicle, component_same, component_conflict,
                   conflicts, missing, target_only, shared_features, both_codes,
                   group_risk):
    """Return the supported identity basis, or None when evidence is insufficient.

    A manufacturer-scoped identifier is stronger than incomplete fitment data.
    Disjoint fitment and observed component/technical conflicts remain unresolved.
    A code-less pair needs a named component, shared fitment and consistent features;
    an extra shared technical feature is not mandatory.
    Quantity and offer comparability are evaluated separately by the caller.
    """
    if brand != 'same' or component_conflict or conflicts or code == 'different':
        return None
    if code == 'same' and vehicle in ('compatible', 'unknown'):
        return 'brand_scoped_code'
    if not component_same or vehicle != 'compatible' or missing or target_only or both_codes:
        return None
    # A named component, shared brand and fitment do not require extra features.
    return 'title_attribute_evidence'
