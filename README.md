# Pure Nutrition

Pure Nutrition is a small English-language recipe app. Enter ingredients you have, choose a taste, and ask Gemini for a practical recipe. Recipes can be saved to **My collection**, which stores them in the current browser using local storage.

## Run locally on Windows

From the project folder in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:GEMINI_API_KEY = "your-gemini-api-key"
.\.venv\Scripts\python.exe -m flask --app app run
```

Then open <http://127.0.0.1:5000>. Keep API keys out of Git. The app reads the Gemini key from `GEMINI_API_KEY`; `GEMINI_MODEL` can optionally select a different Gemini model.

The recipe prompt uses only the ingredients entered by the user, with water available. Savory recipes include salt and pepper to taste when appropriate; sweet recipes must not include salt or pepper. If frying fat is needed but not listed, the recipe may suggest coconut oil, avocado oil, animal fat, or butter as optional choices.

## Web recipe search

The built-in web search endpoint uses the OpenAI Responses API and requires a separately configured `OPENAI_API_KEY`. Without it, the page offers Google, Instagram and Facebook search links. API usage may incur charges according to the provider's account and plan.


Ingredient suggestions contain 100 common local ingredients and query USDA FoodData Central only when there is no local match. Results are cached per query. The app defaults to USDA's rate-limited `DEMO_KEY` (30 requests per IP per hour and 50 per day); set `USDA_API_KEY` in the server environment to use your own key. White and brown sugar are excluded from suggestions, while coconut sugar is allowed.

## Recent changes

- Added AJAX ingredient suggestions with 100 common pantry and fridge ingredients, including milk, flour, maple syrup, honey, and coconut sugar. Common local matches appear without waiting for USDA.
- Tightened recipe generation so it follows the entered ingredients, applies salt and pepper only to savory recipes, and suggests approved cooking fats when needed.
- Changed web search to provide Google, Instagram, and Facebook search links when built-in search is unavailable.
- Updated the homepage branding, bowl image, loading animation, and spacing so the recipe controls fit the opening view more comfortably.
- Added collection-page navigation and a delete button for each saved recipe.

Validation recorded during development: Python compilation, JavaScript syntax, `git diff --check`, and Flask test-client queries for common ingredients and sugar filtering. The visual changes do not have an automated browser test.
