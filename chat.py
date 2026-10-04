import requests

URL = "http://localhost:11434/api/chat"

payload = {
    "model": "qwen3.5:9b",
    "messages": [
        {"role": "user", "content": "Svara med en enda mening: vad är en API?"}
    ],
    "stream": False,
    "think": False,
}

response = requests.post(URL, json=payload, timeout=120)
response.raise_for_status()

data = response.json()
print(data["message"]["content"])