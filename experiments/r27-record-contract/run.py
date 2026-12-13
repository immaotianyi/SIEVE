"""R27 — evidence record v2: verified section boundaries and cross-table uniqueness.

Changes against R26, each traceable to a defect found by R26b's independent check:

  section boundary   the registry <div id=anchor> is closed by depth matching, not by
                     a regex guess at the next heading, so neighbouring registries
                     cannot leak into the section
  table choice       a new claim `table_choice_unique`: the value must map to exactly
                     one name across every candidate table in the section, otherwise
                     the record is rejected as ambiguous
  disputed records   records that fail the new claims are preserved with verdict
                     DISPUTED instead of being dropped

Same 28 tasks (R24 13 + R25 15), corrected router (R25b), no retuning.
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


def fetch(url):
    key = CACHE / (hashlib.sha256(url.encode()).hexdigest() + ".bin")
    return key.read_bytes()


def div_block(html, anchor):
    """Return the exact <div id=anchor> block, closing by <div> depth."""
    pats = [f'id="{anchor}"', f"id={anchor}"]
    pos = -1
    for p in pats:
        pos = html.find(p)
        if pos >= 0:
            break
    if pos < 0:
        return None, None
    start = html.rfind("<div", 0, pos)
    if start < 0:
        return None, None
    depth, i = 0, start
    for match in re.finditer(r"<div\b|</div>", html[start:]):
        if match.group(0).startswith("</"):
            depth -= 1
            if depth == 0:
                end = start + match.end()
                return html[start:end], None
        else:
            depth += 1
    return None, None


def heading_of(frag):
    h = re.search(r"<h2[^>]*>(.*?)</h2>", frag, re.S)
    return " ".join(re.sub(r"<[^>]+>", "", h.group(1)).split()) if h else ""


def title_of(html):
    h = re.search(r"<title>(.*?)</title>", html, re.S)
    return " ".join(h.group(1).split()) if h else ""


def tables_of(frag):
    p = m._T()
    p.feed(frag)
    return [t for t in p.tables if len(t) >= 3]


def map_tables(tables, value, name_col):
    """Every (table, name) that maps value under name_col."""
    out = []
    for tab in tables:
        hdr = [h.strip() for h in tab[0]]
        if name_col not in hdr:
            continue
        kc = hdr.index(name_col)
        width = max(len(r) for r in tab)
        for c in range(width):
            if c == kc:
                continue
            vals = [r[c] for r in tab[1:] if c < len(r) and r[c] != ""]
            if not vals:
                continue
            frac = sum(1 for v in vals if re.fullmatch(r"\d{1,5}", v)) / len(vals)
            if frac < 0.5:
                continue
            hits = [r for r in tab[1:] if max(c, kc) < len(r) and re.fullmatch(r"\d{1,5}", r[c]) and int(r[c]) == value]
            if hits:
                out.append({"table_rows": len(tab), "name": hits[0][kc].strip(), "row": hits[0], "header": hdr})
                break
    return out


def queries():
    r24 = json.loads((REPO / "experiments/r24-graded-gate/tasks.json").read_text())["tasks"]
    t20 = json.loads((REPO / "experiments/r20-retrieval-bridge/tasks.json").read_text())["tasks"]
    id2name = {t["id"]: t["name"] for t in t20}
    req24 = {t["name"]: t["text"] for t in t20 if t["level"] == "paraphrase"}
    exp24 = {}
    for e in json.loads((REPO / "experiments/r21-model-retrieval/expansions.json").read_text())["expansions"]:
        if e["id"].startswith("P-"):
            exp24[id2name[e["id"]]] = e["terms"]
    r25 = json.loads((REPO / "experiments/r25-anchorless/tasks.json").read_text())["tasks"]
    req25 = {r["id"][2:]: r["request"] for r in json.loads((REPO / "experiments/r25-anchorless/requests.json").read_text())["requests"]}
    exp25 = {e["id"][2:]: e["terms"] for e in json.loads((REPO / "experiments/r25-anchorless/expansions.json").read_text())["expansions"]}
    out = []
    for t in r24:
        out.append({"set": "R24", **t, "request": req24[t["registry"]],
                    "q": m.tok(req24[t["registry"]]) + [x for term in exp24.get(t["registry"], []) for x in m.tok(term)]})
    for t in r25:
        out.append({"set": "R25", **t, "request": req25[t["registry"]],
                    "q": m.tok(req25[t["registry"]]) + [x for term in exp25.get(t["registry"], []) for x in m.tok(term)]})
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
    for t in queries():
        q = set(t["q"])
        correct = anchor_of[t["registry"]]
        ranked = rank_supported(links, idf, q)
        top = ranked[0] if ranked else None
        rec = {"set": t["set"], "registry": t["registry"], "value": t["value"], "expected": t["expected"],
               "request": t["request"], "name_column": t["name_column"], "routed": top,
               "route_ok": top == correct, "claims": {}, "evidence": None, "verdict": None}
        if not top:
            rec.update(verdict="REJECTED", reason="no candidate")
            records.append(rec)
            continue
        url = "https://www.iana.org" + top.partition("#")[0]
        html = fetch(url).decode("utf-8", "replace")
        anc = top.partition("#")[2]
        if anc:
            frag, _ = div_block(html, anc)
            if frag is None:
                rec.update(verdict="REJECTED", reason="section block not found")
                records.append(rec)
                continue
            identity, id_source = heading_of(frag), "section_heading"
        else:
            frag, identity, id_source = html, title_of(html), "page_title"
        tables = tables_of(frag)
        mapped = map_tables(tables, t["value"], t["name_column"])
        names = {x["name"] for x in mapped}
        toks = set(m.tok(identity))
        cov = (sum(1 for x in toks if x in q) / len(toks)) if toks else 0.0
        rec["claims"] = {
            "name_column_present": bool(mapped),
            "value_unique_in_table": len(mapped) == 1,
            "table_choice_unique": len(names) == 1,
            "identity_supported": cov >= TAU,
            "source_pinned": True,
        }
        rec["identity"] = {"text": identity, "source": id_source, "coverage": round(cov, 3)}
        rec["candidates"] = [{"name": x["name"], "rows": x["table_rows"], "header": x["header"][:5]} for x in mapped]
        rec["page_sha256"] = m.sha(fetch(url))
        if mapped:
            pick = mapped[0]
            rec["evidence"] = {"page_url": url, "anchor": anc or None, "page_sha256": rec["page_sha256"],
                               "anchor_scope": "div_depth", "row": pick["row"], "value": t["value"],
                               "name": pick["name"], "table_rows": pick["table_rows"]}
        ok = all(rec["claims"].values())
        if ok and not rec["route_ok"]:
            rec.update(verdict="REJECTED", reason="wrong registry routed")
        elif ok:
            rec.update(verdict="ACCEPTED", reason=None)
        elif not mapped:
            rec.update(verdict="REJECTED", reason="value not found")
        elif len(names) > 1:
            rec.update(verdict="DISPUTED", reason="ambiguous across tables: " + " | ".join(sorted(names))[:180])
        elif not rec["claims"]["identity_supported"]:
            rec.update(verdict="REJECTED", reason="identity not supported")
        else:
            rec.update(verdict="REJECTED", reason="claim failed")
        records.append(rec)

    for rec in records:
        if rec["verdict"] != "ACCEPTED":
            rec["judge"] = "SKIPPED"
            continue
        try:
            html = fetch(rec["evidence"]["page_url"]).decode("utf-8", "replace")
            ok_hash = m.sha(html.encode()) == rec["evidence"]["page_sha256"]
            anc = rec["evidence"]["anchor"]
            frag = div_block(html, anc)[0] if anc else html
            mapped = map_tables(tables_of(frag), rec["value"], rec["name_column"])
            jname = mapped[0]["name"] if len({x["name"] for x in mapped}) == 1 else None
            rec["judge"] = "PASS" if (ok_hash and jname == rec["expected"]) else "FAIL"
            rec["judge_rederived"] = jname
        except Exception as ex:  # noqa: BLE001
            rec["judge"] = "INVALID"
            rec["judge_error"] = str(ex)[:120]

    def summ(pred):
        sub = [r for r in records if pred(r)]
        acc = [r for r in sub if r["verdict"] == "ACCEPTED"]
        return {"n": len(sub), "accepted": len(acc),
                "correct": sum(1 for r in acc if r["evidence"] and r["evidence"]["name"] == r["expected"]),
                "disputed": sum(1 for r in sub if r["verdict"] == "DISPUTED"),
                "rejected": sum(1 for r in sub if r["verdict"] == "REJECTED")}

    out = {"id": "R27-EVIDENCE-CONTRACT-V2", "tau": TAU,
           "by_set": {s: summ(lambda r, s=s: r["set"] == s) for s in ("R24", "R25")},
           "overall": summ(lambda r: True),
           "route_accuracy": round(sum(1 for r in records if r["route_ok"]) / len(records), 3),
           "records": records, "elapsed_ms": round((time.time() - t0) * 1000),
           "changes_vs_R26": ["div-depth section boundary", "table_choice_unique claim",
                              "DISPUTED verdict instead of silent acceptance"],
           "limits": ["Same tasks and author; second-implementation check is a separate script.",
                      "No promotion: contract quality is not research quality."]}
    (HERE / "manifest-v2.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"by_set": out["by_set"], "overall": out["overall"], "route": out["route_accuracy"]}, indent=1))


if __name__ == "__main__":
    main()
