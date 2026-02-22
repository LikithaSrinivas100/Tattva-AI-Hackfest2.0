/**
 * connect.js — Connection page interactivity.
 * Handles: DB type switcher, file upload, drag-and-drop, button state.
 */

const dbTypeSelect = document.getElementById("db-type");
const sqliteGroup = document.getElementById("sqlite-upload-group");
const connStringGroup = document.getElementById("conn-string-group");
const connStringInput = document.getElementById("connection-string");
const fileInput = document.getElementById("db-file-input");
const browseBtn = document.getElementById("browse-btn");
const uploadArea = document.getElementById("upload-area");
const fileNameDisplay = document.getElementById("file-name-display");
const analyzeBtn = document.getElementById("analyze-btn");
const btnLabel = document.getElementById("btn-label");
const spinner = document.getElementById("spinner");
const connectForm = document.getElementById("connect-form");

let selectedFile = null;

// ── DB Type switcher ─────────────────────────────────────────────────────
function handleDbTypeChange() {
    const isSqlite = dbTypeSelect.value === "sqlite";
    const isSnowflake = dbTypeSelect.value === "snowflake";

    sqliteGroup.hidden = !isSqlite;
    connStringGroup.hidden = isSqlite || isSnowflake;

    // Update placeholder text per DB type
    if (connStringInput) {
        const placeholders = {
            postgresql: "postgresql://user:password@host:5432/dbname",
            sqlserver: "mssql+pyodbc://user:password@host/dbname?driver=ODBC+Driver+17+for+SQL+Server",
            mysql: "mysql+pymysql://root:password@localhost:3306/dbname",
        };
        connStringInput.placeholder = placeholders[dbTypeSelect.value] || "";
    }

    updateBtnState();
}

dbTypeSelect.addEventListener("change", handleDbTypeChange);
handleDbTypeChange(); // run on load

// ── File upload ──────────────────────────────────────────────────────────
browseBtn.addEventListener("click", () => fileInput.click());

uploadArea.addEventListener("click", (e) => {
    if (e.target !== browseBtn) fileInput.click();
});

fileInput.addEventListener("change", () => {
    if (fileInput.files.length > 0) setFile(fileInput.files[0]);
});

uploadArea.addEventListener("dragover", (e) => {
    e.preventDefault();
    uploadArea.classList.add("drag-over");
});
uploadArea.addEventListener("dragleave", () => uploadArea.classList.remove("drag-over"));
uploadArea.addEventListener("drop", (e) => {
    e.preventDefault();
    uploadArea.classList.remove("drag-over");
    const file = e.dataTransfer?.files[0];
    if (file) setFile(file);
});

function setFile(file) {
    selectedFile = file;
    fileNameDisplay.textContent = file.name;
    fileNameDisplay.classList.add("selected");
    updateBtnState();
}

// ── Button state ─────────────────────────────────────────────────────────
function updateBtnState() {
    const isSqlite = dbTypeSelect.value === "sqlite";
    const isSnowflake = dbTypeSelect.value === "snowflake";

    if (isSnowflake) {
        analyzeBtn.disabled = true;
        return;
    }
    if (isSqlite) {
        analyzeBtn.disabled = !selectedFile;
    } else {
        analyzeBtn.disabled = (connStringInput.value.trim().length === 0);
    }
}

connStringInput && connStringInput.addEventListener("input", updateBtnState);

// ── Loading state on submit ───────────────────────────────────────────────
connectForm.addEventListener("submit", () => {
    analyzeBtn.disabled = true;
    if (spinner) spinner.hidden = false;
    const icon = analyzeBtn.querySelector(".btn-icon");
    if (icon) icon.hidden = true;
    if (btnLabel) btnLabel.textContent = "Connecting…";
});
