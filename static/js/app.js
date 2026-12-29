/* PackGuard UI behaviour. Pages work without it; this only adds comfort. */
document.documentElement.classList.add("js");

(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  // dismiss messages
  $$("[data-dismiss]").forEach((b) => b.addEventListener("click", () => b.closest(".message")?.remove()));

  // public nav toggle
  const nav = $("[data-nav]"), navBtn = $("[data-nav-toggle]");
  navBtn?.addEventListener("click", () => {
    const open = nav.classList.toggle("is-open");
    navBtn.setAttribute("aria-expanded", String(open));
  });

  // app sidebar toggle
  const shell = $("[data-shell]"), menuBtn = $("[data-menu-toggle]");
  // transitions only after first paint, so the closed drawer never animates on load
  if (shell) requestAnimationFrame(() => requestAnimationFrame(() => shell.classList.add("nav-ready")));
  menuBtn?.addEventListener("click", () => {
    const open = shell.classList.toggle("nav-open");
    menuBtn.setAttribute("aria-expanded", String(open));
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && shell?.classList.contains("nav-open")) { shell.classList.remove("nav-open"); menuBtn?.setAttribute("aria-expanded", "false"); menuBtn?.focus(); }
  });

  // password strength
  $$("[data-strength-for]").forEach((meter) => {
    const input = document.getElementById(meter.dataset.strengthFor);
    input?.addEventListener("input", () => {
      const v = input.value; let s = 0;
      if (v.length >= 8) s++;
      if (/[A-Za-z]/.test(v) && /\d/.test(v)) s++;
      if (/[^A-Za-z0-9]/.test(v)) s++;
      if (v.length >= 12) s++;
      meter.dataset.level = v ? String(s) : "0";
    });
  });

  // OTP resend countdown
  $$("[data-countdown]").forEach((btn) => {
    let left = parseInt(btn.dataset.countdown, 10) || 0;
    if (!left) return;
    const base = "send a new code";
    const t = setInterval(() => {
      left -= 1;
      if (left <= 0) { clearInterval(t); btn.disabled = false; btn.textContent = base; }
      else btn.textContent = `${base} in ${left}s`;
    }, 1000);
  });

  // confirm destructive forms
  $$("form[data-confirm]").forEach((f) => f.addEventListener("submit", (e) => { if (!window.confirm(f.dataset.confirm)) e.preventDefault(); }));

  // auto-submit selects
  $$("[data-autosubmit]").forEach((s) => s.addEventListener("change", () => s.form.submit()));

  // print
  $$("[data-print]").forEach((b) => b.addEventListener("click", () => window.print()));

  // toast
  const toastEl = $("[data-toast]");
  let toastT;
  const toast = (msg) => {
    if (!toastEl) return;
    toastEl.textContent = msg; toastEl.hidden = false;
    clearTimeout(toastT); toastT = setTimeout(() => { toastEl.hidden = true; }, 2200);
  };

  // copy to clipboard
  $$("[data-copy]").forEach((b) => b.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(b.dataset.copy); toast("SHA-256 copied"); }
    catch { window.prompt("Copy the hash", b.dataset.copy); }
  }));

  // section map tooltips (hover and keyboard focus)
  let tip;
  const showTip = (el) => {
    tip ??= Object.assign(document.createElement("div"), { className: "tip", role: "tooltip" });
    if (!tip.isConnected) document.body.append(tip);
    tip.textContent = el.dataset.tip;
    const r = el.getBoundingClientRect(), t = tip.getBoundingClientRect();
    tip.style.left = `${Math.max(8, Math.min(window.innerWidth - t.width - 8, r.left + r.width / 2 - t.width / 2))}px`;
    tip.style.top = `${r.top - t.height - 8 < 8 ? r.bottom + 8 : r.top - t.height - 8}px`;
  };
  const hideTip = () => tip?.remove();
  $$("[data-tip]").forEach((el) => {
    el.addEventListener("mouseenter", () => showTip(el)); el.addEventListener("focus", () => showTip(el));
    el.addEventListener("mouseleave", hideTip); el.addEventListener("blur", hideTip);
  });
  window.addEventListener("scroll", hideTip, { passive: true });

  // table filter (imports)
  $$("[data-filter-target]").forEach((input) => {
    const rows = $$(`#${input.dataset.filterTarget} tbody tr`);
    const count = input.parentElement.querySelector("[data-filter-count]");
    const run = () => {
      const q = input.value.trim().toLowerCase(); let n = 0;
      rows.forEach((r) => { const hit = !q || r.dataset.filterText.toLowerCase().includes(q); r.hidden = !hit; if (hit) n++; });
      if (count) count.textContent = q ? `${n} of ${rows.length} DLLs match` : "";
    };
    input.addEventListener("input", run);
  });

  // history: pick two rows to compare
  const cform = $("[data-compare-form]");
  if (cform) {
    const picks = $$("[data-pick]", cform), btn = $("[data-compare-btn]", cform), note = $("[data-pick-note]", cform);
    const sync = () => {
      const on = picks.filter((p) => p.checked);
      picks.forEach((p) => { p.disabled = !p.checked && on.length >= 2; });
      btn.disabled = on.length !== 2;
      $("[data-pick-a]", cform).value = on[0]?.value ?? ""; $("[data-pick-b]", cform).value = on[1]?.value ?? "";
      note.textContent = on.length === 2 ? "Ready to compare." : `Tick ${2 - on.length} more to compare.`;
    };
    picks.forEach((p) => p.addEventListener("change", sync));
  }

  // keyboard shortcuts in the app
  const map = shell?.dataset.shortcuts ? JSON.parse(shell.dataset.shortcuts) : null;
  if (map) document.addEventListener("keydown", (e) => {
    if (e.metaKey || e.ctrlKey || e.altKey || e.defaultPrevented) return;
    const t = e.target, typing = t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName);
    if (typing) return;
    if (e.key === "/") { const s = $("[data-shortcut-search]"); if (s) { e.preventDefault(); s.focus(); } else window.location = `${map.h}#q`; return; }
    if (map[e.key]) { e.preventDefault(); window.location = map[e.key]; }
  });

  // upload: drag and drop, then a queue that sends files one by one with progress
  const form = $("[data-upload-form]");
  if (form) {
    const zone = $("[data-dropzone]", form), input = $("[data-file-input]", form), btn = $("[data-submit]", form);
    const panel = $("[data-queue-panel]"), list = $("[data-queue]"), tpl = $("template[data-queue-item]"), summary = $("[data-queue-summary]"), clear = $("[data-clear]", form);
    const csrf = $("input[name=csrfmiddlewaretoken]", form).value;
    const size = (n) => (n > 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${(n / 1024).toFixed(1)} KB`);
    let items = [], busy = false;

    const sha = async (file, el) => {
      try {
        const dig = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
        const h = [...new Uint8Array(dig)].map((b) => b.toString(16).padStart(2, "0")).join("");
        el.textContent = `${size(file.size)} · ${h.slice(0, 16)}…`;
      } catch { el.textContent = size(file.size); }
    };
    const add = (files) => {
      [...files].forEach((file) => {
        const li = tpl.content.firstElementChild.cloneNode(true);
        $(".queue-name", li).textContent = file.name;
        const meta = $(".queue-meta", li); meta.textContent = size(file.size); sha(file, meta);
        $(".queue-result", li).textContent = "Waiting";
        list.append(li); items.push({ file, li, state: "wait" });
      });
      panel.hidden = !items.length; clear.hidden = !items.length;
      input.required = !items.length;
      report();
    };
    const report = () => {
      const done = items.filter((i) => i.state === "done").length, bad = items.filter((i) => i.state === "fail").length;
      summary.textContent = `${items.length} file${items.length === 1 ? "" : "s"}, ${done} done${bad ? `, ${bad} failed` : ""}`;
    };
    const send = (it) => new Promise((resolve) => {
      const xhr = new XMLHttpRequest(), bar = $(".queue-progress span", it.li), out = $(".queue-result", it.li);
      const fd = new FormData(); fd.append("csrfmiddlewaretoken", csrf); fd.append("file", it.file);
      xhr.open("POST", form.action); xhr.setRequestHeader("x-requested-with", "fetch"); xhr.setRequestHeader("X-CSRFToken", csrf);
      xhr.upload.onprogress = (e) => { if (e.lengthComputable) bar.style.transform = `scaleX(${((e.loaded / e.total) * 0.7).toFixed(3)})`; };
      xhr.upload.onload = () => { bar.style.transform = "scaleX(0.8)"; out.textContent = "Analysing"; };
      xhr.onload = () => {
        let r = {}; try { r = JSON.parse(xhr.responseText); } catch { r = { ok: false, error: "The server answered with an error." }; }
        bar.style.transform = "scaleX(1)"; out.textContent = "";
        if (r.ok) {
          it.state = "done"; it.li.classList.add("is-done");
          const badge = Object.assign(document.createElement("span"), { className: `badge ${r.packed ? "badge-packed" : "badge-clean"}`, textContent: `${r.packed ? "Packed" : "Not packed"}, ${r.score}` });
          const link = Object.assign(document.createElement("a"), { className: "link", href: r.url, textContent: r.reused ? "Earlier result" : "Open result" });
          out.append(badge, " ", link);
        } else { it.state = "fail"; it.li.classList.add("is-failed"); out.textContent = r.error || "Could not analyse this file."; }
        report(); resolve();
      };
      xhr.onerror = () => { it.state = "fail"; it.li.classList.add("is-failed"); out.textContent = "Network error, try again."; report(); resolve(); };
      it.state = "run"; out.textContent = "Uploading"; xhr.send(fd);
    });

    input.addEventListener("change", () => { add(input.files); input.value = ""; });
    ["dragenter", "dragover"].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.add("is-over"); }));
    ["dragleave", "drop"].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.remove("is-over"); }));
    zone.addEventListener("drop", (e) => { if (e.dataTransfer.files.length) add(e.dataTransfer.files); });
    clear.addEventListener("click", () => { if (busy) return; items = []; list.replaceChildren(); panel.hidden = true; clear.hidden = true; input.required = true; });
    form.addEventListener("submit", async (e) => {
      if (!window.XMLHttpRequest || !items.length) return; // plain form post still works
      e.preventDefault();
      if (busy) return;
      busy = true; btn.setAttribute("aria-busy", "true"); btn.disabled = true;
      form.querySelector(".actions-row").classList.add("is-running"); $("[data-stages]")?.classList.add("is-running");
      for (const it of items.filter((i) => i.state === "wait")) await send(it);
      busy = false; btn.removeAttribute("aria-busy"); btn.disabled = false;
      form.querySelector(".actions-row").classList.remove("is-running"); $("[data-stages]")?.classList.remove("is-running");
      const ok = items.filter((i) => i.state === "done");
      if (items.length === 1 && ok.length === 1) window.location = $(".queue-result a", ok[0].li).href;
      else toast(`${ok.length} of ${items.length} analysed`);
    });
  }
})();

/* Auth background: the first bytes of a real (benign) PE file, drawn on a canvas so it is texture, not text. */
(() => {
  const c = document.querySelector("canvas[data-hexdump]");
  if (!c) return;
  const lines = c.dataset.hexdump.split("\n");
  const draw = () => {
    const r = c.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    c.width = r.width * dpr; c.height = r.height * dpr;
    const ctx = c.getContext("2d");
    ctx.scale(dpr, dpr);
    const css = getComputedStyle(c);
    ctx.fillStyle = css.color;
    ctx.font = `13px ${getComputedStyle(document.documentElement).getPropertyValue("--font-mono")}`;
    for (let i = 0, y = 32; y < r.height; i++, y += 25) ctx.fillText(lines[i % lines.length], 24, y);
  };
  draw();
  document.fonts?.ready.then(draw);
  window.addEventListener("resize", draw);
})();

/* IPM inspector: draws the 256x256 matrix, reads cells under the pointer or arrow keys,
   and highlights every place that byte pair occurs in the header bytes. */
(() => {
  const root = document.querySelector("[data-inspector]"), src = document.getElementById("ipm-data");
  if (!root || !src) return;
  const data = JSON.parse(src.textContent) || { cells: [], hex: "" };
  const cv = root.querySelector("[data-ipm-canvas]"), ctx = cv.getContext("2d");
  const pairEl = root.querySelector("[data-readout-pair]"), detEl = root.querySelector("[data-readout-detail]");
  const topEl = root.querySelector("[data-top-cells]"), hexEl = document.querySelector("[data-hexview]");
  const grid = new Uint8Array(65536);
  data.cells.forEach(([r, c, v]) => { grid[r * 256 + c] = v; });
  const bytes = [];
  for (let i = 0; i + 1 < data.hex.length; i += 2) bytes.push(parseInt(data.hex.slice(i, i + 2), 16));
  const css = getComputedStyle(document.documentElement);
  const ramp = [...Array(10)].map((_, i) => css.getPropertyValue(`--ent-${i}`).trim());
  const surface = css.getPropertyValue("--color-surface").trim(), accent = css.getPropertyValue("--color-accent").trim();
  const hx = (n) => `0x${n.toString(16).toUpperCase().padStart(2, "0")}`;
  let sel = null;

  const draw = () => {
    ctx.fillStyle = surface; ctx.fillRect(0, 0, 512, 512);
    for (let k = 0; k < 65536; k++) {
      const v = grid[k]; if (!v) continue;
      ctx.fillStyle = ramp[Math.min(9, Math.max(3, Math.ceil((v / 255) * 9)))];
      ctx.fillRect((k % 256) * 2, Math.floor(k / 256) * 2, 2, 2);
    }
    if (sel) {
      ctx.strokeStyle = accent; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(0, sel.r * 2 + 1); ctx.lineTo(512, sel.r * 2 + 1); ctx.moveTo(sel.c * 2 + 1, 0); ctx.lineTo(sel.c * 2 + 1, 512); ctx.stroke();
      ctx.strokeStyle = surface; ctx.lineWidth = 1; ctx.strokeRect(sel.c * 2 - 3, sel.r * 2 - 3, 8, 8);
    }
  };

  // hex view
  const spans = [];
  if (hexEl) {
    const frag = document.createDocumentFragment();
    for (let o = 0; o < bytes.length; o += 16) {
      const row = document.createElement("div"); row.className = "hx-row";
      const off = Object.assign(document.createElement("span"), { className: "hx-off", textContent: o.toString(16).padStart(6, "0") });
      const cells = document.createElement("span");
      bytes.slice(o, o + 16).forEach((b, j) => {
        const s = Object.assign(document.createElement("span"), { className: "hx-b", textContent: b.toString(16).padStart(2, "0") });
        spans[o + j] = s; cells.append(s, j === 7 ? "  " : " ");
      });
      row.append(off, cells); frag.append(row);
    }
    hexEl.append(frag);
  }

  const select = (r, c, scroll) => {
    sel = { r, c }; draw();
    spans.forEach((s) => s.classList.remove("is-hit"));
    const hits = [];
    for (let i = 0; i + 1 < bytes.length; i++) if (bytes[i] === r && bytes[i + 1] === c) { hits.push(i); spans[i]?.classList.add("is-hit"); spans[i + 1]?.classList.add("is-hit"); }
    const v = grid[r * 256 + c];
    pairEl.textContent = `${hx(r)} then ${hx(c)}`;
    detEl.textContent = v
      ? `Cell value ${v} of 255, about ${Math.round((v / 255) * 100)}% of the bytes after ${hx(r)}. Seen ${hits.length} time${hits.length === 1 ? "" : "s"} in the header${hits.length ? `, first at offset ${hits[0].toString(16).padStart(6, "0")}` : ""}.`
      : `This pair never occurs in the header bytes.`;
    if (scroll && hits.length && spans[hits[0]]) spans[hits[0]].scrollIntoView({ block: "nearest" });
    topEl.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.r == r && b.dataset.c == c)));
  };

  const at = (e) => { const b = cv.getBoundingClientRect(); return { r: Math.min(255, Math.floor(((e.clientY - b.top) / b.height) * 256)), c: Math.min(255, Math.floor(((e.clientX - b.left) / b.width) * 256)) }; };
  cv.addEventListener("mousemove", (e) => { const p = at(e); select(p.r, p.c, false); });
  cv.addEventListener("click", (e) => { const p = at(e); select(p.r, p.c, true); });
  cv.addEventListener("keydown", (e) => {
    const d = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[e.key];
    if (!d) return;
    e.preventDefault(); const s = sel || { r: 0, c: 0 };
    select((s.r + d[0] + 256) % 256, (s.c + d[1] + 256) % 256, true);
  });

  // strongest transitions
  [...data.cells].sort((a, b) => b[2] - a[2]).slice(0, 8).forEach(([r, c, v]) => {
    const li = document.createElement("li"), b = document.createElement("button");
    b.type = "button"; b.dataset.r = r; b.dataset.c = c; b.setAttribute("aria-pressed", "false");
    b.innerHTML = `<span class="mono"></span><span class="mono"></span>`;
    b.children[0].textContent = `${hx(r)} then ${hx(c)}`; b.children[1].textContent = String(v);
    b.addEventListener("click", () => select(r, c, true));
    li.append(b); topEl.append(li);
  });

  draw();
  if (data.cells.length) { const best = [...data.cells].sort((a, b) => b[2] - a[2])[0]; select(best[0], best[1], false); }
})();

/* Motion layer: reveal on scroll, count-up figures, quick help. All of it is skipped under reduced motion. */
(() => {
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const items = [...document.querySelectorAll(".reveal, .grow")];
  // stagger siblings that reveal together
  items.forEach((el) => { const sibs = [...el.parentElement.children].filter((c) => c.classList.contains("reveal")); const i = sibs.indexOf(el); if (i > 0) el.style.setProperty("--stagger", String(Math.min(i, 6))); });
  const countUp = (el) => {
    const end = parseInt(el.dataset.count, 10); if (!end || still) return;
    const t0 = performance.now(), dur = 900;
    const step = (t) => { const k = Math.min(1, (t - t0) / dur); el.textContent = String(Math.round(end * (1 - Math.pow(1 - k, 3)))); if (k < 1) requestAnimationFrame(step); };
    el.textContent = "0"; requestAnimationFrame(step);
  };
  const settle = (el) => { if (!el.classList.contains("reveal")) return; const done = (e) => { if (e.target === el && e.propertyName === "transform") { el.classList.remove("reveal"); el.removeEventListener("transitionend", done); } }; el.addEventListener("transitionend", done); };
  const show = (el) => { settle(el); el.classList.add("is-in"); el.querySelectorAll("[data-count]").forEach(countUp); if (el.matches("[data-count]")) countUp(el); };
  if (still || !("IntersectionObserver" in window)) { items.forEach((el) => el.classList.add("is-in")); }
  else {
    const io = new IntersectionObserver((entries) => entries.forEach((e) => { if (e.isIntersecting) { show(e.target); io.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    items.forEach((el) => io.observe(el));
    document.querySelectorAll(".stats [data-count]").forEach((el) => { if (!el.closest(".reveal")) countUp(el); });
  }

  // quick help
  const fab = document.querySelector("[data-fab]"), panel = document.querySelector("[data-fab-panel]");
  if (fab && panel) {
    const set = (open) => { panel.hidden = !open; fab.setAttribute("aria-expanded", String(open)); if (open) panel.querySelector("a, button")?.focus(); };
    fab.addEventListener("click", () => set(panel.hidden));
    panel.querySelector("[data-fab-close]")?.addEventListener("click", () => { set(false); fab.focus(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !panel.hidden) { set(false); fab.focus(); } });
    document.addEventListener("click", (e) => { if (!panel.hidden && !e.target.closest(".fab-wrap")) set(false); });
  }
})();

/* How it works: letter-pair grid, a small IPM you can type into */
(() => {
  const input = document.querySelector("[data-pair-input]"), grid = document.querySelector("[data-pair-grid]"), list = document.querySelector("[data-pair-list]");
  if (!input || !grid) return;
  const A = "abcdefghijklmnopqrstuvwxyz".split("");
  const cells = {}, rowHead = {}, colHead = {};
  const corner = document.createElement("span"); grid.append(corner);
  A.forEach((c) => { const s = document.createElement("span"); s.textContent = c; colHead[c] = s; grid.append(s); });
  A.forEach((r) => {
    const h = document.createElement("span"); h.textContent = r; rowHead[r] = h; grid.append(h);
    A.forEach((c) => { const s = document.createElement("span"); s.className = "pc"; cells[r + c] = s; grid.append(s); });
  });
  const run = () => {
    const w = input.value.toLowerCase().replace(/[^a-z]/g, "");
    const counts = {};
    for (let i = 0; i + 1 < w.length; i++) { const k = w[i] + w[i + 1]; counts[k] = (counts[k] || 0) + 1; }
    Object.values(cells).forEach((s) => s.classList.remove("on", "on2"));
    Object.values(rowHead).concat(Object.values(colHead)).forEach((s) => s.classList.remove("hl"));
    Object.entries(counts).forEach(([k, n]) => { cells[k].classList.add(n > 1 ? "on2" : "on"); rowHead[k[0]].classList.add("hl"); colHead[k[1]].classList.add("hl"); });
    list.replaceChildren(...Object.entries(counts).map(([k, n]) => { const li = document.createElement("li"); li.textContent = `${k[0]} → ${k[1]}`; if (n > 1) { const b = document.createElement("b"); b.textContent = ` ×${n}`; li.append(b); } return li; }));
    if (!w.length || w.length < 2) { const li = document.createElement("li"); li.textContent = "Type at least two letters"; list.replaceChildren(li); }
    grid.setAttribute("aria-label", `Letter pair grid: ${Object.keys(counts).length} pairs lit`);
  };
  input.addEventListener("input", run); run();
})();

/* How it works: tap clues to build a packing score */
(() => {
  const board = document.querySelector("[data-clues]"); if (!board) return;
  const clues = [...board.querySelectorAll(".clue-toggle")], meter = board.querySelector(".clue-meter");
  const scoreEl = board.querySelector("[data-clue-score]"), fill = board.querySelector("[data-clue-fill]"), verdict = board.querySelector("[data-clue-verdict]");
  const update = () => {
    const score = Math.min(100, clues.filter((c) => c.getAttribute("aria-pressed") === "true").reduce((s, c) => s + Number(c.dataset.weight), 0));
    scoreEl.textContent = String(score); fill.style.transform = `scaleX(${score / 100})`;
    const packed = score >= 50;
    verdict.textContent = packed ? "Looks packed" : score >= 35 ? "Almost there" : "Not packed yet";
    if (packed !== meter.classList.contains("is-packed")) meter.classList.toggle("is-packed", packed);
  };
  clues.forEach((c) => c.addEventListener("click", () => { const on = c.getAttribute("aria-pressed") !== "true"; c.setAttribute("aria-pressed", String(on)); c.closest(".clue").classList.toggle("is-on", on); const why = board.querySelector("[data-clue-why]"); if (why) why.textContent = `${c.querySelector(".clue-name").textContent}: ${c.dataset.plain}`; update(); }));
  update();
})();

/* Families: filter cards by kind */
(() => {
  const bar = document.querySelector("[data-kind-filter]"), wrap = document.querySelector("[data-kind-cards]");
  if (!bar || !wrap) return;
  const btns = [...bar.querySelectorAll("[data-kind]")], cards = [...wrap.querySelectorAll("[data-kind]")];
  btns.forEach((b) => b.addEventListener("click", () => {
    btns.forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    cards.forEach((c) => { c.hidden = b.dataset.kind !== "all" && c.dataset.kind !== b.dataset.kind; });
  }));
})();

/* Sideways rails: buttons and arrow keys move one card */
(() => {
  document.querySelectorAll("[data-rail]").forEach((rail) => {
    const wrap = rail.closest(".carousel"), step = () => (rail.querySelector(":scope > :not([hidden])")?.getBoundingClientRect().width || 300) + 16;
    const go = (d) => rail.scrollBy({ left: d * step(), behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    wrap?.querySelector("[data-rail-prev]")?.addEventListener("click", () => go(-1));
    wrap?.querySelector("[data-rail-next]")?.addEventListener("click", () => go(1));
    rail.addEventListener("keydown", (e) => { if (e.key === "ArrowRight") { e.preventDefault(); go(1); } if (e.key === "ArrowLeft") { e.preventDefault(); go(-1); } });
  });
})();

/* Accordions: one button per panel */
document.querySelectorAll("[data-deep]").forEach((b) => b.addEventListener("click", () => {
  const open = b.getAttribute("aria-expanded") !== "true"; b.setAttribute("aria-expanded", String(open));
  document.getElementById(b.getAttribute("aria-controls")).hidden = !open;
}));
