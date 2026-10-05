# ---------------------------------------------------------------
# app.py: BACKEND
# Tar emot frågor från webbläsaren, skickar dem vidare till Ollama
# (Qwen3.5 9B) och skickar tillbaka svaret.
# ---------------------------------------------------------------
 
# "requests" är HTTP-KLIENT: vi använder det för att prata med Ollama.
import requests

# Från Flask hämtar vi det vi behöver (HTTP-SERVER-delen):
#   Flask               - själva webbservern
#   jsonify             - gör om en Python-dictionary till ett JSON-svar
#   request             - innehåller den inkommande requesten (t.ex. JSON-data)
#   send_from_directory - skickar en fil (vår HTML-sida) till webbläsaren
from flask import Flask, jsonify, request, send_from_directory

# Konstanter (versaler = "ändras inte"). Samlade på ett ställe så att
# det är lätt att byta modell eller adress senare.
OLLAMA_URL = "http://localhost:11434/api/chat"   # Ollama-servern, bara på din egen dator
MODEL = "qwen3.5:9b"                             # exakt samma namn som i "ollama list"

# Skapar webbservern. __name__ berättar för Flask var projektet ligger.
app = Flask(__name__)

# MINNET: en lista i RAM som innehåller hela konversationen.
# Modellen är "stateless" (den minns inget själv), så VI sparar historiken
# här och skickar med den varje gång. Listan försvinner när servern stängs av.
# Obs: den är global, så alla som öppnar sidan delar samma samtal.
history = []


# ROUTE för "/": när webbläsaren hämtar startsidan (GET /).
# @app.get(...) kallas en decorator: den kopplar funktionen under till en URL.
@app.get("/")
def index():
    # Skickar filen static/index.html till webbläsaren. Så får du ditt gränssnitt.
    return send_from_directory("static", "index.html")


# ROUTE för "/chat": webbläsarens JavaScript skickar frågor hit med POST.
# Det här är en API endpoint, alltså en funktion du kan anropa över nätverket.
@app.post("/chat")
def chat():
    # 1. LÄS INPUT
    # get_json(silent=True) ger None istället för ett fel om JSON är trasig.
    # "or {}" gör att vi då får en tom dictionary i stället för None.
    data = request.get_json(silent=True) or {}

    # Hämta fältet "message", ta bort mellanslag i början och slutet.
    # "or ''" skyddar mot att fältet saknas helt (None).
    user_text = (data.get("message") or "").strip()

    # 2. VALIDERA: lita aldrig på input utifrån.
    # Tom text avvisas. Statuskod 400 betyder "klienten skickade något fel".
    if not user_text:
        return jsonify({"error": "Empty message"}), 400

    # 3. LÄGG TILL FRÅGAN I MINNET
    # "role" talar om vem som sa det: "user" (du), "assistant" (modellen)
    # eller "system" (grundinstruktioner).
    history.append({"role": "user", "content": user_text})

    # 4. BYGG DET SOM SKICKAS TILL OLLAMA (samma struktur som i din curl)
    payload = {
        "model": MODEL,
        "messages": history,   # HELA historiken, det är så "minnet" fungerar
        "stream": False,       # vänta och få hela svaret på en gång
        "think": False,        # stäng av det långa resonerandet: mycket snabbare
    }

    # 5. SKICKA TILL OLLAMA, med felhantering (som try/catch i Java)
    try:
        # timeout=300: ge upp efter 5 minuter istället för att hänga för alltid
        response = requests.post(OLLAMA_URL, json=payload, timeout=300)
        # Om Ollama svarar med en felkod (t.ex. 404) kastas ett undantag här
        response.raise_for_status()
    except requests.exceptions.ConnectionError:
        # Kan inte ansluta alls, t.ex. för att Ollama inte är igång.
        # Vi tar bort frågan ur historiken, annars skulle den ligga där utan svar.
        history.pop()
        # 502 = "servern jag pratar med bakom mig fungerade inte"
        return jsonify({"error": "Cannot reach Ollama. Is it running?"}), 502
    except requests.exceptions.RequestException as e:
        # Alla andra nätverksfel (timeout, felkod m.m.)
        history.pop()
        return jsonify({"error": f"Ollama request failed: {e}"}), 502

    # 6. PLOCKA UT SVARET
    # Ollamas svar är JSON. Texten ligger i message -> content.
    answer = response.json()["message"]["content"]

    # Spara även modellens svar i historiken, så att följdfrågor fungerar.
    history.append({"role": "assistant", "content": answer})

    # 7. SKICKA SVARET TILL WEBBLÄSAREN som JSON
    return jsonify({"answer": answer})


# ROUTE för "/reset": Reset-knappen i sidan anropar den.
@app.post("/reset")
def reset():
    # Tömmer minnet så att nästa fråga börjar ett nytt samtal.
    history.clear()
    return jsonify({"status": "ok"})


# Det här körs bara när du startar filen direkt med "python app.py"
# (inte om en annan fil importerar den). Jämför med main() i C/Java.
if __name__ == "__main__":
    # host="127.0.0.1" = lyssna bara på den här datorn. Ingen inloggning finns,
    # så vi exponerar den inte mot nätverket. Debug-läget är avstängt, eftersom
    # det kan exponera en kodkonsol.
    app.run(host="127.0.0.1", port=8000)

    