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

function renderCollection() {
    saved.replaceChildren();
    if (recipes.length === 0) {
        saved.textContent = "Your saved recipes will appear here.";
        return;
    }

    recipes.forEach((recipe, index) => {
        const card = add(saved, "details", "");
        const summary = add(card, "summary", recipe.name);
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
