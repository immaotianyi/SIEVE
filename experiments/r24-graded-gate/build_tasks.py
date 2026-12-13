"""Build the R24 fresh-holdout task set from six IANA registries not used in R18/R22/R23.

Ground truth is the row printed from the official page with an explicitly chosen
name column; the file records the raw row so a reviewer can check it by eye.
"""
from __future__ import annotations

import importlib.util, json, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
spec = importlib.util.spec_from_file_location("r23", REPO / "experiments/r23-paraphrase-chain/run.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

# registry heading -> (name column header, number of values to take)
TARGETS = {
    "syslog Message Severities": ("Severity", 3),
    "syslog Message Facilities": ("Facility", 3),
    "Character Sets": ("Preferred MIME Name", 3),
    "TLS ExtensionType Values": ("Extension Name", 3),
    "Service Name and Transport Protocol Port Number Registry": ("Service Name", 3),
}


def main():
    raw, _ = m.get(m.INDEX)
    links = m.parse_index(raw.decode("utf-8", "replace"))
    anchor = {}
    for l in links:
        anchor.setdefault(l["text"], l["url"])

    tasks = []
    for reg, (name_col, take) in TARGETS.items():
        a = anchor[reg]
        path, _, anc = a.partition("#")
        url = "https://www.iana.org" + path
        b, _ = m.get(url)
        heading, tables = m.section(b.decode("utf-8", "replace"), anc)
        tab = sorted(tables, key=len, reverse=True)[0]
        hdr = tab[0]
        ncol = next(c for c, h in enumerate(hdr) if re.fullmatch(r"Numerical Code|Port Number|MIBenum|Value|Decimal", h.strip()))
        kcol = next(c for c, h in enumerate(hdr) if h.strip() == name_col)
        picked = 0
        for row in tab[1:]:
            if picked >= take or max(ncol, kcol) >= len(row):
                continue
            if not re.fullmatch(r"\d{1,5}", row[ncol]) or not row[kcol].strip():
                continue
            port = int(row[ncol])
            if reg.startswith("Service Name"):
                # keep ports that appear exactly once in this table so the row is unambiguous
                if sum(1 for r in tab[1:] if ncol < len(r) and r[ncol] == str(port)) != 1:
                    continue
            tasks.append({"registry": reg, "anchor": a, "page_url": url, "heading": heading,
                          "value": port, "expected": row[kcol].strip(), "name_column": name_col,
                          "header": hdr, "row": row})
            picked += 1
        print(reg, "->", picked, "tasks")

    doc = {"id": "R24-TASKS-01", "fresh_relative_to": ["R18", "R22", "R23"],
           "construction": "official row printed from the page; name column chosen explicitly; raw row retained for review",
           "n": len(tasks), "tasks": tasks}
    (HERE / "tasks.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    for t in tasks:
        print(f'  {t["registry"][:34]:36s} {t["value"]:>5} -> {t["expected"][:34]}')
    print("total", len(tasks))


if __name__ == "__main__":
    main()
