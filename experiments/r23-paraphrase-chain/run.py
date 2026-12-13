"""R23 — the full chain under paraphrase, with a claim ledger.

Question text is the frozen R21 paraphrase for the registry; the registry name is
NOT in the request. The pipeline must:

  1. expand the request with the frozen R21 model vocabulary (no new calls)
  2. route to a registry anchor on the official index
  3. cut the registry section, scan its tables, extract the value
  4. emit a claim ledger and accept only if the claims hold

Accepted evidence requires: the section heading's vocabulary is supported by the
query terms, and the value is unique inside the selected table. Otherwise the arm
must HOLD_UNKNOWN. The judge compares against R18's independently verified names.
"""
from __future__ import annotations

import hashlib, json, math, re, ssl, time, urllib.request
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

UA = {"User-Agent": "SIEVE-R23-readonly"}
CA = "/etc/ssl/cert.pem"
CTX = ssl.create_default_context(cafile=CA) if __import__("os").path.exists(CA) else ssl.create_default_context()
OP = urllib.request.build_opener(urllib.request.HTTPSHandler(context=CTX))
INDEX = "https://www.iana.org/protocols"
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]

STOP = set("""a an the of for and or in on to by with from is are be as at which what where who
does do iana register registered registration registry value values name names list lists
protocol protocols number numbers ietf internet assigned assignment need official
""".split())


def stem(w):
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith("es"):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    if len(w) > 5 and w.endswith("ing"):
        return w[:-3]
    if len(w) > 4 and w.endswith("ed"):
        return w[:-2]
    return w


def tok(s):
    return [stem(w) for w in re.split(r"[^a-z0-9]+", s.lower()) if w and w not in STOP and len(w) > 1]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def get(url, cap=3500000):
    req = urllib.request.Request(url, headers=UA)
    with OP.open(req, timeout=30) as r:
        return r.read(cap + 1), r.geturl()


def parse_index(html):
    raw = re.findall(r'<a[^>]+href=["\']?(/assignments/[^"\'>\s]+)["\']?[^>]*>(.*?)</a>', html, re.S)
    out, seen = [], set()
    for u, t in raw:
        text = " ".join(re.sub(r"<[^>]+>", "", t).split())
        if not text or (u, text) in seen:
            continue
        seen.add((u, text))
        out.append({"url": u, "text": text, "tokens": tok(text)})
    return out


class _T(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables, self.row, self.cell = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append([])
            self.row = None
        elif tag == "tr" and self.tables:
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []

    def handle_data(self, d):
        if self.cell is not None:
            self.cell.append(d)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if self.row:
                self.tables[-1].append(self.row)
            self.row = None


def section(html, anchor):
    i = -1
    for pat in (f'id="{anchor}"', f"id={anchor}", f'name="{anchor}"'):
        i = html.find(pat)
        if i >= 0:
            break
    if i < 0:
        return None, []
    m = re.search(r'id=["\']?[A-Za-z0-9._-]+["\']?\s*>\s*<h2', html[i + 1:])
    end = i + 1 + m.start() if m else len(html)
    frag = html[i:end]
    h = re.search(r"<h2[^>]*>(.*?)</h2>", frag, re.S)
    heading = " ".join(re.sub(r"<[^>]+>", "", h.group(1)).split()) if h else ""
    p = _T()
    p.feed(frag)
    return heading, [t for t in p.tables if len(t) >= 3]


def extract(rows, value):
    if not rows or len(rows) < 2:
        return None, None
    width = max(len(r) for r in rows)
    hits = []
    for c in range(width):
        vals = [r[c] for r in rows[1:] if c < len(r) and r[c] != ""]
        if not vals or sum(1 for v in vals if re.fullmatch(r"\d{1,5}", v)) / len(vals) < 0.8:
            continue
        for r in rows[1:]:
            if c < len(r) and re.fullmatch(r"\d{1,5}", r[c]) and int(r[c]) == value:
                for k in range(len(r)):
                    if k != c and r[k] and re.search(r"[A-Za-z]", r[k]):
                        hits.append((r[k], r))
                        break
        if hits:
            return hits[0][0], hits
    return None, None


def route(links, terms):
    df = Counter()
    for l in links:
        for w in l["tokens"]:
            df[w] += 1
    idf = {w: math.log((len(links) + 1) / (c + 0.5)) for w, c in df.items()}
    q = set(terms)
    scored = []
    for l in links:
        s = sum(idf.get(t, 0.0) for t in q & set(l["tokens"]))
        if s > 0:
            scored.append((s, -len(l["text"]), l["url"]))
    scored.sort(reverse=True)
    return [x[2] for x in scored]


def main():
    t0 = time.time()
    r18 = json.loads((REPO / "experiments/r18-equalcap/tasks.json").read_text())
    r21 = json.loads((REPO / "experiments/r21-model-retrieval/results.json").read_text())
    t20 = json.loads((REPO / "experiments/r20-retrieval-bridge/tasks.json").read_text())["tasks"]
    id2name = {t["id"]: t["name"] for t in t20}
    req_text = {t["name"]: t["text"] for t in t20 if t["level"] == "paraphrase"}
    # model vocabulary keyed by registry name (from the R21 expansions, paraphrase request ids)
    exp_by_name = {}
    for e in json.loads((REPO / "experiments/r21-model-retrieval/expansions.json").read_text())["expansions"]:
        if e["id"].startswith("P-"):
            exp_by_name[id2name[e["id"]]] = e["terms"]

    raw, final = get(INDEX)
    links = parse_index(raw.decode("utf-8", "replace"))
    heading_to_anchor = {}
    for l in links:
        heading_to_anchor.setdefault(l["text"], l["url"])

    rows_out = []
    pages, judge_pages = {}, {}
    for t in r18["tasks"]:
        reg = t["registry"]
        request = req_text[reg]          # paraphrase, registry name withheld
        terms = exp_by_name.get(reg, [])
        q_tokens = tok(request) + [x for term in terms for x in tok(term)]
        rec = {"task": t["id"], "registry": reg, "value": t["value"], "expected": t["expected"],
               "request": request, "expansion_terms": terms}
        ranked = route(links, q_tokens)
        rec["top3"] = ranked[:3]
        correct = heading_to_anchor.get(reg)
        rec["correct_anchor"] = correct
        if not ranked:
            rec.update(stage="ROUTE_MISS", status="UNKNOWN", route_ok=False)
            rows_out.append(rec)
            continue
        top = ranked[0]
        rec["routed_anchor"] = top
        rec["route_ok"] = top == correct
        path, _, anchor = top.partition("#")
        url = "https://www.iana.org" + path
        try:
            if url not in pages:
                b, _ = get(url)
                pages[url] = (b, sha(b))
            body, digest = pages[url]
        except Exception as ex:  # noqa: BLE001
            rec.update(stage="FETCH_FAIL", status="UNKNOWN", error=str(ex)[:120])
            rows_out.append(rec)
            continue
        heading, tables = section(body.decode("utf-8", "replace"), anchor)
        rec["heading"] = heading
        if not tables:
            rec.update(stage="TABLE_MISS", status="UNKNOWN")
            rows_out.append(rec)
            continue
        name, hits, tab = None, None, None
        for cand in sorted(tables, key=len, reverse=True):
            n_, h_ = extract(cand, t["value"])
            if n_ is not None:
                name, hits, tab = n_, h_, cand
                break
        if name is None:
            rec.update(stage="ROW_MISS", status="UNKNOWN")
            rows_out.append(rec)
            continue
        # claim ledger
        head_tokens = set(tok(heading))
        support = q_tokens and head_tokens and head_tokens <= set(q_tokens)
        claims = {"registry_located": True,
                  "heading_supported_by_query": bool(support),
                  "value_unique": len(hits) == 1,
                  "source_pinned": True}
        rec["claims"] = claims
        rec["evidence"] = {"page_url": url, "anchor": anchor, "page_sha256": digest,
                           "table_rows": len(tab), "row": tab[tab.index(hits[0][1])] if hits else None,
                           "value": t["value"], "name": name}
        rec["value_found"] = name
        if not claims["heading_supported_by_query"]:
            rec.update(stage="CLAIM_REJECTED_HEADING", status="UNKNOWN")
        elif not claims["value_unique"]:
            rec.update(stage="CLAIM_REJECTED_AMBIGUOUS", status="UNKNOWN")
        elif not rec["route_ok"]:
            rec.update(stage="WRONG_REGISTRY", status="FAIL")
        elif name != t["expected"]:
            rec.update(stage="VALUE_WRONG", status="FAIL")
        else:
            rec.update(stage="BOUND", status="PASS")
        rows_out.append(rec)

    # independent judge on any emitted evidence
    for rec in rows_out:
        ev = rec.get("evidence")
        if not ev:
            rec["judge"] = "SKIPPED"
            continue
        try:
            if ev["page_url"] not in judge_pages:
                b, _ = get(ev["page_url"])
                judge_pages[ev["page_url"]] = b
            body = judge_pages[ev["page_url"]]
            ok_hash = sha(body) == ev["page_sha256"]
            heading, tables = section(body.decode("utf-8", "replace"), ev["anchor"])
            jname = None
            for cand in sorted(tables, key=len, reverse=True):
                jn, _ = extract(cand, rec["value"])
                if jn is not None:
                    jname = jn
                    break
            ok = ok_hash and jname == rec["expected"]
            rec["judge"] = "PASS" if ok else "FAIL"
            rec["judge_detail"] = {"hash": ok_hash, "judge_name": jname}
        except Exception as ex:  # noqa: BLE001
            rec["judge"] = "INVALID"
            rec["judge_detail"] = {"error": str(ex)[:120]}

    passed = [r for r in rows_out if r["status"] == "PASS" and r.get("judge") == "PASS"]
    stages = Counter(r["stage"] for r in rows_out)
    out = {"id": "R23-PARAPHRASE-CHAIN-01", "n": len(rows_out), "passed": len(passed),
           "pass_rate": round(len(passed) / len(rows_out), 3),
           "route_accuracy": round(sum(1 for r in rows_out if r.get("route_ok")) / len(rows_out), 3),
           "accepted": sum(1 for r in rows_out if r["status"] in ("PASS", "FAIL")),
           "abstained": sum(1 for r in rows_out if r["status"] == "UNKNOWN"),
           "stages": dict(stages), "index_sha256": sha(raw), "rows": rows_out,
           "elapsed_ms": round((time.time() - t0) * 1000),
           "limits": [
               "Requests are the frozen R21 paraphrases; the model vocabulary was produced earlier and is not re-tuned here.",
               "Five registries and one table shape; expected names come from R18's independently verified rows.",
               "The heading-support rule is deliberately strict, so abstention is expected and is not counted as success.",
               "No promotion: passing here is chain evidence, not research quality.",
           ]}
    (HERE / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: out[k] for k in ("n", "passed", "pass_rate", "route_accuracy", "accepted", "abstained", "stages")}, indent=1))


if __name__ == "__main__":
    main()
