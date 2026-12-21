import pytest
from app.services.samples import sample_pdf
from app.services.parsing import parse_pdf, detect, split_clauses


@pytest.mark.parametrize("key,count", [("lease", 6), ("revised", 7), ("labor", 5), ("prepaid", 5)])
def test_sample_roundtrip(tmp_path, key, count):
    path = tmp_path / "demo.pdf"
    path.write_bytes(sample_pdf(key))
    parsed = parse_pdf(path)
    assert detect(parsed.full_text).contract_type == ("lease" if key == "revised" else key)
    clauses = [c for c in split_clauses(parsed) if c.clause_no]
    assert len(clauses) == count
    if key == "revised":
        assert "180" in clauses[-1].text
