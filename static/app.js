const form = document.querySelector("form");
const result = document.querySelector("#result");
const generateButton = document.querySelector("#generate-recipe");
const searchButton = document.querySelector("#search-recipes");

function setRecipeActionsBusy(busy) {
  generateButton.disabled = busy;
  searchButton.disabled = busy;
}

function addSourceLink(parent, title, url) {
  const link = add(parent, "a", title);
  link.href = url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
}

function showSearchLinks(ingredients, taste) {
  const flavor = taste === "Surprise me" ? "" : taste.toLowerCase();
  const query = [ingredients, flavor, "high-protein recipe without white sugar"].filter(Boolean).join(" ");
  const links = add(result, "ul", "");
  for (const [label, domain] of [["Google", ""], ["Instagram results on Google", "instagram.com"], ["Facebook results on Google", "facebook.com"]]) {
    const terms = domain ? `${query} site:${domain}` : query;
    addSourceLink(add(links, "li", ""), label, `https://www.google.com/search?q=${encodeURIComponent(terms)}`);
  }
}

searchButton.addEventListener("click", () => {
  if (searchButton.disabled || !form.reportValidity()) return;
  const ingredients = document.querySelector("#ingredients").value.trim();
  if (!ingredients) {
    result.textContent = "Enter at least one ingredient.";
    return;
  }

  const taste = form.elements.taste.value;
  result.replaceChildren();
  add(result, "p", "Choose where to search for recipes:");
  showSearchLinks(ingredients, taste);
});
function add(parent, tag, value) {
  const node = document.createElement(tag);
  node.textContent = value;
  parent.append(node);
  return node;
}
function showRecipe(parent, recipe) {
  add(parent, "h4", "Ingredients");
  const ingredients = add(parent, "ul", "");
  ingredients.className = "recipe-ingredient-list";
  formatIngredients(recipe.items).forEach(item => {
    add(ingredients, "li", item.text);
  });
  const list = add(parent,"ol","");
  recipe.steps.forEach(step => add(list,"li",step));
  showNutrition(parent, recipe.nutrition);
}
function formatIngredients(items) {
  return items.filter(item => !/\bsalt\b|\bblack pepper\b|\bpepper\b.*\bto taste\b|\bto taste\b.*\bpepper\b/i.test(item)).map(text => ({text}));
}
function showNutrition(parent, nutrition) {
  const section = add(parent, "details", "");
  section.className = "nutrition-card";
  add(section, "summary", "Estimated nutrition per serving");
  if (!nutrition || !nutrition.available) {
    add(section, "p", "Nutrition estimates are temporarily unavailable.");
    add(section, "small", "Nutrition data is calculated from USDA FoodData Central ingredient matches.");
    return;
  }

  for (const group of ["Energy", "Macros", "Minerals", "Vitamins"]) {
    const nutrients = (nutrition.nutrients || []).filter(item => item.group === group);
    if (!nutrients.length) continue;
    add(section, "h5", group === "Energy" ? "Energy" : group);
    const grid = add(section, "dl", "");
    grid.className = "nutrition-grid";
    for (const nutrient of nutrients) {
      const entry = add(grid, "div", "");
      entry.className = "nutrition-value";
      add(entry, "dt", nutrient.label);
      const value = nutrient.value == null ? "Not available" : `${nutrient.value} ${nutrient.unit}`;
      add(entry, "dd", value);
    }
  }
  if (nutrition.unmatched?.length) {
    add(section, "p", `USDA data could not be matched for: ${nutrition.unmatched.join(", ")}. Values may be incomplete.`);
  }
  add(section, "small", nutrition.note || "Estimated values from USDA FoodData Central.");
  add(section, "small", "Source: USDA FoodData Central.");
}
let collection = [];
try {collection = JSON.parse(localStorage.getItem("recipe-project") || "[]");} catch {}

form.onsubmit = async event => {
  event.preventDefault();
  if (generateButton.disabled) return;
  const ingredients = document.querySelector("#ingredients").value.trim();
  if (!ingredients) {result.textContent = "Enter at least one ingredient."; return;}
  const taste = form.elements.taste.value;
  setRecipeActionsBusy(true);
  const loadingStartedAt = performance.now();
  const keepSpinnerVisible = () => new Promise(resolve => {
    const remaining = Math.max(0, 2200 - (performance.now() - loadingStartedAt));
    setTimeout(resolve, remaining);
  });
result.innerHTML = `<div class="recipe-loading" role="status" aria-live="polite">
    <svg class="loading-logo" viewBox="0 0 64 64" aria-hidden="true">
      <g class="loading-flower">
        <path d="M32 27C23 17 26 8 32 2c6 6 9 15 0 25Z" fill="#8fc8f5"/>
        <path d="M29 27C17 24 11 17 13 10c9 1 16 7 16 17Z" fill="#8fc8f5"/>
        <path d="M35 27c12-3 18-10 16-17-9 1-16 7-16 17Z" fill="#8fc8f5"/>
      </g>
      <path d="M5 34c8-1 14 2 19 6 3-7 6-10 8-11 3 2 6 5 8 11 5-4 11-7 19-6-2 14-13 22-27 22S7 48 5 34Z" fill="#122c47"/>
      <path d="M23 39c3-4 6-7 9-9 3 2 6 5 9 9" fill="none" stroke="#f2f7fc" stroke-width="2.5" stroke-linecap="round"/>
    </svg>
    <span>Creating your recipe…</span>
  </div>`;
  result.scrollIntoView({behavior: "smooth", block: "center"});
  try {
    let recipe;
    let recipeProvider;
    let recipeNotice;
    if (location.protocol !== "file:") {
      const response = await fetch("/recipe",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({ingredients,taste})});
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "The server is busy at the moment. Please try again shortly.");
      recipe = data.recipe;
      recipeProvider = data.provider;
      recipeNotice = data.notice;
    }
    if (!recipe) throw new Error("The server is busy at the moment. Please try again shortly.");
    await keepSpinnerVisible();
    result.replaceChildren();
    if (recipeNotice) add(result, "p", recipeNotice);
    add(result,"small",recipeProvider === "Local backup" ? "Quick recipe · local backup" : "AI-generated recipe");
    add(result,"h3",recipe.name);
    showRecipe(result,recipe);
    const save = add(result,"button",collection.some(item => item.name === recipe.name) ? "♥" : "♡");
    save.className = "recipe-save-button recipe-save-button--generated";
    const hasSaved = () => collection.some(item => item.name === recipe.name);
    save.setAttribute("aria-label", hasSaved() ? `Remove ${recipe.name} from My collection` : `Save ${recipe.name} to My collection`);
    save.setAttribute("aria-pressed", String(hasSaved()));
    save.title = hasSaved() ? "Remove from My collection" : "Save to My collection";
    save.onclick = () => {
      const savedIndex = collection.findIndex(item => item.name === recipe.name);
      if (savedIndex >= 0) collection.splice(savedIndex, 1);
      else collection.push(recipe);
      const isSaved = savedIndex < 0;
      let stored = false;
      try {localStorage.setItem("recipe-project",JSON.stringify(collection));stored=true;} catch {}
      save.textContent = isSaved ? "♥" : "♡";
      save.setAttribute("aria-pressed", String(isSaved));
      save.setAttribute("aria-label", isSaved ? `Remove ${recipe.name} from My collection` : `Save ${recipe.name} to My collection`);
      save.title = stored ? (isSaved ? "Remove from My collection" : "Save to My collection") : "Could not update My collection";
    };
    result.scrollIntoView({behavior: "smooth", block: "start"});
  } catch (error) {
    await keepSpinnerVisible();
    result.textContent=error.message || "The server is busy at the moment. Please try again shortly.";
  }
  finally {setRecipeActionsBusy(false);}
};

const ingredientInput = document.querySelector("#ingredients");
const ingredientOptions = document.querySelector("#ingredient-options");
const suggestionBox = document.querySelector("#ingredient-suggestions");
const choices = [...ingredientOptions.querySelectorAll("input")];
let suggestionRequest;
let suggestionTimer;

function getIngredients() {
  return ingredientInput.value.split(",").map(value => value.trim()).filter(Boolean);
}

function syncChoices() {
  const values = getIngredients().map(value => value.toLowerCase());
  choices.forEach(choice => { choice.checked = values.includes(choice.value.toLowerCase()); });
}

function currentIngredientQuery() {
  const currentPart = ingredientInput.value.split(",").at(-1).trim();
  return currentPart.split(/\s+/).at(-1) || "";
}

function addSuggestedIngredient(item) {
  const parts = ingredientInput.value.split(",").map(value => value.trim()).filter(Boolean);
  if (parts.length) parts.pop();
  parts.push(item);
  ingredientInput.value = `${parts.join(", ")}, `;
}

async function loadIngredientSuggestions() {
  const query = currentIngredientQuery();
  suggestionBox.replaceChildren();
  suggestionBox.hidden = true;
  if (query.length < 2) return;

  suggestionRequest?.abort();
  suggestionRequest = new AbortController();
  try {
    const response = await fetch(`/ingredients/suggest?q=${encodeURIComponent(query)}`, {signal: suggestionRequest.signal});
    if (!response.ok) return;
    const {suggestions} = await response.json();
    const selected = getIngredients().map(value => value.toLowerCase());
    const available = suggestions.filter(item => !selected.includes(item.toLowerCase()));
    if (!available.length) {
      add(suggestionBox, "span", "No matching ingredients found.");
      suggestionBox.hidden = false;
      return;
    }

    available.forEach(item => {
      const option = add(suggestionBox, "button", item);
      option.type = "button";
      option.className = "ingredient-suggestion";
      option.setAttribute("role", "option");
      option.addEventListener("click", () => {
        addSuggestedIngredient(item);
        suggestionBox.replaceChildren();
        suggestionBox.hidden = true;
        syncChoices();
        ingredientInput.focus();
      });
    });
    suggestionBox.hidden = false;
  } catch (error) {
    if (error.name !== "AbortError") console.error("Ingredient suggestions unavailable", error);
  }
}

ingredientInput.addEventListener("input", () => {
  syncChoices();
  clearTimeout(suggestionTimer);
  suggestionTimer = setTimeout(loadIngredientSuggestions, 180);
});

ingredientInput.addEventListener("keydown", event => {
  if (event.key === "Escape") suggestionBox.hidden = true;
});

document.addEventListener("click", event => {
  if (!event.target.closest(".ingredient-picker")) suggestionBox.hidden = true;
});

ingredientOptions.addEventListener("change", event => {
  const choice = event.target;
  const values = getIngredients().filter(value => value.toLowerCase() !== choice.value.toLowerCase());
  if (choice.checked) values.push(choice.value);
  const updated = values.join(", ");
  if (updated.length <= ingredientInput.maxLength) ingredientInput.value = updated;
  syncChoices();
});

syncChoices();
