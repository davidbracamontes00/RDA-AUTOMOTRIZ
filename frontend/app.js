const STORAGE_KEY = "rda-sales-brand-settings-v1";
const AGENCY_FILES = ["fuentes", "citas", "demos"];
const DEFAULT_BRANDS = [
  { id: "mg", name: "MG", agencies: [
    { id: 1, nombre: "MG Chihuahua", gerentes: [{ nombre: "Karina Chavarría", inicial: "K" }, { nombre: "Cindy Muñoz", inicial: "C" }] },
    { id: 2, nombre: "MG Juárez", gerentes: [{ nombre: "Alejandra Mota", inicial: "A" }] },
    { id: 3, nombre: "MG Delicias", gerentes: [{ nombre: "Karina Montes", inicial: "K" }] }
  ] },
  { id: "jetour", name: "Jetour", agencies: [
    { id: 1, nombre: "Jetour Chihuahua", gerentes: [] }, { id: 2, nombre: "Jetour Juárez", gerentes: [] }, { id: 3, nombre: "Jetour Delicias", gerentes: [] }
  ] }
];
const elements = Object.fromEntries(["brandNav","brandTitle","intro","agencyGrid","addAgencyButton","processButton","downloadButton","resetButton","processStatus","progressPanel","progressBar","progressValue","progressStep","results"].map(id => [id, document.getElementById(id)]));
const state = { brands: loadBrands(), activeBrandId: "mg", view: "afluencia", files: new Map(), downloadUrl: null, processing: false };
let progressTimer = null;

function loadBrands() { try { const saved = JSON.parse(localStorage.getItem(STORAGE_KEY)); if (Array.isArray(saved) && saved.length) return saved; } catch (_) { localStorage.removeItem(STORAGE_KEY); } return structuredClone(DEFAULT_BRANDS); }
function saveBrands() { localStorage.setItem(STORAGE_KEY, JSON.stringify(state.brands)); }
function brand() { return state.brands.find(item => item.id === state.activeBrandId); }
function key(id, type) { return `${state.activeBrandId}:${id}:${type}`; }
function escapeHtml(value) { return String(value ?? "").replace(/[&<>"']/g, character => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[character]); }
function setStatus(message, type = "") { elements.processStatus.textContent = message; elements.processStatus.className = `process-status ${type}`; }
function setProgress(value, step) { elements.progressPanel.hidden = false; elements.progressBar.style.width = `${value}%`; elements.progressValue.textContent = `${value}%`; elements.progressStep.textContent = step; }
function startProgress() { let value = 12; setProgress(value, "Enviando solicitud"); progressTimer = window.setInterval(() => { value = Math.min(value + (value < 45 ? 8 : 3), 88); setProgress(value, value < 45 ? "Enviando archivos" : "Esperando turno o procesando información"); }, 900); }
function finishProgress(success) { window.clearInterval(progressTimer); progressTimer = null; setProgress(100, success ? "Proceso terminado" : "No se pudo terminar el proceso"); }
function setProcessingControls(disabled) {
  elements.processButton.disabled = disabled;
  elements.resetButton.disabled = disabled;
  elements.addAgencyButton.disabled = disabled;
  elements.agencyGrid.querySelectorAll("input, button").forEach(control => { control.disabled = disabled; });
  document.querySelectorAll(".view-tab, #brandNav button").forEach(control => { control.disabled = disabled; });
  elements.downloadButton.disabled = disabled || !state.downloadUrl;
}
function changeAgency(id, callback) { const agency = brand().agencies.find(item => item.id === id); if (agency) { callback(agency); saveBrands(); } }

function render() {
  elements.brandTitle.textContent = brand().name;
  elements.brandNav.innerHTML = state.brands.map(item => `<button class="brand-button ${item.id === state.activeBrandId ? "active" : ""}" data-brand="${item.id}" type="button"><span></span>${escapeHtml(item.name)}</button>`).join("");
  const performance = state.view === "performance";
  elements.intro.innerHTML = `<p>${performance ? "Carga los reportes de Performance que quieras analizar." : "Carga Fuentes, Citas y Demos para consolidar el reporte de afluencia."}</p><small>${performance ? "La tabla se detecta desde la celda B6." : "Los gerentes se guardan automáticamente en este navegador. Con un gerente, todos se asignan a él; con varios, se usa la inicial del vendedor."}</small>`;
  elements.agencyGrid.innerHTML = brand().agencies.map(agency => card(agency, performance)).join("");
  document.querySelectorAll(".view-tab").forEach(button => button.classList.toggle("active", button.dataset.view === state.view));
  elements.downloadButton.disabled = !state.downloadUrl;
}
function card(agency, performance) {
  const managers = agency.gerentes.map((manager, index) => `<div class="manager-row" data-manager="${index}"><input data-field="manager-name" value="${escapeHtml(manager.nombre)}" placeholder="Nombre del gerente"><input class="initial" data-field="manager-initial" value="${escapeHtml(manager.inicial)}" maxlength="1" placeholder="K"><button class="icon-button danger" data-action="remove-manager" type="button">×</button></div>`).join("") || '<p class="empty-managers">Sin gerentes; los asesores quedarán sin gerente.</p>';
  const upload = (type, label) => { const file = state.files.get(key(agency.id, type)); return `<button class="file-button ${file ? "loaded" : ""}" data-action="file" data-type="${type}" type="button"><span>${label}</span><strong>${file ? escapeHtml(file.name) : "Seleccionar archivo"}</strong><i>${file ? "✓" : "+"}</i></button>`; };
  return `<article class="agency-card" data-agency="${agency.id}"><header><div><span>AGENCIA</span><input class="agency-name" data-field="agency-name" value="${escapeHtml(agency.nombre)}"></div><button class="icon-button" data-action="remove-agency" type="button">×</button></header>${performance ? `<div class="file-list">${upload("performance", "Reporte Performance")}</div>` : `<div class="manager-heading"><span>Gerentes</span><small>Inicial antes del vendedor</small></div><div class="manager-list">${managers}</div><button class="add-manager" data-action="add-manager" type="button">+ Agregar gerente</button><div class="file-list">${upload("fuentes", "Fuentes")}${upload("citas", "Citas")}${upload("demos", "Demos")}</div>`}</article>`;
}
function openPicker(agencyId, type) { const input = document.createElement("input"); input.type = "file"; input.accept = ".xlsx,.xls"; input.onchange = () => { if (input.files[0]) { state.files.set(key(agencyId, type), input.files[0]); state.downloadUrl = null; render(); setStatus("Archivo seleccionado. Completa los archivos de una agencia para procesar."); } }; input.click(); }
function selectedAgencies() { const types = state.view === "afluencia" ? AGENCY_FILES : ["performance"]; return brand().agencies.filter(agency => types.every(type => state.files.has(key(agency.id, type)))); }
function configPayload(agencies = brand().agencies) { return agencies.map(agency => ({ id: agency.id, nombre: agency.nombre.trim(), gerentes: agency.gerentes.map(manager => ({ nombre: manager.nombre.trim(), inicial: manager.inicial.trim().toUpperCase() })).filter(manager => manager.nombre || manager.inicial) })); }
function validate(agencies) {
  if (!agencies.length) return "Selecciona todos los archivos requeridos de al menos una agencia.";
  if (state.view === "performance") return null;
  const invalid = agencies.find(agency => !agency.nombre.trim() || agency.gerentes.some(manager => (manager.nombre.trim() || manager.inicial.trim()) && (!manager.nombre.trim() || !/^[A-Za-zÁÉÍÓÚÑ]$/i.test(manager.inicial.trim()))));
  if (invalid) return `Completa el nombre y la inicial de cada gerente en ${invalid.nombre || "la agencia"}.`;
  const duplicated = agencies.find(agency => { const initials = agency.gerentes.map(manager => manager.inicial.trim().toUpperCase()).filter(Boolean); return new Set(initials).size !== initials.length; });
  return duplicated ? `Las iniciales de ${duplicated.nombre} deben ser únicas.` : null;
}
async function processData() {
  const agencies = selectedAgencies(), error = validate(agencies); if (error) return setStatus(error, "error");
  state.processing = true; state.downloadUrl = null; setProcessingControls(true); setStatus("Solicitud enviada. Puedes dejar esta pestaña abierta mientras se procesa.", "working");
  startProgress();
  const form = new FormData(); form.append("brand", state.activeBrandId); form.append("agencies", JSON.stringify(configPayload(agencies)));
  agencies.forEach(agency => { if (state.view === "afluencia") AGENCY_FILES.forEach(type => { const file = state.files.get(key(agency.id, type)); form.append(`${type}_${agency.id}`, file, file.name); }); else { const file = state.files.get(key(agency.id, "performance")); form.append(`performance_${agency.id}`, file, file.name); } });
  try {
    const response = await fetch(state.view === "afluencia" ? "/process" : "/performance/process", { method: "POST", body: form });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const retryAfter = response.headers.get("Retry-After");
      const requestId = response.headers.get("X-Request-ID");
      const retryMessage = response.status === 503 && retryAfter ? ` Vuelve a intentar en aproximadamente ${retryAfter} segundos.` : "";
      const requestMessage = requestId ? ` Folio de solicitud: ${requestId}.` : "";
      throw new Error(`${data.detail || `No fue posible procesar los archivos (HTTP ${response.status}).`}${retryMessage}${requestMessage}`);
    }
    state.downloadUrl = data.download_url || null; showResults(data); finishProgress(true); setStatus(state.view === "afluencia" ? "Reporte generado correctamente." : "Tablero de Performance actualizado.", "success");
  } catch (requestError) {
    finishProgress(false);
    setStatus(requestError instanceof TypeError ? "No se pudo conectar con el servidor. La solicitud no tiene confirmación; revisa la conexión antes de volver a enviarla." : requestError.message, "error");
  } finally {
    state.processing = false; setProcessingControls(false);
  }
}
function showResults(data) {
  if (state.view === "performance") { const rows = data.rows || []; elements.results.innerHTML = `<h2>Resultado de Performance</h2>${table(["Agencia","Asesor","Leads","Citas","Demos","Ventas","Puntaje","Nivel"], rows.map(row => [row.agencia,row.usuario,row.leads,row.citas_asistidas,row.demos_asistidas,row.ventas_mes,row.puntaje,row.nivel]))}`; return; }
  elements.results.innerHTML = `<h2>Resumen general</h2>${(data.dashboard || []).map(group => `<div class="result-group"><h3>${escapeHtml(group.nombre)}</h3>${table(["Gerente","APV","Piso","Leads Marca","Leads MKT","Citas","Demos"], group.rows.map(row => [row.Gerente || "Sin asignar",row.APV,row.Piso,row["Leads Marca"],row["Leads MKT"],row.Citas,row.Demos]))}</div>`).join("")}`;
}
function table(headers, rows) { return `<div class="table-wrap"><table><thead><tr>${headers.map(header => `<th>${header}</th>`).join("")}</tr></thead><tbody>${rows.map(row => `<tr>${row.map(cell => `<td>${escapeHtml(cell)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`; }

elements.brandNav.addEventListener("click", event => { const button = event.target.closest("[data-brand]"); if (!button || state.processing) return; state.activeBrandId = button.dataset.brand; state.files.clear(); state.downloadUrl = null; elements.results.innerHTML = ""; setStatus("Configura la marca seleccionada y carga sus archivos."); render(); });
elements.agencyGrid.addEventListener("click", event => { const cardElement = event.target.closest("[data-agency]"), action = event.target.closest("[data-action]"); if (!cardElement || !action || state.processing) return; const agencyId = Number(cardElement.dataset.agency); if (action.dataset.action === "file") return openPicker(agencyId, action.dataset.type); if (action.dataset.action === "add-manager") changeAgency(agencyId, agency => agency.gerentes.push({ nombre:"", inicial:"" })); if (action.dataset.action === "remove-manager") changeAgency(agencyId, agency => agency.gerentes.splice(Number(action.closest("[data-manager]").dataset.manager), 1)); if (action.dataset.action === "remove-agency" && brand().agencies.length > 1) { brand().agencies = brand().agencies.filter(agency => agency.id !== agencyId); saveBrands(); } render(); });
elements.agencyGrid.addEventListener("input", event => { if (state.processing) return; const cardElement = event.target.closest("[data-agency]"); if (!cardElement) return; const agencyId = Number(cardElement.dataset.agency); if (event.target.dataset.field === "agency-name") changeAgency(agencyId, agency => agency.nombre = event.target.value); const managerElement = event.target.closest("[data-manager]"); if (managerElement && event.target.dataset.field) changeAgency(agencyId, agency => agency.gerentes[Number(managerElement.dataset.manager)][event.target.dataset.field === "manager-name" ? "nombre" : "inicial"] = event.target.value); });
elements.addAgencyButton.addEventListener("click", () => { const agencies = brand().agencies; agencies.push({ id: Math.max(...agencies.map(agency => agency.id), 0) + 1, nombre:"Nueva agencia", gerentes:[] }); saveBrands(); render(); });
elements.processButton.addEventListener("click", processData); elements.downloadButton.addEventListener("click", () => { if (state.downloadUrl) window.location.assign(state.downloadUrl); });
elements.resetButton.addEventListener("click", () => { if (state.processing) return; const index = state.brands.findIndex(item => item.id === state.activeBrandId); state.brands[index] = structuredClone(DEFAULT_BRANDS.find(item => item.id === state.activeBrandId)); state.files.clear(); state.downloadUrl = null; elements.results.innerHTML = ""; saveBrands(); setStatus("La marca volvió a su configuración inicial."); render(); });
document.querySelectorAll(".view-tab").forEach(button => button.addEventListener("click", () => { if (state.processing) return; state.view = button.dataset.view; state.files.clear(); state.downloadUrl = null; elements.results.innerHTML = ""; setStatus("Carga los archivos para la vista seleccionada."); render(); }));
render();
