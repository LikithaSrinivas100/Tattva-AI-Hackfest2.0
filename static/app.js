/**
 * app.js — Shared utilities for Tattva AI multi-page app.
 * Loaded on every page (included in base.html).
 *
 * Provides:
 *   - Theme switcher (light / dark / system)
 *   - mdToHtml() — minimal Markdown → HTML converter (exposed as window.mdToHtml)
 *   - inlineFormat() — bold + code inline rendering
 *   - escHtml() — XSS-safe HTML escaping
 */

// ═══════════════════════════════════════════════════════════════
// THEME SWITCHER
// ═══════════════════════════════════════════════════════════════

const THEME_KEY = "tattva-theme";

function resolveTheme(pref) {
    if (pref === "system") {
        return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    }
    return pref;
}

function applyTheme(pref) {
    document.documentElement.setAttribute("data-theme", resolveTheme(pref));
    localStorage.setItem(THEME_KEY, pref);
    document.querySelectorAll(".theme-btn").forEach(btn => {
        btn.classList.toggle("active", btn.dataset.themeVal === pref);
    });
}

document.querySelectorAll(".theme-btn").forEach(btn => {
    btn.addEventListener("click", () => applyTheme(btn.dataset.themeVal));
});

window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
    if (localStorage.getItem(THEME_KEY) === "system") applyTheme("system");
});

applyTheme(localStorage.getItem(THEME_KEY) || "dark");


// ═══════════════════════════════════════════════════════════════
// MARKDOWN → HTML  (exposed globally so templates can call it)
// ═══════════════════════════════════════════════════════════════

/**
 * Escape HTML special characters to prevent XSS.
 * @param {string} str
 * @returns {string}
 */
function escHtml(str) {
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
}

/**
 * Apply inline Markdown: **bold** and `code`.
 * Assumes text is already HTML-escaped.
 * @param {string} text
 * @returns {string}
 */
function inlineFormat(text) {
    return text
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/`([^`]+)`/g, "<code>$1</code>");
}

/**
 * Minimal Markdown → HTML converter.
 * Handles: fenced code blocks (```lang), h1/h2/h3, **bold**, `inline code`,
 *          hr, numbered lists, bullet lists, blank-line paragraph breaks.
 * @param {string} md  Raw Markdown string
 * @returns {string}   Safe HTML string
 */
function mdToHtml(md) {
    const out = [];
    let inList = false;
    let inOl = false;
    let inFence = false;
    let fenceLines = [];

    const lines = String(md).split("\n");

    function closeLists() {
        if (inList) { out.push("</ul>"); inList = false; }
        if (inOl) { out.push("</ol>"); inOl = false; }
    }

    for (const rawLine of lines) {
        // ── Fenced code blocks ───────────────────────────────────────
        if (!inFence && /^```/.test(rawLine)) {
            closeLists();
            inFence = true;
            fenceLines = [];
            continue;
        }
        if (inFence) {
            if (/^```/.test(rawLine)) {
                // End of fence — emit as <pre><code>
                const codeHtml = fenceLines
                    .map(l => l
                        .replace(/&/g, "&amp;")
                        .replace(/</g, "&lt;")
                        .replace(/>/g, "&gt;"))
                    .join("\n");
                out.push(`<pre><code>${codeHtml}</code></pre>`);
                inFence = false;
            } else {
                fenceLines.push(rawLine);
            }
            continue;
        }

        // ── Escape HTML for non-code lines ────────────────────────────
        const line = rawLine
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");

        // ── Headings ──────────────────────────────────────────────────
        if (/^### /.test(line)) {
            closeLists();
            out.push(`<h3>${inlineFormat(line.slice(4))}</h3>`);
        } else if (/^## /.test(line)) {
            closeLists();
            out.push(`<h2>${inlineFormat(line.slice(3))}</h2>`);
        } else if (/^# /.test(line)) {
            closeLists();
            out.push(`<h1>${inlineFormat(line.slice(2))}</h1>`);
            // ── Horizontal rule ────────────────────────────────────────────
        } else if (/^---+$/.test(line.trim())) {
            closeLists();
            out.push("<hr>");
            // ── Numbered list ──────────────────────────────────────────────
        } else if (/^\d+\. /.test(line)) {
            if (inList) { out.push("</ul>"); inList = false; }
            if (!inOl) { out.push("<ol>"); inOl = true; }
            out.push(`<li>${inlineFormat(line.replace(/^\d+\. /, ""))}</li>`);
            // ── Bullet list ────────────────────────────────────────────────
        } else if (/^[-*] /.test(line)) {
            if (inOl) { out.push("</ol>"); inOl = false; }
            if (!inList) { out.push("<ul>"); inList = true; }
            out.push(`<li>${inlineFormat(line.replace(/^[-*] /, ""))}</li>`);
            // ── Blank line ─────────────────────────────────────────────────
        } else if (line.trim() === "") {
            closeLists();
            // ── Paragraph ──────────────────────────────────────────────────
        } else {
            closeLists();
            out.push(`<p>${inlineFormat(line)}</p>`);
        }
    }

    // Close any open fence (malformed Markdown)
    if (inFence && fenceLines.length) {
        const codeHtml = fenceLines
            .map(l => l.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"))
            .join("\n");
        out.push(`<pre><code>${codeHtml}</code></pre>`);
    }
    closeLists();
    return out.join("\n");
}

// Expose globally
window.mdToHtml = mdToHtml;
window.escHtml = escHtml;
window.inlineFormat = inlineFormat;
