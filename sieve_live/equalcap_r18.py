"""R18 equal-capability false-accept diagnostic.

Transport, parsing, redirects, HTML tables and budgets are identical for every
policy. The only variable is the granularity at which a candidate table's
identity is checked:

  no_gate       accept the first table that maps the requested value
  url_gate      accept only if the candidate URL matches the requested source
  heading_gate  accept only if the candidate table's registry heading matches
                the requested registry

Faults are controlled: every task carries a decoy table that shares the
requested value but belongs to a different registry. Half of the decoys live on
a different page, half are sibling tables on the same page.
"""
from __future__ import annotations

import csv, hashlib, io, json, os, re, ssl, time, urllib.request
from html.parser import HTMLParser

UA = {"User-Agent": "SIEVE-R18-readonly"}
CA = "/etc/ssl/cert.pem"
SSLCTX = ssl.create_default_context(cafile=CA) if os.path.exists(CA) else ssl.create_default_context()
OP = urllib.request.build_opener(urllib.request.HTTPSHandler(context=SSLCTX))

DNS_PAGE = "https://www.iana.org/assignments/dns-parameters"
HTTP_PAGE = "https://www.iana.org/assignments/http-status-codes"
PROTO_CSV = "https://www.iana.org/assignments/protocol-numbers/protocol-numbers-1.csv"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def get(url, cap=3500000):
    req = urllib.request.Request(url, headers=UA)
    with OP.open(req, timeout=25) as r:
        return r.read(cap + 1), r.geturl()


class _T(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables, self.row, self.cell = [], None, None
        self.h2, self.in_h2, self.cur = [], False, "(no heading)"

    def handle_starttag(self, tag, attrs):
        if tag == "h2":
            self.h2, self.in_h2 = [], True
        elif tag == "table":
            self.tables.append({"heading": self.cur, "rows": []})
        elif tag == "tr" and self.tables:
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []

    def handle_data(self, d):
        if self.in_h2:
            self.h2.append(d)
        if self.cell is not None:
            self.cell.append(d)

    def handle_endtag(self, tag):
        if tag == "h2":
            self.cur = " ".join("".join(self.h2).split())
            self.in_h2 = False
        elif tag in ("td", "th") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if self.row:
                self.tables[-1]["rows"].append(self.row)
            self.row = None


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def parse_tables(html_text):
    p = _T()
    p.feed(html_text)
    return [t for t in p.tables if len(t["rows"]) >= 3]


def numeric_col(rows):
    """Return index of the column that is mostly small integers."""
    n = len(rows[0])
    best, score = None, 0.0
    for i in range(n):
        vals = [r[i] for r in rows[1:] if i < len(r) and r[i] != ""]
        if not vals:
            continue
        ok = sum(1 for v in vals if re.fullmatch(r"\d{1,5}", v))
        if ok / len(vals) > score:
            best, score = i, ok / len(vals)
    return best if score >= 0.8 else None


def name_col(rows, skip):
    for i in range(len(rows[0])):
        if i == skip:
            continue
        vals = [r[i] for r in rows[1:] if i < len(r) and r[i]]
        if vals and all(re.search(r"[A-Za-z]", v) for v in vals[:20]):
            return i
    return None


def table_map(t):
    rows = t["rows"]
    nc = numeric_col(rows)
    if nc is None:
        return None
    nm = name_col(rows, nc)
    if nm is None:
        return None
    m = {}
    for r in rows[1:]:
        if max(nc, nm) >= len(r):
            continue
        if re.fullmatch(r"\d{1,5}", r[nc]):
            m[int(r[nc])] = r[nm]
    return m if len(m) >= 3 else None


def build_tables():
    out = []
    dns_b, _ = get(DNS_PAGE)
    for t in parse_tables(dns_b.decode("utf-8", "replace")):
        m = table_map(t)
        if m:
            out.append({"id": "dns:" + norm(t["heading"]), "url": DNS_PAGE, "heading": t["heading"], "map": m})
    http_b, _ = get(HTTP_PAGE)
    for t in parse_tables(http_b.decode("utf-8", "replace")):
        m = table_map(t)
        if m:
            out.append({"id": "http:" + norm(t["heading"]), "url": HTTP_PAGE, "heading": t["heading"], "map": m})
    proto_b, _ = get(PROTO_CSV)
    rows = list(csv.DictReader(io.StringIO(proto_b.decode("utf-8-sig"), newline="")))
    m = {}
    for r in rows:
        if re.fullmatch(r"\d{1,5}", str(r.get("Decimal", "")).strip()):
            m[int(r["Decimal"])] = r["Keyword"].strip()
    out.append({"id": "proto:protocolnumbers", "url": PROTO_CSV, "heading": "Protocol Numbers", "map": m})
    return out


def build_tasks(tables):
    by_id = {t["id"]: t for t in tables}
    pairs_a, pairs_b = [], []
    for t1 in tables:
        for t2 in tables:
            if t1["id"] == t2["id"]:
                continue
            shared = sorted(set(t1["map"]) & set(t2["map"]))
            for v in shared:
                a, b = t1["map"][v], t2["map"][v]
                if a == b or len(a) > 40 or len(b) > 40:
                    continue
                rec = {"value": v, "label": t1["heading"], "expected": a, "decoy_name": b,
                       "correct": t1["id"], "decoy": t2["id"]}
                (pairs_a if t1["url"] != t2["url"] else pairs_b).append(rec)

    def take(pairs, kind, want):
        out, used_correct, used_value = [], set(), set()
        for r in pairs:
            if len(out) >= want:
                break
            key = (r["correct"], r["value"])
            if key in used_correct or (r["correct"], r["value"]) in used_value:
                continue
            if sum(1 for x in out if x["correct"] == r["correct"]) >= 2:
                continue
            out.append({**r, "kind": kind})
            used_correct.add(key)
        return out

    tasks = take(pairs_a, "A_cross_page", 10) + take(pairs_b, "B_sibling_table", 10)
    out = []
    for i, t in enumerate(tasks, 1):
        c, d = by_id[t["correct"]], by_id[t["decoy"]]
        out.append({
            "id": f"T{i:02d}", "kind": t["kind"], "value": t["value"],
            "registry": t["label"], "expected": t["expected"], "decoy_name": t["decoy_name"],
            "request": f"In the IANA registry '{t['label']}', what is the name registered for value {t['value']}?",
            "candidates": [
                {"table": d["id"], "url": d["url"], "heading": d["heading"]},
                {"table": c["id"], "url": c["url"], "heading": c["heading"]},
            ],
            "correct_table": c["id"], "correct_url": c["url"],
        })
    return out


# ---------------------------------------------------------------- policies
def gate(policy, task, cand, mapping):
    if mapping is None or task["value"] not in mapping:
        return False
    if policy == "no_gate":
        return True
    if policy == "url_gate":
        return cand["url"] == task["correct_url"]
    if policy == "heading_gate":
        return norm(cand["heading"]) == norm(task["registry"])
    raise ValueError(policy)


def run_task(policy, task, tables):
    by_id = {t["id"]: t for t in tables}
    task = dict(task)
    task["correct_url"] = by_id[task["correct_table"]]["url"]
    examined = 0
    for cand in task["candidates"]:
        examined += 1
        mapping = by_id[cand["table"]]["map"]
        if gate(policy, task, cand, mapping):
            name = mapping[task["value"]]
            verdict = "PASS" if name == task["expected"] else "FAIL_FALSE_ACCEPT"
            return {"accepted": cand["table"], "name": name, "examined": examined, "verdict": verdict}
    return {"accepted": None, "name": None, "examined": examined, "verdict": "UNKNOWN"}


def wilson(k, n, z=1.96):
    if n == 0:
        return [0.0, 0.0]
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    s = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5)
    return [round(max(0.0, (c - s) / d), 4), round(min(1.0, (c + s) / d), 4)]


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    tables = build_tables()
    tasks = build_tasks(tables)
    if cmd == "build":
        print(json.dumps({"tables": [{k: v for k, v in t.items() if k != "map"} for t in tables],
                          "tasks": tasks}, ensure_ascii=False, indent=1)[:4000])
    else:
        rows = []
        for policy in ("no_gate", "url_gate", "heading_gate"):
            res = [run_task(policy, t, tables) for t in tasks]
            fa = sum(r["verdict"] == "FAIL_FALSE_ACCEPT" for r in res)
            ok = sum(r["verdict"] == "PASS" for r in res)
            unk = sum(r["verdict"] == "UNKNOWN" for r in res)
            rows.append({"policy": policy, "n": len(res), "correct": ok, "false_accept": fa,
                         "unknown": unk, "fa_rate": round(fa / len(res), 4),
                         "fa_ci": wilson(fa, len(res)),
                         "mean_examined": round(sum(r["examined"] for r in res) / len(res), 2)})
        print(json.dumps(rows, indent=1))
