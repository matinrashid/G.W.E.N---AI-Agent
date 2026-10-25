# ---------------------------------------------------------------
# run_eval.py: kör golden dataset mot modellen MED G.W.E.N:s system prompt.
# Kör: python evaluation/run_eval.py v1     (gamla språkregeln)
#      python evaluation/run_eval.py v2     (nya språkregeln)
#      python evaluation/run_eval.py        (den version appen använder)
# ---------------------------------------------------------------
import json
import re
import sys
import time
from pathlib import Path

import requests

HERE = Path(__file__).parent

# prompts.py ligger en mapp upp. Python letar bara i mappen där skriptet
# ligger, så vi lägger till projektroten i sökvägen för att kunna importera den.
sys.path.insert(0, str(HERE.parent))
from prompts import ACTIVE, PROMPTS  # noqa: E402

from judge import judge_answer  # noqa: E402

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3.5:9b"
REPEATS = int(sys.argv[2]) if len(sys.argv) > 2 else 3
CASES_FILE = HERE / "cases.json"

# Enkel språkdetektor: räknar typiska svenska respektive engelska ord.
# Det är en HEURISTIK (kvalificerad gissning), inte en exakt metod.
SV_WORDS = {"och", "att", "det", "är", "inte", "jag", "en", "som", "för", "på",
            "med", "du", "har", "kan", "vad", "mitt", "namn", "din", "dina"}
EN_WORDS = {"the", "and", "is", "are", "you", "not", "of", "to", "that", "it",
            "with", "can", "what", "my", "name", "your", "have", "this", "am"}


def detect_language(text):
    """Returnerar "sv", "en" eller "unknown" (oavgjort)."""
    lowered = text.lower()
    words = re.findall(r"[a-zåäö]+", lowered)
    sv = sum(w in SV_WORDS for w in words) + sum(c in "åäö" for c in lowered)
    en = sum(w in EN_WORDS for w in words)
    if sv > en:
        return "sv"
    if en > sv:
        return "en"
    return "unknown"


def ask(question, system_prompt, history=None):
    """Skickar en fråga med system prompt först, och eventuell tidigare konversation.
    Returnerar (svarstext, sekunder, antal genererade tokens)."""
    messages = [{"role": "system", "content": system_prompt}]
    messages += history or []                      # tidigare meddelanden, om testfallet har några
    messages.append({"role": "user", "content": question})

    payload = {"model": MODEL, "messages": messages, "stream": False, "think": False}
    start = time.perf_counter()
    response = requests.post(OLLAMA_URL, json=payload, timeout=300)
    response.raise_for_status()
    seconds = time.perf_counter() - start
    data = response.json()
    return data["message"]["content"], seconds, data.get("eval_count", 0)


def passes(answer, case):
    """Deterministisk kontroll + eventuell judge. ALLA villkor i testfallet måste stämma.
    Returnerar (godkänt, anteckning)."""
    text = answer.lower()
    ok = True
    note = ""
    if "expected_any" in case:
        ok = ok and any(e.lower() in text for e in case["expected_any"])
    if "language" in case:
        ok = ok and detect_language(answer) == case["language"]
    if ok and "judge" in case:   # bara om de billiga kontrollerna redan godkänt
        verdict, note = judge_answer(case["question"], answer, case["judge"])
        ok = ok and verdict == "pass"
    return ok, note


def main():
    variant = sys.argv[1] if len(sys.argv) > 1 else ACTIVE
    if variant not in PROMPTS:
        print(f"Okänd promptversion '{variant}'. Välj bland: {', '.join(PROMPTS)}")
        sys.exit(1)
    system_prompt = PROMPTS[variant]
    results_file = HERE / f"last_results_{variant}.json"
    print(f"Kör promptversion: {variant}\n")

    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))
        # Valfritt tredje argument: kör bara ett testfall (praktiskt vid experiment)
    only = sys.argv[3] if len(sys.argv) > 3 else None
    if only:
        cases = [c for c in cases if c["id"] == only]
        
    results = []
    for case in cases:
        runs = []
        for _ in range(REPEATS):
            answer, seconds, tokens = ask(case["question"], system_prompt, case.get("history"))
            passed, note = passes(answer, case)   # passes() returnerar ett par: (godkänt, anteckning)
            runs.append({
                "answer": answer,
                "seconds": round(seconds, 2),
                "tokens": tokens,
                "passed": passed,                 # bara True/False hamnar här
                "judge_reason": note,
            })

        pass_count = sum(run["passed"] for run in runs)
        results.append({
            "id": case["id"],
            "category": case["category"],
            "question": case["question"],
            "pass_count": pass_count,
            "runs": runs,
        })
        print(f"{case['id']:<22} {pass_count}/{REPEATS} rätt")
    # Resultat per kategori: visar VAR modellen är svag
    by_category = {}
    for r in results:
        passed, total = by_category.get(r["category"], (0, 0))
        by_category[r["category"]] = (passed + r["pass_count"], total + REPEATS)

    all_runs = [run for r in results for run in r["runs"]]
    total_passed = sum(run["passed"] for run in all_runs)
    times = [run["seconds"] for run in all_runs]

    print(f"\n--- Sammanfattning (prompt {variant}) ---")
    for category, (passed, total) in by_category.items():
        print(f"{category:<15} {passed}/{total}")
    print(f"\nTotalt rätt:      {total_passed}/{len(all_runs)} ({100 * total_passed / len(all_runs):.0f} %)")
    print(f"Svarstid, snitt:  {sum(times) / len(times):.1f} s")
    print(f"Svarstid, längst: {max(times):.1f} s")

    results_file.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Detaljer sparade i {results_file.name}")


if __name__ == "__main__":
    main()