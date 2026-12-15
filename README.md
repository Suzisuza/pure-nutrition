# Pure Nutrition

Pure Nutrition is a small English-language recipe app. Enter ingredients you have and ask its AI to create a practical recipe using only OpenRouter's free-model router. Recipes can be saved to **My collection**, which stores them in the current browser using local storage.

## Run locally on Windows

From the project folder in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:OPENROUTER_API_KEY = "your-openrouter-api-key"
.\.venv\Scripts\python.exe -m flask --app app run
```

Then open <http://127.0.0.1:5000>. Keep API keys out of Git. The app uses `OPENROUTER_API_KEY` and tries a short, ordered chain of OpenRouter models explicitly marked `:free`. It does not fall back to paid models. Free models can still be busy or rate-limited, so generation may occasionally need another attempt.

The recipe prompt uses only the ingredients entered by the user, with water available. Savory recipes include salt and pepper to taste when appropriate; sweet recipes must not include salt or pepper. If frying fat is needed but not listed, the recipe may suggest coconut oil, avocado oil, animal fat, or butter as optional choices.

Each generated recipe includes estimated nutrition per serving. The app scales USDA FoodData Central values using the recipe's ingredient weights and serving count. The model's gram weights are estimates; unmeasured seasonings and optional cooking fats are excluded, and unmatched USDA foods are shown as incomplete rather than treated as zero. USDA nutrient lookup uses `USDA_API_KEY` when configured and otherwise falls back to the low-rate-limit `DEMO_KEY`.

## Web recipe search

The built-in web search endpoint uses the OpenAI Responses API and requires a separately configured `OPENAI_API_KEY`. Without it, the page offers Google, Instagram and Facebook search links. API usage may incur charges according to the provider's account and plan.


Ingredient suggestions contain 100 common local ingredients and query USDA FoodData Central only when there is no local match. Results are cached per query. The app defaults to USDA's rate-limited `DEMO_KEY` (30 requests per IP per hour and 50 per day); set `USDA_API_KEY` in the server environment to use your own key. White and brown sugar are excluded from suggestions, while coconut sugar is allowed.

## Recent changes

- Added an ordered fallback chain of three OpenRouter `:free` models for recipe generation. The app does not call Gemini or permit selecting a paid model; it displays the server's helpful retry message if all free models are unavailable. AWS retrieves the OpenRouter key from the encrypted `/pure-nutrition/openrouter-api-key` Parameter Store entry.
- Added per-serving estimated calories, macros, minerals, and vitamins using USDA FoodData Central ingredient records.
- Added AJAX ingredient suggestions with 100 common pantry and fridge ingredients, including milk, flour, maple syrup, honey, and coconut sugar. Common local matches appear without waiting for USDA.
- Tightened recipe generation so it follows the entered ingredients, applies salt and pepper only to savory recipes, and suggests approved cooking fats when needed.
- Changed web search to provide Google, Instagram, and Facebook search links when built-in search is unavailable.
- Updated the homepage branding, bowl image, loading animation, and spacing so the recipe controls fit the opening view more comfortably.
- Added collection-page navigation and a delete button for each saved recipe.

Validation recorded during development: Python compilation, JavaScript syntax, `git diff --check`, and Flask test-client queries for common ingredients and sugar filtering. The visual changes do not have an automated browser test.
