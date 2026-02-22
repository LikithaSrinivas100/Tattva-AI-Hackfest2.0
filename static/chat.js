/**
 * chat.js — Tattva AI Chat page.
 *
 * Features:
 *   - Send messages via POST /chat/message (full history on server)
 *   - Render AI replies using mdToHtml() (from app.js)
 *   - Restore rendered history from server-side session (already in DOM via Jinja)
 *   - Suggested prompt chips
 *   - Clear history via POST /chat/clear
 *   - Auto-grow textarea, Shift+Enter = newline, Enter = send
 *   - Animated typing indicator
 *   - History count footer badge
 */

"use strict";

// ── DOM refs ─────────────────────────────────────────────────────────────
const chatMessages = document.getElementById("chat-messages");
const chatInput = document.getElementById("chat-input");
const sendBtn = document.getElementById("chat-send-btn");
const clearBtn = document.getElementById("clear-chat-btn");
const statusEl = document.getElementById("chat-status");
const histCountEl = document.getElementById("chat-hist-count");
const histSepEl = document.getElementById("sep-hist");
const suggestionsEl = document.getElementById("chat-suggestions");

// ── Render existing history from DOM (Jinja rendered, needs mdToHtml) ───
document.querySelectorAll(".chat-bubble--rendered").forEach(el => {
    const role = el.closest(".chat-msg")?.dataset.role;
    // Only the assistant messages contain Markdown
    if (role === "assistant" && window.mdToHtml) {
        el.innerHTML = window.mdToHtml(el.textContent || "");
    }
    el.classList.remove("chat-bubble--rendered");
});

// Scroll to bottom after history render
scrollToBottom();

// Update footer history count from existing messages
updateHistCount();

// ── Enable send on input ─────────────────────────────────────────────────
chatInput.addEventListener("input", () => {
    sendBtn.disabled = chatInput.value.trim().length === 0;
    // Auto-grow
    chatInput.style.height = "auto";
    chatInput.style.height = Math.min(chatInput.scrollHeight, 200) + "px";
});

// ── Enter = send, Shift+Enter = newline ──────────────────────────────────
chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        if (!sendBtn.disabled) sendMessage();
    }
});

sendBtn.addEventListener("click", sendMessage);

// ── Suggested prompts ────────────────────────────────────────────────────
if (suggestionsEl) {
    suggestionsEl.addEventListener("click", (e) => {
        const btn = e.target.closest(".suggest-btn");
        if (!btn) return;
        chatInput.value = btn.dataset.prompt;
        chatInput.dispatchEvent(new Event("input")); // trigger resize + enable button
        chatInput.focus();
        // Dismiss suggestions after first use
        suggestionsEl.style.opacity = "0";
        setTimeout(() => suggestionsEl.remove(), 300);
    });
}

// ── Clear history ────────────────────────────────────────────────────────
if (clearBtn) {
    clearBtn.addEventListener("click", async () => {
        if (!confirm("Clear conversation history?")) return;
        clearBtn.disabled = true;
        try {
            await fetch("/chat/clear", { method: "POST" });
            // Remove all non-welcome messages from DOM
            document.querySelectorAll(".chat-msg[data-role]").forEach(el => el.remove());
            updateHistCount(0);
            setStatus("");
        } finally {
            clearBtn.disabled = false;
        }
    });
}

// ── Send ─────────────────────────────────────────────────────────────────
async function sendMessage() {
    const text = chatInput.value.trim();
    if (!text) return;

    // Dismiss suggestions permanently after first message
    if (suggestionsEl && suggestionsEl.parentNode) {
        suggestionsEl.style.display = "none";
    }

    appendMsg(window.escHtml ? window.escHtml(text) : text, "user");
    chatInput.value = "";
    chatInput.style.height = "auto";
    sendBtn.disabled = true;

    const typingId = "typing-" + Date.now();
    appendTyping(typingId);
    setStatus("Thinking…");

    try {
        const resp = await fetch("/chat/message", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: text }),
        });

        const data = await resp.json();
        removeTyping(typingId);

        const reply = data.reply || data.error || "No response.";
        appendMsg(window.mdToHtml ? window.mdToHtml(reply) : reply, "assistant");

        if (data.history_length !== undefined) {
            updateHistCount(data.history_length);
        }
        setStatus("");

    } catch (err) {
        removeTyping(typingId);
        appendMsg(`<p class="chat-err">⚠ Network error: ${err.message}</p>`, "assistant");
        setStatus("Error");
    }
}

// ── DOM helpers ──────────────────────────────────────────────────────────
function appendMsg(htmlContent, role) {
    const div = document.createElement("div");
    div.className = `chat-msg chat-msg--${role}`;
    div.dataset.role = role;
    div.innerHTML = `
    <div class="chat-avatar chat-avatar--${role}">${role === "assistant" ? "AI" : "You"}</div>
    <div class="chat-bubble">${htmlContent}</div>`;
    chatMessages.appendChild(div);
    scrollToBottom();
}

function appendTyping(id) {
    const div = document.createElement("div");
    div.className = "chat-msg chat-msg--ai";
    div.id = id;
    div.dataset.role = "assistant";
    div.innerHTML = `
    <div class="chat-avatar chat-avatar--ai">AI</div>
    <div class="chat-bubble chat-typing"><span></span><span></span><span></span></div>`;
    chatMessages.appendChild(div);
    scrollToBottom();
}

function removeTyping(id) {
    document.getElementById(id)?.remove();
}

function scrollToBottom() {
    chatMessages.scrollTo({ top: chatMessages.scrollHeight, behavior: "smooth" });
}

function setStatus(msg) {
    if (statusEl) statusEl.textContent = msg;
}

function updateHistCount(count) {
    // Count user messages in DOM if count not provided
    if (count === undefined) {
        count = document.querySelectorAll(".chat-msg[data-role]").length;
    }
    if (!histCountEl || !histSepEl) return;
    if (count > 0) {
        histCountEl.textContent = `${count} messages in history`;
        histCountEl.hidden = false;
        histSepEl.hidden = false;
    } else {
        histCountEl.hidden = true;
        histSepEl.hidden = true;
    }
}
