# ---------------------------------------------------------------
# run_eval.py: kör golden dataset mot modellen och mäter resultatet
# Kör: python evaluation/run_eval.py   (från AI-project)
# ---------------------------------------------------------------
import json
import time
from pathlib import Path

import requests

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3.5:9b"
REPEATS = 3  # hur många gånger varje fråga körs (modellen är probabilistisk)

# Path(__file__).parent = mappen där den här filen ligger, så det
# fungerar oavsett vilken mapp du står i när du kör skriptet.
HERE = Path(__file__).parent
CASES_FILE = HERE / "cases.json"
RESULTS_FILE = HERE / "last_results.json"


def ask(question):
    """Skickar EN fråga som ett helt nytt samtal (ingen historik).
    Returnerar (svarstext, sekunder, antal genererade tokens)."""
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": question}],
        "stream": False,
        "think": False,
    }
    start = time.perf_counter()  # högprecisions-klocka för tidsmätning
    response = requests.post(OLLAMA_URL, json=payload, timeout=300)
    response.raise_for_status()
    seconds = time.perf_counter() - start

    data = response.json()
    return data["message"]["content"], seconds, data.get("eval_count", 0)


def passes(answer, expected_any):
    """Deterministisk kontroll: innehåller svaret något förväntat ord?
    Ingen AI inblandad, så samma svar ger alltid samma resultat."""
    text = answer.lower()
    return any(expected.lower() in text for expected in expected_any)


def main():
    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    results = []

    for case in cases:
        runs = []
        for _ in range(REPEATS):
            answer, seconds, tokens = ask(case["question"])
            runs.append({
                "answer": answer,
                "seconds": round(seconds, 2),
                "tokens": tokens,
                "passed": passes(answer, case["expected_any"]),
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

    # Sammanfattning över alla körningar
    all_runs = [run for result in results for run in result["runs"]]
    total_passed = sum(run["passed"] for run in all_runs)
    times = [run["seconds"] for run in all_runs]

    print("\n--- Sammanfattning ---")
    print(f"Totalt rätt:      {total_passed}/{len(all_runs)} ({100 * total_passed / len(all_runs):.0f} %)")
    print(f"Svarstid, snitt:  {sum(times) / len(times):.1f} s")
    print(f"Svarstid, längst: {max(times):.1f} s")

    # Spara allt (inklusive själva svaren) så att du kan läsa dem i efterhand
    RESULTS_FILE.write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Detaljer sparade i {RESULTS_FILE.name}")


if __name__ == "__main__":
    main()