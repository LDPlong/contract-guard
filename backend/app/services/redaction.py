"""A short-lived, versioned mask plan. Never modify the stored source document."""
import hashlib
import json
import re

from pydantic import BaseModel, Field

from app.core.errors import BadRequest

IDENTIFIER = re.compile(r"(?<!\d)(?:\d{17}[0-9Xx]|\d{15,19}|1[3-9]\d{9})(?!\d)")


class Span(BaseModel):
    id: str
    start: int
    end: int


class MaskPlan(BaseModel):
    version: str
    spans: list[Span] = Field(default_factory=list, max_length=5000)
    extra: list[str] = Field(default_factory=list, max_length=50)
    confirmed: bool = False


def version(clauses):
    payload = json.dumps([(c.id, c.text) for c in clauses], ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def suggestions(clauses):
    return dict(version=version(clauses), spans=[
        dict(id=c.id, start=m.start(), end=m.end())
        for c in clauses for m in IDENTIFIER.finditer(c.text)
    ])


def apply_masks(clauses, plan: MaskPlan):
    if not plan.confirmed or plan.version != version(clauses):
        raise BadRequest("原文已变更或尚未确认，请重新核对遮盖范围")
    values = {c.id: c.text for c in clauses}
    secrets = set()
    for span in plan.spans:
        text = values.get(span.id, "")
        if not 0 <= span.start < span.end <= len(text):
            raise BadRequest("遮盖范围已失效")
        secrets.add(text[span.start:span.end])
    for value in plan.extra:
        if not value.strip() or len(value) > 120 or not any(value in t for t in values.values()):
            raise BadRequest("请从原文中选择不超过 120 个字符的文字")
        secrets.add(value)
    alternatives = "|".join(map(re.escape, sorted(secrets, key=len, reverse=True)))
    pattern = re.compile(f"(?=({alternatives}))") if alternatives else None

    def clean(text):
        if not pattern:
            return text
        pieces = []
        end = 0
        for match in pattern.finditer(text):
            start, stop = match.span(1)
            if start >= end:
                pieces.extend((text[end:start], "【已遮盖】"))
            end = max(end, stop)
        return "".join(pieces) + text[end:]

    return [clean(c.text) for c in clauses], clean
