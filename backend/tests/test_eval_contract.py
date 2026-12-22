from scripts.eval_set import SampleResult, summarize


def test_wrong_clause_is_not_strict_hit():
    item = dict(item_id="L01", risk_level="high")
    r = SampleResult("a", "problem", "lease", "a", 3, None, 0,
                     found={"L01": "high"}, raw_findings=[dict(item, clause_no="第二条")])
    labels = {"samples": [{"file": "a", "expected": [dict(item, clause="第三条")]}]}
    assert summarize([r], labels)["recall_all"] == (1, 1)
    assert summarize([r], labels)["located"] == (0, 1)
    r.raw_findings[0]["clause_no"] = "第三条"
    assert summarize([r], labels)["strict"] == (1, 1)


def test_grading_counts_misses_and_does_not_require_location():
    r = SampleResult("a", "problem", "lease", "a", 3, None, 0,
                     found={"a": "medium", "b": "high", "c": "high", "d": "low"})
    expected = [
        dict(item_id=item, risk_level=level)
        for item, level in zip("abcde", ("high", "medium", "high", "medium", "high"))
    ]
    labels = {"samples": [{"file": "a", "expected": expected}]}
    stat = summarize([r], labels)
    assert stat["graded"] == (1, 5)
    assert stat["recall_all"] == (3, 5)
    assert stat["located"] == (0, 0)
    assert stat["grade_counts"] == {
        "high": {"high": 1, "medium": 1, "other": 1},
        "medium": {"high": 1, "medium": 0, "other": 1},
    }
