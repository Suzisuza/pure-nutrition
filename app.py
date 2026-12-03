import json
import os
from urllib.request import Request, urlopen
from urllib.error import URLError

from flask import Flask, request

app = Flask(__name__, static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 8192


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.post("/recipe")
def recipe():
    data = request.get_json()
    if not isinstance(data, dict):
        return {"error": "Invalid request"}, 400
    ingredients = data.get("ingredients")
    if not isinstance(ingredients, str) or not 1 <= len(ingredients.strip()) <= 400:
        return {"error": "Enter ingredients"}, 400
    taste = data.get("taste")
    if taste not in ("Sweet", "Savory", "Surprise me"):
        return {"error": "Invalid preference"}, 400
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        return {"recipe": None}
    instructions = ("Create one English high-protein recipe without white sugar. "
                    "Prioritize the supplied ingredients and taste. Include amounts. "
                    "Return JSON with name (string), items and steps (arrays of strings).")
    payload = {"model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
               "messages": [{"role": "system", "content": instructions},
                            {"role": "user", "content": json.dumps({"ingredients": ingredients, "taste": taste})}],
               "response_format": {"type": "json_object"}}
    api_request = Request("https://api.openai.com/v1/chat/completions",
                          data=json.dumps(payload).encode(),
                          headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urlopen(api_request, timeout=30) as response:
            result = json.loads(json.load(response)["choices"][0]["message"]["content"])
        if not isinstance(result["name"], str) or not all(
            isinstance(result[k], list) and result[k] and all(isinstance(s, str) for s in result[k])
            for k in ("items", "steps")
        ):
            raise ValueError("Invalid recipe")
    except (URLError, TimeoutError, ValueError, IndexError, KeyError, TypeError):
        return {"error": "Recipe service unavailable"}, 502
    return {"recipe": result}

