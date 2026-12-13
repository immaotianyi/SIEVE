"""R25b — routing correction against the R25 defect, with a regression check on R24.

Defect observed in R25: sibling registries whose titles share vocabulary beat the
correct one, because ranking summed matched IDF and ignored title words the query
never mentions (`RADIUS Packet Type Codes` over `RADIUS Attribute Types`,
`Relative Addresses used with Scoped Multicast Addresses` over `Address Family Numbers`).

Pre-declared correction `supported_title`:
    score = coverage(title, query) * sum(idf(t) for t in title & query)
i.e. a title must be mostly explained by the query before its matches count.

Evaluated as routing only (top-1 anchor), on the frozen R25 set (15 tasks) with the
frozen R24 set (13 tasks) as a no-regression check. No extraction, no tuning.
"""
from __future__ import annotations

import importlib.util, json, math
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
spec = importlib.util.spec_from_file_location("r23", REPO / "experiments/r23-paraphrase-chain/run.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def build_idf(links):
    df = Counter()
    for l in links:
        for w in l["tokens"]:
            df[w] += 1
    n = len(links)
    return {w: math.log((n + 1) / (c + 0.5)) for w, c in df.items()}


def rank_baseline(links, idf, q):
    out = []
    for l in links:
        s = sum(idf.get(t, 0.0) for t in set(l["tokens"]) & q)
        if s > 0:
            out.append((s, -len(l["text"]), l["url"]))
    out.sort(reverse=True)
    return [x[2] for x in out]


def rank_supported(links, idf, q):
    out = []
    for l in links:
        toks = set(l["tokens"])
        if not toks:
            continue
        matched = toks & q
        if not matched:
            continue
        cov = len(matched) / len(toks)
        s = cov * sum(idf.get(t, 0.0) for t in matched)
        out.append((s, -len(l["text"]), l["url"]))
    out.sort(reverse=True)
    return [x[2] for x in out]


def r24_queries():
    tasks = json.loads((REPO / "experiments/r24-graded-gate/tasks.json").read_text())["tasks"]
    t20 = json.loads((REPO / "experiments/r20-retrieval-bridge/tasks.json").read_text())["tasks"]
    id2name = {t["id"]: t["name"] for t in t20}
    req = {t["name"]: t["text"] for t in t20 if t["level"] == "paraphrase"}
    exp = {}
    for e in json.loads((REPO / "experiments/r21-model-retrieval/expansions.json").read_text())["expansions"]:
        if e["id"].startswith("P-"):
            exp[id2name[e["id"]]] = e["terms"]
    out = []
    for t in tasks:
        q = set(m.tok(req[t["registry"]]) + [x for term in exp.get(t["registry"], []) for x in m.tok(term)])
        out.append({"set": "R24", "registry": t["registry"], "anchor": t["anchor"], "q": q})
    return out


def r25_queries():
    tasks = json.loads((REPO / "experiments/r25-anchorless/tasks.json").read_text())["tasks"]
    req = {r["id"][2:]: r["request"] for r in json.loads((REPO / "experiments/r25-anchorless/requests.json").read_text())["requests"]}
    exp = {e["id"][2:]: e["terms"] for e in json.loads((REPO / "experiments/r25-anchorless/expansions.json").read_text())["expansions"]}
    out = []
    for t in tasks:
        q = set(m.tok(req[t["registry"]]) + [x for term in exp.get(t["registry"], []) for x in m.tok(term)])
        out.append({"set": "R25", "registry": t["registry"], "anchor": t["anchor"], "q": q})
    return out


def main():
    raw = Path("/tmp/idx.html").read_bytes()
    links = m.parse_index(raw.decode("utf-8", "replace"))
    idf = build_idf(links)
    anchor_of = {}
    for l in links:
        anchor_of.setdefault(l["text"], l["url"])

    rows = []
    for case in r24_queries() + r25_queries():
        correct = anchor_of.get(case["registry"])
        b = rank_baseline(links, idf, case["q"])
        s = rank_supported(links, idf, case["q"])
        rows.append({"set": case["set"], "registry": case["registry"],
                     "baseline_top1": b[0] if b else None,
                     "supported_top1": s[0] if s else None,
                     "baseline_hit": bool(b and b[0] == correct),
                     "supported_hit": bool(s and s[0] == correct)})

    summary = {}
    for s in ("R24", "R25"):
        sub = [r for r in rows if r["set"] == s]
        summary[s] = {"n": len(sub),
                      "baseline_hit@1": sum(r["baseline_hit"] for r in sub),
                      "supported_hit@1": sum(r["supported_hit"] for r in sub)}
    out = {"id": "R25B-ROUTER-CORRECTION-01", "correction": "supported_title coverage-weighted ranking",
           "summary": summary, "rows": rows,
           "limits": ["Routing only; no extraction, no claims.", "Same frozen queries as R24/R25.",
                      "Two datasets, 28 cases total; no tuning of the coverage exponent."]}
    (HERE / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(summary, indent=1))
    for r in rows:
        if r["set"] == "R25":
            mark = "FIX" if (not r["baseline_hit"] and r["supported_hit"]) else ("BREAK" if (r["baseline_hit"] and not r["supported_hit"]) else "")
            print(f'  {r["registry"][:34]:36s} base={str(r["baseline_hit"]):5s} supp={str(r["supported_hit"]):5s} {mark}')


if __name__ == "__main__":
    main()
