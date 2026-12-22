"""审查接口集成测试：SSE 事件序列 + 结果落库 + 会话隔离。

模型与检索全部注入假实现，不联网、不烧 token。
"""

from __future__ import annotations

import json

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.services import review_service
from app.services.llm.client import LLMClient
from app.services.rag.types import RetrievedChunk

SESSION = "review-session-001"

PAYLOAD = {
    "hit": True,
    "risk_level": "high",
    "category": "违约金",
    "title": "违约金过高",
    "reason": "第二条约定违约金畸高。",
    "legal_basis": [
        {
            "source": "民法典",
            "article": "第五百八十五条",
            "quote": "约定的违约金过分高于造成的损失的，可以请求适当减少。",
            "chunk_id": "civil_code:五百八十五",
        }
    ],
    "suggestion": "建议将违约金调整为与实际损失相当。",
    "negotiation_tip": "违约金按实际损失写。",
    "confidence": 0.9,
}


class FakeRetriever:
    def resolve_refs(self, refs):
        return []

    async def search(self, query, top_k=5):
        return [
            RetrievedChunk(
                "civil_code:五百八十五", "条文", 0.9, "第五百八十五条", "民法典", "2021-01-01"
            )
        ]


@pytest.fixture(autouse=True)
def patch_dependencies(monkeypatch):
    def client_factory():
        async def transport(messages, json_mode, max_tokens):
            return json.dumps(PAYLOAD, ensure_ascii=False), {
                "prompt_tokens": 10,
                "completion_tokens": 5,
            }, "fake-model"

        return LLMClient(transport=transport)

    monkeypatch.setattr(review_service, "llm_client_factory", client_factory)
    monkeypatch.setattr(review_service, "retriever_factory", FakeRetriever)


@pytest.fixture()
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def upload(client: AsyncClient, content: bytes, contract_type: str = "lease") -> str:
    resp = await client.post(
        "/api/v1/documents",
        files={"file": ("contract.pdf", content, "application/pdf")},
        data={"contract_type": contract_type},
        headers={"X-Session-Id": SESSION},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["document_id"]


def parse_stream(raw: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in raw.split("\n\n"):
        if not block.strip():
            continue
        event, data = "", ""
        for line in block.strip().splitlines():
            if line.startswith("event:"):
                event = line[len("event:") :].strip()
            elif line.startswith("data:"):
                data += line[len("data:") :].strip()
        if event:
            events.append((event, json.loads(data) if data else {}))
    return events


@pytest.mark.asyncio
async def test_review_stream_and_persist(client, chinese_pdf_bytes):
    doc_id = await upload(client, chinese_pdf_bytes)

    async with client.stream(
        "POST",
        f"/api/v1/documents/{doc_id}/review",
        headers={"X-Session-Id": SESSION},
    ) as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        body = "".join([chunk async for chunk in resp.aiter_text()])

    events = parse_stream(body)
    kinds = [e for e, _ in events]
    assert kinds[0] == "step"
    assert kinds[-1] == "done"
    assert "progress" in kinds

    done = events[-1][1]
    assert done["review_id"]
    assert done["safety_score"] < 100
    assert done["findings"]

    # 落库校验：重新查一次
    resp = await client.get(
        f"/api/v1/reviews/{done['review_id']}", headers={"X-Session-Id": SESSION}
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["status"] in {"done", "partial"}
    assert data["safety_score"] == done["safety_score"]
    assert len(data["findings"]) == len(done["findings"])

    # SSE 出口必须换成数据库 clauses.id：工作流内部用 c{seq}，透传出去前端永远匹配不上
    detail = await client.get(f"/api/v1/documents/{doc_id}", headers={"X-Session-Id": SESSION})
    clause_ids = {c["id"] for c in detail.json()["data"]["clauses"]}

    stream_linked = [f for f in done["findings"] if f.get("clause_id")]
    assert stream_linked, "SSE 结论里必须带 clause_id"
    unknown = {f["clause_id"] for f in stream_linked} - clause_ids
    assert not unknown, f"SSE 里的 clause_id 不属于本条例：{unknown}"

    # 逐条推的 finding 帧同样要换，否则流式期间高亮不亮
    stream_findings = [d for e, d in events if e == "finding"]
    assert stream_findings
    bad = {
        d["clause_id"]
        for d in stream_findings
        if d.get("clause_id") and d["clause_id"] not in clause_ids
    }
    assert not bad, f"finding 帧里的 clause_id 不属于本条例：{bad}"

    # 条款级结论必须映射到数据库 clauses.id（必备条款缺失类没有对应条款，跳过）
    linked = [f for f in data["findings"] if f["item_id"] != "L09"]
    assert linked and all(f["clause_id"] for f in linked)
    keys = [k for k in linked[0]["legal_basis"] if k["chunk_id"]]
    assert keys
    assert any(
        b["chunk_id"] == "civil_code:五百八十五"
        for f in linked
        for b in f["legal_basis"]
    )


@pytest.mark.asyncio
async def test_review_requires_session(client, sample_pdf_bytes):
    doc_id = await upload(client, sample_pdf_bytes)
    resp = await client.post(f"/api/v1/documents/{doc_id}/review")
    assert resp.status_code == 400
    assert resp.json()["code"] == 1004


@pytest.mark.asyncio
async def test_review_of_missing_document(client):
    resp = await client.post(
        "/api/v1/documents/not-exist/review", headers={"X-Session-Id": SESSION}
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_list_reviews(client, sample_pdf_bytes):
    doc_id = await upload(client, sample_pdf_bytes)

    async with client.stream(
        "POST", f"/api/v1/documents/{doc_id}/review", headers={"X-Session-Id": SESSION}
    ) as resp:
        body = "".join([chunk async for chunk in resp.aiter_text()])
    assert parse_stream(body)[-1][0] == "done"

    resp = await client.get(
        f"/api/v1/documents/{doc_id}/reviews", headers={"X-Session-Id": SESSION}
    )
    assert resp.status_code == 200
    items = resp.json()["data"]
    assert len(items) >= 1
    assert items[0]["safety_score"] is not None


def test_db_clause_id_maps_internal_key():
    from app.services.review_service import _db_clause_id

    mapping = {4: "uuid-4", 11: "uuid-11"}
    assert _db_clause_id("c4", mapping) == "uuid-4"
    assert _db_clause_id("c11", mapping) == "uuid-11"
    # 已经是数据库 id 的原样放行
    assert _db_clause_id("uuid-11", mapping) == "uuid-11"
    # 映射不到、或不是字符串，一律给 None，由前端按"无定位"处理
    assert _db_clause_id("c99", mapping) is None
    assert _db_clause_id(None, mapping) is None
    assert _db_clause_id("", mapping) is None

@pytest.mark.asyncio
async def test_assistant_uses_only_selected_masked_clause(client, chinese_pdf_bytes, monkeypatch):
    from app.services import assistant

    doc = await upload(client, chinese_pdf_bytes)
    headers = {"X-Session-Id": SESSION}
    root = f"/api/v1/documents/{doc}"
    data = (await client.get(root, headers=headers)).json()["data"]
    clause = next(c for c in data["clauses"] if "违约金" in c["text"])
    masks = (await client.get(root + "/mask-preview", headers=headers)).json()["data"]
    masks.update(confirmed=True, extra=["乙方"])
    queries, prompts = [], []

    class Search(FakeRetriever):
        async def search(self, query, top_k=5):
            queries.append(query)
            return await super().search(query, top_k)

    async def respond(messages, json_mode, max_tokens):
        prompts.append(messages[-1]["content"])
        return json.dumps({"scope_ok": True, "answer": "测试回答",
                           "used_chunk_ids": ["civil_code:五百八十五"]}), {}, "test"

    monkeypatch.setattr(assistant, "get_retriever", Search)
    monkeypatch.setattr(assistant, "LLMClient", lambda: LLMClient(transport=respond))
    body = {"document_id": doc, "clause_id": clause["id"], "masks": masks, "question": "这一条有什么风险？"}
    url = "/api/v1/assistant/ask"
    invalid = await client.post(url, json=dict(body, clause_id="other"), headers=headers)
    assert invalid.status_code == 400 and not queries
    response = await client.post(url, json=body, headers=headers)
    events = parse_stream(response.text)
    assert [name for name, _ in events] == ["refs", "answer"]
    assert events[-1][1]["refs"][0]["chunk_id"] == "civil_code:五百八十五"
    assert "逾期支付租金" in prompts[0] and "【已遮盖】" in prompts[0]
    assert any("违约金" in query for query in queries)
    assert all("乙方" not in text and "某市" not in text for text in queries + prompts)


@pytest.mark.asyncio
async def test_masked_review_and_session_boundary(client, monkeypatch):
    from app.services.samples import sample_pdf
    doc = await upload(client, sample_pdf("lease"))
    headers = {"X-Session-Id": SESSION}
    root = f"/api/v1/documents/{doc}"
    other = {"X-Session-Id": "different"}
    for suffix in ("/mask-preview", "/amounts"):
        assert (await client.get(root+suffix, headers=other)).status_code == 404
    resp = await client.post("/api/v1/assistant/ask", headers=other,
                             json={"question": "试算", "document_id": doc})
    assert resp.status_code == 404
    resp = await client.post("/api/v1/assistant/ask", headers=headers,
                             json={"question": "试算", "document_id": doc, "clause_id": None})
    assert resp.status_code == 400
    spans = (await client.get(root+"/mask-preview", headers=headers)).json()["data"]
    protected = dict(spans, confirmed=True, extra=["云栖"])
    seen = []

    async def transport(messages, json_mode, max_tokens):
        seen.extend(m["content"] for m in messages)
        return json.dumps(PAYLOAD), {}, "fake"

    monkeypatch.setattr(review_service, "llm_client_factory", lambda: LLMClient(transport=transport))
    response = await client.post(root+"/review", headers=headers, json=protected)
    assert response.status_code == 200 and seen
    assert all("云栖" not in s for s in seen)
    assert "云栖" in (await client.get(root, headers=headers)).text
    assert (await client.post(root+"/review", headers=headers, json=dict(protected,version="old"))).status_code == 400
