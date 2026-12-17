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
    const steps = add(parent, "ol", "");
    recipe.steps.forEach(step => add(steps, "li", step));
    showNutrition(parent, recipe.nutrition);
}

function formatIngredients(items) {
    return items.filter(item => !/\bsalt\b|\bblack pepper\b|\bpepper\b.*\bto taste\b|\bto taste\b.*\bpepper\b/i.test(item)).map(text => ({text}));
}

function showNutrition(parent, nutrition) {
    if (!nutrition) return;
    const section = add(parent, "details", "");
    section.className = "nutrition-card";
    add(section, "summary", "Estimated nutrition per serving");
    if (!nutrition.available) {
        add(section, "p", "Nutrition estimates are temporarily unavailable.");
        return;
    }
    for (const group of ["Energy", "Macros", "Minerals", "Vitamins"]) {
        const nutrients = (nutrition.nutrients || []).filter(item => item.group === group);
        if (!nutrients.length) continue;
        add(section, "h5", group);
        const grid = add(section, "dl", "");
        grid.className = "nutrition-grid";
        for (const nutrient of nutrients) {
            const entry = add(grid, "div", "");
            entry.className = "nutrition-value";
            add(entry, "dt", nutrient.label);
            const value = nutrient.value === null ? "—" : `${nutrient.value} ${nutrient.unit}`;
            add(entry, "dd", value);
        }
    }
    if (nutrition.unmatched?.length) {
        add(section, "p", `USDA data could not be matched for: ${nutrition.unmatched.join(", ")}. Values may be incomplete.`);
    }
    add(section, "small", nutrition.note || "Estimated values from USDA FoodData Central.");
    add(section, "small", "Source: USDA FoodData Central.");
}

const saved = document.querySelector("#saved");
let recipes = [];
try {
    recipes = JSON.parse(localStorage.getItem("recipe-project") || "[]");
    if (!Array.isArray(recipes)) recipes = [];
} catch {
    recipes = [];
}

function renderCollection() {
    saved.replaceChildren();
    if (recipes.length === 0) {
        return;
    }

    recipes.forEach((recipe, index) => {
        const card = add(saved, "details", "");
        const summary = add(card, "summary", "");
        const title = add(summary, "span", recipe.name);
        title.className = "saved-recipe-title";
        const remove = add(summary, "button", "Delete");
        remove.type = "button";
        remove.className = "delete-recipe";
        remove.setAttribute("aria-label", `Delete ${recipe.name}`);
        remove.addEventListener("click", event => {
            event.preventDefault();
            event.stopPropagation();
            recipes.splice(index, 1);
            try {
                localStorage.setItem("recipe-project", JSON.stringify(recipes));
            } catch {}
            renderCollection();
        });
        showRecipe(card, recipe);
    });
}

renderCollection();
