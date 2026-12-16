# Pure Nutrition

Pure Nutrition is a small English-language recipe app. Enter ingredients you have and ask its AI to create a practical recipe using only OpenRouter's free-model router. Recipes can be saved to **My collection**, which stores them in the current browser using local storage.

## Run locally on Windows

From the project folder in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:GEMINI_API_KEY = "your-gemini-api-key"
# Optional extra AI provider:
$env:OPENROUTER_API_KEY = "your-openrouter-api-key"
.\.venv\Scripts\python.exe -m flask --app app run
```

Then open <http://127.0.0.1:5000>. Keep API keys out of Git. The app tries Gemini's free Flash models, then an optional chain of OpenRouter models explicitly marked `:free`. If all AI providers are unavailable, a local recipe builder still returns a practical recipe using the listed ingredients. No paid model is selected.

The recipe prompt uses only the ingredients entered by the user, with water available. Savory recipes include salt and pepper to taste when appropriate; sweet recipes must not include salt or pepper. If frying fat is needed but not listed, the recipe may suggest coconut oil, avocado oil, animal fat, or butter as optional choices.

Each generated recipe includes estimated nutrition per serving, shown after the cooking steps. The app scales USDA FoodData Central values using the recipe's ingredient weights and serving count. The model's gram weights are estimates; unmeasured seasonings and optional cooking fats are excluded, and unmatched USDA foods are shown as incomplete rather than treated as zero. USDA nutrient lookup uses `USDA_API_KEY` when configured and otherwise falls back to the low-rate-limit `DEMO_KEY`.

## Web recipe search

The built-in web search endpoint uses the OpenAI Responses API and requires a separately configured `OPENAI_API_KEY`. Without it, the page offers Google, Instagram and Facebook search links. API usage may incur charges according to the provider's account and plan.


Ingredient suggestions contain 100 common local ingredients and query USDA FoodData Central only when there is no local match. Results are cached per query. The app defaults to USDA's shared `DEMO_KEY` (30 requests per IP per hour and 50 per day); request a free personal key from FoodData Central for the standard 1,000 requests per hour, then store it as the SecureString `/pure-nutrition/usda-api-key` in AWS Systems Manager Parameter Store. White and brown sugar are excluded from suggestions, while coconut sugar is allowed.

## Recent changes

- Added a **Protein Recipes** page with sweet and savory high-protein ideas, measured servings, smaller recipe photos, and per-serving USDA estimates for protein, macros, minerals, and vitamins. Sweet recipes use fruit and may include dates, honey, maple syrup, or coconut sugar; missing USDA values appear as dashes.
- Added a free Gemini model fallback chain, an optional OpenRouter `:free` chain, and a local recipe builder so recipe generation continues during provider outages. AWS retrieves the Gemini key from `/pure-nutrition/gemini-api-key`; the OpenRouter key is optional.
- Added per-serving estimated calories, macros, minerals, and vitamins using USDA FoodData Central ingredient records.
- Placed the nutrition panel after the recipe steps and added optional AWS retrieval of a personal free USDA API key to avoid the shared demo-key rate limit.
- Added AJAX ingredient suggestions with 100 common pantry and fridge ingredients, including milk, flour, maple syrup, honey, and coconut sugar. Common local matches appear without waiting for USDA.
- Tightened recipe generation so it follows the entered ingredients, applies salt and pepper only to savory recipes, and suggests approved cooking fats when needed.
- Changed web search to provide Google, Instagram, and Facebook search links when built-in search is unavailable.
- Updated the homepage branding, bowl image, loading animation, and spacing so the recipe controls fit the opening view more comfortably.
- Added collection-page navigation and a delete button for each saved recipe.

Validation recorded during development: Python compilation, JavaScript syntax, `git diff --check`, and Flask test-client queries for common ingredients and sugar filtering. The visual changes do not have an automated browser test.
