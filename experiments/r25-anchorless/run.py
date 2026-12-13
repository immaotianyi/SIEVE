"""R25 — anchor-less fallback claim on a third fresh registry set.

Pre-declared claims, identical for both rules:
  C1 value_unique        exactly one row in the selected table carries the value
  C2 column_present      the table header contains the requested name column
  C3 identity_supported  >= 75% of the identity tokens are supported by the query
  C4 source_pinned       the page digest is recorded

Rules differ only in the identity source used by C3:
  no_fallback  section heading only (R23/R24 behaviour); page-level registries fail C3
  fallback     section heading when anchored, page <title> when the registry is page-level

Fresh relative to R18/R22/R23/R24. Requests are paraphrases (registry name withheld)
with model vocabulary produced separately; nothing is tuned on this set.
"""
from __future__ import annotations

import hashlib, importlib.util, json, re, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CACHE = HERE / ".cache"
spec = importlib.util.spec_from_file_location("r23", REPO / "experiments/r23-paraphrase-chain/run.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

TAU = 0.75


def fetch(url, tries=4):
    CACHE.mkdir(exist_ok=True)
    key = CACHE / (hashlib.sha256(url.encode()).hexdigest() + ".bin")
    if key.exists():
        return key.read_bytes(), 0, True
    last = None
    for i in range(tries):
        try:
            b, _ = m.get(url)
            key.write_bytes(b)
            return b, i + 1, False
        except Exception as ex:  # noqa: BLE001
            last = ex
            time.sleep(2.0 * (i + 1))
    raise last


def coverage(tokens, q_tokens):
    t = set(tokens)
    return (sum(1 for x in t if x in q_tokens) / len(t)) if t else 0.0


def page_title(html):
    h = re.search(r"<title>(.*?)</title>", html, re.S)
    return " ".join(h.group(1).split()) if h else ""


def extract_with_column(tables, value, name_col):
    for tab in sorted(tables, key=len, reverse=True):
        hdr = [h.strip() for h in tab[0]]
        if name_col not in hdr:
            continue
        try:
            kc = hdr.index(name_col)
        except ValueError:
            continue
        nc = None
        width = max(len(r) for r in tab)
        for c in range(width):
            vals = [r[c] for r in tab[1:] if c < len(r) and r[c] != ""]
            if vals and sum(1 for v in vals if re.fullmatch(r"\d{1,5}", v)) / len(vals) >= 0.8:
                nc = c
                break
        if nc is None:
            continue
        hits = [r for r in tab[1:] if max(nc, kc) < len(r) and re.fullmatch(r"\d{1,5}", r[nc]) and int(r[nc]) == value]
        if hits:
            return hits[0][kc].strip(), hits, tab, hdr
    return None, [], None, None


def main():
    t0 = time.time()
    tasks = json.loads((HERE / "tasks.json").read_text())["tasks"]
    reqs = {r["id"][2:]: r["request"] for r in json.loads((HERE / "requests.json").read_text())["requests"]}
    exps = {e["id"][2:]: e["terms"] for e in json.loads((HERE / "expansions.json").read_text())["expansions"]}

    try:
        raw, _, _ = fetch(m.INDEX)
    except Exception:
        raw = Path("/tmp/idx.html").read_bytes()
    links = m.parse_index(raw.decode("utf-8", "replace"))
    anchor_of = {}
    for l in links:
        anchor_of.setdefault(l["text"], l["url"])

    rows = []
    for t in tasks:
        reg = t["registry"]
        q = set(m.tok(reqs[reg]) + [x for term in exps.get(reg, []) for x in m.tok(term)])
        rec = {"registry": reg, "value": t["value"], "expected": t["expected"], "anchor": t["anchor"], "id_source": t["id_source"]}
        ranked = m.route(links, list(q))
        top = ranked[0] if ranked else None
        rec["routed"] = top
        rec["route_ok"] = top == anchor_of.get(reg)
        if not top:
            rec["stage"] = "ROUTE_MISS"
            rows.append(rec)
            continue
        url = "https://www.iana.org" + top.partition("#")[0]
        try:
            body, tries, cached = fetch(url)
        except Exception as ex:  # noqa: BLE001
            rec.update(stage="FETCH_FAIL", error=str(ex)[:120])
            rows.append(rec)
            continue
        html = body.decode("utf-8", "replace")
        anc = top.partition("#")[2]
        if anc:
            heading, tables = m.section(html, anc)
            identity, id_source = heading, "section_heading"
        else:
            p = m._T()
            p.feed(html)
            tables = [x for x in p.tables if len(x) >= 3]
            identity, id_source = page_title(html), "page_title"
        rec.update(identity=identity, identity_source=id_source, fetch_tries=tries, cached=cached,
                   page_sha256=m.sha(body))
        name, hits, tab, hdr = extract_with_column(tables, t["value"], t["name_column"])
        cov = coverage(m.tok(identity), q)
        rec.update(found=name, unique=len(hits) == 1, column_present=hdr is not None,
                   identity_coverage=round(cov, 3))
        value_correct = name == t["expected"]
        rec["value_correct"] = value_correct
        # rule A: identity from section heading only
        rec["accept_no_fallback"] = bool(name and len(hits) == 1 and hdr is not None
                                         and id_source == "section_heading" and cov >= TAU)
        # rule B: page title fallback when anchor-less
        rec["accept_fallback"] = bool(name and len(hits) == 1 and hdr is not None and cov >= TAU)
        rec["judge"] = "SKIPPED"
        rows.append(rec)

    # independent judge for anything either rule accepted
    for rec in rows:
        if not (rec.get("accept_no_fallback") or rec.get("accept_fallback")):
            continue
        try:
            body, _, _ = fetch("https://www.iana.org" + rec["routed"].partition("#")[0])
            ok_hash = m.sha(body) == rec["page_sha256"]
            anc = rec["routed"].partition("#")[2]
            if anc:
                _h, tables = m.section(body.decode("utf-8", "replace"), anc)
            else:
                p = m._T()
                p.feed(body.decode("utf-8", "replace"))
                tables = [x for x in p.tables if len(x) >= 3]
            jname, _h2, _t, _hd = extract_with_column(tables, rec["value"], next(
                t["name_column"] for t in tasks if t["registry"] == rec["registry"]))
            rec["judge"] = "PASS" if (ok_hash and jname == rec["expected"]) else "FAIL"
            rec["judge_name"] = jname
        except Exception as ex:  # noqa: BLE001
            rec["judge"] = "INVALID"
            rec["judge_error"] = str(ex)[:120]

    def summary(rule):
        acc = [r for r in rows if r.get(f"accept_{rule}")]
        fa = [r for r in acc if not r.get("value_correct")]
        ca = [r for r in acc if r.get("value_correct")]
        abst = [r for r in rows if not r.get(f"accept_{rule}")]
        fab = [r for r in abst if r.get("value_correct")]
        return {"n": len(rows), "accepted": len(acc), "correct_accept": len(ca),
                "false_accept": len(fa), "abstained": len(abst), "false_abstention": len(fab),
                "pass_rate": round(len(ca) / len(rows), 3)}

    out = {"id": "R25-ANCHORLESS-01", "tau": TAU, "n": len(rows),
           "no_fallback": summary("no_fallback"), "fallback": summary("fallback"),
           "route_accuracy": round(sum(1 for r in rows if r.get("route_ok")) / len(rows), 3),
           "page_level_tasks": sum(1 for t in tasks if t["id_source"] == "page_title"),
           "index_sha256": m.sha(raw), "rows": rows, "elapsed_ms": round((time.time() - t0) * 1000),
           "limits": [
               "Third fresh set but same author; 15 tasks across five registries, one page-level registry.",
               "tau=0.75 pre-declared and not tuned on these results.",
               "Judge shares parser family with the chain.",
               "No promotion: claim calibration is not research quality.",
           ]}
    (HERE / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: out[k] for k in ("n", "route_accuracy", "page_level_tasks", "no_fallback", "fallback")}, indent=1))


if __name__ == "__main__":
    main()
