from scripts.field_acceptance import corpus, verified
from scripts.field_cases import CASES, CROSS_CHECKS, render
from scripts.field_report import score_targets
from app.services.parsing import parse_pdf, split_clauses


def test_quote_requires_all_four_fields():
    chunks = corpus()
    source = chunks["civil_code:四百九十七"]
    row = dict(chunk_id=source.id, article=source.article_no, source=source.source,
               quote=source.content[:40])
    assert verified(row, chunks)
    for key in row:
        assert not verified(dict(row, **{key: "无效值"}), chunks)
        assert not verified(dict(row, **{key: ""}), chunks)


def test_fixture_targets_stay_on_expected_clauses(tmp_path):
    for case in CASES + CROSS_CHECKS:
        path = tmp_path / f"{case.name}.pdf"
        path.write_bytes(render(case))
        clauses = split_clauses(parse_pdf(path))
        assert len(clauses) == 7
        for _, number, _, _ in case.targets:
            assert sum(c.clause_no == number for c in clauses) == 1
        if case.name == "R4":
            assert any(c.clause_no == "第四条" and len(c.text) > 1200 and "涨租" in c.text
                       for c in clauses)


def test_case_score_marks_wrong_locations_and_missing_uploads():
    case = CASES[0]
    finding = dict(item="L01", clause="第三条", level="high", mapped=False, refs=[])
    stats = score_targets(case, {"findings": [finding]}, {})
    assert stats["located"] == 0 and stats["extra"] == 1
    assert score_targets(case, {"error": "failed"}, {})["missed"] == ["L01", "L03"]
    finding["mapped"] = True
    stats = score_targets(case, {"findings": [finding]}, {})
    assert stats["located"] == stats["graded"] == 1 and not stats["cited"]
