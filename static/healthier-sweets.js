const fallbackNutrients = [
  ["Calories", "kcal", "Energy"],
  ["Protein", "g", "Macros"], ["Total fat", "g", "Macros"],
  ["Saturated fat", "g", "Macros"], ["Trans fat", "g", "Macros"],
  ["Carbohydrates", "g", "Macros"], ["Fiber", "g", "Macros"],
  ["Total sugars", "g", "Macros"], ["Sodium", "mg", "Macros"],
  ["Cholesterol", "mg", "Macros"],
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

function renderNutrition(card, nutrition) {
  card.recipeNutrition = nutrition || null;
  const servingLabel = card.dataset.servingLabel || "bar";
  const rows = nutrition?.nutrients?.length ? nutrition.nutrients : fallbackNutrients;
  const calories = rows.find(item => item.label === "Calories");
  card.querySelector("[data-calorie-label]").textContent = `Calories per ${servingLabel}:`;
  card.querySelector("[data-calories]").textContent = calories?.value == null
    ? "-"
    : `${calories.value} ${calories.unit}`;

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
  note.textContent = `Estimated per ${servingLabel} from USDA FoodData Central ingredient records. A dash means a value was unavailable.`;
  output.append(note);
}

async function loadSweetNutrition() {
  const cards = [...document.querySelectorAll(".protein-card[data-recipe]")];
  try {
    const response = await fetch("/healthier-sweets/nutrition");
    if (!response.ok) throw new Error("Nutrition lookup failed");
    const data = await response.json();
    cards.forEach(card => renderNutrition(card, data.recipes?.[card.dataset.recipe]));
  } catch {
    cards.forEach(card => renderNutrition(card, null));
    document.querySelectorAll("[data-nutrition-results]").forEach(output => {
      const note = document.createElement("small");
      note.textContent = "USDA nutrition estimates could not be loaded. Please refresh to try again.";
      output.append(note);
    });
  }
}

loadSweetNutrition();
