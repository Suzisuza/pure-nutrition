# Recept Projekt — The Recipe Project
An English-language first draft for creating high-protein recipes without white sugar.

## Try the preview
Extract the whole ZIP and open static/index.html. Enter ingredients, choose a taste and save a recipe. Preview mode selects from two sample recipes. Saved recipes stay in the current browser.

## Run the Python app on Windows
From the extracted project folder in PowerShell:
```powershell
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m flask --app app run
```
Open http://127.0.0.1:5000. To enable live generation, configure OPENAI_API_KEY in the server environment before starting Flask. OPENAI_MODEL optionally overrides the default model. Keep the key outside Git.

## Research and implementation
Python and Flask handle ingredient submissions and the optional AI request. HTML structures the form and CSS adapts it to mobile screens. A browser collection keeps this first milestone small. The next milestones are live AI testing, web recipe search and AWS deployment following Level 3.

