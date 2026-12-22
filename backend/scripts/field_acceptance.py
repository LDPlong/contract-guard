"""对隔离服务上传固定公开或合成合同。--live 会调用真实模型，不接受自定义文件。"""
import argparse
import json
import time
import uuid
from pathlib import Path

import httpx

from app.services.rag.indexer import parse_corpus_file
from scripts.eval_set import EVAL_DIR, LABELS
from scripts.field_cases import CASES, CROSS_CHECKS, render

ROOT = Path(__file__).resolve().parents[1]


def corpus():
    return {c.id: c for path in (ROOT / "app/data/corpus").glob("*.md")
            for c in parse_corpus_file(path)}


def verified(entry, chunks):
    chunk = chunks.get(entry.get("chunk_id"))
    return bool(chunk and entry.get("source") == chunk.source
                and entry.get("article") == chunk.article_no
                and entry.get("quote") and chunk.content.startswith(entry["quote"]))


def inputs():
    for c in CASES:
        yield c.name, c.kind, render(c)
    yield "R1-image", CASES[0].kind, render(CASES[0], image=True)
    for c in CROSS_CHECKS:
        yield c.name, c.kind, render(c)
    for n, s in enumerate(json.loads(LABELS.read_text("utf-8"))["samples"], 1):
        path = (EVAL_DIR / s["file"]).resolve()
        if not path.is_relative_to(EVAL_DIR.parent.resolve()) or path.suffix != ".pdf":
            raise ValueError("无效样本路径")
        yield f"old{n}", s["contract_type"], path.read_bytes()


def request(client, method, url, **kwargs):
    for _ in range(3):
        response = client.request(method, url, **kwargs)
        delay = response.headers.get("Retry-After", "")
        if response.status_code != 429 or not delay.isdigit() or int(delay) > 60:
            return response.raise_for_status().json()["data"]
        time.sleep(int(delay) + 1)
    raise RuntimeError("rate limited")


def signature(findings):
    return sorted(json.dumps({key: f.get(key) for key in (
        "clause_id", "clause_no", "item_id", "risk_level", "legal_basis",
        "title", "reason", "needs_review", "suggestion"
    )}, sort_keys=True) for f in findings)


def review(client, name, data, chunks):
    start = time.perf_counter()
    image = name.endswith("-image")
    filename, mime = ("sample.png", "image/png") if image else ("sample.pdf", "application/pdf")
    upload = request(client, "POST", "documents", files={"file": (filename, data, mime)})
    root = "documents/" + upload["document_id"]
    try:
        while upload["status"] == "parsing" and time.perf_counter() - start < 150:
            time.sleep(0.5)
            upload = request(client, "GET", root + "/status")
        doc = request(client, "GET", root)
        clauses = {c["id"]: c for c in doc["clauses"]}
        plan = request(client, "GET", root + "/mask-preview")
        ready = time.perf_counter()
        done = first = None
        event = ""
        with client.stream("POST", root + "/review", json=dict(plan, confirmed=True)) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if line.startswith("event:"):
                    event = line[6:].strip()
                elif line.startswith("data:"):
                    if event == "finding" and first is None:
                        first = round(time.perf_counter() - start, 2)
                    if event == "done":
                        done = json.loads(line[5:])
                    if event == "error":
                        raise RuntimeError("review stream error")
        end = time.perf_counter()
        if not done:
            raise RuntimeError("incomplete stream")
        history = request(client, "GET", "reviews/" + done["review_id"])
        same = (signature(done["findings"]) == signature(history["findings"])
                and history["safety_score"] == done["safety_score"])
        findings = []
        for f in done["findings"]:
            c = clauses.get(f["clause_id"])
            findings.append(dict(
                item=f["item_id"], level=f["risk_level"], clause=f["clause_no"],
                page=c["page_no"] if c else None, title=f["title"], reason=f["reason"],
                mapped=bool(c and c["clause_no"] == f["clause_no"]),
                pending=f["needs_review"],
                refs=[dict(id=b["chunk_id"], valid=verified(b, chunks)) for b in f["legal_basis"]],
            ))
        return dict(kind=doc["contract_type"], count=len(clauses), pages=len(doc["pages"]),
                    first=first, ready=round(ready-start, 2), total=round(end-start, 2),
                    version=done["prompt_version"], checklist=done["checklist_version"],
                    model=history["model"], same=same, score=done["safety_score"],
                    pending=done["needs_review"], findings=findings)
    finally:
        client.delete(root).raise_for_status()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--live", required=True, action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--only", nargs="+")
    args = parser.parse_args()
    chunks = corpus()
    with args.output.open("x", encoding="utf-8") as out, httpx.Client(
        base_url=f"http://127.0.0.1:{args.port}/api/v1/", trust_env=False,
        headers={"X-Session-Id": uuid.uuid4().hex}, timeout=180,
    ) as client:
        failed = 0
        for name, expected, data in inputs():
            if args.only and name not in args.only:
                continue
            row = dict(name=name, expected=expected)
            try:
                row.update(review(client, name, data, chunks))
            except (httpx.HTTPError, RuntimeError, KeyError, ValueError) as exc:
                row["error"] = type(exc).__name__
                if isinstance(exc, httpx.HTTPStatusError):
                    row["status"] = exc.response.status_code
                failed += 1
            print(json.dumps(row, ensure_ascii=False), file=out, flush=True)
            print(name, row.get("kind"), row.get("total"), row.get("same"), row.get("error"), flush=True)
        if failed or out.tell() == 0:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
