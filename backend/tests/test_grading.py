from types import SimpleNamespace

import pytest

from app.schemas.review import to_review_out
from app.services.agent.checklist import ChecklistItem
from app.services.agent.prompts import PROMPT_VERSION, build_user


@pytest.mark.parametrize("weight", ["high", "medium"])
def test_prompt_includes_current_checklist_weight(weight):
    item = ChecklistItem("X", "费用", "费用", [], "", "额外费用", weight=weight)
    prompt = build_user(item, [], [])
    assert f"【命中后的参考等级】{weight}" in prompt


@pytest.mark.parametrize("version", ["judge-1.3", "judge-1.4", "judge-1.5", "judge-1.6", PROMPT_VERSION, "judge-1.2", "unknown"])
def test_history_preserves_verified_versions_only(version):
    review = SimpleNamespace(
        id="r", document_id="d", status="done", safety_score=76, summary="原有结论",
        model=None, prompt_version=version, checklist_version="1", latency_ms=None, findings=[],
    )
    result = to_review_out(review)
    if version in {"judge-1.2", "unknown"}:
        assert result.status == "partial" and result.safety_score is None
    else:
        assert result.status == "done" and result.safety_score == 76
        assert result.summary == "原有结论"
