# ---------------------------------------------------------------
# calibrate_judge.py: mäter hur ofta bedömaren är överens med MÄNNISKAN.
# Kör: python evaluation/calibrate_judge.py
# ---------------------------------------------------------------
import json
from pathlib import Path

from judge import judge_answer   # judge.py ligger i samma mapp

HERE = Path(__file__).parent
items = json.loads((HERE / "calibration.json").read_text(encoding="utf-8"))

agree = false_pass = false_fail = errors = 0
disagreements = []

for item in items:
    verdict, reason = judge_answer(item["question"], item["answer"], item["criterion"])
    human = item["human"]
    mark = "ok " if verdict == human else "XXX"
    print(f"{mark} {item['id']:<4} människa={human:<5} judge={verdict:<5} ({item['source']})")

    if verdict == "error":
        errors += 1
    elif verdict == human:
        agree += 1
    else:
        disagreements.append((item, verdict, reason))
        if verdict == "pass":   # judge sa pass, människan sa fail
            false_pass += 1
        else:                   # judge sa fail, människan sa pass
            false_fail += 1

total = len(items)
print(f"\n--- Kalibrering ---")
print(f"Överens:      {agree}/{total} ({100 * agree / total:.0f} %)")
print(f"Falskt pass:  {false_pass}   (judge godkände ett svar som människan underkände)")
print(f"Falskt fail:  {false_fail}   (judge underkände ett svar som människan godkände)")
print(f"Fel:          {errors}")

if disagreements:
    print("\n--- Där ni var oense ---")
    for item, verdict, reason in disagreements:
        print(f"\n[{item['id']}] människa={item['human']}, judge={verdict}")
        print(f"Svar:  {item['answer']}")
        print(f"Judge: {reason}")