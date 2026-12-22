"""内置答疑助手接口（v1.3）。

SSE 走 POST，事件序列：refs → answer。
refs 先到，用户能在等待模型时就看到本轮检索到的法条。
"""

from __future__ import annotations

import re
from fastapi import APIRouter, Header, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.base import get_session
from app.services.document_service import get_document
from types import SimpleNamespace
from app.services.redaction import MaskPlan, apply_masks
from app.services.rent import calculate_rent
from app.services.llm.client import LLMClient
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.core.constants import ErrorCode
from app.core.errors import BizError
from app.core.sse import sse_frame
from app.services import assistant

router = APIRouter(prefix="/assistant", tags=["assistant"])

SSE_HEADERS = {
    "Cache-Control": "no-cache, no-transform",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


class AskIn(BaseModel):
    masks: MaskPlan | None = None
    document_id: str | None = None
    clause_id: str | None = None
    question: str = Field(min_length=1, max_length=assistant.MAX_QUESTION_CHARS)
    context: str = Field(default="", max_length=assistant.MAX_CONTEXT_CHARS)


@router.post("/ask", summary="问一个合同法律问题（SSE）")
async def ask(payload: AskIn, x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
              session: AsyncSession = Depends(get_session)):
    question = payload.question.strip()
    if not question:
        raise BizError(ErrorCode.PARAM_INVALID, "问题不能为空")

    doc = None
    if payload.document_id:
        if not x_session_id:
            raise BizError(ErrorCode.SESSION_INVALID, "缺少会话标识")
        doc = await get_document(session, payload.document_id, x_session_id)
        if payload.clause_id and not any(c.id == payload.clause_id for c in doc.clauses):
            raise BizError(ErrorCode.PARAM_INVALID, "请选择当前文档中的条款")

    if doc and not payload.masks:
        raise BizError(ErrorCode.PARAM_INVALID, "请先重新确认本次文字遮盖范围")
    context = payload.context
    clauses = doc.clauses if doc else []
    if payload.masks:
        texts, clean = apply_masks(clauses, payload.masks)
        question, context = clean(question), clean(context)
        clauses = [SimpleNamespace(id=c.id, clause_no=c.clause_no, text=text)
                   for c, text in zip(clauses, texts)]
        if doc and payload.clause_id:
            # 以已确认遮盖的服务端选段为准，避免切换条款后仍引用上一条批注。
            selected = next(c for c in clauses if c.id == payload.clause_id)
            context = selected.text[:assistant.MAX_CONTEXT_CHARS]

    def report() -> str:
        entries = calculate_rent(clauses, payload.clause_id)
        if not entries:
            return "所选条款没有明确可试算的费用，请核对原文。"
        lines = []
        for row in entries[:8]:
            places = "、".join(s["no"] or "未编号" for s in row["sources"])
            value = row["reason"] or f"{row['formula']} = {row['cents']/100:,.2f} {row['unit']}"
            lines.append(f"{places} · {row['label']}  {value}")
        return "\n".join(lines) + "\n各项按约定条件分别试算，不能直接相加。"

    async def frames():
        if (doc and doc.contract_type == "lease" and not assistant.looks_out_of_scope(question)
                and re.search("试算|算一下|多少钱|算一算|计算|多少元|付多少|赔多少", question)):
            try:
                amount = await LLMClient().rent_tool(question, report)
                answer = "已调用租赁试算工具\n" + amount
            except Exception:
                answer = "模型工具暂时不可用，请直接展开手记的「核对租赁费用」查看规则试算。"
            yield sse_frame("answer", {"answer": answer, "refs": [], "scope_ok": True})
            return
        async for event in assistant.stream_answer(question=question, context=context):
            yield sse_frame(event["event"], event["data"])

    return StreamingResponse(
        frames(),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )
