import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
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
FDC_SEARCH_CACHE = {}
FDC_DETAIL_CACHE = {}

NUTRIENT_FIELDS = [
    ("Calories", 1008, "kcal", "Energy"),
    ("Protein", 1003, "g", "Macros"),
    ("Total fat", 1004, "g", "Macros"),
    ("Saturated fat", 1258, "g", "Macros"),
    ("Trans fat", 1257, "g", "Macros"),
    ("Carbohydrates", 1005, "g", "Macros"),
    ("Fiber", 1079, "g", "Macros"),
    ("Total sugars", 2000, "g", "Macros"),
    ("Sodium", 1093, "mg", "Macros"),
    ("Cholesterol", 1253, "mg", "Macros"),
    ("Calcium", 1087, "mg", "Minerals"),
    ("Iron", 1089, "mg", "Minerals"),
    ("Magnesium", 1090, "mg", "Minerals"),
    ("Phosphorus", 1091, "mg", "Minerals"),
    ("Potassium", 1092, "mg", "Minerals"),
    ("Zinc", 1095, "mg", "Minerals"),
    ("Vitamin A", 1104, "µg", "Vitamins"),
    ("Vitamin C", 1162, "mg", "Vitamins"),
    ("Vitamin D", 1114, "µg", "Vitamins"),
    ("Vitamin E", 1109, "mg", "Vitamins"),
    ("Vitamin K", 1185, "µg", "Vitamins"),
    ("Thiamin (B1)", 1165, "mg", "Vitamins"),
    ("Riboflavin (B2)", 1166, "mg", "Vitamins"),
    ("Niacin (B3)", 1167, "mg", "Vitamins"),
    ("Vitamin B6", 1175, "mg", "Vitamins"),
    ("Folate", 1177, "µg", "Vitamins"),
    ("Vitamin B12", 1178, "µg", "Vitamins"),
]

# All entries are explicitly zero-priced OpenRouter variants. Keep the IDs
# current with OpenRouter's free-model catalog; every model supports JSON mode.
RECIPE_FREE_MODELS = [
    "meta/muse-ember-1.1:free",
    "google/gemma-4-26b-a4b-it:free",
    "nvidia/nemotron-3-super-120b-a12b:free",
]


def _parse_recipe(text, taste):
    result = json.loads(text)
    if not isinstance(result, dict) or not isinstance(result.get("name"), str):
        raise ValueError("Invalid recipe response")
    if not isinstance(result.get("steps"), list) or not result["steps"] or not all(
        isinstance(step, str) and step.strip() for step in result["steps"]
    ):
        raise ValueError("Invalid recipe steps")

    ingredients = result.get("ingredients")
    if not isinstance(ingredients, list) or not ingredients or len(ingredients) > 12:
        raise ValueError("Invalid recipe ingredients")
    servings = result.get("servings", 1)
    if isinstance(servings, bool) or not isinstance(servings, int) or not 1 <= servings <= 12:
        raise ValueError("Invalid recipe serving count")

    display_items = []
    nutrition_ingredients = []
    for ingredient in ingredients:
        if not isinstance(ingredient, dict):
            raise ValueError("Invalid recipe ingredient")
        name = ingredient.get("name")
        amount = ingredient.get("amount")
        grams = ingredient.get("grams")
        if not isinstance(name, str) or not name.strip() or len(name) > 80:
            raise ValueError("Invalid ingredient name")
        if not isinstance(amount, str) or not amount.strip() or len(amount) > 80:
            raise ValueError("Invalid ingredient amount")
        if grams is not None and (
            isinstance(grams, bool)
            or not isinstance(grams, (int, float))
            or not 0 < grams <= 10000
        ):
            raise ValueError("Invalid ingredient weight")
        item = f"{amount.strip()} {name.strip()}"
        if grams is not None:
            item += f" ({grams:g} g)"
            nutrition_ingredients.append({"name": name.strip(), "grams": float(grams)})
        display_items.append(item)
    result["items"] = display_items
    result["servings"] = servings
    result["nutrition_ingredients"] = nutrition_ingredients

    if taste == "Sweet":
        recipe_text = " ".join([result["name"], *display_items, *result["steps"]])
        if re.search(r"\b(salt|pepper)\b", recipe_text, flags=re.IGNORECASE):
            raise ValueError("Sweet recipe included salt or pepper")
    return result


def _fdc_json(endpoint, payload=None):
    api_key = os.getenv("USDA_API_KEY", "DEMO_KEY")
    url = f"https://api.nal.usda.gov/fdc/v1/{endpoint}?api_key={quote_plus(api_key)}"
    body = json.dumps(payload).encode() if payload is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    api_request = Request(url, data=body, headers=headers)
    with urlopen(api_request, timeout=4) as response:
        return json.load(response)


def _find_fdc_food(name):
    normalized_name = name.casefold().strip()
    if normalized_name in FDC_SEARCH_CACHE:
        return FDC_SEARCH_CACHE[normalized_name]
    try:
        result = _fdc_json("foods/search", {
            "query": name,
            "pageSize": 5,
            "dataType": ["Foundation", "SR Legacy", "Survey (FNDDS)"],
        })
        foods = result.get("foods", [])
        selected = foods[0] if foods else None
        food_id = selected.get("fdcId") if selected else None
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError, TypeError) as error:
        app.logger.warning("USDA food lookup failed for a recipe ingredient: %s", error)
        return None
    FDC_SEARCH_CACHE[normalized_name] = food_id
    return food_id


def _food_nutrients(food):
    nutrient_map = {}
    for entry in food.get("foodNutrients", []):
        nutrient = entry.get("nutrient") or {}
        nutrient_id = nutrient.get("id", entry.get("nutrientId"))
        amount = entry.get("amount", entry.get("value"))
        if isinstance(nutrient_id, int) and isinstance(amount, (int, float)):
            nutrient_map[nutrient_id] = float(amount)
    return nutrient_map


def _calculate_recipe_nutrition(recipe):
    ingredients = recipe.get("nutrition_ingredients", [])
    servings = recipe.get("servings", 1)
    if not ingredients:
        return {"available": False, "servings": servings, "unmatched": []}

    searchable = [
        ingredient for ingredient in ingredients
        if ingredient["name"].casefold().strip() not in {"water", "ice"}
    ]
    unique_names = list(dict.fromkeys(item["name"] for item in searchable))
    if not unique_names:
        return {"available": False, "servings": servings, "unmatched": []}

    with ThreadPoolExecutor(max_workers=min(6, len(unique_names))) as executor:
        food_ids = list(executor.map(_find_fdc_food, unique_names))
    matched_ids = list(dict.fromkeys(food_id for food_id in food_ids if food_id))
    unmatched = [name for name, food_id in zip(unique_names, food_ids) if not food_id]

    foods_by_id = {}
    ids_to_fetch = [food_id for food_id in matched_ids if food_id not in FDC_DETAIL_CACHE]
    if ids_to_fetch:
        try:
            foods = _fdc_json("foods", {"fdcIds": ids_to_fetch, "format": "full"})
            for food in foods:
                food_id = food.get("fdcId")
                if food_id:
                    FDC_DETAIL_CACHE[food_id] = _food_nutrients(food)
        except (HTTPError, URLError, TimeoutError, ValueError, KeyError, TypeError) as error:
            app.logger.warning("USDA nutrient lookup failed: %s", error)
    for food_id in matched_ids:
        foods_by_id[food_id] = FDC_DETAIL_CACHE.get(food_id)

    matched_items = []
    for name, food_id in zip(unique_names, food_ids):
        if food_id and foods_by_id.get(food_id) is not None:
            matched_items.append((name, food_id))
        elif food_id:
            unmatched.append(name)

    nutrient_rows = []
    for label, nutrient_id, unit, group in NUTRIENT_FIELDS:
        total = 0.0
        complete = bool(matched_items) and not unmatched
        for item in searchable:
            food_id = next((found_id for name, found_id in matched_items if name == item["name"]), None)
            # Water contributes no meaningful amount of these nutrients.
            if item["name"].casefold().strip() in {"water", "ice"}:
                continue
            nutrient_values = foods_by_id.get(food_id) if food_id else None
            if nutrient_values is None or nutrient_id not in nutrient_values:
                complete = False
                continue
            total += nutrient_values[nutrient_id] * item["grams"] / 100
        nutrient_rows.append({
            "label": label,
            "value": round(total / servings, 1) if complete else None,
            "unit": unit,
            "group": group,
        })

    return {
        "available": bool(matched_items),
        "servings": servings,
        "nutrients": nutrient_rows,
        "unmatched": list(dict.fromkeys(unmatched)),
        "source": "USDA FoodData Central",
        "note": "Estimated per serving from ingredient weights. Unquantified salt or pepper and optional cooking fats are excluded.",
    }


def _generate_openrouter_recipe(prompt, taste):
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        return None

    payload = {
        # OpenRouter tries these free models in order when one is unavailable.
        # Do not allow configuration to silently add a paid model.
        "models": RECIPE_FREE_MODELS,
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"},
        "max_tokens": 900,
        "temperature": 0.4,
    }
    api_request = Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urlopen(api_request, timeout=35) as response:
            completion = json.load(response)
            content = completion["choices"][0]["message"]["content"]
        if isinstance(content, list):
            content = "".join(
                part.get("text", "") for part in content if isinstance(part, dict)
            )
        if not isinstance(content, str):
            raise ValueError("Invalid OpenRouter recipe response")
        recipe_result = _parse_recipe(content, taste)
        app.logger.info(
            "Recipe generated by OpenRouter free model %s",
            completion.get("model", "unknown"),
        )
        return recipe_result
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:1000]
        app.logger.error("OpenRouter free-model chain returned HTTP %s: %s", error.code, detail)
    except (URLError, TimeoutError, ValueError, IndexError, KeyError, TypeError) as error:
        app.logger.error("OpenRouter free-model chain failed: %s", error)
    return None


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
    prompt = (
        "Write one practical recipe in English using only the ingredients the user listed. Do not introduce any other food ingredients. "
        "Water is always available and may be used. For savory recipes only, include salt and black pepper to taste unless the user listed either one. Never include or suggest salt or pepper anywhere in a sweet recipe, even as optional seasoning. For Surprise me, follow the taste of the recipe you create: add salt and pepper only if it is savory. "
        "For savory recipes, if the recipe genuinely needs a specific larger amount of salt, state that amount in the recipe instructions and do not add a separate to-taste amount. "
        "Do not add spices, herbs, oil, sauces, broth, garnish, sweeteners, or other ingredients unless the user listed them. "
        "If a cooking fat is necessary for frying and the user did not list one, do not add it as a required ingredient. Instead, add this optional note in English: For a healthy option, I suggest using coconut oil, avocado oil, animal fat, or butter. "
        "Keep every instruction consistent with the ingredient list. Use the requested taste. Return JSON only with name, servings, ingredients, and steps. "
        "Set servings to an integer from 1 to 6. Ingredients must be an array of objects with name (a simple generic food name suitable for USDA FoodData Central search), amount (a readable quantity such as '1/2 cup' or '2 large'), and grams (the estimated edible weight in grams for the whole recipe as a number). "
        "Use grams:null only for unmeasured 'to taste' seasonings. Include only user-provided ingredients, water, and salt and pepper when allowed by the savory/sweet rules above. Do not include an optional cooking-fat suggestion in the ingredients array; put it only in a step. Keep ingredients to 10 or fewer and steps to 5 or fewer. "
        + json.dumps({"ingredients": ingredients.strip(), "taste": taste})
    )
    result = _generate_openrouter_recipe(prompt, taste)
    if result:
        result["nutrition"] = _calculate_recipe_nutrition(result)
        return {"recipe": result, "provider": "OpenRouter Free"}
    return {"error": "The server is busy at the moment. Please try again shortly."}, 502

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
