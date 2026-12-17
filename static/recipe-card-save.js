function loadSavedRecipes() {
  try {
    const recipes = JSON.parse(localStorage.getItem("recipe-project") || "[]");
    return Array.isArray(recipes) ? recipes : [];
  } catch {
    return [];
  }
}

function recipeFromCard(card) {
  const name = card.querySelector("h3")?.textContent?.trim();
  const items = [...card.querySelectorAll(".recipe-ingredient-list li")]
    .map(item => item.textContent.trim())
    .filter(Boolean);
  const steps = [...card.querySelector("details:not(.nutrition-details) ol")?.querySelectorAll("li") || []]
    .map(step => step.textContent.trim())
    .filter(Boolean);
  if (!name || !items.length || !steps.length) return null;
  return {
    id: card.dataset.recipe,
    name,
    items,
    steps,
    nutrition: card.recipeNutrition || null,
  };
}

function isAlreadySaved(recipes, recipe) {
  return recipes.some(item => item.id === recipe.id || item.name === recipe.name);
}

for (const card of document.querySelectorAll(".protein-card[data-recipe]")) {
  const recipe = recipeFromCard(card);
  if (!recipe) continue;

  const button = document.createElement("button");
  button.type = "button";
  button.className = "recipe-save-button";
  button.textContent = "♡";
  button.setAttribute("aria-label", `Save ${recipe.name} to My collection`);
  button.title = "Save to My collection";
  button.setAttribute("aria-pressed", "false");

  if (isAlreadySaved(loadSavedRecipes(), recipe)) {
    button.textContent = "♥";
    button.setAttribute("aria-label", `Remove ${recipe.name} from My collection`);
    button.title = "Remove from My collection";
    button.setAttribute("aria-pressed", "true");
  }

  button.addEventListener("click", () => {
    const saved = loadSavedRecipes();
    const currentRecipe = recipeFromCard(card);
    if (!currentRecipe) return;
    const savedIndex = saved.findIndex(item => item.id === currentRecipe.id || item.name === currentRecipe.name);
    if (savedIndex >= 0) saved.splice(savedIndex, 1);
    else saved.push(currentRecipe);
    const isSaved = savedIndex < 0;
    try {
      localStorage.setItem("recipe-project", JSON.stringify(saved));
      button.textContent = isSaved ? "♥" : "♡";
      button.setAttribute("aria-pressed", String(isSaved));
      button.setAttribute("aria-label", isSaved ? `Remove ${currentRecipe.name} from My collection` : `Save ${currentRecipe.name} to My collection`);
      button.title = isSaved ? "Remove from My collection" : "Save to My collection";
    } catch {
      button.title = "Could not update My collection";
    }
  });

  const imageFrame = card.querySelector(".protein-card-image");
  (imageFrame || card).append(button);
  if (imageFrame) {
    const photo = imageFrame.querySelector("img");
    const alignButtonWithPhoto = () => {
      const frameWidth = imageFrame.clientWidth;
      const frameHeight = imageFrame.clientHeight;
      const photoWidth = photo.naturalWidth;
      const photoHeight = photo.naturalHeight;
      if (!frameWidth || !frameHeight || !photoWidth || !photoHeight) return;
      const scale = Math.min(frameWidth / photoWidth, frameHeight / photoHeight);
      const horizontalInset = (frameWidth - photoWidth * scale) / 2;
      const verticalInset = (frameHeight - photoHeight * scale) / 2;
      button.style.top = `${verticalInset + 10}px`;
      button.style.right = `${horizontalInset + 10}px`;
    };
    if (photo.complete) alignButtonWithPhoto();
    else photo.addEventListener("load", alignButtonWithPhoto, {once: true});
    window.addEventListener("resize", alignButtonWithPhoto);
  }
}
