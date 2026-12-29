"""The mapping identity's published labels."""
from aou_mondo.identity import cdr_label


def test_cdr_label_carries_the_release_date_when_known():
    assert cdr_label("2025-02-13") == "All of Us CDR v9 (2025-02-13)"
    assert cdr_label() == "All of Us CDR v9"
    assert cdr_label(None) == "All of Us CDR v9"


def test_cdr_label_falls_back_to_the_query_date():
    assert cdr_label(None, queried="2026-12-29") == "All of Us CDR v9 (queried 2026-12-29)"
    assert cdr_label("2025-02-13", queried="2026-12-29") == "All of Us CDR v9 (2025-02-13)"
