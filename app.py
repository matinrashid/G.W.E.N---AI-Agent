import requests
from flask import Flask, jsonify, request, send_from_directory

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3.5:9b"

app = Flask(__name__)

# The conversation memory. Lives in RAM, one list for the whole server.
history = []


@app.get("/")
def index():
    return send_from_directory("static", "index.html")


@app.post("/chat")
def chat():
    data = request.get_json(silent=True) or {}
    user_text = (data.get("message") or "").strip()
    if not user_text:
        return jsonify({"error": "Empty message"}), 400

    history.append({"role": "user", "content": user_text})

    payload = {
        "model": MODEL,
        "messages": history,
        "stream": False,
        "think": False,
    }

    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=300)
        response.raise_for_status()
    except requests.exceptions.ConnectionError:
        history.pop()
        return jsonify({"error": "Cannot reach Ollama. Is it running?"}), 502
    except requests.exceptions.RequestException as e:
        history.pop()
        return jsonify({"error": f"Ollama request failed: {e}"}), 502

    answer = response.json()["message"]["content"]
    history.append({"role": "assistant", "content": answer})
    return jsonify({"answer": answer})


@app.post("/reset")
def reset():
    history.clear()
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000)