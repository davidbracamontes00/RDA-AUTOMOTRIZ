/* Flujo independiente: no comparte archivos ni estado con Reporte de Afluencia. */
const Performance = (() => {
    const agencies = [
        { id: 1, name: "CHIHUAHUA" },
        { id: 2, name: "JUÁREZ" },
        { id: 3, name: "DELICIAS" }
    ];
    const files = new Map();
    const processButton = document.getElementById("btnProcesarPerformance");
    const dashboard = document.getElementById("performanceDashboard");
    const status = document.getElementById("performanceStatus");

    function setStatus(message, type = "") {
        status.textContent = message;
        status.className = `performance-status ${type}`;
    }

    function selectFile(agency) {
        const input = document.createElement("input");
        input.type = "file";
        input.accept = ".xlsx,.xls";
        input.onchange = () => {
            const file = input.files[0];
            if (!file) return;
            files.set(agency.id, file);
            const button = document.getElementById(`performance_file_${agency.id}`);
            button.classList.add("loaded");
            button.querySelector("span").textContent = file.name;
            processButton.disabled = files.size === 0;
            setStatus(`${files.size} de 3 archivos de Performance seleccionados.`);
        };
        input.click();
    }

    function badge(level) {
        const css = level === "Buen performance" ? "good" : level === "En riesgo" ? "risk" : "follow";
        return `<span class="performance-badge ${css}">${escapeHtml(level)}</span>`;
    }

    function escapeHtml(value) {
        return String(value ?? "").replace(/[&<>"']/g, character => ({
            "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
        })[character]);
    }

    function render(data) {
        if (!data.rows.length) {
            dashboard.innerHTML = "<p>No se encontraron asesores en los archivos cargados.</p>";
            return;
        }
        const counts = data.summary || {};
        dashboard.innerHTML = `
            <div class="performance-summary">
                <div class="summary-card good"><b>${counts["Buen performance"] || 0}</b><span>Buen performance</span></div>
                <div class="summary-card follow"><b>${counts["En seguimiento"] || 0}</b><span>En seguimiento</span></div>
                <div class="summary-card risk"><b>${counts["En riesgo"] || 0}</b><span>En riesgo</span></div>
            </div>
            <div class="performance-table-wrap"><table class="performance-table">
                <thead><tr><th>Agencia</th><th>Asesor</th><th>Leads</th><th>Citas asistidas</th><th>Demos asistidas</th><th>Créditos OK</th><th>Apartados</th><th>Tomas</th><th>Ventas mes</th><th>Puntaje</th><th>Segmentación</th></tr></thead>
                <tbody>${data.rows.map(row => `<tr class="row-${row.nivel === "Buen performance" ? "good" : row.nivel === "En riesgo" ? "risk" : "follow"}">
                    <td>${escapeHtml(row.agencia)}</td><td>${escapeHtml(row.usuario)}</td><td>${escapeHtml(row.leads)}</td><td>${escapeHtml(row.citas_asistidas)}</td><td>${escapeHtml(row.demos_asistidas)}</td><td>${escapeHtml(row.creditos_ok)}</td><td>${escapeHtml(row.apartados)}</td><td>${escapeHtml(row.toma)}</td><td>${escapeHtml(row.ventas_mes)}</td><td><strong>${escapeHtml(row.puntaje)}</strong></td><td>${badge(row.nivel)}</td>
                </tr>`).join("")}</tbody>
            </table></div>`;
    }

    async function process() {
        if (!files.size) return;
        processButton.disabled = true;
        setStatus("Leyendo los archivos y calculando el performance…");
        const form = new FormData();
        agencies.forEach(agency => {
            const file = files.get(agency.id);
            if (file) form.append(`performance_${agency.id}`, file, file.name);
            form.append(`agencia_${agency.id}`, agency.name);
        });
        try {
            const response = await fetch("/performance/process", { method: "POST", body: form });
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "No se pudo procesar el archivo.");
            render(data);
            setStatus("Tablero de Performance actualizado.", "success");
        } catch (error) {
            setStatus(error.message, "error");
        } finally {
            processButton.disabled = files.size === 0;
        }
    }

    function init() {
        agencies.forEach(agency => document.getElementById(`performance_file_${agency.id}`).addEventListener("click", () => selectFile(agency)));
        processButton.addEventListener("click", process);
    }
    return Object.freeze({ init });
})();

document.addEventListener("DOMContentLoaded", Performance.init);
