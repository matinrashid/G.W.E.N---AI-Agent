# ---------------------------------------------------------------
# app.py: BACKEND
# Tar emot frågor från webbläsaren, skickar dem vidare till Ollama
# (Qwen3.5 9B) och strömmar tillbaka svaret bit för bit.
# ---------------------------------------------------------------
import json

import requests
from flask import Flask, Response, jsonify, request, send_from_directory

from prompts import SYSTEM_PROMPT

OLLAMA_BASE = "http://localhost:11434"        # Ollama-servern, bara på din egen dator
OLLAMA_URL = f"{OLLAMA_BASE}/api/chat"        # endpointen för chatt
MODEL = "qwen3.5:9b"                          # samma namn som i "ollama list"

app = Flask(__name__)

# MINNET: en lista i RAM med hela konversationen. Modellen minns inget själv,
# så vi sparar historiken här och skickar med den varje gång.
history = []


def ndjson(obj):
    """Gör om en dictionary till EN rad JSON följd av radbrytning.
    Det är formatet vi strömmar till webbläsaren: en händelse per rad."""
    return json.dumps(obj, ensure_ascii=False) + "\n"


@app.get("/")
def index():
    return send_from_directory("static", "index.html")


@app.post("/chat")
def chat():
    # 1. Läs och validera input (som förut)
    data = request.get_json(silent=True) or {}
    user_text = (data.get("message") or "").strip()
    if not user_text:
        return jsonify({"error": "Empty message"}), 400

    # 2. Lägg frågan i minnet
    history.append({"role": "user", "content": user_text})

    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}] + history,
        "stream": True,        # NU på: Ollama skickar svaret i bitar
        "think": False,
    }

    # 3. En GENERATOR: en funktion som använder "yield" istället för "return".
    #    Varje yield skickar ut en bit direkt till webbläsaren, och funktionen
    #    fortsätter sedan där den slutade. Jämför med att skriva ut en rad i taget
    #    i en loop istället för att samla allt och skriva ut efteråt.
    def generate():
        parts = []            # textbitarna samlas här i RAM
        completed = False
        try:
            # stream=True gör att requests inte väntar på hela svaret
            with requests.post(OLLAMA_URL, json=payload, stream=True, timeout=300) as response:
                response.raise_for_status()
                for line in response.iter_lines():      # en rad JSON i taget
                    if not line:
                        continue
                    chunk = json.loads(line)

                    if "error" in chunk:                 # Ollama kan rapportera fel mitt i
                        yield ndjson({"error": chunk["error"]})
                        return

                    piece = chunk.get("message", {}).get("content", "")
                    if piece:
                        parts.append(piece)
                        yield ndjson({"delta": piece})   # skicka biten vidare direkt

                    if chunk.get("done"):                # sista raden: nu är svaret klart
                        history.append({"role": "assistant", "content": "".join(parts)})
                        completed = True
                        yield ndjson({
                            "done": True,
                            "tokens": chunk.get("eval_count", 0),
                            "eval_seconds": round(chunk.get("eval_duration", 0) / 1_000_000_000, 2),
                        })
                        return
        except requests.exceptions.ConnectionError:
            yield ndjson({"error": "Cannot reach Ollama. Is it running?"})
        except requests.exceptions.RequestException as e:
            yield ndjson({"error": f"Ollama request failed: {e}"})
        finally:
            # "finally" körs ALLTID: även om användaren stänger fliken mitt i svaret.
            # Blev svaret aldrig klart tar vi bort frågan, så historiken inte
            # får en fråga utan svar. (Kollen skyddar mot att Reset hunnit tömma listan.)
            if not completed and history and history[-1]["role"] == "user":
                history.pop()

    # NDJSON är inte en inbyggd webbtyp, så vi anger en egen och stänger av cache.
    return Response(
        generate(),
        mimetype="application/x-ndjson",
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/status")
def status():
    """Låter gränssnittet fråga: kör Ollama? Hur stort är minnet?"""
    info = {"ollama": False, "version": None, "model": MODEL, "messages": len(history)}
    try:
        r = requests.get(f"{OLLAMA_BASE}/api/version", timeout=2)
        r.raise_for_status()
        info["ollama"] = True
        info["version"] = r.json().get("version")
    except requests.exceptions.RequestException:
        pass
    return jsonify(info)


@app.post("/reset")
def reset():
    history.clear()
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    # 127.0.0.1 = lyssna bara på den här datorn (ingen inloggning finns).
    # Debug-läget är avstängt eftersom det kan exponera en kodkonsol.
    app.run(host="127.0.0.1", port=8000)