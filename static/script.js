/**
 * script.js — Tattva AI frontend logic
 *
 * Sections:
 *  A. State & Element references (declared first to avoid temporal dead zone)
 *  B. Theme switcher (light / dark / system) with localStorage persistence
 *  C. DB type switcher (SQLite file upload vs connection string)
 *  D. File selection (browse button + drag-and-drop)
 *  E. Analyze: POST to /analyze, render results
 *  F. Reset (back to connect view)
 *  G. Rendering helpers
 *  H. Utilities
 */

// ═══════════════════════════════════════════════════════════════════════════
// A. STATE & ELEMENT REFERENCES
// All state variables and DOM references are declared here at the top to
// avoid JavaScript temporal dead zone (TDZ) issues with `const`/`let`.
// ═══════════════════════════════════════════════════════════════════════════

// Mutable state
let selectedFile = null;

// Theme
const THEME_KEY = "tattva-theme";

// DB type switcher elements
const dbTypeSelect = document.getElementById("db-type");
const sqliteGroup = document.getElementById("sqlite-upload-group");
const connStringGroup = document.getElementById("conn-string-group");
const connStringInput = document.getElementById("connection-string");

// File upload elements
const fileInput = document.getElementById("db-file-input");
const browseBtn = document.getElementById("browse-btn");
const uploadArea = document.getElementById("upload-area");
const fileNameDisplay = document.getElementById("file-name-display");

// Analyze button elements
const analyzeBtn = document.getElementById("analyze-btn");
const btnLabel = document.getElementById("btn-label");
const spinner = document.getElementById("spinner");

// Section visibility
const connectSection = document.getElementById("connect-section");
const featuresSection = document.getElementById("features-section");
const resultsSection = document.getElementById("results-section");


// ═══════════════════════════════════════════════════════════════════════════
// B. THEME SWITCHER
// ═══════════════════════════════════════════════════════════════════════════

/**
 * Resolve "system" preference to an actual "light" or "dark" value.
 * @param {string} preference
 * @returns {string}
 */
function resolveTheme(preference) {
    if (preference === "system") {
        return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    }
    return preference;
}

/** Apply chosen theme to <html> and highlight the correct button. */
function applyTheme(preference) {
    const resolved = resolveTheme(preference);
    document.documentElement.setAttribute("data-theme", resolved);
    localStorage.setItem(THEME_KEY, preference);

    document.querySelectorAll(".theme-btn").forEach(btn => {
        btn.classList.toggle("active", btn.dataset.themeVal === preference);
    });
}

// Wire up theme buttons
document.querySelectorAll(".theme-btn").forEach(btn => {
    btn.addEventListener("click", () => applyTheme(btn.dataset.themeVal));
});

// Re-apply if OS preference changes at runtime
window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
    if (localStorage.getItem(THEME_KEY) === "system") applyTheme("system");
});

// Restore saved preference on load (default: dark)
applyTheme(localStorage.getItem(THEME_KEY) || "dark");


// ═══════════════════════════════════════════════════════════════════════════
// C. DB TYPE SWITCHER
// ═══════════════════════════════════════════════════════════════════════════

/**
 * Toggle between SQLite file-upload UI and connection-string input.
 * Called on page load and on every change event.
 */
function handleDbTypeChange() {
    const isSqlite = dbTypeSelect.value === "sqlite";
    sqliteGroup.hidden = !isSqlite;
    connStringGroup.hidden = isSqlite;
    updateAnalyzeBtnState();
}

dbTypeSelect.addEventListener("change", handleDbTypeChange);
// Run immediately on load so UI matches the default "sqlite" value
handleDbTypeChange();


// ═══════════════════════════════════════════════════════════════════════════
// D. FILE SELECTION (browse + drag-and-drop)
// ═══════════════════════════════════════════════════════════════════════════

// Open hidden input on browse-link click
browseBtn.addEventListener("click", () => fileInput.click());

// Open hidden input when clicking anywhere in the upload-area
uploadArea.addEventListener("click", (e) => {
    if (e.target !== browseBtn) fileInput.click();
});

// File dialog selection
fileInput.addEventListener("change", () => {
    if (fileInput.files.length > 0) handleFileSelected(fileInput.files[0]);
});

// Drag & drop
uploadArea.addEventListener("dragover", (e) => {
    e.preventDefault();
    uploadArea.classList.add("drag-over");
});
uploadArea.addEventListener("dragleave", () => uploadArea.classList.remove("drag-over"));
uploadArea.addEventListener("drop", (e) => {
    e.preventDefault();
    uploadArea.classList.remove("drag-over");
    const file = e.dataTransfer?.files[0];
    if (file) handleFileSelected(file);
});

/** Store file reference and update UI labels. */
function handleFileSelected(file) {
    selectedFile = file;
    fileNameDisplay.textContent = file.name;
    fileNameDisplay.classList.add("selected");
    hideError();
    updateAnalyzeBtnState();
}

/**
 * Enable the Analyze button only when the user has provided the required input.
 * SQLite → a file must be selected.
 * Other types → connection string must be non-empty.
 */
function updateAnalyzeBtnState() {
    const isSqlite = dbTypeSelect.value === "sqlite";
    if (isSqlite) {
        analyzeBtn.disabled = !selectedFile;
    } else {
        analyzeBtn.disabled = connStringInput.value.trim().length === 0;
    }
}

// Keep button state in sync as user types in the connection string field
connStringInput.addEventListener("input", updateAnalyzeBtnState);


// ═══════════════════════════════════════════════════════════════════════════
// E. ANALYZE: POST to /analyze, render results
// ═══════════════════════════════════════════════════════════════════════════

analyzeBtn.addEventListener("click", async () => {
    const isSqlite = dbTypeSelect.value === "sqlite";
    if (isSqlite && !selectedFile) return;

    setLoading(true);
    hideError();

    try {
        const formData = new FormData();

        if (isSqlite) {
            formData.append("file", selectedFile);
        } else {
            // Connection-string support will be added in a future step.
            showError("Connection-string mode is coming soon. Please upload a SQLite file for now.");
            setLoading(false);
            return;
        }

        const response = await fetch("/analyze", {
            method: "POST",
            body: formData,
        });

        const data = await response.json();

        if (!response.ok) {
            showError(data.error || "An unknown error occurred.");
            return;
        }

        renderResults(data, selectedFile.name);

    } catch (err) {
        showError(`Network error: ${err.message}`);
    } finally {
        setLoading(false);
    }
});


// ═══════════════════════════════════════════════════════════════════════════
// F. RESET — back to connect view
// ═══════════════════════════════════════════════════════════════════════════

document.getElementById("reset-btn").addEventListener("click", () => {
    resultsSection.hidden = true;
    connectSection.hidden = false;
    featuresSection.hidden = false;

    // Reset file state
    selectedFile = null;
    fileInput.value = "";
    fileNameDisplay.textContent = "No file selected";
    fileNameDisplay.classList.remove("selected");
    analyzeBtn.disabled = true;

    window.scrollTo({ top: 0, behavior: "smooth" });
});


// ═══════════════════════════════════════════════════════════════════════════
// G. RENDERING
// ═══════════════════════════════════════════════════════════════════════════

/**
 * Populate and show the results section from /analyze JSON.
 * @param {Object} data       Parsed JSON from /analyze
 * @param {string} fileName   Name of the uploaded file (shown as subtitle)
 */
function renderResults(data, fileName) {
    const { tables = [], relationships = [], summary = {} } = data;

    // Summary stats
    document.getElementById("stat-tables").textContent = summary.total_tables ?? tables.length;
    document.getElementById("stat-columns").textContent = summary.total_columns ?? "—";
    document.getElementById("stat-rels").textContent = summary.total_relationships ?? relationships.length;
    document.getElementById("results-db-name").textContent = fileName;

    // Table chip
    document.getElementById("table-count-badge").textContent =
        `${tables.length} table${tables.length !== 1 ? "s" : ""}`;

    // Tables grid
    const tablesContainer = document.getElementById("tables-container");
    tablesContainer.innerHTML = "";
    tables.forEach(t => tablesContainer.appendChild(buildTableCard(t)));

    // Relationship chip
    document.getElementById("rel-count-badge").textContent =
        `${relationships.length} link${relationships.length !== 1 ? "s" : ""}`;

    // Relationships list
    const relContainer = document.getElementById("relationships-container");
    relContainer.innerHTML = "";
    if (relationships.length === 0) {
        relContainer.innerHTML = `<p class="rel-no-data">No foreign-key relationships detected.</p>`;
    } else {
        relationships.forEach(r => relContainer.appendChild(buildRelItem(r)));
    }

    // Raw JSON viewer
    document.getElementById("raw-json").textContent = JSON.stringify(data, null, 2);

    // AI Documentation
    renderAiDoc(data.ai_summary || "");

    // Section visibility: show results, hide connect + features
    connectSection.hidden = true;
    featuresSection.hidden = true;
    resultsSection.hidden = false;

    window.scrollTo({ top: 0, behavior: "smooth" });
}

/**
 * Build a table card DOM element.
 * @param {{ name:string, columns:Array, primary_keys:Array, foreign_keys:Array }} table
 * @returns {HTMLElement}
 */
function buildTableCard(table) {
    const fkCols = new Set(table.foreign_keys.map(fk => fk.column));

    const card = document.createElement("div");
    card.className = "table-card";
    card.innerHTML = `
        <div class="table-card-header">
          <span class="table-icon">🗂</span>
          <span class="table-name">${escHtml(table.name)}</span>
          <span class="col-count">${table.columns.length} cols</span>
        </div>
        <div class="table-card-body"></div>
    `;

    const body = card.querySelector(".table-card-body");
    table.columns.forEach(col => {
        const isPK = table.primary_keys.includes(col.name);
        const isFK = fkCols.has(col.name);

        const row = document.createElement("div");
        row.className = "col-row";
        row.innerHTML = `
            <span class="col-name">${escHtml(col.name)}</span>
            <span class="col-meta">
              <span class="col-type">${escHtml(col.type)}</span>
              ${isPK ? '<span class="tag tag-pk">PK</span>' : ""}
              ${isFK ? '<span class="tag tag-fk">FK</span>' : ""}
            </span>
        `;
        body.appendChild(row);
    });

    return card;
}

/**
 * Build a relationship row element.
 * @param {{ source_table, source_column, target_table, target_column }} rel
 * @returns {HTMLElement}
 */
function buildRelItem(rel) {
    const item = document.createElement("div");
    item.className = "rel-item";
    item.innerHTML = `
        <span class="rel-table">${escHtml(rel.source_table)}</span>
        <span class="rel-col">.${escHtml(rel.source_column)}</span>
        <span class="rel-arrow">
          <svg viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
            <path d="M1 7h12M8 2l5 5-5 5" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </span>
        <span class="rel-table">${escHtml(rel.target_table)}</span>
        <span class="rel-col">.${escHtml(rel.target_column)}</span>
    `;
    return item;
}


// ═══════════════════════════════════════════════════════════════════════════
// G-2. AI DOCUMENTATION RENDERER
// ═══════════════════════════════════════════════════════════════════════════

/**
 * Render the AI-generated Markdown summary into the #ai-doc-body panel.
 * Uses a minimal regex-based Markdown→HTML converter (no external library).
 *
 * @param {string} aiText  The ai_summary string from /analyze response.
 */
function renderAiDoc(aiText) {
    const loadingEl = document.getElementById("ai-loading");
    const errorEl = document.getElementById("ai-error");
    const bodyEl = document.getElementById("ai-doc-body");

    // Reset panel state
    loadingEl.hidden = true;
    errorEl.hidden = true;
    bodyEl.innerHTML = "";

    if (!aiText) {
        errorEl.textContent = "No AI summary returned.";
        errorEl.hidden = false;
        return;
    }

    // Detect error strings returned by ai_engine (start with ⚠ or known prefixes)
    const isError = aiText.startsWith("⚠") ||
        aiText.startsWith("AI generation failed") ||
        aiText.startsWith("Internal server error");

    if (isError) {
        errorEl.textContent = aiText;
        errorEl.hidden = false;
        return;
    }

    // Convert Markdown → safe HTML (minimal subset: h1-h3, bold, hr, ul, p)
    bodyEl.innerHTML = mdToHtml(aiText);
}

/**
 * Minimal Markdown → HTML converter for the AI doc output.
 * Handles: h1/h2/h3, **bold**, `code`, horizontal rules, bullet lists, paragraphs.
 * All user-supplied content is escaped first to prevent XSS.
 *
 * @param {string} md  Raw Markdown string.
 * @returns {string}   Safe HTML string.
 */
function mdToHtml(md) {
    // Step 1: escape HTML special chars in the raw string
    let s = md
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");

    // Step 2: convert block elements line by line
    const lines = s.split("\n");
    const out = [];
    let inList = false;

    for (let i = 0; i < lines.length; i++) {
        let line = lines[i];

        // Headings
        if (/^### (.+)/.test(line)) {
            if (inList) { out.push("</ul>"); inList = false; }
            out.push(`<h3>${line.replace(/^### /, "")}</h3>`);
        } else if (/^## (.+)/.test(line)) {
            if (inList) { out.push("</ul>"); inList = false; }
            out.push(`<h2>${line.replace(/^## /, "")}</h2>`);
        } else if (/^# (.+)/.test(line)) {
            if (inList) { out.push("</ul>"); inList = false; }
            out.push(`<h1>${line.replace(/^# /, "")}</h1>`);

            // Horizontal rule
        } else if (/^---+$/.test(line.trim())) {
            if (inList) { out.push("</ul>"); inList = false; }
            out.push("<hr>");

            // Bullet list items (- or *)
        } else if (/^[\-\*] (.+)/.test(line)) {
            if (!inList) { out.push("<ul>"); inList = true; }
            out.push(`<li>${inlineFormat(line.replace(/^[\-\*] /, ""))}</li>`);

            // Blank line
        } else if (line.trim() === "") {
            if (inList) { out.push("</ul>"); inList = false; }
            // skip blank lines (they separate paragraphs)

            // Paragraph
        } else {
            if (inList) { out.push("</ul>"); inList = false; }
            out.push(`<p>${inlineFormat(line)}</p>`);
        }
    }

    if (inList) out.push("</ul>");
    return out.join("\n");
}

/**
 * Apply inline Markdown formatting: **bold** and `code`.
 * Assumes the string is already HTML-escaped.
 * @param {string} text
 * @returns {string}
 */
function inlineFormat(text) {
    return text
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/`([^`]+)`/g, "<code>$1</code>");
}


// ═══════════════════════════════════════════════════════════════════════════
// H. UTILITIES
// ═══════════════════════════════════════════════════════════════════════════

function setLoading(isLoading) {
    analyzeBtn.disabled = isLoading;
    spinner.hidden = !isLoading;
    btnLabel.textContent = isLoading ? "Analyzing…" : "Connect & Analyze";
    const icon = analyzeBtn.querySelector(".btn-icon");
    if (icon) icon.hidden = isLoading;
}

function showError(msg) {
    document.getElementById("error-message").textContent = msg;
    document.getElementById("error-banner").hidden = false;
}

function hideError() {
    document.getElementById("error-banner").hidden = true;
}

/** Escape HTML special characters to prevent XSS. */
function escHtml(str) {
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
}
