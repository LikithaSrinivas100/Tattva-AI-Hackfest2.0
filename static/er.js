/**
 * er.js — Force-directed ER diagram renderer using HTML5 Canvas.
 * No external libraries required.
 *
 * Reads the globals ER_TABLES and ER_RELS injected by er.html.
 */

(function () {
    const canvas = document.getElementById("er-canvas");
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    const tables = ER_TABLES || [];
    const rels = ER_RELS || [];

    // ── Layout constants ────────────────────────────────────────────────
    const NODE_W = 160;
    const NODE_H = 36;
    const PADDING = 24;
    const FONT_SIZE = 13;

    // Compute canvas size from container
    function resize() {
        const wrap = canvas.parentElement;
        canvas.width = wrap.clientWidth;
        canvas.height = Math.max(wrap.clientHeight, 520);
    }
    resize();
    window.addEventListener("resize", () => { resize(); draw(); });

    // ── Node positions (random start, spring physics) ───────────────────
    const nodes = tables.map((t, i) => ({
        id: t.name,
        x: PADDING + NODE_W / 2 + (i % 4) * (NODE_W + 80) + Math.random() * 40,
        y: PADDING + NODE_H / 2 + Math.floor(i / 4) * (NODE_H + 100) + Math.random() * 40,
        vx: 0,
        vy: 0,
        cols: t.columns || [],
    }));

    const nodeMap = Object.fromEntries(nodes.map(n => [n.id, n]));

    // Build edge list
    const edges = rels.map(r => ({
        source: nodeMap[r.source_table],
        target: nodeMap[r.target_table],
        srcCol: r.source_column,
        tgtCol: r.target_column,
    })).filter(e => e.source && e.target);

    // ── Force simulation ─────────────────────────────────────────────────
    const SIM_STEPS = 120;
    const REPULSION = 12000;
    const SPRING_K = 0.04;
    const SPRING_L = 220;
    const DAMPING = 0.85;

    function simulate() {
        for (let step = 0; step < SIM_STEPS; step++) {
            // Repulsion between all nodes
            for (let i = 0; i < nodes.length; i++) {
                for (let j = i + 1; j < nodes.length; j++) {
                    const a = nodes[i], b = nodes[j];
                    const dx = b.x - a.x, dy = b.y - a.y;
                    const dist = Math.max(Math.sqrt(dx * dx + dy * dy), 1);
                    const force = REPULSION / (dist * dist);
                    a.vx -= (dx / dist) * force;
                    a.vy -= (dy / dist) * force;
                    b.vx += (dx / dist) * force;
                    b.vy += (dy / dist) * force;
                }
            }
            // Spring attraction along edges
            for (const edge of edges) {
                const dx = edge.target.x - edge.source.x;
                const dy = edge.target.y - edge.source.y;
                const dist = Math.max(Math.sqrt(dx * dx + dy * dy), 1);
                const force = SPRING_K * (dist - SPRING_L);
                const fx = (dx / dist) * force;
                const fy = (dy / dist) * force;
                edge.source.vx += fx; edge.source.vy += fy;
                edge.target.vx -= fx; edge.target.vy -= fy;
            }
            // Integrate + damp + clamp to canvas
            for (const n of nodes) {
                n.vx *= DAMPING; n.vy *= DAMPING;
                n.x += n.vx; n.y += n.vy;
                n.x = Math.max(NODE_W / 2 + PADDING, Math.min(canvas.width - NODE_W / 2 - PADDING, n.x));
                n.y = Math.max(NODE_H / 2 + PADDING, Math.min(canvas.height - NODE_H / 2 - PADDING, n.y));
            }
        }
    }
    simulate();

    // ── CSS variable helpers (reads theme colors) ────────────────────────
    function cssVar(name) {
        return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    }

    // ── Draw ─────────────────────────────────────────────────────────────
    function draw() {
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        const accent = cssVar("--accent-color") || "#4f6bff";
        const card = cssVar("--bg-card") || "#1a1f2e";
        const surface = cssVar("--bg-surface") || "#111624";
        const border = cssVar("--border-color") || "#2a3045";
        const textPri = cssVar("--text-primary") || "#e8eaf0";
        const textMut = cssVar("--text-muted") || "#5a6480";

        // Draw edges
        for (const edge of edges) {
            const sx = edge.source.x, sy = edge.source.y;
            const tx = edge.target.x, ty = edge.target.y;

            ctx.beginPath();
            ctx.moveTo(sx, sy);
            // Curved bezier
            const cx1 = sx + (tx - sx) * 0.4, cy1 = sy;
            const cx2 = sx + (tx - sx) * 0.6, cy2 = ty;
            ctx.bezierCurveTo(cx1, cy1, cx2, cy2, tx, ty);
            ctx.strokeStyle = accent;
            ctx.globalAlpha = 0.45;
            ctx.lineWidth = 1.5;
            ctx.stroke();
            ctx.globalAlpha = 1;

            // Arrowhead
            const angle = Math.atan2(ty - cy2, tx - cx2);
            const al = 10;
            ctx.beginPath();
            ctx.moveTo(tx, ty);
            ctx.lineTo(tx - al * Math.cos(angle - 0.4), ty - al * Math.sin(angle - 0.4));
            ctx.lineTo(tx - al * Math.cos(angle + 0.4), ty - al * Math.sin(angle + 0.4));
            ctx.closePath();
            ctx.fillStyle = accent;
            ctx.globalAlpha = 0.7;
            ctx.fill();
            ctx.globalAlpha = 1;
        }

        // Draw nodes
        for (const n of nodes) {
            const x = n.x - NODE_W / 2, y = n.y - NODE_H / 2;

            // Shadow
            ctx.shadowColor = "rgba(0,0,0,0.35)";
            ctx.shadowBlur = 12;

            // Card background
            ctx.beginPath();
            roundRect(ctx, x, y, NODE_W, NODE_H, 7);
            ctx.fillStyle = card;
            ctx.fill();
            ctx.strokeStyle = border;
            ctx.lineWidth = 1;
            ctx.stroke();

            ctx.shadowBlur = 0;

            // Header bar
            ctx.beginPath();
            roundRectTop(ctx, x, y, NODE_W, 22, 7);
            ctx.fillStyle = accent + "33";  // accent with low opacity
            ctx.fill();

            // Table name
            ctx.font = `600 ${FONT_SIZE}px Inter, sans-serif`;
            ctx.fillStyle = textPri;
            ctx.fillText(truncate(n.id, 18), x + 10, y + 15, NODE_W - 20);

            // Column count
            ctx.font = `400 10px Inter, sans-serif`;
            ctx.fillStyle = textMut;
            ctx.fillText(`${n.cols.length} cols`, x + 10, y + 29, NODE_W - 20);
        }
    }

    draw();

    // Redraw on theme change (MutationObserver on data-theme attr)
    new MutationObserver(draw).observe(document.documentElement, {
        attributes: true, attributeFilter: ["data-theme"],
    });

    // ── Drag support ─────────────────────────────────────────────────────
    let dragging = null, dragOffX = 0, dragOffY = 0;

    canvas.addEventListener("mousedown", (e) => {
        const rect = canvas.getBoundingClientRect();
        const mx = e.clientX - rect.left, my = e.clientY - rect.top;
        dragging = nodes.find(n =>
            Math.abs(n.x - mx) < NODE_W / 2 && Math.abs(n.y - my) < NODE_H / 2
        ) || null;
        if (dragging) { dragOffX = dragging.x - mx; dragOffY = dragging.y - my; }
    });
    canvas.addEventListener("mousemove", (e) => {
        if (!dragging) return;
        const rect = canvas.getBoundingClientRect();
        dragging.x = e.clientX - rect.left + dragOffX;
        dragging.y = e.clientY - rect.top + dragOffY;
        draw();
    });
    canvas.addEventListener("mouseup", () => { dragging = null; });
    canvas.addEventListener("mouseleave", () => { dragging = null; });

    // ── Helpers ──────────────────────────────────────────────────────────
    function roundRect(ctx, x, y, w, h, r) {
        ctx.moveTo(x + r, y);
        ctx.lineTo(x + w - r, y);
        ctx.quadraticCurveTo(x + w, y, x + w, y + r);
        ctx.lineTo(x + w, y + h - r);
        ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
        ctx.lineTo(x + r, y + h);
        ctx.quadraticCurveTo(x, y + h, x, y + h - r);
        ctx.lineTo(x, y + r);
        ctx.quadraticCurveTo(x, y, x + r, y);
        ctx.closePath();
    }

    function roundRectTop(ctx, x, y, w, h, r) {
        ctx.moveTo(x + r, y);
        ctx.lineTo(x + w - r, y);
        ctx.quadraticCurveTo(x + w, y, x + w, y + r);
        ctx.lineTo(x + w, y + h);
        ctx.lineTo(x, y + h);
        ctx.lineTo(x, y + r);
        ctx.quadraticCurveTo(x, y, x + r, y);
        ctx.closePath();
    }

    function truncate(str, max) {
        return str.length > max ? str.slice(0, max - 1) + "…" : str;
    }
})();
