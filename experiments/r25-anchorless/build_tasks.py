"""Build the R25 fresh set: five registries never used in R18/R22/R23/R24.

Four are section registries (anchored) and one — Power State Sets — is a page-level
registry with no anchor, which is the case the fallback claim is meant to handle.
"""
from __future__ import annotations

import importlib.util, json, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
spec = importlib.util.spec_from_file_location("r23", REPO / "experiments/r23-paraphrase-chain/run.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

TARGETS = {
    "Power State Sets": ("Name", 3),
    "Address Family Numbers": ("Description", 3),
    "TLS Alerts": ("Description", 3),
    "RADIUS Attribute Types": ("Description", 3),
    "BOOTP Vendor Extensions and DHCP Options": ("Name", 3),
}
NUM = re.compile(r"Value|Number|Tag|ID|Code")


def get_retry(url, tries=4):
    import time
    last = None
    for i in range(tries):
        try:
            return m.get(url)
        except Exception as ex:  # noqa: BLE001
            last = ex
            time.sleep(2.0 * (i + 1))
    raise last


def page_title(html):
    h = re.search(r"<title>(.*?)</title>", html, re.S)
    return " ".join(h.group(1).split()) if h else ""


def main():
    try:
        raw, _ = get_retry(m.INDEX)
    except Exception:
        from pathlib import Path as _P
        raw = _P("/tmp/idx.html").read_bytes()
        print("index: falling back to cached /tmp/idx.html")
    links = m.parse_index(raw.decode("utf-8", "replace"))
    anchor = {}
    for l in links:
        anchor.setdefault(l["text"], l["url"])

    tasks = []
    for reg, (name_col, take) in TARGETS.items():
        u = anchor[reg]
        path, _, anc = u.partition("#")
        url = "https://www.iana.org" + path
        b, _ = get_retry(url)
        html = b.decode("utf-8", "replace")
        if anc:
            heading, tables = m.section(html, anc)
            id_source, identity = "section_heading", heading
        else:
            p = m._T()
            p.feed(html)
            tables = [t for t in p.tables if len(t) >= 3]
            identity = page_title(html)
            id_source = "page_title"
        tab = None
        for cand in sorted(tables, key=len, reverse=True):
            hdr = [h.strip() for h in cand[0]]
            if name_col in hdr and any(NUM.fullmatch(h) for h in hdr):
                tab = cand
                break
        if tab is None:
            print("SKIP", reg)
            continue
        hdr = [h.strip() for h in tab[0]]
        ncol = next(i for i, h in enumerate(hdr) if NUM.fullmatch(h))
        kcol = hdr.index(name_col)
        picked = 0
        for row in tab[1:]:
            if picked >= take or max(ncol, kcol) >= len(row):
                continue
            if not re.fullmatch(r"\d{1,5}", row[ncol]) or not row[kcol].strip():
                continue
            tasks.append({"registry": reg, "anchor": anc, "page_url": url, "id_source": id_source,
                          "identity_text": identity, "value": int(row[ncol]),
                          "expected": row[kcol].strip(), "name_column": name_col,
                          "header": hdr, "row": row})
            picked += 1
        print(reg, "->", picked, "tasks", "| identity:", identity[:60])

    doc = {"id": "R25-TASKS-01", "fresh_relative_to": ["R18", "R22", "R23", "R24"],
           "construction": "official row printed from the page; name column chosen explicitly; raw row retained",
           "n": len(tasks), "tasks": tasks}
    (HERE / "tasks.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    for t in tasks:
        print(f'  {t["registry"][:36]:38s} {t["value"]:>4} -> {t["expected"][:36]}')
    print("total", len(tasks))


if __name__ == "__main__":
    main()
