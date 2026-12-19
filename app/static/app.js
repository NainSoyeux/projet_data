const sector = document.querySelector("#sector");
const model = document.querySelector("#model");
const modelInfo = document.querySelector("#model-info");
const historical = document.querySelector("#historical-inputs");
const result = document.querySelector("#result");
const status = document.querySelector("#status");
const form = document.querySelector("#prediction-form");
const button = form.querySelector("button");
button.disabled = true;
let configurations = null;

const labels = [
  ["equity_to_assets", "Fonds propres / actif"],
  ["operating_margin", "Marge d'exploitation"],
  ["return_on_assets", "Résultat net / actif"],
];
for (const year of [2, 3]) {
  const container = document.querySelector(`[data-year="${year}"]`);
  for (const [name, label] of labels) {
    const id = `${name}_n${year}`;
    const wrapper = document.createElement("div");
    const caption = document.createElement("label");
    caption.htmlFor = id;
    caption.textContent = label;
    const field = document.createElement("div");
    field.className = "percent-field";
    const input = document.createElement("input");
    input.id = id;
    input.name = id;
    input.type = "number";
    input.step = "any";
    input.inputMode = "decimal";
    input.placeholder = "En %";
    input.disabled = true;
    const suffix = document.createElement("span");
    suffix.setAttribute("aria-hidden", "true");
    suffix.textContent = "%";
    field.append(input, suffix);
    wrapper.append(caption, field);
    container.append(wrapper);
  }
}

function currentConfiguration() {
  return configurations?.[sector.value]?.[model.value] || null;
}

function updateForm() {
  const selected = currentConfiguration();
  const usesHistory = selected?.variant === "heavy";
  historical.hidden = !usesHistory;
  for (const year of [2, 3]) {
    for (const [name] of labels) {
      const input = document.getElementById(`${name}_n${year}`);
      input.disabled = !usesHistory;
      input.required = usesHistory;
    }
  }
  modelInfo.textContent = selected
    ? `${selected.label} · version ${usesHistory ? "historique (N−1 à N−3)" : "légère (N−1)"}. Rang calculé avec ce modèle et ce secteur.`
    : "";
  result.hidden = true;
}
sector.addEventListener("change", updateForm);
model.addEventListener("change", updateForm);

async function checkServer() {
  try {
    const versionResponse = await fetch("/version", { cache: "no-store" });
    const version = await versionResponse.json();
    if (!versionResponse.ok || version.app_version !== "0.3.0") {
      throw new Error("Serveur à redémarrer : arrêtez-le avec Ctrl+C, puis relancez make serve et rechargez cette page.");
    }
    const health = await fetch("/health", { cache: "no-store" });
    if (!health.ok) throw new Error("Modèles absents : exécutez make reproduce, puis relancez make serve.");
    configurations = version.models;
    updateForm();
    status.classList.add("ok");
    status.textContent = "Modèles prêts";
    button.disabled = false;
  } catch (error) {
    status.classList.add("error");
    status.textContent = error.message || "API indisponible";
  }
}
checkServer();

form.addEventListener("submit", async event => {
  event.preventDefault();
  const selected = currentConfiguration();
  if (!selected) return;
  button.disabled = true;
  result.hidden = true;
  const values = {};
  for (const name of selected.required_ratios) {
    const input = document.getElementById(name);
    values[name] = Number(input.value.replace(",", ".")) / 100;
  }
  try {
    const response = await fetch("/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sector: sector.value, model: model.value, ratios: values }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Entrée invalide");
    if (!Number.isFinite(data.rank_100)) {
      throw new Error("Serveur à redémarrer : arrêtez-le avec Ctrl+C, puis relancez make serve et rechargez cette page.");
    }
    result.classList.remove("error");
    result.innerHTML = "";
    const title = document.createElement("h2");
    title.textContent = `Secteur ${data.sector} · ${data.model} (${data.variant === "heavy" ? "historique" : "léger"})`;
    const score = document.createElement("strong");
    score.textContent = `Rang ${data.rank_100.toFixed(1).replace(".", ",")} / 100`;
    const track = document.createElement("div");
    track.className = "rank-track";
    track.setAttribute("role", "meter");
    track.setAttribute("aria-label", "Rang relatif parmi les dossiers de validation du secteur et du modèle");
    track.setAttribute("aria-valuemin", "0");
    track.setAttribute("aria-valuemax", "100");
    track.setAttribute("aria-valuenow", String(data.rank_100));
    const fill = document.createElement("div");
    fill.className = "rank-fill";
    fill.style.width = `${data.rank_100}%`;
    track.append(fill);
    const note = document.createElement("p");
    note.textContent = "Rang comparé aux dossiers de validation du même secteur et du même modèle. Plus il est élevé, plus le dossier est prioritaire pour examen. Ce n'est pas une probabilité de procédure.";
    result.append(title, score, track, note);
  } catch (error) {
    result.classList.add("error");
    result.textContent = error.message;
  } finally {
    result.hidden = false;
    button.disabled = false;
  }
});
