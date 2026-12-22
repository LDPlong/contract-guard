"""离线复核 field_acceptance 输出。首测、回归及交叉样本分别统计。"""
import argparse
import json
from pathlib import Path
from statistics import median

from scripts.eval_set import HIT_LEVELS, LABELS, LEVEL_ORDER, SampleResult, summarize
from scripts.field_acceptance import corpus
from scripts.field_cases import CASES, CROSS_CHECKS


def score_targets(case, row, chunks):
    hits = [f for f in row.get("findings", []) if f["level"] in HIT_LEVELS]
    located, graded, cited, misses = 0, 0, 0, []
    for item, clause, level, ref in case.targets:
        match = [f for f in hits if f["item"] == item and f["clause"] == clause and f["mapped"]]
        if not match:
            misses.append(item)
            continue
        located += 1
        graded += int(any(f["level"] == level for f in match))
        cited += int(any(
            r["valid"] and (c := chunks.get(r["id"])) and f"{c.source} {c.article_no}" == ref
            for f in match for r in f["refs"]
        ))
    return dict(targets=len(case.targets), located=located, graded=graded, cited=cited,
                missed=misses, extra=len(hits) - located)


def report(rows):
    by_name = {r["name"]: r for r in rows}
    if len(rows) != len(by_name):
        raise ValueError("同一轮不能含重名样本")
    chunks = corpus()
    for group in (CASES, CROSS_CHECKS):
        for case in group:
            if case.name in by_name:
                print(case.name, score_targets(case, by_name[case.name], chunks))
    if "R1-image" in by_name:
        print("R1-image", score_targets(CASES[0], by_name["R1-image"], chunks))

    labels = json.loads(LABELS.read_text("utf-8"))
    results = []
    for n, s in enumerate(labels["samples"], 1):
        r = by_name.get(f"old{n}")
        if r is None:
            continue
        fs = [dict(item_id=f["item"], risk_level=f["level"],
                   clause_no=f["clause"] if f["mapped"] else None) for f in r.get("findings", [])]
        found = {}
        for f in fs:
            item, level = f["item_id"], f["risk_level"]
            if LEVEL_ORDER.get(level, 9) < LEVEL_ORDER.get(found.get(item), 9):
                found[item] = level
        results.append(SampleResult(
            s["file"], s["group"], s["contract_type"], s["title"],
            r.get("count", 0), r.get("score"), r.get("total", 0), r.get("kind", "failed"),
            found=found, raw_findings=fs,
            false_positives=[f for f in fs if f["risk_level"] in HIT_LEVELS and s["group"] == "fair"],
        ))
    if results:
        print("history set", summarize(results, labels))

    ok = [r for r in rows if "error" not in r]
    findings = [f for r in ok for f in r["findings"]]
    rated = [f for f in findings if f["level"] in HIT_LEVELS]
    refs = [ref for f in findings for ref in f["refs"]]
    for row in rows:
        if "error" in row or not row["same"] or row["kind"] != row["expected"]:
            print("check", row["name"], row.get("error"), row.get("status"), row.get("kind"))
    print("uploads", len(rows), "complete", len(ok),
          "type", sum(r["kind"] == r["expected"] for r in ok),
          "history", sum(r["same"] for r in ok))
    print("verified citations", sum(ref["valid"] for ref in refs), "/", len(refs),
          "cited high/medium", sum(bool(f["refs"]) for f in rated), "/", len(rated))
    for key in ("ready", "first", "total"):
        values = [r[key] for r in ok if r[key] is not None]
        if values:
            print(key, len(values), "median", round(median(values), 2), "max", max(values))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    report([json.loads(line) for line in args.file.read_text("utf-8").splitlines()])
