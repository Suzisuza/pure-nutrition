import json
import os
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from flask import Flask, request

app = Flask(__name__, static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 8192


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.get("/collection")
def collection():
    return app.send_static_file("collection.html")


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
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return {"recipe": None}
    prompt = (
        "Write one practical recipe in English using only the ingredients the user listed. "
        "Water, salt, and black pepper are allowed in every recipe. In every savory recipe, if no specific amount of salt is given, include salt and black pepper to taste. For savory recipes only, you may suggest common pantry spices as optional additions to taste, clearly marked optional. "
        "Do not add unlisted oil, sauces, broth, garnish, sweeteners, or other ingredients to the required ingredients. If the recipe requires frying and the user did not list a cooking fat, add this clearly optional note in English: For a healthy option, I suggest using a cooking fat you have available, such as butter, coconut oil, olive oil, or avocado oil. "
        "Every ingredient in the items list and every cooking step must follow these rules. "
        "Use the requested taste. Return JSON only with name, items, and steps. "
        "Keep items to 8 or fewer and steps to 5 or fewer. "
        + json.dumps({"ingredients": ingredients.strip(), "taste": taste})
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "maxOutputTokens": 450,
            "temperature": 0.4,
        },
    }
    api_request = Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{os.getenv('GEMINI_MODEL', 'gemini-3.1-flash-lite')}:generateContent",
        data=json.dumps(payload).encode(),
        headers={"x-goog-api-key": key, "Content-Type": "application/json"},
    )
    try:
        with urlopen(api_request, timeout=90) as response:
            candidates = json.load(response)["candidates"]
        result = json.loads(candidates[0]["content"]["parts"][0]["text"])
        if not isinstance(result.get("name"), str) or not all(
            isinstance(result.get(field), list)
            and result[field]
            and all(isinstance(value, str) for value in result[field])
            for field in ("items", "steps")
        ):
            raise ValueError("Invalid recipe")
    except HTTPError as error:
        app.logger.error("Gemini API returned HTTP %s: %s", error.code, error.read().decode("utf-8", errors="replace"))
        return {"error": "Recipe service unavailable"}, 502
    except (URLError, TimeoutError, ValueError, IndexError, KeyError, TypeError) as error:
        app.logger.error("Gemini recipe request failed: %s", error)
        return {"error": "Recipe service unavailable"}, 502
    return {"recipe": result}

@app.post("/recipe/search")
def search_recipes():
    data = request.get_json(silent=True)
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
        return {"error": "Web search is unavailable"}, 503

    payload = {
        "model": os.getenv("OPENAI_SEARCH_MODEL", "gpt-4.1-mini"),
        "tools": [{"type": "web_search"}],
        "tool_choice": "required",
        "max_output_tokens": 700,
        "instructions": (
            "Find up to five existing English recipes on the public web. "
            "Prioritize the supplied ingredients, taste, and high-protein recipes without white sugar. "
            "Include suitable public Instagram or Facebook recipe posts when available. "
            "Cite the direct page for each recipe. Cite only pages that contain a relevant recipe."
        ),
        "input": json.dumps({"ingredients": ingredients.strip(), "taste": taste}),
    }
    api_request = Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )

    try:
        with urlopen(api_request, timeout=90) as response:
            output = json.load(response)["output"]

        results = {}
        for item in output:
            if item.get("type") != "message":
                continue
            for part in item.get("content", []):
                if part.get("type") != "output_text":
                    continue
                for citation in part.get("annotations", []):
                    if citation.get("type") != "url_citation":
                        continue
                    url = citation.get("url")
                    title = citation.get("title")
                    if not isinstance(url, str) or not isinstance(title, str):
                        continue
                    parsed = urlsplit(url)
                    if parsed.scheme in ("https", "http") and parsed.hostname:
                        results.setdefault(url, {"url": url, "title": title.strip() or parsed.hostname})
    except (URLError, TimeoutError, ValueError, KeyError, TypeError, AttributeError):
        return {"error": "Web search is unavailable"}, 502

    return {"results": list(results.values())[:5]}
