"""R24 — graded heading-support gate on a fresh holdout.

Pre-declared comparison, fixed before the run:
  strict  : accept only if every heading token is supported by the query (R23 rule)
  graded  : accept if at least 75% of heading tokens are supported
Both also require the value to appear exactly once in the selected table.

Tasks come from five IANA registries that R18/R22/R23 never used. Requests are
the frozen R21 paraphrases with the frozen R21 model vocabulary; nothing is tuned
on this set.
"""
from __future__ import annotations

import hashlib, importlib.util, json, re, time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
spec = importlib.util.spec_from_file_location("r23", REPO / "experiments/r23-paraphrase-chain/run.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

TAU = 0.75
RETRIES = 2


def get_retry(url, cap=3500000):
    """Bounded retry for flaky provider transport; attempts are recorded by the caller."""
    last = None
    for i in range(RETRIES + 1):
        try:
            return m.get(url, cap), i + 1
        except Exception as ex:  # noqa: BLE001
            last = ex
            if i < RETRIES:
                time.sleep(1.5 * (i + 1))
    raise last


def extract_col(rows, value, name_col):
    """Find the row for value; return (name, all_matching_rows, table)."""
    if not rows or len(rows) < 2:
        return None, [], None
    hdr = [h.strip() for h in rows[0]]
    try:
        nc = next(i for i, h in enumerate(hdr) if re.fullmatch(r"Numerical Code|Port Number|MIBenum|Value|Decimal", h))
        kc = hdr.index(name_col)
    except (StopIteration, ValueError):
        return None, [], None
    hits = []
    for r in rows[1:]:
        if max(nc, kc) < len(r) and re.fullmatch(r"\d{1,5}", r[nc]) and int(r[nc]) == value:
            hits.append(r)
    if not hits:
        return None, [], None
    return hits[0][kc].strip(), hits, rows


def main():
    t0 = time.time()
    tasks = json.loads((HERE / "tasks.json").read_text())["tasks"]
    r21 = json.loads((REPO / "experiments/r21-model-retrieval/results.json").read_text())
    t20 = json.loads((REPO / "experiments/r20-retrieval-bridge/tasks.json").read_text())["tasks"]
    id2name = {t["id"]: t["name"] for t in t20}
    req_text = {t["name"]: t["text"] for t in t20 if t["level"] == "paraphrase"}
    exp_by_name = {}
    for e in json.loads((REPO / "experiments/r21-model-retrieval/expansions.json").read_text())["expansions"]:
        if e["id"].startswith("P-"):
            exp_by_name[id2name[e["id"]]] = e["terms"]

    raw, _ = m.get(m.INDEX)
    links = m.parse_index(raw.decode("utf-8", "replace"))
    heading_to_anchor = {}
    for l in links:
        heading_to_anchor.setdefault(l["text"], l["url"])

    pages, rows_out = {}, []
    for t in tasks:
        reg = t["registry"]
        request = req_text[reg]
        terms = exp_by_name.get(reg, [])
        q_tokens = set(m.tok(request) + [x for term in terms for x in m.tok(term)])
        rec = {"registry": reg, "value": t["value"], "expected": t["expected"], "request": request}
        ranked = m.route(links, list(q_tokens))
        top = ranked[0] if ranked else None
        rec["routed_anchor"] = top
        rec["route_ok"] = top == t["anchor"]
        if not top:
            rec.update(stage="ROUTE_MISS")
            rows_out.append(rec)
            continue
        url = "https://www.iana.org" + top.partition("#")[0]
        try:
            if url not in pages:
                (b, _), tries = get_retry(url)
                pages[url] = (b, m.sha(b), tries)
            body, digest = pages[url][0], pages[url][1]
            rec["fetch_attempts"] = pages[url][2]
        except Exception as ex:  # noqa: BLE001
            rec.update(stage="FETCH_FAIL", error=str(ex)[:120])
            rows_out.append(rec)
            continue
        anchor = top.partition("#")[2]
        heading, tables = m.section(body.decode("utf-8", "replace"), anchor)
        name, hits, tab = None, [], None
        for cand in sorted(tables, key=len, reverse=True):
            n_, h_, tb = extract_col(cand, t["value"], t["name_column"])
            if n_ is not None:
                name, hits, tab = n_, h_, tb
                break
        rec.update(heading=heading, found=name, unique=len(hits) == 1,
                   page_sha256=digest, anchor=anchor)
        head_tokens = set(m.tok(heading))
        support = (sum(1 for x in head_tokens if x in q_tokens) / len(head_tokens)) if head_tokens else 0.0
        rec["support"] = round(support, 3)
        rec["value_correct"] = (name == t["expected"])
        for rule, ok in (("strict", support >= 1.0), ("graded", support >= TAU)):
            rec[f"accept_{rule}"] = bool(ok and rec["unique"] and name is not None)
        rows_out.append(rec)

    # independent judge for anything accepted under either rule
    judge_pages = {}
    for rec in rows_out:
        if not (rec.get("accept_strict") or rec.get("accept_graded")):
            rec["judge"] = "SKIPPED"
            continue
        try:
            url = "https://www.iana.org" + rec["routed_anchor"].partition("#")[0]
            if url not in judge_pages:
                (b, _), _t = get_retry(url)
                judge_pages[url] = b
            body = judge_pages[url]
            ok_hash = m.sha(body) == rec["page_sha256"]
            heading, tables = m.section(body.decode("utf-8", "replace"), rec["anchor"])
            jname = None
            for cand in sorted(tables, key=len, reverse=True):
                jn, _, _ = extract_col(cand, rec["value"], next(t for t in tasks if t["value"] == rec["value"] and t["registry"] == rec["registry"])["name_column"])
                if jn is not None:
                    jname = jn
                    break
            rec["judge"] = "PASS" if (ok_hash and jname == rec["expected"]) else "FAIL"
            rec["judge_name"] = jname
        except Exception as ex:  # noqa: BLE001
            rec["judge"] = "INVALID"
            rec["judge_error"] = str(ex)[:120]

    def summary(rule):
        sub = rows_out
        accepted = [r for r in sub if r.get(f"accept_{rule}")]
        false_accept = [r for r in accepted if not r.get("value_correct")]
        correct_accept = [r for r in accepted if r.get("value_correct")]
        abst = [r for r in sub if not r.get(f"accept_{rule}")]
        false_abst = [r for r in abst if r.get("value_correct")]
        return {"n": len(sub), "accepted": len(accepted), "correct_accept": len(correct_accept),
                "false_accept": len(false_accept), "abstained": len(abst),
                "false_abstention": len(false_abst),
                "pass_rate": round(len(correct_accept) / len(sub), 3)}

    out = {"id": "R24-GRADED-GATE-01", "tau": TAU, "n": len(rows_out),
           "strict": summary("strict"), "graded": summary("graded"),
           "route_accuracy": round(sum(1 for r in rows_out if r.get("route_ok")) / len(rows_out), 3),
           "fresh_holdout": True, "index_sha256": m.sha(raw), "rows": rows_out,
           "elapsed_ms": round((time.time() - t0) * 1000),
           "limits": [
               "Fresh relative to R18/R22/R23 but authored by the same agent; five registries, 13 rows.",
               "The 0.75 threshold was declared before this run and is not tuned on these results.",
               "Name column is stated in the task; the system still has to find the row, the table and the section.",
               "No promotion: gate calibration is not research quality.",
           ]}
    (HERE / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"n": out["n"], "route_accuracy": out["route_accuracy"],
                      "strict": out["strict"], "graded": out["graded"]}, indent=1))


if __name__ == "__main__":
    main()
