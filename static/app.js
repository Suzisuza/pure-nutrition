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

searchButton.addEventListener("click", async () => {
  if (searchButton.disabled || !form.reportValidity()) return;
  const ingredients = document.querySelector("#ingredients").value.trim();
  if (!ingredients) {
    result.textContent = "Enter at least one ingredient.";
    return;
  }

  const taste = form.elements.taste.value;
  setRecipeActionsBusy(true);
  result.textContent = "Searching the web for recipes…";

  try {
    if (location.protocol === "file:") throw new Error("Server required");
    const response = await fetch("/recipe/search", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({ingredients, taste})
    });
    if (!response.ok) throw new Error("Search unavailable");
    const {results} = await response.json();

    result.replaceChildren();
    if (results.length) {
      add(result, "h3", "Recipes from the web");
      const list = add(result, "ul", "");
      for (const {title, url} of results) {
        addSourceLink(add(list, "li", ""), title, url);
      }
    } else {
      add(result, "p", "No matching recipes were found.");
    }
  } catch {
    result.textContent = "Built-in web search is unavailable. Try these search links.";
  } finally {
    showSearchLinks(ingredients, taste);
    setRecipeActionsBusy(false);
  }
});
const samples = [
  {name:"Banana crunch yogurt bowl", taste:"Sweet", items:["plain Greek yogurt","banana","oats"], steps:["Spoon 200 g of plain Greek yogurt into a bowl.","Slice a banana over the yogurt and sprinkle with two tablespoons of oats."]},
  {name:"Chickpea cottage cheese toast", taste:"Savory", items:["chickpeas","cottage cheese","bread"], steps:["Toast a slice of bread and spread with cottage cheese.","Mash two spoonfuls of cooked chickpeas and pile them on top."]}
];
function add(parent, tag, value) {
  const node = document.createElement(tag);
  node.textContent = value;
  parent.append(node);
  return node;
}
function showRecipe(parent, recipe) {
  add(parent,"p",recipe.items.join(" · "));
  const list = add(parent,"ol","");
  recipe.steps.forEach(step => add(list,"li",step));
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
  result.textContent = "Finding your recipe…";
  try {
    let recipe;
    if (location.protocol !== "file:") {
      const response = await fetch("/recipe",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({ingredients,taste})});
      if (!response.ok) throw Error();
      recipe = (await response.json()).recipe;
    }
    const generated = Boolean(recipe);
    if (!recipe) {
      const score = item => item.items.filter(word => ingredients.toLowerCase().includes(word.split(" ").pop())).length;
      recipe = samples.filter(item => taste === "Surprise me" || item.taste === taste).sort((a,b) => score(b)-score(a))[0];
    }
    result.replaceChildren();
    add(result,"small",generated ? "AI-generated recipe" : "Sample recipe · Preview mode");
    add(result,"h3",recipe.name);
    showRecipe(result,recipe);
    const save = add(result,"button","Save to collection");
    save.onclick = () => {
      if (!collection.some(item => item.name === recipe.name)) collection.push(recipe);
      try {localStorage.setItem("recipe-project",JSON.stringify(collection));save.textContent="Saved";} catch {save.textContent="Saved for this session";}
      save.disabled=true;
    };
  } catch {result.textContent="The recipe service is unavailable. Please try again.";}
  finally {setRecipeActionsBusy(false);}
};

const ingredientInput = document.querySelector("#ingredients");
const ingredientOptions = document.querySelector("#ingredient-options");
const choices = [...ingredientOptions.querySelectorAll("input")];
function getIngredients() {
  return ingredientInput.value.split(",").map(value => value.trim()).filter(Boolean);
}
function syncChoices() {
  const values = getIngredients().map(value => value.toLowerCase());
  choices.forEach(choice => { choice.checked = values.includes(choice.value.toLowerCase()); });
}
ingredientInput.addEventListener("input", syncChoices);
ingredientOptions.addEventListener("change", event => {
  const choice = event.target;
  const values = getIngredients().filter(value => value.toLowerCase() !== choice.value.toLowerCase());
  if (choice.checked) values.push(choice.value);
  const updated = values.join(", ");
  if (updated.length <= ingredientInput.maxLength) ingredientInput.value = updated;
  syncChoices();
});
syncChoices();
