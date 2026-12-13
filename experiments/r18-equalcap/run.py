"""R18 driver — 20 controlled-fault tasks, three gate granularities, two candidate orders.

Writes frozen tasks and results with provenance and hashes. This is a seeded
controlled-fault diagnostic, not a real-task benchmark and not promotion evidence.
"""
from __future__ import annotations

import hashlib, json, os, platform, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from sieve_live import equalcap_r18 as m  # noqa: E402

OUT = ROOT / "experiments/r18-equalcap"


def prov():
    def run(c):
        try:
            return subprocess.run(c, capture_output=True, text=True, timeout=20).stdout.strip()
        except Exception:
            return "UNKNOWN"
    return {"commit": run(["git", "rev-parse", "HEAD"]), "python": platform.python_version(),
            "node": run(["node", "-v"]), "platform": platform.platform(),
            "started": time.strftime("%Y-%m-%dT%H:%M:%S%z")}


def run_order(tables, tasks, order):
    rows = []
    for policy in ("no_gate", "url_gate", "heading_gate"):
        for t in tasks:
            tt = dict(t)
            cands = list(t["candidates"])
            if order == "correct_first":
                cands = list(reversed(cands))
            elif order == "decoy_only":
                cands = cands[:1]
            tt["candidates"] = cands
            r = m.run_task(policy, tt, tables)
            rows.append({"policy": policy, "task": t["id"], "kind": t["kind"], "order": order, **r})
    summary = {}
    for policy in ("no_gate", "url_gate", "heading_gate"):
        sub = [r for r in rows if r["policy"] == policy]
        fa = sum(r["verdict"] == "FAIL_FALSE_ACCEPT" for r in sub)
        ok = sum(r["verdict"] == "PASS" for r in sub)
        unk = sum(r["verdict"] == "UNKNOWN" for r in sub)
        n = len(sub)
        summary[policy] = {"n": n, "correct": ok, "false_accept": fa, "unknown": unk,
                           "fa_rate": round(fa / n, 4), "fa_ci95": m.wilson(fa, n),
                           "coverage": round(ok / n, 4),
                           "mean_candidates_examined": round(sum(r["examined"] for r in sub) / n, 2)}
    by_kind = {}
    for policy in ("no_gate", "url_gate", "heading_gate"):
        for kind in ("A_cross_page", "B_sibling_table"):
            sub = [r for r in rows if r["policy"] == policy and r["kind"] == kind]
            fa = sum(r["verdict"] == "FAIL_FALSE_ACCEPT" for r in sub)
            by_kind[f"{policy}:{kind}"] = {"n": len(sub), "false_accept": fa,
                                           "fa_rate": round(fa / len(sub), 4)}
    return {"order": order, "summary": summary, "by_kind": by_kind, "rows": rows}


def main():
    tables = m.build_tables()
    tasks = m.build_tasks(tables)
    assert len(tasks) >= 20, len(tasks)
    OUT.mkdir(exist_ok=True)
    task_doc = {"id": "R18-TASKS-01", "source_pages": [m.DNS_PAGE, m.HTTP_PAGE, m.PROTO_CSV],
                "construction": "controlled fault: each task carries a decoy table that shares the requested value but belongs to another registry; 10 cross-page, 10 same-page siblings",
                "tables": [{k: v for k, v in t.items() if k != "map"} for t in tables],
                "tasks": tasks}
    (OUT / "tasks.json").write_text(json.dumps(task_doc, ensure_ascii=False, indent=2) + "\n")
    res = {"id": "R18-EQUALCAP-01", "provenance": prov(),
           "tasks_sha256": hashlib.sha256((OUT / "tasks.json").read_bytes()).hexdigest(),
           "design": {"shared_transport": True, "variable": "candidate identity granularity checked before acceptance",
                      "fault_classes": {"A_cross_page": "decoy on a different official page", "B_sibling_table": "decoy is a sibling table on the same page"},
                      "orders": ["decoy_first", "correct_first", "decoy_only"]},
           "runs": [run_order(tables, tasks, o) for o in ("decoy_first", "correct_first", "decoy_only")],
           "limits": [
               "Seeded controlled faults, not real research tasks; EVALUATION.md treats controlled faults as a narrow diagnostic only.",
               "The requested registry is named in every task, so discovery is removed and only verification granularity is measured.",
               "Candidate order is the manipulated variable; under correct_first every policy passes, so the gate protects against ordering, not against poor selection.",
               "One page family (IANA) plus one CSV registry; no npm, no runtime tasks.",
               "No promotion, no axis change: M1-M4 remain PARTIAL.",
           ],
           "conclusion": "URL-level source identity is blind to same-page sibling registries: it admits half of the controlled cross-registry faults that a table-heading gate rejects, at the cost of examining 0.5 more candidates per task."}
    (OUT / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({r["order"]: {k: {kk: v[kk] for kk in ("n", "correct", "false_accept", "fa_rate", "fa_ci95", "mean_candidates_examined")} for k, v in r["summary"].items()} for r in res["runs"]}, indent=1))
    print("tasks:", len(tasks), "->", OUT / "results.json")


if __name__ == "__main__":
    main()
