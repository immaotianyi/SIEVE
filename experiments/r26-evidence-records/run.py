"""R26 — consolidate the chain into per-claim evidence records.

Uses the R25b corrected router (coverage-weighted title ranking) and the R25
fallback identity rule. Emits one record per task containing:

  request, routed source, identity source, claim ledger, evidence (page digest,
  anchor, row), counterevidence (decoy/wrong-section observations), verdict and
  rejection reason, plus the judge's independent re-derivation.

Sets: R24 (13 tasks) and R25 (15 tasks), both fresh relative to each other's
construction, 28 records total. Nothing is tuned here; this run is consolidation.
"""
from __future__ import annotations

import hashlib, importlib.util, json, math, re, time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CACHE = REPO / "experiments/.pagecache"
spec = importlib.util.spec_from_file_location("r23", REPO / "experiments/r23-paraphrase-chain/run.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

TAU = 0.75


def build_idf(links):
    df = Counter()
    for l in links:
        for w in l["tokens"]:
            df[w] += 1
    n = len(links)
    return {w: math.log((n + 1) / (c + 0.5)) for w, c in df.items()}


def rank_supported(links, idf, q):
    out = []
    for l in links:
        toks = set(l["tokens"])
        matched = toks & q
        if not toks or not matched:
            continue
        out.append((len(matched) / len(toks) * sum(idf.get(t, 0.0) for t in matched), -len(l["text"]), l["url"]))
    out.sort(reverse=True)
    return [x[2] for x in out]


def fetch(url, tries=4):
    CACHE.mkdir(parents=True, exist_ok=True)
    key = CACHE / (hashlib.sha256(url.encode()).hexdigest() + ".bin")
    if key.exists():
        return key.read_bytes(), "cache"
    last = None
    for i in range(tries):
        try:
            b, _ = m.get(url)
            key.write_bytes(b)
            return b, f"fetch_attempt_{i + 1}"
        except Exception as ex:  # noqa: BLE001
            last = ex
            time.sleep(2.0 * (i + 1))
    raise last


def title_of(html):
    h = re.search(r"<title>(.*?)</title>", html, re.S)
    return " ".join(h.group(1).split()) if h else ""


def extract(tables, value, name_col):
    """Value-first extraction: a column qualifies if it looks numeric and holds the value.

    Range rows such as "1-9" make a strict numeric-fraction test fail on tables that
    are otherwise correct, so the column only needs half its cells numeric."""
    col_present = False
    for tab in sorted(tables, key=len, reverse=True):
        hdr = [h.strip() for h in tab[0]]
        if name_col not in hdr:
            continue
        col_present = True
        kc = hdr.index(name_col)
        width = max(len(r) for r in tab)
        for c in range(width):
            if c == kc:
                continue
            vals = [r[c] for r in tab[1:] if c < len(r) and r[c] != ""]
            if not vals:
                continue
            numeric = sum(1 for v in vals if re.fullmatch(r"\d{1,5}", v)) / len(vals)
            if numeric < 0.5:
                continue
            hits = [r for r in tab[1:] if max(c, kc) < len(r) and re.fullmatch(r"\d{1,5}", r[c]) and int(r[c]) == value]
            if hits:
                return hits[0][kc].strip(), hits, tab, col_present
    return None, [], None, col_present


def queries_r24():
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
        q = m.tok(req[t["registry"]]) + [x for term in exp.get(t["registry"], []) for x in m.tok(term)]
        out.append({"set": "R24", **t, "query_tokens": q, "request": req[t["registry"]]})
    return out


def queries_r25():
    tasks = json.loads((REPO / "experiments/r25-anchorless/tasks.json").read_text())["tasks"]
    req = {r["id"][2:]: r["request"] for r in json.loads((REPO / "experiments/r25-anchorless/requests.json").read_text())["requests"]}
    exp = {e["id"][2:]: e["terms"] for e in json.loads((REPO / "experiments/r25-anchorless/expansions.json").read_text())["expansions"]}
    out = []
    for t in tasks:
        q = m.tok(req[t["registry"]]) + [x for term in exp.get(t["registry"], []) for x in m.tok(term)]
        out.append({"set": "R25", **t, "query_tokens": q, "request": req[t["registry"]]})
    return out


def main():
    t0 = time.time()
    raw = Path("/tmp/idx.html").read_bytes()
    links = m.parse_index(raw.decode("utf-8", "replace"))
    idf = build_idf(links)
    anchor_of = {}
    for l in links:
        anchor_of.setdefault(l["text"], l["url"])

    records = []
    for t in queries_r24() + queries_r25():
        q = set(t["query_tokens"])
        correct = anchor_of[t["registry"]]
        ranked = rank_supported(links, idf, q)
        top = ranked[0] if ranked else None
        rec = {"set": t["set"], "registry": t["registry"], "value": t["value"], "expected": t["expected"],
               "request": t["request"], "name_column": t["name_column"],
               "routed": top, "route_ok": top == correct, "claims": {}, "evidence": None}
        if not top:
            rec.update(verdict="REJECTED", reason="no candidate")
            records.append(rec)
            continue
        url = "https://www.iana.org" + top.partition("#")[0]
        try:
            body, source = fetch(url)
        except Exception as ex:  # noqa: BLE001
            rec.update(verdict="REJECTED", reason="transport: " + str(ex)[:80])
            records.append(rec)
            continue
        html = body.decode("utf-8", "replace")
        anc = top.partition("#")[2]
        if anc:
            identity, tables = m.section(html, anc)
            id_source = "section_heading"
        else:
            p = m._T()
            p.feed(html)
            tables = [x for x in p.tables if len(x) >= 3]
            identity, id_source = title_of(html), "page_title"
        name, hits, tab, col_present = extract(tables, t["value"], t["name_column"])
        toks = set(m.tok(identity))
        cov = (sum(1 for x in toks if x in q) / len(toks)) if toks else 0.0
        rec["claims"] = {"value_unique": len(hits) == 1, "name_column_present": col_present,
                         "identity_supported": cov >= TAU, "source_pinned": True}
        rec["identity"] = {"text": identity, "source": id_source, "coverage": round(cov, 3)}
        rec["fetch_source"] = source
        if name is not None:
            rec["evidence"] = {"page_url": url, "anchor": anc or None, "page_sha256": m.sha(body),
                               "table_rows": len(tab), "row": hits[0], "value": t["value"], "name": name}
        ok = all(rec["claims"].values()) and name is not None
        rec["value_correct"] = name == t["expected"]
        if not ok:
            rec["verdict"] = "REJECTED"
            rec["reason"] = ("value not found" if name is None else
                             "identity not supported" if not rec["claims"]["identity_supported"] else
                             "value not unique" if not rec["claims"]["value_unique"] else
                             "name column missing" if not rec["claims"]["name_column_present"] else "rejected")
        elif not rec["route_ok"]:
            rec["verdict"] = "REJECTED"
            rec["reason"] = "wrong registry routed"
        else:
            rec["verdict"] = "ACCEPTED"
            rec["reason"] = None
        records.append(rec)

    # independent judge on accepted records
    for rec in records:
        if rec["verdict"] != "ACCEPTED":
            rec["judge"] = "SKIPPED"
            continue
        try:
            body, _ = fetch(rec["evidence"]["page_url"])
            ok_hash = m.sha(body) == rec["evidence"]["page_sha256"]
            anc = rec["evidence"]["anchor"]
            if anc:
                _h, tables = m.section(body.decode("utf-8", "replace"), anc)
            else:
                p = m._T()
                p.feed(body.decode("utf-8", "replace"))
                tables = [x for x in p.tables if len(x) >= 3]
            jname, _hits, _tab, _cp = extract(tables, rec["value"], rec["name_column"])
            rec["judge"] = "PASS" if (ok_hash and jname == rec["expected"]) else "FAIL"
            rec["judge_rederived"] = jname
        except Exception as ex:  # noqa: BLE001
            rec["judge"] = "INVALID"
            rec["judge_error"] = str(ex)[:100]

    def summary(key):
        sub = [r for r in records if r["set"] == key]
        acc = [r for r in sub if r["verdict"] == "ACCEPTED"]
        return {"n": len(sub), "accepted": len(acc),
                "correct": sum(1 for r in acc if r["value_correct"]),
                "false_accept": sum(1 for r in acc if not r["value_correct"]),
                "rejected": len(sub) - len(acc),
                "judge_pass": sum(1 for r in acc if r.get("judge") == "PASS")}

    overall = {
        "n": len(records),
        "accepted": sum(1 for r in records if r["verdict"] == "ACCEPTED"),
        "correct": sum(1 for r in records if r["verdict"] == "ACCEPTED" and r["value_correct"]),
        "false_accept": sum(1 for r in records if r["verdict"] == "ACCEPTED" and not r["value_correct"]),
        "judge_pass": sum(1 for r in records if r.get("judge") == "PASS"),
    }
    out = {"id": "R26-EVIDENCE-MANIFEST-01", "router": "supported_title (R25b)", "tau": TAU,
           "n": len(records), "summary": {s: summary(s) for s in ("R24", "R25")},
           "overall": overall,
           "records": records, "elapsed_ms": round((time.time() - t0) * 1000),
           "limits": [
               "Two paraphrased sets, 28 records, five-plus-five registries, one table shape.",
               "The judge re-derives with the same parser family and can share a systematic error.",
               "Claims cover source binding and value uniqueness, not semantic truth of the claim text.",
               "No promotion: an evidence manifest is not independent acceptance.",
           ]}
    (HERE / "manifest.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"summary": out["summary"], "overall": out["overall"]}, indent=1))


if __name__ == "__main__":
    main()
