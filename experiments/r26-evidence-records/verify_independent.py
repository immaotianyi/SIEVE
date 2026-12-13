"""R26b — independent re-derivation of the R26 manifest with a different parser.

R26's judge shares the HTMLParser implementation with the chain, so a systematic
parser error could survive both sides. This verifier re-extracts every accepted
record with a regex-based row scanner (no HTMLParser, no shared helpers) directly
from the cached page bytes, and compares.

It is a second implementation, not an external authority: same author, same table
shape assumptions, same cache.
"""
from __future__ import annotations

import hashlib, html, json, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CACHE = REPO / "experiments/.pagecache"


def page_for(url):
    key = CACHE / (hashlib.sha256(url.encode()).hexdigest() + ".bin")
    return key.read_bytes()


def section_slice(doc, anchor):
    if not anchor:
        return doc
    m = re.search(r'id\s*=\s*"?%s"?' % re.escape(anchor), doc)
    if not m:
        return None
    rest = doc[m.end():]
    nxt = re.search(r'id\s*=\s*"?[A-Za-z0-9._-]+"?\s*>\s*<h2', rest)
    return rest[:nxt.start()] if nxt else rest


def rows_regex(fragment):
    """Regex row scanner: yields lists of cell texts."""
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", fragment, re.S | re.I):
        cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S | re.I)
        cells = [" ".join(html.unescape(re.sub(r"<[^>]+>", "", c)).split()) for c in cells]
        if cells:
            out.append(cells)
    return out


def rederive(page, anchor, value, name_col):
    frag = section_slice(page, anchor)
    if frag is None:
        return None, "anchor not found"
    # a registry section can hold several tables (registration-procedure summary first);
    # scan every table and keep those that contain the requested name column
    chunks = re.split(r"<table[^>]*>", frag, flags=re.I)[1:]
    candidates = []
    for ch in chunks:
        rows = rows_regex(ch)
        if not rows:
            continue
        hdr, body = rows[0], rows[1:]
        if name_col not in hdr:
            for i, r in enumerate(rows[:4]):
                if name_col in r:
                    hdr, body = r, rows[i + 1:]
                    break
            else:
                continue
        kc = hdr.index(name_col)
        hits = []
        for r in body:
            for c, cell in enumerate(r):
                if c != kc and re.fullmatch(r"\d{1,5}", cell) and int(cell) == value and kc < len(r):
                    hits.append(r[kc].strip())
                    break
        if hits:
            candidates.append(hits)
    if not candidates:
        return None, "no table maps the value"
    names = {n for c in candidates for n in c}
    if len(names) == 1:
        return names.pop(), "ok"
    return None, "ambiguous across tables: " + " | ".join(sorted(names))


def main():
    man = json.loads((HERE / "manifest.json").read_text())
    results = []
    for rec in man["records"]:
        if rec["verdict"] != "ACCEPTED":
            continue
        ev = rec["evidence"]
        page = page_for(ev["page_url"]).decode("utf-8", "replace")
        name, why = rederive(page, ev["anchor"], rec["value"], rec["name_column"])
        results.append({"set": rec["set"], "registry": rec["registry"], "value": rec["value"],
                        "expected": rec["expected"], "rederived": name, "why": why,
                        "agree": name == rec["expected"]})
    agree = sum(1 for r in results if r["agree"])
    out = {"id": "R26B-INDEPENDENT-REDERIVATION-01", "n": len(results), "agree": agree,
           "disagree": [r for r in results if not r["agree"]],
           "method": "regex <tr>/<td> scanner, no shared parser helpers",
           "limits": ["Same author and cache; second implementation, not an external authority."],
           "results": results}
    (HERE / "independent-rederivation.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"n": out["n"], "agree": out["agree"], "disagree": out["disagree"]}, indent=1))


if __name__ == "__main__":
    main()
