# ---------------------------------------------------------------
# app.py: BACKEND
# Tar emot frågor från webbläsaren, skickar dem vidare till Ollama
# (Qwen3.5 9B), kör filverktyg om modellen ber om det, och strömmar
# tillbaka svaret bit för bit.
# ---------------------------------------------------------------
import json
import logging

import requests
from flask import Flask, Response, jsonify, request, send_from_directory

from prompts import SYSTEM_PROMPT
from tools import TOOL_SCHEMAS, run_tool

# Strukturerad logg till terminalen: varje verktygsanrop skrivs ut (en revisionslogg).
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")

OLLAMA_BASE = "http://localhost:11434"
OLLAMA_URL = f"{OLLAMA_BASE}/api/chat"
MODEL = "qwen3.5:9b"
MAX_TOOL_ROUNDS = 4            # högst så många verktygsvarv per fråga

app = Flask(__name__)

# MINNET: frågor och slutliga svar. Verktygsanrop och filinnehåll sparas INTE här.
history = []


def ndjson(obj):
    """En händelse per rad JSON: formatet vi strömmar till webbläsaren."""
    return json.dumps(obj, ensure_ascii=False) + "\n"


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

    def generate():
        completed = False
        total_tokens = 0
        total_eval_ns = 0
        turn = []   # meddelanden som bara hör till DEN HÄR frågan: verktygsbegäran + verktygsresultat
        try:
            for round_no in range(MAX_TOOL_ROUNDS + 1):
                # Sista varvet saknar verktyg, så modellen tvingas svara med text
                allow_tools = round_no < MAX_TOOL_ROUNDS
                payload = {
                    "model": MODEL,
                    "messages": [{"role": "system", "content": SYSTEM_PROMPT}] + history + turn,
                    "stream": True,
                    "think": False,
                }
                if allow_tools:
                    payload["tools"] = TOOL_SCHEMAS

                parts, tool_calls, final_chunk = [], [], None
                with requests.post(OLLAMA_URL, json=payload, stream=True, timeout=300) as response:
                    response.raise_for_status()
                    for line in response.iter_lines():
                        if not line:
                            continue
                        chunk = json.loads(line)
                        if "error" in chunk:
                            yield ndjson({"error": chunk["error"]})
                            return
                        message = chunk.get("message", {})
                        piece = message.get("content", "")
                        if piece:
                            parts.append(piece)
                            yield ndjson({"delta": piece})
                        tool_calls.extend(message.get("tool_calls") or [])
                        if chunk.get("done"):
                            final_chunk = chunk
                            break

                if final_chunk is None:
                    yield ndjson({"error": "Ollama closed the stream early."})
                    return
                total_tokens += final_chunk.get("eval_count", 0)
                total_eval_ns += final_chunk.get("eval_duration", 0)

                # --- Ber modellen om ett verktyg? ---
                if tool_calls and allow_tools:
                    turn.append({"role": "assistant", "content": "".join(parts), "tool_calls": tool_calls})
                    for call in tool_calls:
                        function = call.get("function", {})
                        name = function.get("name", "")
                        arguments = function.get("arguments") or {}
                        if isinstance(arguments, str):           # ibland kommer argumenten som text
                            try:
                                arguments = json.loads(arguments)
                            except json.JSONDecodeError:
                                arguments = {}
                        if not isinstance(arguments, dict):
                            arguments = {}
                        yield ndjson({"tool": name, "args": arguments})   # webbläsaren kan visa detta senare
                        result = run_tool(name, arguments)                # alltid en sträng, kraschar aldrig
                        turn.append({"role": "tool", "tool_name": name, "content": result})
                    continue   # nytt varv: modellen får se resultatet

                # --- Nej: det här är det slutliga svaret ---
                history.append({"role": "assistant", "content": "".join(parts)})
                completed = True
                yield ndjson({
                    "done": True,
                    "tokens": total_tokens,
                    "eval_seconds": round(total_eval_ns / 1_000_000_000, 2),
                })
                return
        except requests.exceptions.ConnectionError:
            yield ndjson({"error": "Cannot reach Ollama. Is it running?"})
        except requests.exceptions.RequestException as e:
            yield ndjson({"error": f"Ollama request failed: {e}"})
        except json.JSONDecodeError:
            yield ndjson({"error": "Got an unreadable response from Ollama."})
        finally:
            # Blev svaret aldrig klart tar vi bort frågan, så historiken inte får en fråga utan svar.
            if not completed and history and history[-1]["role"] == "user":
                history.pop()

    return Response(generate(), mimetype="application/x-ndjson", headers={"Cache-Control": "no-cache"})


@app.get("/status")
def status():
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
    app.run(host="127.0.0.1", port=8000)