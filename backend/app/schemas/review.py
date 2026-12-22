"""审查结果响应模型（文档 8.5）。"""

from __future__ import annotations

import json

from pydantic import BaseModel

from app.services.agent.prompts import VERIFIED_PROMPT_VERSIONS
from app.core.constants import Priority
from app.models.review import Finding, Review


class LegalBasisOut(BaseModel):
    source: str
    article: str
    quote: str
    chunk_id: str


class FindingOut(BaseModel):
    id: str
    clause_id: str | None = None
    clause_no: str | None = None
    item_id: str | None = None
    risk_level: str
    category: str
    title: str
    reason: str
    legal_basis: list[LegalBasisOut] = []
    suggestion: str
    negotiation_tip: str | None = None
    confidence: float
    # v1.2：谈判优先级 / 白话影响 / 是否需人工复核
    priority: str = Priority.YIELDABLE
    impact: str = ""
    needs_review: bool = False


class ReviewOut(BaseModel):
    id: str
    document_id: str
    status: str
    safety_score: int | None = None
    summary: str | None = None
    model: str | None = None
    prompt_version: str
    checklist_version: str
    latency_ms: int | None = None
    findings: list[FindingOut] = []


def _basis(raw: str) -> list[LegalBasisOut]:
    try:
        items = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []
    return [LegalBasisOut(**item) for item in items if isinstance(item, dict)]


def to_finding_out(row: Finding) -> FindingOut:
    return FindingOut(
        id=row.id,
        clause_id=row.clause_id,
        clause_no=row.clause.clause_no if row.clause else None,
        item_id=row.item_id,
        risk_level=row.risk_level,
        category=row.category,
        title=row.title,
        reason=row.reason,
        legal_basis=_basis(row.legal_basis_json),
        suggestion=row.suggestion,
        negotiation_tip=row.negotiation_tip,
        confidence=round(row.confidence, 3),
        priority=row.priority or Priority.YIELDABLE,
        impact=row.impact or "",
        needs_review=bool(row.needs_review),
    )


def to_review_out(review: Review) -> ReviewOut:
    order = {"high": 3, "medium": 2, "low": 1, "none": 0}
    findings = sorted(
        review.findings, key=lambda f: order.get(f.risk_level, 0), reverse=True
    )
    current = review.prompt_version in VERIFIED_PROMPT_VERSIONS
    items = [to_finding_out(f) for f in findings]
    if not current:
        for item in items:
            item.legal_basis = []
            item.needs_review = True
    return ReviewOut(
        id=review.id,
        document_id=review.document_id,
        status=review.status if current else "partial",
        safety_score=review.safety_score if current and review.status == "done" else None,
        summary=review.summary if current else "旧版结果未核验引用，请重新审查。",
        model=review.model,
        prompt_version=review.prompt_version,
        checklist_version=review.checklist_version,
        latency_ms=review.latency_ms,
        findings=items,
    )
