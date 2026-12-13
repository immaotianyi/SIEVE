"""R28 — compare model verifier verdicts with the chain's accepted records.

The model saw the table text, the value and the name column only: never the
expected name, never the chain's answer, never the verdict.
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def main():
    man = json.loads((REPO / "experiments/r27-record-contract/manifest-v2.json").read_text())
    recs = [r for r in man["records"] if r["verdict"] == "ACCEPTED"]
    key = {(r["set"], r["registry"], r["value"]): r for r in recs}

    verdicts = {}
    for i in (1, 2, 3):
        p = HERE / f"verdicts-part{i}.json"
        if not p.exists():
            print("missing", p)
            continue
        d = json.loads(p.read_text())
        for v in d["verdicts"]:
            verdicts[v["id"]] = {"name": v.get("name"), "verifier": d.get("verifier")}

    rows = []
    for k, r in key.items():
        vid = f'{r["set"]}-{r["registry"]}-{r["value"]}'.replace(" ", "_")
        v = verdicts.get(vid)
        model = v["name"] if v else None
        rows.append({"id": vid, "set": r["set"], "registry": r["registry"], "value": r["value"],
                     "expected": r["evidence"]["name"], "model": model,
                     "agree": model == r["evidence"]["name"],
                     "model_flag": bool(model) and model.startswith(("AMBIGUOUS", "NOT_FOUND"))})

    agree = sum(1 for x in rows if x["agree"])
    flags = [x for x in rows if x["model_flag"]]
    disagree = [x for x in rows if not x["agree"] and not x["model_flag"]]
    out = {"id": "R28-MODEL-INDEPENDENT-VERIFICATION-01",
           "verifiers": sorted({v["verifier"] for v in verdicts.values() if v.get("verifier")}),
           "n": len(rows), "agree": agree, "agreement_rate": round(agree / len(rows), 3),
           "model_flags": flags, "disagreements": disagree, "rows": rows,
           "design": {"model_saw": ["table_text", "value", "name_column", "registry name"],
                      "model_did_not_see": ["expected name", "chain answer", "verdict"]},
           "limits": ["Same cached fragments; the model does not fetch pages itself.",
                      "Three independent model sessions, no shared context.",
                      "Not promotion evidence: this is verifier independence calibration."]}
    (HERE / "comparison.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"n": out["n"], "agree": out["agree"], "rate": out["agreement_rate"],
                      "flags": [(f["registry"], f["value"], f["model"]) for f in flags],
                      "disagree": [(d["registry"], d["value"], d["expected"], d["model"]) for d in disagree]}, indent=1))


if __name__ == "__main__":
    main()
