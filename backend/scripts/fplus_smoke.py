"""Opt-in live smoke test against a local disposable server. Only synthetic PDFs."""
import argparse
import json
import time
import uuid

import httpx
import pymupdf

CASES = [
    ("lease", "L01", "high", "出租人与承租人签订房屋租赁合同，月租金人民币3500元。", "租赁期满不论有无损坏，押金一律不予退还。"),
    ("lease", "L05", "medium", "房屋租赁期限为一年，月租金为2500元。", "房屋和设备自然老化产生的全部维修费用由承租人承担。"),
    ("labor", "W01", "high", "用人单位与劳动者订立一年期劳动合同。", "试用期为八个月，试用期后方可转正。"),
    ("labor", "W06", "high", "双方签订劳动合同，劳动者的工资按月发放。", "乙方自愿放弃社会保险，用人单位无需缴纳任何社保费用。"),
    ("prepaid", "P02", "high", "培训机构向学员提供预付课程三十课时。", "一经报名，学员未消费课时的学费也概不退款。"),
    ("prepaid", "P03", "medium", "甲方机构提供乐器培训服务，乙方预付课程费用。", "学员必须购买本机构指定的附加课程，否则不予报名。"),
]


# 同一审查项、不同后果，单独运行以检查模型是否机械复制清单权重。
RENT = "出租人与承租人签订一年期房屋租赁合同，初始月租金为三千元。"
GRADING_CASES = [
    ("lease", "L06", "none", RENT, "租期内租金固定，出租人不得单方涨租。"),
    ("lease", "L06", "medium", RENT, "出租人可随时单方上调租金，涨幅不限。"),
    ("lease", "L06", "high", RENT, "出租人可随时单方上调租金，涨幅不限。次月起必须按初始租金十倍支付，不得拒绝。"),
]


def render(a, b):
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        for i, text in enumerate(["合成测试样本", "第一条 "+a, "第二条 "+b, "第三条 双方各执一份。"]):
            page.insert_text((50, 90+55*i), text, fontname="china-s", fontsize=11)
        return pdf.tobytes()


def run(client, case):
    kind, item, expected, a, b = case
    start = time.perf_counter()
    upload = client.post("documents", files={"file": ("sample.pdf", render(a,b), "application/pdf")})
    data = upload.raise_for_status().json()["data"]
    root = "documents/"+data["document_id"]
    try:
        plan = client.get(root+"/mask-preview").raise_for_status().json()["data"]
        response = client.post(root+"/review", json=dict(plan, confirmed=True)).raise_for_status()
        result = next(json.loads(line[5:]) for line in response.text.splitlines()
                      if line.startswith("data:") and '"findings"' in line)
        hits = [r for r in result["findings"] if r["item_id"] == item]
        return {"id":item, "type_ok":kind == data["contract_type"], "expected": expected,
                "skipped":item in result["skipped_items"], "version":result["prompt_version"],
                "needs_review":any(h.get("needs_review") for h in hits),
                "actual":[(h["clause_no"],h["risk_level"]) for h in hits],
                "extra":[r["item_id"] for r in result["findings"] if r["item_id"] != item],
                "seconds": round(time.perf_counter()-start,1)}
    finally:
        client.delete(root).raise_for_status()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--grading", action="store_true", help="only run the three rent adjustment variants")
    parser.add_argument("--live", action="store_true", required=True, help="uses the server's configured model")
    args = parser.parse_args()
    with httpx.Client(base_url=f"http://127.0.0.1:{args.port}/api/v1/", trust_env=False, timeout=180,
                      headers={"X-Session-Id":uuid.uuid4().hex}) as client:
        for case in GRADING_CASES if args.grading else CASES:
            print(json.dumps(run(client, case), ensure_ascii=False), flush=True)
