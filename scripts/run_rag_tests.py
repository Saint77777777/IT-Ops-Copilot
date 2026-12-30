#!/usr/bin/env python3
"""RAG 检索测试跑分脚本（V1.1）。

用法:
    python3 scripts/run_rag_tests.py [--search hybrid_search]

对 tests/rag_testset.json 中的每个问题调用 Dify hit-testing 接口，
按 Top1 是否命中预期文档判定 PASS / PARTIAL / FAIL，输出汇总报告。

无答案问题（CORRECT_REJECTION）需走 Agent 对话测试，见 tests/rag_testset.json
的 no_answer_questions 字段。
"""

import argparse
import base64
import json
import re
import urllib.request
from pathlib import Path

BASE = "http://localhost/console/api"
KEYS = Path("/mnt/c/Users/xuhua/.it-ops-copilot")
TESTSET = Path(__file__).resolve().parent.parent / "tests" / "rag_testset.json"


def login() -> dict:
    creds = {}
    for line in (KEYS / "dify-admin.txt").read_text(encoding="utf-8").splitlines():
        if ":" in line:
            k, _, v = line.partition(":")
            creds[k.strip()] = v.strip()
    b64 = base64.b64encode(creds["password"].encode()).decode()
    req = urllib.request.Request(
        f"{BASE}/login",
        data=json.dumps({"email": creds["email"], "password": b64, "remember_me": True}).encode(),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        cookies = "; ".join(resp.headers.get_all("Set-Cookie") or [])
        resp.read()
    token = re.search(r"access_token=([^;]+)", cookies).group(1)
    csrf = re.search(r"csrf_token=([^;]+)", cookies).group(1)
    return {
        "Authorization": f"Bearer {token}",
        "X-CSRF-Token": csrf,
        "Cookie": f"access_token={token}; csrf_token={csrf}",
        "Content-Type": "application/json",
    }


def hit_testing(headers: dict, dataset_id: str, query: str, search_method: str, top_k: int = 4) -> list[dict]:
    payload = {
        "query": query,
        "retrieval_model": {
            "search_method": search_method,
            "top_k": top_k,
            "score_threshold_enabled": False,
            "reranking_enable": search_method == "hybrid_search",
        },
    }
    req = urllib.request.Request(
        f"{BASE}/datasets/{dataset_id}/hit-testing",
        data=json.dumps(payload).encode(),
        method="POST",
        headers=headers,
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode())
    records = data.get("records") or []
    results = []
    for r in records:
        seg = r.get("segment") or {}
        doc_name = (
            (seg.get("document") or {}).get("name")
            or seg.get("document_name")
            or (r.get("document") or {}).get("name")
            or ""
        )
        results.append({"doc": doc_name, "score": r.get("score")})
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--search", default="semantic_search", choices=["semantic_search", "hybrid_search"])
    parser.add_argument("--top-k", type=int, default=4)
    args = parser.parse_args()

    testset = json.loads(TESTSET.read_text(encoding="utf-8"))
    ds = testset["dataset_id"]
    headers = login()

    rows = []
    counts = {"PASS": 0, "PARTIAL": 0, "FAIL": 0}
    for q in testset["questions"]:
        results = hit_testing(headers, ds, q["question"], args.search, args.top_k)
        top1 = results[0]["doc"] if results else ""
        hit_docs = [r["doc"] for r in results]
        if top1 == q["expected_doc"]:
            verdict = "PASS"
        elif q["expected_doc"] in hit_docs:
            verdict = "PARTIAL"
        else:
            verdict = "FAIL"
        counts[verdict] += 1
        rows.append((q["id"], q["category"], q["question"], q["expected_doc"], top1, verdict))
        print(f"[{verdict:7}] #{q['id']:2} {q['question'][:26]:26} 期望={q['expected_doc'][:34]:34} Top1={top1[:34]}")

    print("\n==== 汇总 ====")
    print(f"PASS: {counts['PASS']}  PARTIAL: {counts['PARTIAL']}  FAIL: {counts['FAIL']}")
    print(f"通过率(PASS): {counts['PASS'] / len(rows) * 100:.0f}%   含部分命中: {(counts['PASS'] + counts['PARTIAL']) / len(rows) * 100:.0f}%")

    # 保存结果 JSON（测试记录用）
    out = {
        "search_method": args.search,
        "top_k": args.top_k,
        "summary": counts,
        "pass_rate": round(counts["PASS"] / len(rows), 3),
        "results": [
            {"id": r[0], "category": r[1], "question": r[2], "expected": r[3], "top1": r[4], "verdict": r[5]}
            for r in rows
        ],
    }
    out_path = Path(__file__).resolve().parent.parent / "docs" / f"rag-results-{args.search}.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"结果已保存: {out_path}")


if __name__ == "__main__":
    main()
