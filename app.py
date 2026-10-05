# ---------------------------------------------------------------
# app.py: BACKEND
# Tar emot frågor från webbläsaren, skickar dem vidare till Ollama
# (Qwen3.5 9B) och skickar tillbaka svaret.
# ---------------------------------------------------------------
import requests
from flask import Flask, jsonify, request, send_from_directory

OLLAMA_BASE = "http://localhost:11434"        # Ollama-servern, bara på din egen dator
OLLAMA_URL = f"{OLLAMA_BASE}/api/chat"        # endpointen för chatt
MODEL = "qwen3.5:9b"                          # samma namn som i "ollama list"

app = Flask(__name__)

# MINNET: en lista i RAM med hela konversationen. Modellen minns inget själv,
# så vi sparar historiken här och skickar med den varje gång.
# Den försvinner när servern stängs av och delas av alla som öppnar sidan.
history = []


@app.get("/")
def index():
    # Skickar sidan static/index.html till webbläsaren.
    return send_from_directory("static", "index.html")


@app.post("/chat")
def chat():
    # 1. Läs input. silent=True ger None istället för fel om JSON är trasig.
    data = request.get_json(silent=True) or {}
    user_text = (data.get("message") or "").strip()

    # 2. Validera: tom text avvisas. 400 = "klienten gjorde fel".
    if not user_text:
        return jsonify({"error": "Empty message"}), 400

    # 3. Lägg frågan i minnet.
    history.append({"role": "user", "content": user_text})

    # 4. Bygg det som skickas till Ollama.
    payload = {
        "model": MODEL,
        "messages": history,   # HELA historiken: det är så minnet fungerar
        "stream": False,       # vänta på hela svaret på en gång
        "think": False,        # hoppa över det långa resonerandet: mycket snabbare
    }

    # 5. Skicka till Ollama med felhantering.
    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=300)
        response.raise_for_status()
    except requests.exceptions.ConnectionError:
        history.pop()   # ta bort frågan så historiken inte får en fråga utan svar
        return jsonify({"error": "Cannot reach Ollama. Is it running?"}), 502
    except requests.exceptions.RequestException as e:
        history.pop()
        return jsonify({"error": f"Ollama request failed: {e}"}), 502

    # 6. Plocka ut svaret och spara det i minnet.
    result = response.json()
    answer = result["message"]["content"]
    history.append({"role": "assistant", "content": answer})

    # Ollama rapporterar själv hur många tokens som genererades och hur lång
    # tid det tog (i nanosekunder). Vi skickar vidare det till gränssnittet.
    tokens = result.get("eval_count", 0)
    eval_seconds = result.get("eval_duration", 0) / 1_000_000_000

    # 7. Skicka svaret till webbläsaren som JSON.
    return jsonify({
        "answer": answer,
        "tokens": tokens,
        "eval_seconds": round(eval_seconds, 2),
    })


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
        pass  # Ollama nåddes inte, så info["ollama"] förblir False
    return jsonify(info)


@app.post("/reset")
def reset():
    # Tömmer minnet så att nästa fråga börjar ett nytt samtal.
    history.clear()
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    # 127.0.0.1 = lyssna bara på den här datorn (ingen inloggning finns).
    # Debug-läget är avstängt eftersom det kan exponera en kodkonsol.
    app.run(host="127.0.0.1", port=8000)