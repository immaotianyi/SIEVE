"""R20 — vocabulary bridging on the frozen R19 requests.

Baseline reproduction: R19 `name_only` router (IDF-weighted binary token overlap
over the IANA index link texts, exact anchor match).

Bridging methods, all derived from the index itself except the last:
  M1 stem        light suffix folding (plural, -ies, -es, -ing, -ed)
  M2 cooccur     M1 plus token expansion from an index-derived co-occurrence table
                 (tokens that appear in the same registry title)
  M3 ngram       character 4-gram TF-IDF cosine over link text plus anchor slug
  M4 oracle      hand-written expansion built from the target name (UPPER BOUND
                 only; it reads the answer, so it is not a deployable method)

Everything is deterministic and offline apart from one index fetch.
"""
from __future__ import annotations

import hashlib, json, math, os, re, ssl, time, urllib.request
from collections import Counter, defaultdict
from pathlib import Path

UA = {"User-Agent": "SIEVE-R20-readonly"}
CA = "/etc/ssl/cert.pem"
CTX = ssl.create_default_context(cafile=CA) if os.path.exists(CA) else ssl.create_default_context()
OP = urllib.request.build_opener(urllib.request.HTTPSHandler(context=CTX))
INDEX = "https://www.iana.org/protocols"
OUT = Path(__file__).resolve().parent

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


def tok(s, do_stem=True):
    out = []
    for w in re.split(r"[^a-z0-9]+", s.lower()):
        if not w or w in STOP or len(w) < 2:
            continue
        out.append(stem(w) if do_stem else w)
    return out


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
        out.append({"url": u, "text": text})
    return out


def build(docs):
    df = Counter()
    for d in docs:
        for w in d["tokens"]:
            df[w] += 1
    n = len(docs)
    idf = {w: math.log((n + 1) / (c + 0.5)) for w, c in df.items()}
    # index-derived co-occurrence: tokens sharing a registry title
    co = defaultdict(Counter)
    for d in docs:
        ts = sorted(d["tokens"])
        for i, a in enumerate(ts):
            for b in ts[i + 1:]:
                co[a][b] += 1
                co[b][a] += 1
    return idf, co


def rank_binary(docs, idf, query_tokens, extra=None, extra_w=0.45):
    q = list(query_tokens)
    if extra:
        q += [(t, extra_w) for t in extra]
    weights = {}
    for item in q:
        t, w = item if isinstance(item, tuple) else (item, 1.0)
        weights[t] = max(weights.get(t, 0.0), w)
    scored = []
    for d in docs:
        s = sum(idf.get(t, 0.0) * w for t, w in weights.items() if t in d["tokens"])
        if s > 0:
            scored.append((s, -len(d["text"]), d["url"]))
    scored.sort(reverse=True)
    return [x[2] for x in scored]


def rank_ngram(docs, query, k=4):
    def grams(s):
        s = " " + re.sub(r"[^a-z0-9]+", " ", s.lower()) + " "
        return Counter(s[i:i + k] for i in range(len(s) - k + 1))
    qg = grams(query)
    qn = math.sqrt(sum(v * v for v in qg.values())) or 1.0
    scored = []
    for d in docs:
        dg = d["grams"]
        dn = d["gramnorm"] or 1.0
        dot = sum(v * dg.get(g, 0) for g, v in qg.items())
        if dot:
            scored.append((dot / (qn * dn), -len(d["text"]), d["url"]))
    scored.sort(reverse=True)
    return [x[2] for x in scored]


def hit(urls, targets, k):
    for i, u in enumerate(urls[:k]):
        if u in targets:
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
    r19 = json.loads((Path(__file__).resolve().parents[1] / "r19-retrieval/results.json").read_text())
    seen, tasks = set(), []
    for r in r19["rows"]:
        key = (r["id"], r["level"])
        if key in seen:
            continue
        seen.add(key)
        tasks.append({"id": r["id"], "level": r["level"], "text": r["text"],
                      "target": r["target"], "name": r["name"]})
    assert len(tasks) == 40

    raw, final = get(INDEX)
    links = parse_index(raw.decode("utf-8", "replace"))
    docs_raw, docs = [], []
    for l in links:
        field = l["text"] + " " + l["url"].split("#")[-1].replace("-", " ")
        docs_raw.append({"url": l["url"], "text": l["text"], "tokens": tok(l["text"], do_stem=False)})
        d = {"url": l["url"], "text": l["text"], "tokens": tok(field)}
        grams = Counter()
        s = " " + re.sub(r"[^a-z0-9]+", " ", (l["text"] + " " + l["url"]).lower()) + " "
        for i in range(len(s) - 4):
            grams[s[i:i + 4]] += 1
        d["grams"] = grams
        d["gramnorm"] = math.sqrt(sum(v * v for v in grams.values()))
        docs.append(d)
    idf_raw, _ = build(docs_raw)
    idf, co = build(docs)

    oracle = {t["name"]: tok(t["name"]) for t in tasks}

    def neighbours(qtoks, k=3):
        agg = Counter()
        for t in qtoks:
            for w, c in co.get(t, {}).items():
                agg[w] += c * idf.get(w, 0.0)
        return [w for w, _ in agg.most_common(k)]

    rows = []
    for t in tasks:
        q_raw = tok(t["text"], do_stem=False)
        q = tok(t["text"])
        m0 = rank_binary(docs_raw, idf_raw, q_raw)
        m1 = rank_binary(docs, idf, q)
        m2 = rank_binary(docs, idf, q, extra=neighbours(q))
        m3 = rank_ngram(docs, t["text"])
        m4 = rank_binary(docs, idf, q + oracle[t["name"]])
        for name, urls in (("M0_baseline", m0), ("M1_stem", m1), ("M2_cooccur", m2),
                           ("M3_ngram", m3), ("M4_oracle_upper_bound", m4)):
            rows.append({"id": t["id"], "level": t["level"], "method": name,
                         "hit@1": hit(urls, t["target"], 1), "hit@5": hit(urls, t["target"], 5),
                         "top1": urls[0] if urls else None})

    summary = {}
    for method in ("M0_baseline", "M1_stem", "M2_cooccur", "M3_ngram", "M4_oracle_upper_bound"):
        for level in ("verbatim", "paraphrase"):
            sub = [x for x in rows if x["method"] == method and x["level"] == level]
            h1 = sum(1 for x in sub if x["hit@1"])
            h5 = sum(1 for x in sub if x["hit@5"])
            summary[f"{method}:{level}"] = {"n": len(sub), "hit@1": h1, "hit@5": h5,
                                            "hit@1_rate": round(h1 / len(sub), 3),
                                            "hit@1_ci": ci(h1, len(sub))}

    task_doc = {"id": "R20-TASKS-01", "derived_from": "experiments/r19-retrieval/results.json",
                "frozen": True, "n": len(tasks), "tasks": tasks}
    (OUT / "tasks.json").write_text(json.dumps(task_doc, ensure_ascii=False, indent=2) + "\n")
    out = {"id": "R20-RETRIEVAL-BRIDGE-01", "channel": {"url": final, "links": len(links)},
           "index_sha256": hashlib.sha256(raw).hexdigest(),
           "tasks_sha256": hashlib.sha256((OUT / "tasks.json").read_bytes()).hexdigest(),
           "methods": ["M0_baseline", "M1_stem", "M2_cooccur", "M3_ngram", "M4_oracle_upper_bound"],
           "summary": summary, "rows": rows, "elapsed_ms": round((time.time() - t0) * 1000),
           "limits": [
               "M0 reproduces the R19 tokenizer (no stemming) against link text plus anchor slug; M1 adds suffix folding.",
               "M4 reads the target registry name and is an upper bound, not a deployable method.",
               "20 paraphrase requests authored by the same agent; paraphrase difficulty may be mis-estimated.",
               "hit@k measures registry location only, not value extraction or binding.",
           ]}
    (OUT / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    for k, v in summary.items():
        print(f'{k:28s} hit@1 {v["hit@1"]:2d}/{v["n"]} ({v["hit@1_rate"]:.2f})  hit@5 {v["hit@5"]}')


if __name__ == "__main__":
    main()
