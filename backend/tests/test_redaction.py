from types import SimpleNamespace
import pytest
from app.core.errors import BadRequest
from app.services.redaction import MaskPlan, apply_masks, suggestions


def test_mask_before_model():
    raw="张某 13812345678 11010519491231002X 6222021234567890123"
    item=SimpleNamespace(id="clause",text=raw)
    plan=MaskPlan(**suggestions([item]),confirmed=True,extra=["张某"])
    texts,clean=apply_masks([item],plan)
    assert item.text == raw
    assert all(token not in texts[0] and token not in clean(raw) for token in raw.split())
    item.text += " changed"
    with pytest.raises(BadRequest):
        apply_masks([item],plan)


def test_unconfirmed_masks_are_rejected():
    doc=[SimpleNamespace(id="x",text="测试")]
    with pytest.raises(BadRequest):
        apply_masks(doc,MaskPlan(**suggestions(doc)))

def test_overlap_hides_entire_identifier():
    item = SimpleNamespace(id="x", text="联系电话13812345678。")
    plan = MaskPlan(**suggestions([item]), extra=["联系电话1"], confirmed=True)
    texts, clean = apply_masks([item], plan)
    assert texts[0] == clean(item.text) == "【已遮盖】。"
