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
