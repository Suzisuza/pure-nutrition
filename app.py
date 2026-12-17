import json
import os
import re
import time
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


@app.get("/protein-recipes")
def protein_recipes():
    return app.send_static_file("protein-recipes.html")


@app.get("/healthier-sweets")
def healthier_sweets():
    return app.send_static_file("healthier-sweets.html")


@app.get("/iron-rich-recipes")
def iron_rich_recipes():
    return app.send_static_file("iron-rich-recipes.html")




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
PROTEIN_RECIPE_NUTRITION_CACHE = {"created": 0.0, "recipes": None, "ttl": 30}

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

PROTEIN_RECIPE_NUTRITION_INPUTS = {
    "greek-yogurt-berry-bowl": {
        "servings": 1,
        "nutrition_ingredients": [
            {"name": "Greek yogurt", "grams": 150},
            {"name": "Blueberries", "grams": 50},
            {"name": "Raspberries", "grams": 50},
            {"name": "Oats", "grams": 15},
            {"name": "Chia seeds", "grams": 5},
            {"name": "Almonds", "grams": 10},
        ],
    },
    "cottage-cheese-pancakes": {
        "servings": 1,
        "nutrition_ingredients": [
            {"name": "Cottage cheese", "grams": 100},
            {"name": "Eggs", "grams": 100},
            {"name": "Oat flour", "grams": 40},
        ],
    },
    "chicken-quinoa-avocado-bowl": {
        "servings": 1,
        "nutrition_ingredients": [
            {"name": "Chicken breast, raw", "grams": 150},
            {"name": "Quinoa, dry", "grams": 60},
            {"name": "Avocado", "grams": 70},
            {"name": "Cucumber", "grams": 80},
            {"name": "Cherry tomatoes", "grams": 80},
            {"name": "Spinach", "grams": 30},
            {"name": "Feta cheese", "grams": 20},
            {"name": "Lemon juice", "grams": 15},
        ],
    },
    "steak-and-egg-power-bowl": {
        "servings": 1,
        "nutrition_ingredients": [
            {"name": "Beef steak, raw", "grams": 150},
            {"name": "Eggs", "grams": 50},
            {"name": "Cottage cheese", "grams": 50},
            {"name": "Avocado", "grams": 70},
            {"name": "Spinach", "grams": 30},
        ],
    },
}

HEALTHIER_SWEETS_NUTRITION_INPUTS = {
    "fudgy-brownie-cheesecake-bars": {
        # The creator does not specify a serving count; the page transparently
        # estimates one serving as one eighth of the batch.
        "servings": 8,
        "nutrition_ingredients": [
            {"name": "Almond flour", "grams": 144},
            {"name": "Cocoa powder", "grams": 50.2},
            {"name": "Maple syrup", "grams": 80},
            {"name": "Coconut oil", "grams": 54.4},
            {"name": "Almond milk", "grams": 45},
            {"name": "Vanilla extract", "grams": 6.3},
            {"name": "Cream cheese", "grams": 250},
            {"name": "Lemon juice", "grams": 5},
            {"name": "Milk", "grams": 15},
        ],
    },
    "blueberry-chocolate-cups": {
        "servings": 12,
        "nutrition_ingredients": [
            {"name": "Chickpeas, canned, drained", "grams": 240},
            {"name": "Oats", "grams": 90},
            {"name": "Dates", "grams": 90},
            {"name": "Peanut butter powder", "grams": 25},
            {"name": "Vanilla extract", "grams": 10},
            {"name": "Blueberries", "grams": 300},
            {"name": "Maple syrup", "grams": 20},
            {"name": "Chia seeds", "grams": 12},
            {"name": "Dark chocolate, 70-85% cacao", "grams": 130},
        ],
    },
}

IRON_RECIPE_NUTRITION_INPUTS = {
    "moroccan-beef-lentil-stew": {
        "servings": 4,
        "nutrition_ingredients": [
            {"name": "Beef chuck, raw", "grams": 450}, {"name": "Lentils, dry", "grams": 190},
            {"name": "Onions", "grams": 150}, {"name": "Carrots", "grams": 120},
            {"name": "Tomatoes", "grams": 240}, {"name": "Tomato paste", "grams": 16},
            {"name": "Garlic", "grams": 12},
        ],
    },
    "beef-kidney-bean-chili": {
        "servings": 4,
        "nutrition_ingredients": [
            {"name": "Ground beef, 90% lean, raw", "grams": 450}, {"name": "Kidney beans, canned", "grams": 425},
            {"name": "Onions", "grams": 150}, {"name": "Red bell pepper", "grams": 150},
            {"name": "Tomatoes, canned", "grams": 400}, {"name": "Tomato paste", "grams": 30},
            {"name": "Garlic", "grams": 12},
        ],
    },
    "chicken-spinach-lentil-traybake": {
        "servings": 4,
        "nutrition_ingredients": [
            {"name": "Chicken breast, raw", "grams": 600}, {"name": "Lentils, dry", "grams": 190},
            {"name": "Spinach, raw", "grams": 120}, {"name": "Onions", "grams": 150},
            {"name": "Tomatoes", "grams": 240}, {"name": "Lemon juice", "grams": 30},
            {"name": "Garlic", "grams": 12},
        ],
    },
    "alexandrian-spiced-beef-liver": {
        "servings": 4,
        "nutrition_ingredients": [
            {"name": "Beef liver, raw", "grams": 500}, {"name": "Onions", "grams": 150},
            {"name": "Red bell pepper", "grams": 150}, {"name": "Garlic", "grams": 12},
            {"name": "Lemon juice", "grams": 30},
        ],
    },
    "red-lentil-coconut-daal": {
        "servings": 5,
        "nutrition_ingredients": [
            {"name": "Red lentils, dry", "grams": 240}, {"name": "Onions", "grams": 110},
            {"name": "Carrots", "grams": 120}, {"name": "Tomatoes", "grams": 246},
            {"name": "Tomato paste", "grams": 16}, {"name": "Ginger root", "grams": 15},
            {"name": "Garlic", "grams": 12}, {"name": "Coconut milk", "grams": 200},
        ],
    },
    "lentil-stuffed-peppers": {
        "servings": 4,
        "nutrition_ingredients": [
            {"name": "Red bell pepper", "grams": 600}, {"name": "Lentils, cooked", "grams": 400},
            {"name": "Brown rice, cooked", "grams": 300}, {"name": "Tomatoes", "grams": 240},
            {"name": "Feta cheese", "grams": 80}, {"name": "Onions", "grams": 100},
            {"name": "Lemon juice", "grams": 30},
        ],
    },
    "black-sesame-date-pumpkin-bites": {
        "servings": 12,
        "nutrition_ingredients": [
            {"name": "Dates", "grams": 180}, {"name": "Black sesame paste", "grams": 60},
            {"name": "Cocoa powder", "grams": 25}, {"name": "Pumpkin seed kernels", "grams": 60},
            {"name": "Walnuts", "grams": 30}, {"name": "Shredded coconut", "grams": 25},
        ],
    },
    "date-sweetened-black-bean-brownies": {
        "servings": 9,
        "nutrition_ingredients": [
            {"name": "Black beans, cooked", "grams": 250}, {"name": "Dates", "grams": 180},
            {"name": "Cocoa powder", "grams": 40}, {"name": "Almond butter", "grams": 60},
            {"name": "Eggs", "grams": 100}, {"name": "Baking powder", "grams": 4},
        ],
    },
}

# All entries are explicitly zero-priced OpenRouter variants. Keep the IDs
# current with OpenRouter's free-model catalog; every model supports JSON mode.
RECIPE_FREE_MODELS = [
    "meta/muse-ember-1.1:free",
    "google/gemma-4-26b-a4b-it:free",
    "nvidia/nemotron-3-super-120b-a12b:free",
]
GEMINI_FREE_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.8-flash",
]
COOKING_FAT_OPTIONS_LINE = "For a healthy choice choose avocado oil, coconut oil, butter or animal fat for the pan (1-2 tsp)"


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
    has_banana = any(
        isinstance(ingredient, dict)
        and isinstance(ingredient.get("name"), str)
        and re.search(r"\bbananas?\b", ingredient.get("name", ""), re.IGNORECASE)
        for ingredient in ingredients
    )
    is_sweet_recipe = has_banana or taste == "Sweet" or (
        taste == "Surprise me" and _looks_like_sweet_recipe(result)
    )
    if has_banana:
        result["name"] = re.sub(r"\bsavory\b", "Sweet", result["name"], flags=re.IGNORECASE)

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
        is_seasoning = re.search(
            r"\bsalt\b|\bblack pepper\b|\bpepper\b.*\bto taste\b|\bto taste\b.*\bpepper\b",
            name,
            flags=re.IGNORECASE,
        )
        if is_sweet_recipe and re.search(r"\bpepper\b", name, flags=re.IGNORECASE):
            is_seasoning = True
        is_fat_options = bool(re.search(r"cooking fat.*pan|healthy choice choose", name, flags=re.IGNORECASE))
        if grams is not None:
            item += f" ({grams:g} g)"
            if not is_seasoning and not is_fat_options:
                nutrition_ingredients.append({"name": name.strip(), "grams": float(grams)})
        if is_fat_options:
            if COOKING_FAT_OPTIONS_LINE not in display_items:
                display_items.append(COOKING_FAT_OPTIONS_LINE)
        elif not is_seasoning:
            display_items.append(item)
    result["items"] = display_items
    result["servings"] = servings
    result["nutrition_ingredients"] = nutrition_ingredients

    result["steps"] = [_simplify_cooking_safety_language(step) for step in result["steps"]]

    if is_sweet_recipe:
        result["steps"] = [
            cleaned
            for step in result["steps"]
            if (cleaned := _remove_sweet_seasoning(step))
        ]
        if not result["steps"]:
            raise ValueError("Sweet recipe contained only seasoning instructions")
    else:
        result["steps"] = [
            re.sub(r"\s+unless they were already listed", "", step, flags=re.IGNORECASE)
            .replace("black pepper", "pepper")
            .replace("Black pepper", "pepper")
            for step in result["steps"]
        ]
        method = " ".join(result["steps"])
        if not re.search(r"\bseason\w*\b.*\bsalt\b.*\bpepper\b", method, flags=re.IGNORECASE):
            seasoning_step = "Season with salt and pepper to taste."
            if len(result["steps"]) < 5:
                result["steps"].append(seasoning_step)
            else:
                result["steps"][-1] = result["steps"][-1].rstrip(" .") + ". " + seasoning_step

    has_pan_cooking = any(
        re.search(r"\b(pan|skillet|fry|frying|fried|saute|sauté)\b", step, flags=re.IGNORECASE)
        for step in result["steps"]
    )
    has_fat_options = any(item == COOKING_FAT_OPTIONS_LINE for item in display_items)
    if has_pan_cooking and not has_fat_options:
        display_items.append(COOKING_FAT_OPTIONS_LINE)

    return result


def _looks_like_sweet_recipe(result):
    ingredient_names = [
        ingredient.get("name", "")
        for ingredient in result.get("ingredients", [])
        if isinstance(ingredient, dict)
    ]
    savory_text = " ".join([result.get("name", ""), *ingredient_names]).casefold()
    if re.search(
        r"\b(chicken|beef|steak|pork|bacon|sausage|salmon|tuna|turkey|cod|shrimp|prawn)\b",
        savory_text,
    ):
        return False
    sweet_text = " ".join([result.get("name", ""), *ingredient_names, *result.get("steps", [])]).casefold()
    return bool(re.search(
        r"\b(sweet|dessert|pancake|waffle|muffin|cake|cookie|oatmeal|porridge|smoothie|banana|apple|berry|berries|blueberr\w*|raspberr\w*|strawberr\w*|honey|maple syrup|coconut sugar|date|dates|fruit|yogurt)\b",
        sweet_text,
    ))


def _remove_sweet_seasoning(step):
    if re.search(r"\bpepper\b", step, flags=re.IGNORECASE):
        return ""
    if not re.search(r"\bsalt\b", step, flags=re.IGNORECASE):
        return step
    measured_salt = re.search(
        r"\b(?:\d+(?:\s*/\s*\d+)?|\d+\.\d+)\s*(?:g|grams?|tsp|teaspoons?|tbsp|tablespoons?)\s+(?:of\s+)?salt\b",
        step,
        flags=re.IGNORECASE,
    )
    if measured_salt and not re.search(r"\bsalt\s+to\s+taste\b", step, flags=re.IGNORECASE):
        return step
    return ""


def _simplify_cooking_safety_language(step):
    if not re.search(r"\b(thermometer|doneness)\b", step, flags=re.IGNORECASE):
        return step
    step = re.sub(
        r"(?:;|,|\.)\s*(?:use|check|insert|read)[^.!?]*(?:thermometer|doneness)[^.!?]*",
        "",
        step,
        flags=re.IGNORECASE,
    )
    step = re.sub(r"\s+until fully cooked", ". Check that it's fully cooked", step, flags=re.IGNORECASE)
    step = re.sub(r"\s+to (?:your preferred )?doneness", ". Check that it's fully cooked", step, flags=re.IGNORECASE)
    step = re.sub(r"\s+to check (?:safe )?doneness", ". Check that it's fully cooked", step, flags=re.IGNORECASE)
    if not re.search(r"check that it's fully cooked", step, flags=re.IGNORECASE):
        step = step.rstrip(" .;,") + ". Check that it's fully cooked"
    return re.sub(r"\.{2,}", ".", step).strip()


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
            "pageSize": 10,
            "dataType": ["Foundation", "SR Legacy", "Survey (FNDDS)"],
        })
        foods = result.get("foods", [])
        target_ids = {nutrient_id for _, nutrient_id, _, _ in NUTRIENT_FIELDS}

        def candidate_score(candidate):
            nutrient_ids = {
                entry.get("nutrientId", (entry.get("nutrient") or {}).get("id"))
                for entry in candidate.get("foodNutrients", [])
            }
            return len(nutrient_ids & target_ids)

        # USDA often ranks a partial Foundation record first. Prefer a highly
        # relevant result with broader nutrient coverage, while keeping search
        # order important enough to avoid drifting to similarly named foods.
        selected = max(
            enumerate(foods),
            key=lambda item: candidate_score(item[1]) * 2 - item[0] * 3,
            default=(0, None),
        )[1]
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


@app.get("/protein-recipes/nutrition")
def protein_recipe_nutrition():
    now = time.monotonic()
    cache_age = now - PROTEIN_RECIPE_NUTRITION_CACHE["created"]
    if (
        PROTEIN_RECIPE_NUTRITION_CACHE["recipes"] is None
        or cache_age >= PROTEIN_RECIPE_NUTRITION_CACHE["ttl"]
    ):
        recipes = {
            recipe_id: _calculate_recipe_nutrition(recipe)
            for recipe_id, recipe in PROTEIN_RECIPE_NUTRITION_INPUTS.items()
        }
        cache_ttl = 600 if any(recipe.get("available") for recipe in recipes.values()) else 30
        PROTEIN_RECIPE_NUTRITION_CACHE.update({"created": now, "recipes": recipes, "ttl": cache_ttl})
    return {"recipes": PROTEIN_RECIPE_NUTRITION_CACHE["recipes"]}


HEALTHIER_SWEETS_NUTRITION_CACHE = {"created": 0.0, "recipes": None, "ttl": 600}


@app.get("/healthier-sweets/nutrition")
def healthier_sweets_nutrition():
    now = time.monotonic()
    cache = HEALTHIER_SWEETS_NUTRITION_CACHE
    if cache["recipes"] is None or now - cache["created"] >= cache["ttl"]:
        recipes = {
            recipe_id: _calculate_recipe_nutrition(recipe)
            for recipe_id, recipe in HEALTHIER_SWEETS_NUTRITION_INPUTS.items()
        }
        cache_ttl = 600 if any(recipe.get("available") for recipe in recipes.values()) else 30
        cache.update({"created": now, "recipes": recipes, "ttl": cache_ttl})
    return {"recipes": cache["recipes"]}


IRON_RECIPE_NUTRITION_CACHE = {"created": 0.0, "recipes": None, "ttl": 600}


@app.get("/iron-rich-recipes/nutrition")
def iron_rich_recipe_nutrition():
    now = time.monotonic()
    cache = IRON_RECIPE_NUTRITION_CACHE
    if cache["recipes"] is None or now - cache["created"] >= cache["ttl"]:
        recipes = {
            recipe_id: _calculate_recipe_nutrition(recipe)
            for recipe_id, recipe in IRON_RECIPE_NUTRITION_INPUTS.items()
        }
        cache_ttl = 600 if any(recipe.get("available") for recipe in recipes.values()) else 30
        cache.update({"created": now, "recipes": recipes, "ttl": cache_ttl})
    return {"recipes": cache["recipes"]}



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
        with urlopen(api_request, timeout=12) as response:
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


def _generate_gemini_recipe(prompt, taste):
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return None

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.4,
            "maxOutputTokens": 900,
        },
    }
    for model in GEMINI_FREE_MODELS:
        api_request = Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=json.dumps(payload).encode(),
            headers={"x-goog-api-key": key, "Content-Type": "application/json"},
        )
        try:
            with urlopen(api_request, timeout=12) as response:
                completion = json.load(response)
            content = completion["candidates"][0]["content"]["parts"][0]["text"]
            recipe_result = _parse_recipe(content, taste)
            app.logger.info("Recipe generated by Gemini free model %s", model)
            return recipe_result
        except HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")[:800]
            app.logger.warning("Gemini free model %s returned HTTP %s: %s", model, error.code, detail)
        except (URLError, TimeoutError, ValueError, IndexError, KeyError, TypeError) as error:
            app.logger.warning("Gemini free model %s failed: %s", model, error)
    return None


def _local_recipe(ingredients_text, taste):
    names = [
        part.strip().strip(" .")
        for part in re.split(r"[,;\n]+", ingredients_text)
        if part.strip().strip(" .")
    ]
    if len(names) == 1:
        candidates = sorted(INGREDIENT_SUGGESTIONS, key=len, reverse=True)
        pattern = re.compile(
            r"(?<!\w)(" + "|".join(re.escape(item) for item in candidates) + r")(?!\w)",
            flags=re.IGNORECASE,
        )
        matches = list(pattern.finditer(names[0]))
        remainder = pattern.sub("", names[0]).strip(" ,.;\n")
        if matches and not remainder:
            names = [match.group(0) for match in matches]
    names = list(dict.fromkeys(name for name in names if name.casefold()))
    if not names or len(names) > 10:
        return None

    sweet_terms = ("banana", "apple", "berry", "blueberry", "raspberry", "strawberry", "honey", "maple", "coconut sugar", "oat", "yogurt", "milk", "flour", "raisin", "date", "pineapple", "orange")
    savory_terms = ("chicken", "beef", "steak", "salmon", "tuna", "turkey", "tofu", "bean", "lentil", "egg", "spinach", "broccoli", "tomato", "pepper", "mushroom", "onion", "potato", "carrot", "cheese")
    all_names = " ".join(names).casefold()
    is_sweet = bool(re.search(r"\bbananas?\b", all_names)) or taste == "Sweet" or (
        taste == "Surprise me"
        and any(term in all_names for term in sweet_terms)
        and not any(term in all_names for term in savory_terms)
    )
    if is_sweet:
        names = [name for name in names if not re.search(r"\b(salt|pepper)\b", name, re.I)]
        if not names:
            return None

    provided = " ".join(names).casefold()
    added_seasonings = []
    if not is_sweet:
        if not re.search(r"\bsalt\b", provided):
            added_seasonings.append("Salt")
        if not re.search(r"\b(black pepper|pepper)\b", provided):
            added_seasonings.append("Black pepper")

    def amount_for(name):
        normalized = name.casefold()
        if re.search(r"\b(salt|pepper)\b", normalized):
            return "to taste", None
        if "egg" in normalized:
            return "2 large", 100
        if "banana" in normalized:
            return "1 medium", 118
        if "apple" in normalized:
            return "1 medium", 182
        if "orange" in normalized:
            return "1 medium", 131
        if "carrot" in normalized:
            return "1 medium", 61
        if "potato" in normalized:
            return "1 medium", 150
        if "onion" in normalized:
            return "1/2 medium", 55
        if "avocado" in normalized:
            return "1/2 medium", 70
        if "cherry tomato" in normalized:
            return "8 cherry tomatoes", 80
        if "tomato" in normalized:
            return "1 medium", 123
        if "cucumber" in normalized:
            return "1/2 small", 80
        if "spinach" in normalized:
            return "1 cup / 2.4 dl", 30
        if any(term in normalized for term in ("blueberr", "raspberr", "strawberr", "berry")):
            return "1/3 cup / 0.8 dl", 50
        if "oat" in normalized:
            return "1/2 cup / 1.2 dl", 40
        if "flour" in normalized:
            return "1/2 cup / 1.2 dl", 60
        if "cottage cheese" in normalized:
            return "1/2 cup / 1.2 dl", 100
        if "milk" in normalized or "yogurt" in normalized:
            return "1/2 cup / 1.2 dl", 120
        if any(term in normalized for term in ("chicken", "beef", "steak", "salmon", "tuna", "turkey", "tofu")):
            return "1 portion", 150
        if "oil" in normalized or "butter" in normalized or "animal fat" in normalized:
            return "1 teaspoon", 5
        return "1/2 cup / 1.2 dl", 80

    recipe_ingredients = []
    for name in [*names, *added_seasonings]:
        amount, grams = amount_for(name)
        recipe_ingredients.append({"name": name, "amount": amount, "grams": grams})

    meat_name = next((name for name in names if any(term in name.casefold() for term in ("chicken", "beef", "steak", "salmon", "tuna", "turkey"))), None)
    egg_name = next((name for name in names if "egg" in name.casefold()), None)
    oats_name = next((name for name in names if "oat" in name.casefold()), None)
    flour_name = next((name for name in names if "flour" in name.casefold()), None)
    banana_name = next((name for name in names if "banana" in name.casefold()), None)
    title_ingredients = " & ".join(name.title() for name in names[:2])
    cooking_fat_listed = any(
        term in provided
        for term in ("oil", "butter", "animal fat", "ghee", "lard")
    )
    fat_note = (
        "Heat the pan using the listed cooking fat."
        if cooking_fat_listed
        else "Use one of the listed cooking-fat choices for the pan."
    )
    steps = []

    if is_sweet and flour_name and (egg_name or banana_name):
        name = f"Simple {title_ingredients} Pancakes"
        steps.append("Mash the listed banana in a bowl if using one.") if banana_name else None
        steps.append("Whisk the listed eggs, then stir in the listed flour and remaining ingredients. Add a little water only if needed to make a thick batter.")
        steps.append(f"Warm a non-stick pan over medium heat. {fat_note}")
        steps.append("Cook small portions until bubbles appear and the edges look set, then flip and cook the other side until fully set.")
    elif is_sweet and oats_name:
        name = f"Simple Sweet {title_ingredients} Oat Bowl"
        steps = [
            "Add the listed oats and milk to a small pot. If milk was not listed, use water, which is always available.",
            "Cook over medium-low heat, stirring regularly, until the oats are soft.",
            "Mash or slice any listed fruit, then stir in the remaining listed ingredients and serve warm.",
        ]
    elif is_sweet:
        name = f"Simple Sweet {title_ingredients} Bowl"
        steps = [
            "Slice or mash any listed fruit, then combine the listed ingredients in a bowl.",
            "Add a small splash of water only if needed to reach the consistency you like.",
            "Taste and adjust the balance using only the listed ingredients, then serve.",
        ]
    elif meat_name:
        name = f"Savory {title_ingredients} Skillet"
        steps = [
            f"Cut the listed {meat_name} into evenly sized pieces. Cook it in a pan. Check that it's fully cooked.",
            fat_note,
            "Add the remaining listed ingredients that need cooking and cook until tender and hot. Stir in ready-to-eat ingredients near the end.",
            "Season with salt and pepper to taste, then serve.",
        ]
    elif egg_name:
        name = f"Savory {title_ingredients} Egg Skillet"
        steps = [
            "Whisk the listed eggs in a bowl. Stir in the remaining listed ingredients.",
            f"Warm a non-stick pan over medium-low heat. {fat_note}",
            "Pour in the mixture and cook, stirring gently, until the eggs are fully set and any raw ingredients are cooked through.",
            "Season with salt and pepper to taste, then serve.",
        ]
    elif oats_name:
        name = f"Savory {title_ingredients} Oat Bowl"
        steps = [
            "Add the listed oats and water to a small pot and cook over medium heat, stirring, until soft.",
            "Cook any remaining listed ingredients that need cooking until fully done; stir in ready-to-eat ingredients near the end.",
            "Season with salt and pepper to taste, then serve.",
        ]
    else:
        name = f"Savory {title_ingredients} Bowl"
        steps = [
            "Cut any listed fresh ingredients into bite-sized pieces and cook ingredients that need cooking until fully done.",
            "Combine the prepared ingredients in a bowl, using only what was listed.",
            "Season with salt and pepper to taste, then serve.",
        ]

    parsed = _parse_recipe(json.dumps({
        "name": name,
        "servings": 2,
        "ingredients": recipe_ingredients,
        "steps": steps,
    }), "Sweet" if is_sweet else "Savory")
    return parsed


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
    banana_forces_sweet = bool(re.search(r"\bbananas?\b", ingredients, re.IGNORECASE)) and taste != "Sweet"
    if banana_forces_sweet:
        taste = "Sweet"
    prompt = (
        "Write one practical recipe in English using only the ingredients the user listed. Do not introduce any other food ingredients. "
        "Any recipe containing banana is always sweet, even if the user selected Savory or Surprise me. Never include salt or pepper in a banana recipe. For savory recipes without banana only, keep salt and pepper out of the ingredients list and mention 'Season with salt and pepper to taste' in the cooking steps. Never include pepper in a sweet recipe. Do not add salt to taste to a sweet recipe; only mention a measured quantity of salt in the method when it is genuinely required for baking. For Surprise me without banana, decide whether the recipe is sweet or savory, and apply the matching seasoning rules. "
        "For savory recipes, if the recipe genuinely needs a specific larger amount of salt, state that amount in the recipe instructions and do not add a separate to-taste amount. "
        "Do not use the words 'doneness' or 'thermometer'. For meat, say 'Check that it’s fully cooked'. "
        "Do not add spices, herbs, sauces, broth, garnish, sweeteners, or other ingredients unless the user listed them. The standard cooking-fat options line below is the only exception. "
        "Whenever a recipe fries or needs cooking oil/fat for a pan, include this exact ingredient line: 'For a healthy choice choose avocado oil, coconut oil, butter or animal fat for the pan (1-2 tsp)'. This line lists alternatives; the user chooses one. "
        "Keep every instruction consistent with the ingredient list. Use the requested taste. Return JSON only with name, servings, ingredients, and steps. "
        "Set servings to an integer from 1 to 6. Ingredients must be an array of objects with name (a simple generic food name suitable for USDA FoodData Central search), amount (a readable kitchen measure), and grams (the estimated edible weight in grams for the whole recipe as a number). For fruit and vegetables, prefer a piece/count measure such as '1 medium avocado' or '8 cherry tomatoes'. For flour, grains, oats, dairy and liquids, give a US cup measure and its dl equivalent when practical (for example '1/2 cup / 1.2 dl'). Do not write 'approx.' or 'approximately' in ingredient names or amounts. Use tablespoons or teaspoons for small quantities. Do not include grams in amount; the app adds the gram weight in parentheses for USDA nutrition. Keep the volume measure and gram weight consistent with the ingredient. "
        "Use grams:null for unmeasured seasonings and the optional cooking-fat choice. Include only user-provided ingredients, water, and the exact cooking-fat line above when pan-cooking; salt and pepper belong only in the savory cooking steps. Keep ingredients to 10 or fewer and steps to 5 or fewer. "
        + json.dumps({"ingredients": ingredients.strip(), "taste": taste})
    )
    result = _generate_gemini_recipe(prompt, taste)
    provider = "Gemini Free"
    if not result:
        result = _generate_openrouter_recipe(prompt, taste)
        provider = "OpenRouter Free"
    if not result:
        result = _local_recipe(ingredients.strip(), taste)
        provider = "Local backup"
        app.logger.warning("AI providers unavailable; returned a locally assembled recipe")
    if not result:
        return {"error": "Please enter a practical combination of up to ten ingredients."}, 400
    result["nutrition"] = _calculate_recipe_nutrition(result)
    response = {"recipe": result, "provider": provider}
    if banana_forces_sweet:
        response["notice"] = "Banana recipes are always sweet, so salt and pepper have been left out."
    return response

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
