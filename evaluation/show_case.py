# ---------------------------------------------------------------
# show_case.py: skriver ut alla svar för ETT testfall, med RÄTT/FEL.
# Kör: python evaluation/show_case.py v2 lang-sv-name
# ---------------------------------------------------------------
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent

variant, case_id = sys.argv[1], sys.argv[2]
results = json.loads((HERE / f"last_results_{variant}.json").read_text(encoding="utf-8"))

for r in results:
    if r["id"] == case_id:
        print(f"Fråga: {r['question']}\n")
        for i, run in enumerate(r["runs"], 1):
            status = "RÄTT" if run["passed"] else "FEL"
            print(f"--- Körning {i}: {status} ---")
            print(run["answer"], "\n")
            if run.get("judge_reason"):
                print(f"   [judge: {run['judge_reason']}]\n")