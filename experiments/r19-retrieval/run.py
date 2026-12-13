"""R19 — retrieval yield of a lexical router over the real IANA registry index.

Channel: the official IANA "Protocol Registries" index (2,861 links, 2,857 unique).
Question: given a request that does not name the answer, how often does a
deterministic router put the correct registry in the top-k?

Two routers, same index and same scoring family:
  name_only : score only the visible link text
  fielded   : score link text plus the anchor slug and page path

Two request levels, frozen before the run:
  verbatim    : the registry name appears in the request
  paraphrase  : the registry is described, not named

No model, no embeddings, no network calls beyond the index itself.
"""
from __future__ import annotations

import json, math, os, re, ssl, time, urllib.request
from pathlib import Path

UA = {"User-Agent": "SIEVE-R19-readonly"}
CA = "/etc/ssl/cert.pem"
CTX = ssl.create_default_context(cafile=CA) if os.path.exists(CA) else ssl.create_default_context()
OP = urllib.request.build_opener(urllib.request.HTTPSHandler(context=CTX))
INDEX = "https://www.iana.org/assignments"

STOP = set("""a an the of for and or in on to by with from is are be as at which what where who
does do iana register registered registration registry value values name names list lists
protocol protocols number numbers ietf internet assigned assignment""".split())

TARGETS = [
    ("HTTP Status Codes", ["/assignments/http-status-codes#http-status-codes-1"], "numeric codes returned by web servers together with their reason phrases"),
    ("DNS RCODEs", ["/assignments/dns-parameters#dns-parameters-6"], "error and status results returned in DNS responses"),
    ("DNS CLASSes", ["/assignments/dns-parameters#dns-parameters-2"], "the class field values carried in DNS resource records"),
    ("Resource Record (RR) TYPEs", ["/assignments/dns-parameters#dns-parameters-4"], "record types such as address records or mail exchange records"),
    ("DNS OpCodes", ["/assignments/dns-parameters#dns-parameters-5"], "the operation codes carried in DNS message headers"),
    ("Extended DNS Error Codes", ["/assignments/dns-parameters#extended-dns-error-codes"], "extended error information attached to DNS responses"),
    ("DNS EDNS0 Option Codes (OPT)", ["/assignments/dns-parameters#dns-parameters-11"], "optional pseudo record codes carried in DNS queries"),
    ("Character Sets", ["/assignments/character-sets#character-sets-1", "/assignments/character-sets"], "text encodings together with their MIB identifiers"),
    ("Media Types", ["/assignments/media-types"], "file content types used on the web"),
    ("Service Name and Transport Protocol Port Number Registry", ["/assignments/service-names-port-numbers"], "which port numbers are assigned to which network services"),
    ("TLS Cipher Suites", ["/assignments/tls-parameters#tls-parameters-4"], "encryption suites negotiated during a TLS handshake"),
    ("TLS ExtensionType Values", ["/assignments/tls-extensiontype-values#tls-extensiontype-values-1"], "extension identifiers used in TLS hello messages"),
    ("TLS SignatureScheme", ["/assignments/tls-parameters#tls-signaturescheme"], "signature algorithm identifiers used by TLS"),
    ("HTTP Method Registry", ["/assignments/http-methods#methods"], "verbs such as GET and POST used in HTTP requests"),
    ("syslog Message Facilities", ["/assignments/syslog-parameters#syslog-parameters-1"], "facility numbers carried in syslog messages"),
    ("syslog Message Severities", ["/assignments/syslog-parameters#syslog-parameters-2"], "severity levels carried in syslog messages"),
    ("syslog Version Values", ["/assignments/syslog-parameters#syslog-parameters-3"], "version numbers used in syslog protocol headers"),
    ("TLSA Certificate Usages", ["/assignments/dane-parameters#certificate-usages"], "association usage values for TLSA certificate records"),
    ("HTTP Alt-Svc Parameter Registry", ["/assignments/http-alt-svc-parameters#alt-svc-parameters"], "parameters used with alternative service response headers"),
    ("BRSKI Well-Known URIs", ["/assignments/brski-parameters#brski-well-known-uris"], "well known URI paths defined for BRSKI bootstrapping"),
]


def get(url, cap=3500000):
    req = urllib.request.Request(url, headers=UA)
    with OP.open(req, timeout=30) as r:
        return r.read(cap + 1), r.geturl()


def tok(s):
    return [w for w in re.split(r"[^a-z0-9]+", s.lower()) if w and w not in STOP and len(w) > 1]


def parse_index(html):
    raw = re.findall(r'<a[^>]+href=["\']?(/assignments/[^"\'>\s]+)["\']?[^>]*>(.*?)</a>', html, re.S)
    out, seen = [], set()
    for u, t in raw:
        text = " ".join(re.sub(r"<[^>]+>", "", t).split())
        if not text or (u, text) in seen:
            continue
        seen.add((u, text))
        out.append({"url": u, "text": text})
    return out


def build_router(links):
    docs = []
    for l in links:
        parts = re.split(r"[/#_-]", l["url"])
        docs.append({"link": l, "name": set(tok(l["text"])), "field": set(tok(l["text"] + " " + " ".join(parts)))})
    df = {}
    for d in docs:
        for w in d["field"]:
            df[w] = df.get(w, 0) + 1
    n = len(docs)
    idf = {w: math.log((n + 1) / (c + 0.5)) for w, c in df.items()}
    return docs, idf


def rank(docs, idf, query, fielded):
    q = set(tok(query))
    scored = []
    for d in docs:
        toks = d["field"] if fielded else d["name"]
        s = sum(idf.get(w, 0.0) for w in q & toks)
        if s > 0:
            scored.append((s, -len(d["link"]["text"]), d["link"]["url"], d["link"]["text"]))
    scored.sort(reverse=True)
    return scored


def hit(scored, targets, k):
    want = set(targets)
    for i, (_, _, url, _) in enumerate(scored[:k]):
        if url in want:
            return i + 1
    return None


def ci(k, n, z=1.96):
    if n == 0:
        return [0.0, 0.0]
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    s = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5)
    return [round(max(0.0, (c - s) / d), 3), round(min(1.0, (c + s) / d), 3)]


def main():
    t0 = time.time()
    raw, final = get(INDEX)
    links = parse_index(raw.decode("utf-8", "replace"))
    docs, idf = build_router(links)

    requests = []
    for name, urls, para in TARGETS:
        requests.append({"id": f"V-{name[:18]}", "level": "verbatim", "target": urls, "name": name,
                         "text": f"Where does IANA register the {name}?"})
        requests.append({"id": f"P-{name[:18]}", "level": "paraphrase", "target": urls, "name": name,
                         "text": f"I need the official IANA registry for {para}."})

    rows = []
    for r in requests:
        for router in ("name_only", "fielded"):
            scored = rank(docs, idf, r["text"], router == "fielded")
            rows.append({**r, "router": router,
                         "hit@1": hit(scored, r["target"], 1),
                         "hit@3": hit(scored, r["target"], 3),
                         "hit@5": hit(scored, r["target"], 5),
                         "top1": scored[0][3] if scored else None,
                         "top1_url": scored[0][2] if scored else None})

    summary = {}
    for router in ("name_only", "fielded"):
        for level in ("verbatim", "paraphrase"):
            sub = [x for x in rows if x["router"] == router and x["level"] == level]
            h1 = sum(1 for x in sub if x["hit@1"])
            h3 = sum(1 for x in sub if x["hit@3"])
            h5 = sum(1 for x in sub if x["hit@5"])
            summary[f"{router}:{level}"] = {
                "n": len(sub), "hit@1": h1, "hit@3": h3, "hit@5": h5,
                "hit@1_rate": round(h1 / len(sub), 3), "hit@1_ci": ci(h1, len(sub)),
                "mrr": round(sum(1 / x["hit@1"] for x in sub if x["hit@1"]) / len(sub), 3)}

    out = {
        "id": "R19-RETRIEVAL-YIELD-01",
        "channel": {"url": final, "links": len(links), "unique_paths": len({l["url"].split("#")[0] for l in links})},
        "index_sha256": __import__("hashlib").sha256(raw).hexdigest(),
        "design": {"routers": ["name_only", "fielded"], "levels": ["verbatim", "paraphrase"],
                   "scoring": "idf-weighted binary token overlap; tie-break shorter link text",
                   "frozen_before_run": True},
        "summary": summary,
        "rows": rows,
        "limits": [
            "Only one channel (the IANA index) and one router family; no embeddings, no model, no query expansion.",
            "Paraphrases were authored by the same agent that wrote the routers, so they may be systematically easy or hard.",
            "hit@k measures registry location only; it does not measure value extraction or claim binding.",
            "No promotion: locating a registry is not evidence of capability.",
        ],
        "elapsed_ms": round((time.time() - t0) * 1000),
    }
    dest = Path(__file__).resolve().parent
    (dest / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"channel": out["channel"], "summary": summary}, indent=1))


if __name__ == "__main__":
    main()
