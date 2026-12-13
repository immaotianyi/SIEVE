"""R27b — second-implementation check of the v2 manifest.

Independent of run.py: chunks the page by splitting on `<div class=registry`,
scans rows with a regex `tr`/`td` reader, and never imports the chain's helpers.
Compares accepted records against its own re-derivation and reports disputable ones
that the chain accepted anyway.
"""
from __future__ import annotations

import hashlib, html as H, json, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CACHE = REPO / "experiments/.pagecache"


def page(url):
    return (CACHE / (hashlib.sha256(url.encode()).hexdigest() + ".bin")).read_bytes().decode("utf-8", "replace")


def chunks(doc):
    """Split the page on registry div markers, keeping the opening tag so the id survives."""
    parts = re.split(r"(?=<div[^>]*class=[\"']?registry)", doc, flags=re.I)
    out = {}
    for p in parts[1:]:
        m = re.match(r'<div[^>]*?id=["\']?([A-Za-z0-9._-]+)', p)
        if m:
            out.setdefault(m.group(1), []).append(p)
    return out


def rows(frag):
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", frag, re.S | re.I):
        cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S | re.I)
        out.append([" ".join(H.unescape(re.sub(r"<[^>]+>", "", c)).split()) for c in cells])
    return out


def names_for(frag, value, name_col):
    found = []
    for tbl in re.split(r"<table[^>]*>", frag, flags=re.I)[1:]:
        rws = rows(tbl)
        if not rws:
            continue
        hdr, body = rws[0], rws[1:]
        if name_col not in hdr:
            continue
        kc = hdr.index(name_col)
        for r in body:
            if kc < len(r) and any(re.fullmatch(r"\d{1,5}", c) and int(c) == value for i, c in enumerate(r) if i != kc):
                found.append(r[kc].strip())
                break
    return sorted(set(found))


def main():
    man = json.loads((HERE / "manifest-v2.json").read_text())
    out = []
    for rec in man["records"]:
        if rec["verdict"] != "ACCEPTED":
            continue
        doc = page(rec["evidence"]["page_url"])
        anc = rec["evidence"]["anchor"]
        frag = chunks(doc).get(anc, [doc])[0] if anc else doc
        ns = names_for(frag, rec["value"], rec["name_column"])
        agree = ns == [rec["expected"]]
        out.append({"set": rec["set"], "registry": rec["registry"], "value": rec["value"],
                    "expected": rec["expected"], "independent_names": ns, "agree": agree,
                    "reason": None if agree else ("ambiguous: " + " | ".join(ns) if len(ns) > 1 else "not found")})
    agree = sum(1 for r in out if r["agree"])
    doc = {"id": "R27B-SECOND-IMPLEMENTATION-01", "n": len(out), "agree": agree,
           "disagree": [r for r in out if not r["agree"]],
           "method": "registry-chunk split + regex row scanner, no shared helpers",
           "limits": ["Same author and cache; second implementation, not an external authority."]}
    (HERE / "independent-check.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"n": doc["n"], "agree": doc["agree"],
                      "disagree": [(r["registry"], r["reason"]) for r in doc["disagree"]]}, indent=1))


if __name__ == "__main__":
    main()
