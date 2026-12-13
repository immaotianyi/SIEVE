"""R17 calibration driver — four tasks, both policies, isolated caches.

Runs the incumbent and the challenger over the same calibration task list,
records every attempt, adjudicates each arm independently, and applies the
frozen calibration rule from contract.json:

    proceed  iff  incumbent PASS <= 1 of 4  and  challenger strict wins >= 3 of 4

No evaluation task is touched. Results are written verbatim, including failures.
"""
from __future__ import annotations

import json, os, platform, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import sieve_live.r17_judge as judge_mod  # noqa: E402
import sieve_live.r17_workflow as wf  # noqa: E402

TASKS = ["C01", "C02", "C03", "C04"]


def provenance():
    def run(cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
        except Exception:
            return "UNKNOWN"
    return {
        "commit": run(["git", "rev-parse", "HEAD"]),
        "python": platform.python_version(),
        "node": run(["node", "-v"]),
        "platform": platform.platform(),
        "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }


def main():
    run_id = time.strftime("%Y%m%dT%H%M%S")
    cache_root = Path(tempfile.mkdtemp(prefix=f"sieve-r17-{run_id}-"))
    arms, judgments, verdicts = [], {}, {}
    for task in TASKS:
        for policy in ("incumbent", "challenger"):
            cache = cache_root / task / policy
            rec = wf.run(task, policy, cache)
            rec["cache_dir"] = str(cache)
            arms.append(rec)
            try:
                j = judge_mod.judge(task, rec)
            except Exception as ex:  # noqa: BLE001
                j = {"task": task, "policy": policy, "status": "INVALID",
                     "reason": ("judge transport failure: " + str(ex))[:200]}
            judgments[f"{task}:{policy}"] = j
        inc = judgments[f"{task}:incumbent"]["status"]
        ch = judgments[f"{task}:challenger"]["status"]
        verdict = ("INVALID" if "INVALID" in (inc, ch)
                   else "WIN" if ch == "PASS" and inc != "PASS"
                   else "LOSS" if inc == "PASS" and ch != "PASS"
                   else "TIE")
        verdicts[task] = {"incumbent": inc, "challenger": ch, "verdict": verdict}

    wins = sum(v["verdict"] == "WIN" for v in verdicts.values())
    ties = sum(v["verdict"] == "TIE" for v in verdicts.values())
    invalid = sum(v["verdict"] == "INVALID" for v in verdicts.values())
    inc_pass = sum(v["incumbent"] == "PASS" for v in verdicts.values())
    proceed = inc_pass <= 1 and wins >= 3 and invalid == 0
    out = {
        "id": "R17-CALIBRATION-01",
        "contract": "experiments/snowball-r17-scoped-general/contract.json",
        "task_set": "experiments/snowball-r17-scoped-general/task-set.json",
        "run_id": run_id,
        "provenance": provenance(),
        "arms": arms,
        "judgments": judgments,
        "pairs": verdicts,
        "totals": {"n": len(TASKS), "wins": wins, "ties": ties,
                   "losses": len(TASKS) - wins - ties - invalid, "invalid": invalid,
                   "incumbent_pass": inc_pass},
        "rule": {"incumbent_pass_max": 1, "min_wins": 3},
        "decision": "PROCEED_TO_EVALUATION" if proceed else "CALIBRATION_INSUFFICIENT_DISCRIMINATION",
        "limits": [
            "Four calibration tasks only; not a capability claim and not admissible as promotion evidence.",
            "The incumbent lacks the four corrections by construction, so a win records that a correction works, not that selection is better in general.",
            "D1 has no public machine-readable registry index, so the source family is disclosed to both arms; the round tests bounded acquisition and verification, not open-ended discovery.",
            "Unmeasured: money, tokens, human effort, underlying HTTP retries below the connector.",
        ],
    }
    dest = ROOT / "experiments/snowball-r17-scoped-general/calibration-results.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("run_id", "totals", "decision")}, indent=2))
    print("cache:", cache_root)
    return 0 if proceed else 2


if __name__ == "__main__":
    raise SystemExit(main())
