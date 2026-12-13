"""Independent adjudicator for the R17 calibration round.

Builds expected values from pinned official bytes and own-runtime probes, then
compares them with an arm's claims. It never trusts an arm's citation to decide
correctness and never rewrites an arm's output.
"""
from __future__ import annotations

import csv, io, json, os, re, ssl, subprocess, urllib.parse, urllib.request
from html.parser import HTMLParser

UA = {"User-Agent": "SIEVE-R17-judge"}


def _get(url, allow_redirect=True, cap=3500000):
    class NR(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    ca = "/etc/ssl/cert.pem"
    ctx = ssl.create_default_context(cafile=ca) if os.path.exists(ca) else ssl.create_default_context()
    h = urllib.request.HTTPSHandler(context=ctx)
    op = urllib.request.build_opener(h) if allow_redirect else urllib.request.build_opener(NR(), h)
    last = None
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers=UA)
            with op.open(req, timeout=25) as r:
                return r.read(cap + 1), r.geturl()
        except Exception as ex:  # noqa: BLE001
            last = ex
            if attempt == 0:
                import time as _t
                _t.sleep(1.5)
    raise last


class _T(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables, self.row, self.cell = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append([])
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


def _tables(text):
    p = _T()
    p.feed(text)
    return [t for t in p.tables if len(t) >= 2]


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def expected(task):
    if task == "C01":
        b, final = _get("https://www.iana.org/assignments/protocol-numbers/protocol-numbers-1.csv")
        rows = list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"), newline="")))
        hit = next(r for r in rows if _norm(r.get("Keyword")) == _norm("IPv6-ICMP"))
        return {"keyword": hit["Keyword"], "value": int(hit["Decimal"]), "row_count": len(rows)}
    if task == "C02":
        b, _ = _get("https://registry.npmjs.org/glob")
        d = json.loads(b)
        v = "15.0.3"
        m = d["versions"][v]
        url = m["repository"]["url"]
        mm = re.fullmatch(r"(?:git\+)?(?:https?|ssh|git)://(?:git@)?github\.com[:/]([^/]+)/(.+?)(?:\.git)?/?", url)
        return {"package": "glob", "repository": mm.group(1) + "/" + mm.group(2), "git_head": m["gitHead"],
                "license": m["license"], "directory_present": False}
    if task == "C03":
        ver = subprocess.run(["node", "-p", "process.version"], capture_output=True, text=True, check=True).stdout.strip().lstrip("v")
        uni = subprocess.run(["node", "-p", "process.versions.unicode"], capture_output=True, text=True, check=True).stdout.strip()
        return {"value": uni, "runtime_version": ver}
    if task == "C04":
        b, final = _get("https://www.iana.org/assignments/character-sets/character-sets.xhtml")
        for t in _tables(b.decode("utf-8", "replace")):
            for row in t:
                if any(c.strip() == "UTF-8" for c in row):
                    nums = [c for c in row if re.fullmatch(r"\d{1,4}", c.strip())]
                    if nums:
                        return {"canonical_name": "UTF-8", "mibenum": int(nums[1] if len(nums) > 1 else nums[0]),
                                "final_url": final}
        raise RuntimeError("expected UTF-8 row not found")
    raise ValueError("unknown task")


def judge(task, arm):
    exp = expected(task)
    c = arm.get("claims")
    if not c:
        return {"task": task, "policy": arm["policy"], "status": "UNKNOWN",
                "reason": arm.get("error") or "no claims", "expected": exp}
    checks = {}
    if task == "C01":
        checks["value"] = c.get("value") == exp["value"]
        checks["keyword"] = _norm(c.get("keyword")) == _norm(exp["keyword"])
    elif task == "C02":
        checks["repository"] = c.get("repository") == exp["repository"]
        checks["git_head"] = c.get("git_head") == exp["git_head"]
        checks["license"] = c.get("license") == exp["license"]
    elif task == "C03":
        checks["value"] = str(c.get("value")) == str(exp["value"])
        checks["citation_version"] = str(c.get("citation_version")) == str(exp["runtime_version"])
    elif task == "C04":
        checks["mibenum"] = c.get("mibenum") == exp["mibenum"]
        checks["canonical_name"] = _norm(c.get("canonical_name")) == _norm(exp["canonical_name"])
    ok = all(checks.values())
    return {"task": task, "policy": arm["policy"], "status": "PASS" if ok else "FAIL",
            "checks": checks, "expected": exp, "claimed": c}
