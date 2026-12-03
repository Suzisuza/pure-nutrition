function add(parent, tag, value) {
    const node = document.createElement(tag);
    node.textContent = value;
    parent.append(node);
    return node;
}

function showRecipe(parent, recipe) {
    add(parent, "p", recipe.items.join(" · "));
    const steps = add(parent, "ol", "");
    recipe.steps.forEach(step => add(steps, "li", step));
}

const saved = document.querySelector("#saved");
let recipes = [];
try {
    recipes = JSON.parse(localStorage.getItem("recipe-project") || "[]");
    if (!Array.isArray(recipes)) recipes = [];
} catch {
    recipes = [];
}

if (recipes.length === 0) {
    saved.textContent = "Your saved recipes will appear here.";
} else {
    recipes.forEach(recipe => {
        const card = add(saved, "details", "");
        add(card, "summary", recipe.name);
        showRecipe(card, recipe);
    });
}
