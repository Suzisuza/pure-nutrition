const form = document.querySelector("form");
const result = document.querySelector("#result");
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
function renderCollection() {
  const saved = document.querySelector("#saved");
  saved.replaceChildren();
  if (!collection.length) saved.textContent = "Your saved recipes will appear here.";
  collection.forEach(recipe => {
    const row = add(saved,"details","");
    add(row,"summary",recipe.name);
    showRecipe(row,recipe);
  });
}
form.onsubmit = async event => {
  event.preventDefault();
  const ingredients = document.querySelector("#ingredients").value.trim();
  if (!ingredients) {result.textContent = "Enter at least one ingredient."; return;}
  const taste = form.elements.taste.value;
  form.querySelector("button").disabled = true;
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
      renderCollection();
      try {localStorage.setItem("recipe-project",JSON.stringify(collection));save.textContent="Saved";} catch {save.textContent="Saved for this session";}
      save.disabled=true;
    };
  } catch {result.textContent="The recipe service is unavailable. Please try again.";}
  finally {form.querySelector("button").disabled = false;}
};
renderCollection();
