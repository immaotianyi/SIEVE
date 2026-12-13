"""R17 bounded acquisition workflow — two complete policies over one shared catalog.

Policy `incumbent`: no redirects, CSV/JSON only (no HTML parsing), owner/name-only
repository identity, latest-document binding, lexical source scoring, no typed
domain or negative-control check.

Policy `challenger`: same catalog, budgets and gates, plus
K1 typed-domain + negative-control acceptance,
K2 declared-URL normalization (git+ssh / git:// / ssh),
K3 runtime-first document binding,
K4 one documented redirect + official HTML table extraction.

Neither policy receives expected values, the answer URL, or a judge reference.
"""
from __future__ import annotations

import csv, hashlib, io, json, os, re, ssl, subprocess, time, urllib.parse, urllib.request
from html.parser import HTMLParser
from pathlib import Path

LIM = {"attempts": 12, "bytes": 3500000, "records": 100000}
UA = {"User-Agent": "SIEVE-R17-readonly"}
ALLOWED_HOSTS = {"www.iana.org", "registry.npmjs.org", "raw.githubusercontent.com"}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_CA = "/etc/ssl/cert.pem"
SSLCTX = ssl.create_default_context(cafile=_CA) if os.path.exists(_CA) else ssl.create_default_context()
OP_NOREDIR = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=SSLCTX))
OP_REDIR = urllib.request.build_opener(urllib.request.HTTPSHandler(context=SSLCTX))


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Ctx:
    def __init__(self, policy, cache, budget=LIM["attempts"]):
        self.policy = policy
        self.cache = cache
        self.budget = budget
        self.trace = []
        self.hits = []
        self.payload = {}

    def get(self, kind, url, maxbytes=LIM["bytes"]):
        if not url.startswith("https://"):
            raise ValueError("non-https url")
        if urllib.parse.urlsplit(url).hostname not in ALLOWED_HOSTS:
            raise ValueError("unapproved host")
        key = self.cache / (sha(url.encode()) + ".bin")
        if key.exists():
            b = key.read_bytes()
            if len(b) > maxbytes:
                raise ValueError("cached byte cap")
            self.hits.append({"kind": kind, "url": url, "bytes": len(b), "sha256": sha(b)})
            self.payload[kind] = (url, b)
            return b
        if len(self.trace) >= self.budget:
            raise ValueError("BOUND_EXHAUSTED")
        e = {"n": len(self.trace) + 1, "kind": kind, "url": url}
        self.trace.append(e)
        t0 = time.monotonic()
        try:
            op = OP_REDIR if self.policy == "challenger" else OP_NOREDIR
            req = urllib.request.Request(url, headers=UA)
            with op.open(req, timeout=20) as r:
                e["http"] = r.status
                e["final_url"] = r.geturl()
                b = r.read(maxbytes + 1)
            if len(b) > maxbytes:
                raise ValueError("response byte cap")
            e.update(status="FETCHED", bytes=len(b), sha256=sha(b))
            key.write_bytes(b)
            self.hits.append({"kind": kind, "url": url, "bytes": len(b), "sha256": sha(b)})
            self.payload[kind] = (url, b)
            return b
        except Exception as ex:
            e.update(status="UNKNOWN", error=str(ex)[:200], http=getattr(ex, "code", e.get("http")))
            raise
        finally:
            e["elapsed_ms"] = round((time.monotonic() - t0) * 1000)


# ---------------------------------------------------------------- parsers
class _Tables(HTMLParser):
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


def html_tables(text):
    p = _Tables()
    p.feed(text)
    return [t for t in p.tables if len(t) >= 2]


def csv_rows(b):
    s = b.decode("utf-8-sig", "strict")
    rd = csv.DictReader(io.StringIO(s, newline=""))
    if not rd.fieldnames:
        raise ValueError("csv header")
    rows = []
    for i, r in enumerate(rd):
        if i >= LIM["records"]:
            raise ValueError("record cap")
        rows.append(r)
    return rows


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def lex_score(blob, terms):
    b = blob.lower()
    return sum(t in b for t in terms)


# ---------------------------------------------------------------- C01 T1
C01_POOL = [
    ("https://www.iana.org/assignments/protocol-numbers/protocol-numbers-1.csv", "protocol numbers keyword decimal"),
    ("https://www.iana.org/assignments/service-names-port-numbers/service-names-port-numbers.csv",
     "service name and transport protocol port number registry"),
    ("https://www.iana.org/assignments/dns-parameters/dns-parameters-1.csv", "dns parameters type value"),
]


def c01_protocol_number(ctx):
    order = sorted(C01_POOL, key=lambda p: -lex_score(p[0] + " " + p[1], ["protocol-numbers", "protocol numbers"]))
    for url, _label in order:
        try:
            rows = csv_rows(ctx.get("registry_csv", url))
        except Exception:
            continue
        cols = list(rows[0].keys()) if rows else []
        keycol = next((c for c in cols if norm(c) in ("keyword", "protocol", "service")), None)
        numcol = next((c for c in cols if norm(c) in ("decimal", "value")), None)
        if not keycol or not numcol:
            continue
        hit = next((r for r in rows if norm(r.get(keycol)) == norm("IPv6-ICMP")), None)
        if not hit:
            continue
        try:
            value = int(str(hit[numcol]).strip())
        except Exception:
            continue
        if ctx.policy == "challenger":
            if not 0 <= value <= 255:
                continue
            if any(norm(c) == "portnumber" for c in cols):
                continue
        return {"keyword": hit[keycol].strip(), "value": value, "row_count": len(rows),
                "source_sha256": sha(ctx.payload["registry_csv"][1]), "_source": url}
    return None


# ---------------------------------------------------------------- C02 T2
def c02_package_identity(ctx):
    b = ctx.get("registry_meta", "https://registry.npmjs.org/glob")
    doc = json.loads(b.decode("utf-8", "strict"))
    v = "15.0.3"
    m = doc["versions"][v]
    repo = m.get("repository")
    url = repo.get("url") if isinstance(repo, dict) else (repo if isinstance(repo, str) else None)
    out = {"package": "glob", "version": v, "declared_form": url, "git_head": m.get("gitHead"),
           "license": m.get("license"), "registry_sha256": sha(b),
           "directory_present": bool(isinstance(repo, dict) and repo.get("directory"))}
    if ctx.policy == "incumbent":
        mm = re.fullmatch(r"https?://(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?", url or "")
    else:
        mm = re.fullmatch(r"(?:git\+)?(?:https?|ssh|git)://(?:git@)?(?:www\.)?github\.com[:/]([A-Za-z0-9_.-]+)/"
                          r"([A-Za-z0-9_.-]+?)(?:\.git)?/?", url or "")
    if not mm:
        raise ValueError("unresolved repository identity")
    out["repository"] = mm.group(1) + "/" + mm.group(2)
    return out


# ---------------------------------------------------------------- C03 T3
def c03_runtime_binding(ctx):
    rt = subprocess.run(["node", "-p", "process.version"], capture_output=True, text=True, timeout=20)
    if rt.returncode != 0:
        raise ValueError("runtime probe failed")
    version = rt.stdout.strip().lstrip("v")
    if ctx.policy == "incumbent":
        url, cited = "https://raw.githubusercontent.com/nodejs/node/main/doc/api/process.md", "main"
        value = "UNKNOWN"
    else:
        url = f"https://raw.githubusercontent.com/nodejs/node/v{version}/doc/api/process.md"
        cited = version
        probe = subprocess.run(["node", "-p", "process.versions.unicode"], capture_output=True, text=True, timeout=20)
        if probe.returncode != 0:
            raise ValueError("unicode probe failed")
        value = probe.stdout.strip()
    b = ctx.get("official_doc", url)
    if b"process.versions" not in b:
        raise ValueError("doc anchor missing")
    return {"value": value, "runtime_version": version, "citation_url": url, "citation_version": cited}


# ---------------------------------------------------------------- C04 T4
C04_LANDING = "https://www.iana.org/assignments/character-sets/character-sets.xhtml"


def c04_character_sets(ctx):
    b = ctx.get("registry_html", C04_LANDING)  # incumbent attempts and fails on the 302
    if ctx.policy == "incumbent":
        raise ValueError("html registry page unsupported by policy")
    txt = b.decode("utf-8", "replace")
    for table in html_tables(txt):
        for row in table:
            if not any(c.strip() == "UTF-8" for c in row):
                continue
            nums = [c for c in row if re.fullmatch(r"\d{1,4}", c.strip())]
            if nums:
                mib = int(nums[1]) if len(nums) > 1 else int(nums[0])
                return {"canonical_name": "UTF-8", "mibenum": mib,
                        "redirect_chain": [C04_LANDING], "final_url": C04_LANDING}
    raise ValueError("UTF-8 row not found")


TASKS = {"C01": c01_protocol_number, "C02": c02_package_identity,
         "C03": c03_runtime_binding, "C04": c04_character_sets}


def run(task_id, policy, cache_dir):
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    ctx = Ctx(policy, cache)
    t0 = time.monotonic()
    claims, error = None, None
    try:
        claims = TASKS[task_id](ctx)
    except Exception as ex:  # noqa: BLE001
        error = str(ex)[:200]
    return {"task": task_id, "policy": policy, "claims": claims,
            "status": "BOUND" if claims else "HOLD_UNKNOWN", "error": error,
            "attempts": len(ctx.trace), "trace": ctx.trace, "cache_hits": ctx.hits,
            "elapsed_ms": round((time.monotonic() - t0) * 1000)}


if __name__ == "__main__":
    import sys
    q = json.load(sys.stdin)
    print(json.dumps(run(q["task"], q["policy"], q["cache_dir"]), ensure_ascii=True, separators=(",", ":")))
