const fallbackIronNutrients = [
  ["Calories", "kcal", "Energy"], ["Protein", "g", "Macros"],
  ["Total fat", "g", "Macros"], ["Saturated fat", "g", "Macros"],
  ["Trans fat", "g", "Macros"], ["Carbohydrates", "g", "Macros"],
  ["Fiber", "g", "Macros"], ["Total sugars", "g", "Macros"],
  ["Sodium", "mg", "Macros"], ["Cholesterol", "mg", "Macros"],
  ["Calcium", "mg", "Minerals"], ["Iron", "mg", "Minerals"],
  ["Magnesium", "mg", "Minerals"], ["Phosphorus", "mg", "Minerals"],
  ["Potassium", "mg", "Minerals"], ["Zinc", "mg", "Minerals"],
  ["Vitamin A", "µg", "Vitamins"], ["Vitamin C", "mg", "Vitamins"],
  ["Vitamin D", "µg", "Vitamins"], ["Vitamin E", "mg", "Vitamins"],
  ["Vitamin K", "µg", "Vitamins"], ["Thiamin (B1)", "mg", "Vitamins"],
  ["Riboflavin (B2)", "mg", "Vitamins"], ["Niacin (B3)", "mg", "Vitamins"],
  ["Vitamin B6", "mg", "Vitamins"], ["Folate", "µg", "Vitamins"],
  ["Vitamin B12", "µg", "Vitamins"],
].map(([label, unit, group]) => ({label, unit, group, value: null}));

function renderIronNutrition(card, nutrition) {
  card.recipeNutrition = nutrition || null;
  const rows = nutrition?.nutrients?.length ? nutrition.nutrients : fallbackIronNutrients;
  const iron = rows.find(item => item.label === "Iron");
  card.querySelector("[data-iron]").textContent = iron?.value == null ? "-" : `${iron.value} ${iron.unit}`;

  const output = card.querySelector("[data-nutrition-results]");
  output.replaceChildren();
  for (const group of ["Energy", "Macros", "Minerals", "Vitamins"]) {
    const items = rows.filter(item => item.group === group);
    if (!items.length) continue;
    const heading = document.createElement("h4");
    heading.textContent = group;
    output.append(heading);
    const grid = document.createElement("dl");
    grid.className = "protein-nutrient-grid";
    for (const item of items) {
      const cell = document.createElement("div");
      cell.className = "protein-nutrient";
      const label = document.createElement("dt");
      label.textContent = item.label;
      const value = document.createElement("dd");
      value.textContent = item.value == null ? "-" : `${item.value} ${item.unit}`;
      cell.append(label, value);
      grid.append(cell);
    }
    output.append(grid);
  }
  const note = document.createElement("small");
  note.textContent = "Estimated per serving from USDA FoodData Central ingredient records. A dash means a value was unavailable.";
  output.append(note);
}

async function loadIronNutrition() {
  const cards = [...document.querySelectorAll(".protein-card[data-recipe]")];
  try {
    const response = await fetch("/iron-rich-recipes/nutrition");
    if (!response.ok) throw new Error("Nutrition lookup failed");
    const data = await response.json();
    cards.forEach(card => renderIronNutrition(card, data.recipes?.[card.dataset.recipe]));
  } catch {
    cards.forEach(card => renderIronNutrition(card, null));
  }
}

loadIronNutrition();
