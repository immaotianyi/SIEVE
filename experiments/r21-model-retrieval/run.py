"""R21 — model-in-the-loop query expansion on the frozen R19/R20 requests.

Only one thing changes relative to R20: the query terms fed to the same lexical
router. A model sees the 40 request texts (targets withheld) and produces
registry-title vocabulary. The router, index and hit definition are unchanged.

Methods
  M0_baseline   no stemming, link text only (reproduces R19)
  M1_stem       suffix folding
  M2_model      M1 plus model-expanded terms (primary weight 0.8, sensitivity 1.0)
  M3_oracle     M1 plus the target's own vocabulary (upper bound, reads the answer)
"""
from __future__ import annotations

import hashlib, json, math, os, re, ssl, time, urllib.request
from collections import Counter, defaultdict
from pathlib import Path

UA = {"User-Agent": "SIEVE-R21-readonly"}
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


def idf_of(docs):
    df = Counter()
    for d in docs:
        for w in d["tokens"]:
            df[w] += 1
    n = len(docs)
    return {w: math.log((n + 1) / (c + 0.5)) for w, c in df.items()}


def rank(docs, idf, weights):
    scored = []
    for d in docs:
        s = sum(idf.get(t, 0.0) * w for t, w in weights.items() if t in d["tokens"])
        if s > 0:
            scored.append((s, -len(d["text"]), d["url"]))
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
    tasks_doc = json.loads((REPO / "experiments/r20-retrieval-bridge/tasks.json").read_text())
    tasks = {t["id"]: t for t in tasks_doc["tasks"]}
    exp_doc = json.loads((HERE / "expansions.json").read_text())
    expansions = {e["id"]: e["terms"] for e in exp_doc["expansions"]}

    raw, final = get(INDEX)
    links = parse_index(raw.decode("utf-8", "replace"))
    docs_raw = [{"url": l["url"], "text": l["text"], "tokens": tok(l["text"], do_stem=False)} for l in links]
    docs = [{"url": l["url"], "text": l["text"], "tokens": tok(l["text"])} for l in links]
    idf_raw, idf = idf_of(docs_raw), idf_of(docs)

    rows = []
    for tid, t in tasks.items():
        q_raw = tok(t["text"], do_stem=False)
        q = tok(t["text"])
        exp = [x for term in expansions.get(tid, []) for x in tok(term)]
        oracle = tok(t["name"])
        names_target = any(set(q) <= set(d["tokens"]) for d in docs) if q else False
        cands = {
            "M0_baseline": (docs_raw, idf_raw, {w: 1.0 for w in q_raw}),
            "M1_stem": (docs, idf, {w: 1.0 for w in q}),
            "M2_model_w1.0": (docs, idf, {**{w: 1.0 for w in q}, **{w: 1.0 for w in exp}}),
            "M2_model_w0.8": (docs, idf, {**{w: 1.0 for w in q}, **{w: 0.8 for w in exp}}),
            "M3_oracle": (docs, idf, {**{w: 1.0 for w in q}, **{w: 1.0 for w in oracle}}),
            "M4_gated": ((docs_raw, idf_raw, {t: 1.0 for t in q_raw}) if names_target
                         else (docs, idf, {**{t: 1.0 for t in q}, **{t: 1.0 for t in exp}})),
        }
        for name, (ds, idfx, w) in cands.items():
            urls = rank(ds, idfx, w)
            rows.append({"id": tid, "level": t["level"], "method": name,
                         "hit@1": hit(urls, t["target"], 1), "hit@5": hit(urls, t["target"], 5),
                         "top1": urls[0] if urls else None})

    summary = {}
    for method in sorted({r["method"] for r in rows}):
        for level in ("verbatim", "paraphrase"):
            sub = [r for r in rows if r["method"] == method and r["level"] == level]
            h1 = sum(1 for r in sub if r["hit@1"])
            h5 = sum(1 for r in sub if r["hit@5"])
            summary[f"{method}:{level}"] = {"n": len(sub), "hit@1": h1, "hit@5": h5,
                                            "hit@1_rate": round(h1 / len(sub), 3),
                                            "hit@1_ci": ci(h1, len(sub))}

    base = {r["id"]: r for r in rows if r["method"] == "M1_stem"}
    mdl = {r["id"]: r for r in rows if r["method"] == "M2_model_w1.0"}
    fixed = [i for i in base if base[i]["level"] == "paraphrase" and not base[i]["hit@1"] and mdl[i]["hit@1"]]
    broke = [i for i in base if base[i]["level"] == "paraphrase" and base[i]["hit@1"] and not mdl[i]["hit@1"]]

    out = {
        "id": "R21-MODEL-RETRIEVAL-01",
        "model": exp_doc.get("model"),
        "requests_sha256": hashlib.sha256((HERE / "requests.json").read_bytes()).hexdigest(),
        "expansions_sha256": hashlib.sha256((HERE / "expansions.json").read_bytes()).hexdigest(),
        "index_sha256": hashlib.sha256(raw).hexdigest(),
        "tasks_sha256": hashlib.sha256((REPO / "experiments/r20-retrieval-bridge/tasks.json").read_bytes()).hexdigest(),
        "summary": summary, "rows": rows,
        "paired_vs_M1": {"paraphrase_fixed": fixed, "paraphrase_broke": broke,
                         "net": len(fixed) - len(broke)},
        "elapsed_ms": round((time.time() - t0) * 1000),
        "limits": [
            "The model only produced vocabulary terms; retrieval, ranking and judging stayed deterministic.",
            "Targets were withheld from the model, but a model may know IANA registry names from pretraining, which is exactly the vocabulary knowledge under test.",
            "One model, one prompt, 40 requests; no prompt sensitivity analysis.",
            "hit@k measures registry location only; no value extraction, no claim binding.",
        ],
    }
    (HERE / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    for k, v in summary.items():
        print(f'{k:26s} hit@1 {v["hit@1"]:2d}/{v["n"]} ({v["hit@1_rate"]:.2f})  hit@5 {v["hit@5"]}')
    print("paired vs M1:", out["paired_vs_M1"])


if __name__ == "__main__":
    main()
