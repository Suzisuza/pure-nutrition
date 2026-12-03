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

The recipe prompt prioritizes the ingredients entered by the user. Water, salt and black pepper are allowed; savory recipes should use “salt and pepper to taste” when no salt quantity is specified. Any pantry spices or cooking fat not entered by the user must be framed as optional.

## Web recipe search

The built-in web search endpoint uses the OpenAI Responses API and requires a separately configured `OPENAI_API_KEY`. Without it, the page offers Google, Instagram and Facebook search links. API usage may incur charges according to the provider's account and plan.
