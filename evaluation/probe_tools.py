# ---------------------------------------------------------------
# probe_tools.py: skickar EN fråga med verktyg och visar modellens RÅA svar.
# Kör: python evaluation/probe_tools.py "Fråga" think promptversion
#      promptversion "none" = ingen system prompt alls
# ---------------------------------------------------------------
import json
import sys
from pathlib import Path

import requests

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from prompts import PROMPTS          # noqa: E402
from tools import TOOL_SCHEMAS       # noqa: E402

question = sys.argv[1]
think = sys.argv[2].lower() == "true"
variant = sys.argv[3] if len(sys.argv) > 3 else "v2+files2"

messages = []
if variant != "none":
    messages.append({"role": "system", "content": PROMPTS[variant]})
messages.append({"role": "user", "content": question})

payload = {"model": "qwen3.5:9b", "messages": messages, "tools": TOOL_SCHEMAS,
           "stream": False, "think": think}
response = requests.post("http://localhost:11434/api/chat", json=payload, timeout=600)
response.raise_for_status()
message = response.json()["message"]

print("tool_calls:", json.dumps(message.get("tool_calls"), ensure_ascii=False, indent=2))
print("content   :", message.get("content"))
if message.get("thinking"):
    print("thinking  :", message["thinking"][:600])