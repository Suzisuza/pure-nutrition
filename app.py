import json
import os
import re
from urllib.parse import quote_plus, urlsplit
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



INGREDIENT_SUGGESTIONS = sorted({
    "All-purpose flour", "Almond flour", "Almonds", "Apple", "Applesauce", "Baking powder", "Baking soda", "Banana",
    "Basil", "Beef", "Black beans", "Black pepper", "Blueberries", "Bread crumbs", "Bread flour", "Broccoli",
    "Brown rice", "Butter", "Cabbage", "Canned corn", "Canned tomatoes", "Canned tuna", "Carrots", "Cauliflower",
    "Celery", "Chia seeds", "Chicken", "Chickpeas", "Cinnamon", "Cocoa powder", "Coconut flour", "Coconut milk",
    "Coconut oil", "Coconut sugar", "Corn", "Corn flour", "Cornstarch", "Cottage cheese", "Cucumber", "Dates",
    "Dried oregano", "Dried thyme", "Eggs", "Feta", "Flaxseed", "Flour", "Garlic", "Ginger",
    "Green lentils", "Greek yogurt", "Honey", "Kidney beans", "Lemon", "Lentils", "Maple syrup", "Milk",
    "Mozzarella", "Mushrooms", "Oats", "Oat flour", "Oat milk", "Olive oil", "Avocado oil", "Animal fat", "Onion", "Orange",
    "Parsley", "Pasta", "Peanut butter", "Peas", "Pineapple", "Potatoes", "Quinoa", "Raisins",
    "Raspberries", "Red lentils", "Rice flour", "Salt", "Salmon", "Sesame seeds", "Soy sauce",
    "Spinach", "Steak", "Sweet potato", "Tomato paste", "Tomatoes", "Turkey", "Vanilla extract",
    "Walnuts", "Wheat flour", "White rice", "Whole wheat flour", "Whole wheat pasta", "Yogurt",
    *["Eggs", "Chicken", "Steak", "Salmon", "Tuna", "Turkey", "Cottage cheese", "Greek yogurt",
      "Quark", "Tofu", "Edamame", "Chickpeas", "Lentils", "Black beans", "Oats", "Quinoa",
      "Brown rice", "Whole wheat pasta", "Spinach", "Broccoli", "Avocado", "Tomatoes", "Bell peppers",
      "Carrots", "Sweet potato", "Mushrooms", "Banana", "Blueberries", "Raspberries", "Almonds"],
}, key=str.casefold)


SUGGESTION_CACHE = {}


@app.get("/ingredients/suggest")
def suggest_ingredients():
    query = request.args.get("q", "").strip()
    if not query or len(query) > 60:
        return {"suggestions": []}

    normalized_query = query.casefold()
    if normalized_query in SUGGESTION_CACHE:
        return {"suggestions": SUGGESTION_CACHE[normalized_query]}

    local_suggestions = [
        item for item in INGREDIENT_SUGGESTIONS
        if normalized_query in item.casefold()
    ]
    local_suggestions.sort(key=lambda item: (
        item.casefold() != "flour",
        not item.casefold().startswith(normalized_query),
        item.casefold(),
    ))
    # Serve common ingredients immediately; only use USDA for terms absent from
    # the local list so typing everyday ingredients never waits on the network.
    if local_suggestions:
        suggestions = local_suggestions[:8]
        SUGGESTION_CACHE[normalized_query] = suggestions
        return {"suggestions": suggestions}

    api_key = os.getenv("USDA_API_KEY", "DEMO_KEY")
    url = f"https://api.nal.usda.gov/fdc/v1/foods/search?api_key={quote_plus(api_key)}"
    payload = {
        "query": query,
        "pageSize": 8,
        "dataType": ["Foundation", "SR Legacy", "Survey (FNDDS)"],
    }
    api_request = Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )

    database_suggestions = []
    try:
        with urlopen(api_request, timeout=2) as response:
            foods = json.load(response).get("foods", [])
        database_suggestions = list(dict.fromkeys(
            food["description"].strip()
            for food in foods
            if isinstance(food.get("description"), str)
            and food["description"].strip()
            and (
                "sugar" not in food["description"].casefold()
                or "coconut sugar" in food["description"].casefold()
            )
        ))[:8]
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError, TypeError):
        pass

    suggestions = list(dict.fromkeys(database_suggestions))[:8]

    SUGGESTION_CACHE[normalized_query] = suggestions
    if len(SUGGESTION_CACHE) > 256:
        SUGGESTION_CACHE.pop(next(iter(SUGGESTION_CACHE)))
    return {"suggestions": suggestions}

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
        "Write one practical recipe in English using only the ingredients the user listed. Do not introduce any other food ingredients. "
        "Water is always available and may be used. For savory recipes only, include salt and black pepper to taste unless the user listed either one. Never include or suggest salt or pepper anywhere in a sweet recipe, even as optional seasoning. For Surprise me, follow the taste of the recipe you create: add salt and pepper only if it is savory. "
        "For savory recipes, if the recipe genuinely needs a specific larger amount of salt, state that amount in the recipe instructions and do not add a separate to-taste amount. "
        "Do not add spices, herbs, oil, sauces, broth, garnish, sweeteners, or other ingredients unless the user listed them. "
        "If a cooking fat is necessary for frying and the user did not list one, do not add it as a required ingredient. Instead, add this optional note in English: For a healthy option, I suggest using coconut oil, avocado oil, animal fat, or butter. "
        "Keep every instruction consistent with the ingredient list. Use the requested taste. Return JSON only with name, items, and steps. "
        "List only user-provided ingredients, water, and salt and pepper when allowed by the savory/sweet rules above; put an optional cooking-fat suggestion in a step. Keep items to 8 or fewer and steps to 5 or fewer. "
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
        if taste == "Sweet":
            recipe_text = " ".join([result["name"], *result["items"], *result["steps"]])
            if re.search(r"\b(salt|pepper)\b", recipe_text, flags=re.IGNORECASE):
                raise ValueError("Sweet recipe included salt or pepper")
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
