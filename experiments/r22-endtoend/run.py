"""R22 — end-to-end: question -> located registry -> bound value.

Chain under test:
  1. route the question to a registry anchor using only the official index
  2. fetch that page and locate the table the anchor points at
  3. extract the row for the requested value
  4. emit an evidence record with page and table hashes

The judge independently re-fetches the page, re-derives the value and checks the
hashes. No answer locator is given: only the question text.
"""
from __future__ import annotations

import hashlib, json, math, os, re, ssl, time, urllib.request
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

UA = {"User-Agent": "SIEVE-R22-readonly"}
CA = "/etc/ssl/cert.pem"
CTX = ssl.create_default_context(cafile=CA) if os.path.exists(CA) else ssl.create_default_context()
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


def section_tables(html, anchor):
    """Return every table inside the registry section that starts at `anchor`."""
    i = -1
    for pat in (f'id="{anchor}"', f"id={anchor}", f'name="{anchor}"'):
        i = html.find(pat)
        if i >= 0:
            break
    if i < 0:
        return []
    m = re.search(r'id=["\']?[A-Za-z0-9._-]+["\']?\s*>\s*<h2', html[i + 1:])
    end = i + 1 + m.start() if m else len(html)
    frag = html[i:end]
    p = _T()
    p.feed(frag)
    return [t for t in p.tables if len(t) >= 3]


def extract(rows, value):
    """Find the row whose numeric cell equals value; return (name, row, numeric_col)."""
    if not rows or len(rows) < 2:
        return None, None, None
    width = max(len(r) for r in rows)
    for c in range(width):
        vals = [r[c] for r in rows[1:] if c < len(r) and r[c] != ""]
        if not vals or sum(1 for v in vals if re.fullmatch(r"\d{1,5}", v)) / len(vals) < 0.8:
            continue
        for r in rows[1:]:
            if c < len(r) and re.fullmatch(r"\d{1,5}", r[c]) and int(r[c]) == value:
                for k in range(len(r)):
                    if k != c and r[k] and re.search(r"[A-Za-z]", r[k]):
                        return r[k], r, c
    return None, None, None


def route(links, query):
    q = set(tok(query))
    idf = {w: math.log((len(links) + 1) / (c + 0.5)) for w, c in _df(links).items()}
    scored = []
    for l in links:
        s = sum(idf.get(t, 0.0) for t in q & set(l["tokens"]))
        if s > 0:
            scored.append((s, -len(l["text"]), l["url"]))
    scored.sort(reverse=True)
    return [x[2] for x in scored]


def _df(links):
    df = Counter()
    for l in links:
        for w in l["tokens"]:
            df[w] += 1
    return df


def main():
    t0 = time.time()
    r18 = json.loads((REPO / "experiments/r18-equalcap/tasks.json").read_text())
    tasks = r18["tasks"]
    raw, final = get(INDEX)
    links = parse_index(raw.decode("utf-8", "replace"))
    heading_to_anchor = {}
    for l in links:
        heading_to_anchor.setdefault(l["text"], l["url"])

    rows_out = []
    pages = {}
    for t in tasks:
        rec = {"task": t["id"], "registry": t["registry"], "value": t["value"], "expected": t["expected"]}
        correct_anchor = heading_to_anchor.get(t["registry"])
        rec["correct_anchor"] = correct_anchor
        ranked = route(links, t["request"])
        rec["top3"] = ranked[:3]
        if not ranked:
            rec.update(stage="ROUTE_MISS", status="FAIL")
            rows_out.append(rec)
            continue
        top = ranked[0]
        rec["routed_anchor"] = top
        rec["route_ok"] = (top == correct_anchor)
        page_path, _, anchor = top.partition("#")
        page_url = "https://www.iana.org" + page_path
        try:
            if page_url not in pages:
                b, _ = get(page_url)
                pages[page_url] = (b, sha(b))
            body, digest = pages[page_url]
        except Exception as ex:  # noqa: BLE001
            rec.update(stage="FETCH_FAIL", status="FAIL", error=str(ex)[:120])
            rows_out.append(rec)
            continue
        tables = section_tables(body.decode("utf-8", "replace"), anchor)
        if not tables:
            rec.update(stage="TABLE_MISS", status="FAIL")
            rows_out.append(rec)
            continue
        name, row, col, frag = None, None, None, None
        for tab in sorted(tables, key=len, reverse=True):
            n_, r_, c_ = extract(tab, t["value"])
            if n_ is not None:
                name, row, col, frag = n_, r_, c_, json.dumps(tab)
                break
        if name is None:
            rec.update(stage="ROW_MISS", status="FAIL")
            rows_out.append(rec)
            continue
        rec["evidence"] = {"page_url": page_url, "anchor": anchor, "page_sha256": digest,
                           "table_sha256": sha(frag.encode()), "row": row, "value": t["value"], "name": name}
        if not rec["route_ok"]:
            rec.update(stage="WRONG_REGISTRY", status="FAIL")
        elif name != t["expected"]:
            rec.update(stage="VALUE_WRONG", status="FAIL")
        else:
            rec.update(stage="BOUND", status="PASS")
        rows_out.append(rec)

    # independent judge: re-fetch each page, re-derive, verify hashes
    judge_pages = {}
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
            jtables = section_tables(body.decode("utf-8", "replace"), ev["anchor"])
            jname = None
            for tab in sorted(jtables, key=len, reverse=True):
                jn, _, _ = extract(tab, rec["value"])
                if jn is not None:
                    jname = jn
                    break
            ok_val = jname == ev["name"] == rec["expected"]
            rec["judge"] = "PASS" if (ok_hash and ok_val) else "FAIL"
            rec["judge_detail"] = {"hash": ok_hash, "value": ok_val, "judge_name": jname}
        except Exception as ex:  # noqa: BLE001
            rec["judge"] = "INVALID"
            rec["judge_detail"] = {"error": str(ex)[:120]}

    passed = [r for r in rows_out if r["status"] == "PASS" and r.get("judge") == "PASS"]
    stages = Counter(r["stage"] for r in rows_out)
    out = {
        "id": "R22-END-TO-END-01",
        "n": len(rows_out),
        "passed": len(passed),
        "pass_rate": round(len(passed) / len(rows_out), 3),
        "stages": dict(stages),
        "route_accuracy": round(sum(1 for r in rows_out if r.get("route_ok")) / len(rows_out), 3),
        "index_sha256": sha(raw),
        "rows": rows_out,
        "elapsed_ms": round((time.time() - t0) * 1000),
        "limits": [
            "Requests name their registry, so this measures the chain, not open discovery; R21 covers discovery.",
            "Only five registries and 20 rows; table shapes are HTML Value/Name tables.",
            "The judge re-derives with the same parser family, so a systematic parser error could survive.",
            "No promotion: binding a value is evidence of a working chain, not of research quality.",
        ],
    }
    (HERE / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: out[k] for k in ("n", "passed", "pass_rate", "route_accuracy", "stages")}, indent=1))


if __name__ == "__main__":
    main()
