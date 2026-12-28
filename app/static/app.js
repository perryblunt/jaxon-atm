/* Jaxon's Bank - kiosk frontend logic. Plain JavaScript, no libraries. */
(function () {
  "use strict";

  const $ = function (id) { return document.getElementById(id); };
  const state = {
    data: null,
    parentToken: null,
    parentExpiresAt: 0,
    pin: "",
    manualCents: 0,
    manualSource: "parent_match",
    matchPct: 100,
    newPin: "",
    celebrationQueue: [],
    celebrating: false,
    lastTier: -1,
  };

  // ---------------------------------------------------------------- utils
  function money(cents) {
    const neg = cents < 0;
    const c = Math.abs(Math.round(cents));
    return (neg ? "-" : "") + "$" + Math.floor(c / 100).toLocaleString("en-US") + "." + String(c % 100).padStart(2, "0");
  }
  function shortMoney(cents) {
    return cents % 100 === 0 ? "$" + (cents / 100).toLocaleString("en-US") : money(cents);
  }
  function esc(text) {
    return String(text == null ? "" : text).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
  }
  function childName() {
    return (state.data && state.data.settings && state.data.settings.child_name) || "Jaxon";
  }

  async function api(path, options) {
    options = options || {};
    const headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
    if (options.parent && state.parentToken) headers["X-Parent-Token"] = state.parentToken;
    const res = await fetch(path, {
      method: options.method || "GET",
      headers: headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
    });
    let data = null;
    try { data = await res.json(); } catch (e) { data = null; }
    if (!res.ok) {
      const err = new Error((data && data.detail) || ("Request failed (" + res.status + ")"));
      err.status = res.status;
      if (res.status === 401 && options.parent) parentSessionExpired();
      throw err;
    }
    return data;
  }

  // ---------------------------------------------------------------- scaling
  function fitStage() {
    const scale = Math.min(window.innerWidth / 1024, window.innerHeight / 600);
    $("stage").style.transform = "translate(-50%, -50%) scale(" + scale + ")";
  }
  window.addEventListener("resize", fitStage);
  fitStage();

  // ---------------------------------------------------------------- clock
  function tickClock() {
    const now = new Date();
    const date = now.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric" });
    const time = now.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
    $("clockText").textContent = date + "  ·  " + time;
  }
  tickClock();
  setInterval(tickClock, 15000);

  // ---------------------------------------------------------------- sound
  let soundOn = true;
  function applySound() {
    const parentAllows = !(state.data && state.data.settings && state.data.settings.sound_enabled === false);
    Sounds.setMuted(!(soundOn && parentAllows));
    $("soundOnIcon").classList.toggle("hidden", Sounds.isMuted());
    $("soundOffIcon").classList.toggle("hidden", !Sounds.isMuted());
  }
  try { soundOn = localStorage.getItem("jaxon_sound") !== "off"; } catch (e) { /* ignore */ }
  $("muteBtn").addEventListener("click", function () {
    soundOn = !soundOn;
    try { localStorage.setItem("jaxon_sound", soundOn ? "on" : "off"); } catch (e) { /* ignore */ }
    Sounds.unlock();
    applySound();
    if (!Sounds.isMuted()) Sounds.key();
  });
  function unlockAudio() {
    Sounds.unlock();
    setTimeout(function () { $("startHint").classList.toggle("hidden", Sounds.isReady()); }, 150);
  }
  document.addEventListener("pointerdown", unlockAudio, { passive: true });
  setTimeout(function () { $("startHint").classList.toggle("hidden", Sounds.isReady()); }, 800);

  // ---------------------------------------------------------------- render
  function tierOf(data) {
    return data.unlocked_milestones ? data.unlocked_milestones.length : 0;
  }

  function render(data, opts) {
    opts = opts || {};
    state.data = data;
    const name = childName();
    $("bankName").textContent = data.bank_name || (name.toUpperCase() + "'S BANK");
    document.title = name + "'s Bank";
    $("jaxonTallyLabel").textContent = name + "'s Deposits";
    $("legendJaxon").textContent = name;
    $("matchChildName").textContent = name;
    $("autoChildName").textContent = name;
    $("manualJaxonLabel").textContent = name;
    $("mascotName").textContent = (data.settings && data.settings.mascot_name) || "Penny";

    animateNumber($("totalAmount"), data.total_cents);
    $("jaxonAmount").textContent = money(data.jaxon_cents);
    $("parentAmount").textContent = money(data.parent_cents);

    const positive = Math.max(0, data.jaxon_cents) + Math.max(0, data.parent_cents);
    const jPct = positive > 0 ? Math.max(0, data.jaxon_cents) * 100 / positive : 50;
    $("splitJaxon").style.width = jPct + "%";
    $("splitParent").style.width = (100 - jPct) + "%";

    const tier = tierOf(data);
    const rank = data.current_milestone ? data.current_milestone.name : "Saver in Training";
    $("rankName").textContent = rank;
    $("rankPill").classList.toggle("starter", !data.current_milestone);
    $("mascotLevel").textContent = rank;
    $("badgeCount").textContent = tier + "/" + data.milestones.length;

    if (data.next_milestone) {
      $("progressTitle").textContent = "Next: " + data.next_milestone.name + " (" + shortMoney(data.next_milestone.cents) + ")";
      $("progressLeft").textContent = money(data.remaining_cents) + " to go to " + data.next_milestone.name + "!";
    } else {
      $("progressTitle").textContent = "All milestones unlocked!";
      $("progressLeft").textContent = "You are a Vault Legend! 🏆";
    }
    $("progressFill").style.width = Math.max(0, Math.min(100, data.progress_pct)) + "%";
    $("progressTrack").setAttribute("aria-valuenow", String(Math.round(data.progress_pct)));

    $("heroChip").textContent = data.transaction_count === 0 ? "Every coin counts!" :
      (data.auto_match_pct > 0 ? "Auto-Match " + data.auto_match_pct + "% is ON" : tier + " badge" + (tier === 1 ? "" : "s") + " earned");

    $("demoPill").classList.toggle("hidden", !data.demo_mode);
    if (data.demo_mode) buildDemoButtons(data);

    if (tier !== state.lastTier) {
      Mascot.render($("mascotWrap"), tier);
      state.lastTier = tier;
    }
    applySound();
    renderParentInfo(data);
  }

  const counters = new WeakMap();
  function animateNumber(el, target) {
    const from = counters.has(el) ? counters.get(el) : 0;
    counters.set(el, target);
    if (from === target) { el.textContent = money(target); return; }
    const start = performance.now();
    const dur = 700;
    el.classList.remove("bump"); void el.offsetWidth; el.classList.add("bump");
    function step(now) {
      const t = Math.min(1, (now - start) / dur);
      const eased = 1 - Math.pow(1 - t, 3);
      el.textContent = money(Math.round(from + (target - from) * eased));
      if (t < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  async function refresh() {
    try {
      render(await api("/api/state"));
    } catch (e) {
      $("connBadge").classList.remove("hidden");
    }
  }

  // ---------------------------------------------------------------- speech
  let speechTimer = null;
  function say(text, holdMs) {
    const el = $("speech");
    el.textContent = text;
    el.classList.remove("pop"); void el.offsetWidth; el.classList.add("pop");
    clearTimeout(speechTimer);
    if (holdMs !== 0) {
      speechTimer = setTimeout(function () {
        el.textContent = idleLine();
      }, holdMs || 6000);
    }
  }
  function idleLine() {
    const d = state.data;
    const mascot = (d && d.settings && d.settings.mascot_name) || "Penny";
    if (!d) return "Hi! I'm " + mascot + "!";
    if (d.next_milestone) {
      const lines = [
        "Hi " + childName() + "! I'm " + mascot + ". Feed me some savings!",
        money(d.remaining_cents) + " to go to " + d.next_milestone.name + "!",
        "Every coin counts, " + childName() + "!",
        "You're doing great! Keep saving!",
      ];
      return lines[Math.floor(Math.random() * lines.length)];
    }
    return "Wow, " + childName() + "! You're a Vault Legend!";
  }
  setInterval(function () {
    if (!state.celebrating && !speechTimer) return;
  }, 1000);
  setInterval(function () {
    if (!state.celebrating) $("speech").textContent = idleLine();
  }, 20000);

  // ---------------------------------------------------------------- effects
  let toastTimer = null;
  function showToast(html, parent) {
    const t = $("toast");
    t.innerHTML = html;
    t.classList.toggle("parent", !!parent);
    t.classList.remove("hidden");
    t.style.animation = "none"; void t.offsetWidth; t.style.animation = "";
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.classList.add("hidden"); }, 3200);
  }

  function burst(method, amountCents, parent) {
    const layer = $("fxLayer");
    const count = method === "bill" ? 5 : 9;
    for (let i = 0; i < count; i++) {
      const el = document.createElement("div");
      const isBill = method === "bill";
      el.className = "fly " + (isBill ? "bill" : "coin");
      el.textContent = isBill ? shortMoney(amountCents) : "¢";
      if (parent) el.style.filter = "hue-rotate(-20deg) saturate(1.4)";
      layer.appendChild(el);
      const startX = 120 + Math.random() * 380;
      const startY = 620;
      const endX = 820 + Math.random() * 80;
      const endY = 330 + Math.random() * 60;
      const midX = (startX + endX) / 2 + (Math.random() - 0.5) * 120;
      const delay = i * 70;
      const anim = el.animate([
        { transform: "translate(" + startX + "px," + startY + "px) rotate(0deg) scale(.6)", opacity: 0 },
        { transform: "translate(" + startX + "px," + (startY - 80) + "px) rotate(20deg) scale(1)", opacity: 1, offset: 0.15 },
        { transform: "translate(" + midX + "px, 120px) rotate(200deg) scale(1)", opacity: 1, offset: 0.55 },
        { transform: "translate(" + endX + "px," + endY + "px) rotate(380deg) scale(.4)", opacity: 0 },
      ], { duration: 1300, delay: delay, easing: "cubic-bezier(.3,.6,.4,1)", fill: "forwards" });
      anim.onfinish = function () { el.remove(); };
    }
  }

  function glow(id, cls) {
    const el = $(id);
    el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls);
  }

  function handleDeposit(ev) {
    const tx = ev.transaction || {};
    const auto = ev.auto_match;
    const isParent = tx.source === "parent_match";
    const amount = tx.amount_cents || 0;
    if (ev.state) render(ev.state);

    if (isParent) {
      Sounds.match();
      glow("tallyParent", "glow-parent");
      showToast("Parent Match! +" + money(amount) + "<small>Thanks for matching, grown-ups!</small>", true);
      say("Yay! A parent match of " + money(amount) + "! 💛");
    } else {
      if (tx.method === "coin") Sounds.coin(); else Sounds.bill();
      glow("tallyJaxon", "glow-jaxon");
      let html = "+" + money(amount) + "<small>" + esc(childName()) + " added " + esc(tx.label || "money") + "</small>";
      if (auto) html += "<small>Parent auto-match +" + money(auto.amount_cents) + "</small>";
      showToast(html, false);
      const big = amount >= 2000 ? "Whoa! " : "Nice! ";
      say(big + money(amount) + " added!" + (auto ? " Plus a " + money(auto.amount_cents) + " match!" : ""));
      if (auto) { glow("tallyParent", "glow-parent"); setTimeout(function () { Sounds.match(); }, 450); }
    }
    burst(tx.method, amount, isParent);
    Mascot.animate($("mascotWrap"), "happy", 900);

    (ev.milestones_unlocked || []).forEach(function (m) { queueCelebration(m); });
  }

  // ---------------------------------------------------------------- celebrations
  function queueCelebration(m) {
    state.celebrationQueue.push(m);
    if (!state.celebrating) nextCelebration();
  }

  let confettiRAF = null;
  let celebrationTimer = null;
  function nextCelebration() {
    const m = state.celebrationQueue.pop(); // highest reached shown last; show in order instead
    if (!m) { state.celebrating = false; return; }
    // keep order: we pushed in ascending order, so take from the front
    state.celebrationQueue.unshift(m);
    const next = state.celebrationQueue.shift();
    state.celebrating = true;
    const tier = state.data ? state.data.milestones.findIndex(function (x) { return x.cents === next.cents; }) + 1 : 4;
    $("celebrationKicker").textContent = next.cents >= 100000 ? "LEGENDARY MILESTONE!" : "MILESTONE UNLOCKED";
    $("celebrationTitle").textContent = next.name.toUpperCase() + " UNLOCKED!";
    $("celebrationSub").textContent = childName() + " reached " + money(next.cents) + " in savings!";
    Mascot.render($("celebrationMascot"), tier || 1, { trophy: true });
    Mascot.animate($("celebrationMascot"), "dance");
    $("celebration").classList.remove("hidden");
    startConfetti(next.cents >= 50000);
    setTimeout(function () { Sounds.fanfare(); }, 150);
    clearTimeout(celebrationTimer);
    celebrationTimer = setTimeout(closeCelebration, 20000);
  }

  function closeCelebration() {
    clearTimeout(celebrationTimer);
    $("celebration").classList.add("hidden");
    stopConfetti();
    if (state.celebrationQueue.length) {
      setTimeout(nextCelebration, 400);
    } else {
      state.celebrating = false;
      say("Woohoo! New badge for " + childName() + "!", 6000);
    }
  }
  $("awesomeBtn").addEventListener("click", function () { Sounds.key(); closeCelebration(); });

  function startConfetti(fireworks) {
    const canvas = $("confetti");
    const ctx = canvas.getContext("2d");
    canvas.width = 1024; canvas.height = 600;
    const colors = ["#10b981", "#f59e0b", "#38bdf8", "#f472b6", "#fde68a", "#ffffff"];
    const parts = [];
    for (let i = 0; i < 160; i++) {
      parts.push({
        x: Math.random() * 1024, y: -20 - Math.random() * 600,
        w: 8 + Math.random() * 8, h: 6 + Math.random() * 10,
        vy: 2 + Math.random() * 3.5, vx: -1.5 + Math.random() * 3,
        rot: Math.random() * Math.PI, vr: -0.1 + Math.random() * 0.2,
        color: colors[i % colors.length], round: Math.random() < 0.3,
      });
    }
    const sparks = [];
    let frame = 0;
    function draw() {
      ctx.clearRect(0, 0, 1024, 600);
      parts.forEach(function (p) {
        p.y += p.vy; p.x += p.vx + Math.sin(p.y / 30); p.rot += p.vr;
        if (p.y > 620) { p.y = -20; p.x = Math.random() * 1024; }
        ctx.save();
        ctx.translate(p.x, p.y); ctx.rotate(p.rot);
        ctx.fillStyle = p.color;
        if (p.round) { ctx.beginPath(); ctx.arc(0, 0, p.w / 2, 0, Math.PI * 2); ctx.fill(); }
        else ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h);
        ctx.restore();
      });
      if (fireworks && frame % 45 === 0) {
        const cx = 120 + Math.random() * 784, cy = 80 + Math.random() * 200;
        const color = colors[Math.floor(Math.random() * colors.length)];
        for (let i = 0; i < 36; i++) {
          const a = (i / 36) * Math.PI * 2;
          sparks.push({ x: cx, y: cy, vx: Math.cos(a) * (2 + Math.random() * 3), vy: Math.sin(a) * (2 + Math.random() * 3), life: 50, color: color });
        }
      }
      for (let i = sparks.length - 1; i >= 0; i--) {
        const s = sparks[i];
        s.x += s.vx; s.y += s.vy; s.vy += 0.05; s.life--;
        ctx.globalAlpha = Math.max(0, s.life / 50);
        ctx.fillStyle = s.color;
        ctx.fillRect(s.x, s.y, 4, 4);
        ctx.globalAlpha = 1;
        if (s.life <= 0) sparks.splice(i, 1);
      }
      frame++;
      confettiRAF = requestAnimationFrame(draw);
    }
    stopConfetti();
    draw();
  }
  function stopConfetti() {
    if (confettiRAF) cancelAnimationFrame(confettiRAF);
    confettiRAF = null;
  }

  // ---------------------------------------------------------------- live events (SSE)
  function connectEvents() {
    if (!window.EventSource) { setInterval(refresh, 3000); return; }
    const es = new EventSource("/api/events");
    es.onopen = function () { $("connBadge").classList.add("hidden"); refresh(); };
    es.onerror = function () { $("connBadge").classList.remove("hidden"); };
    es.addEventListener("deposit", function (e) { handleDeposit(JSON.parse(e.data)); });
    ["settings", "undo"].forEach(function (name) {
      es.addEventListener(name, function (e) {
        const ev = JSON.parse(e.data);
        if (ev.state) render(ev.state);
      });
    });
    es.addEventListener("unknown_pulses", function (e) {
      const ev = JSON.parse(e.data);
      say("Hmm, I didn't recognise that " + ev.method + " (" + ev.pulses + " pulses). Ask a grown-up!", 8000);
    });
  }

  // ---------------------------------------------------------------- demo bar
  let demoBuilt = false;
  function buildDemoButtons(data) {
    if (demoBuilt) return;
    demoBuilt = true;
    const bills = $("demoBills"), coins = $("demoCoins");
    (data.demo_bills_cents || [100, 500, 1000, 2000, 5000, 10000]).forEach(function (c) {
      bills.appendChild(demoButton(c, "bill"));
    });
    (data.demo_coins_cents || [5, 10, 25, 100]).forEach(function (c) {
      coins.appendChild(demoButton(c, "coin"));
    });
  }
  function demoButton(cents, method) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "demo-btn" + (method === "coin" ? " coin" : "");
    b.textContent = cents < 100 ? cents + "¢" : shortMoney(cents);
    b.addEventListener("click", async function () {
      Sounds.unlock();
      b.disabled = true;
      try {
        await api("/api/demo/deposit", { method: "POST", body: { amount_cents: cents, method: method } });
      } catch (e) {
        say(e.message, 5000);
      }
      setTimeout(function () { b.disabled = false; }, 250);
    });
    return b;
  }
  function toggleDemo(force) {
    const bar = $("demoBar");
    const open = force == null ? !bar.classList.contains("open") : force;
    bar.classList.toggle("open", open);
    bar.setAttribute("aria-hidden", String(!open));
    $("demoPill").setAttribute("aria-pressed", String(open));
  }
  $("demoPill").addEventListener("click", function () { Sounds.key(); toggleDemo(); });
  $("demoClose").addEventListener("click", function () { toggleDemo(false); });

  // ---------------------------------------------------------------- badges & history
  function openModal(id) { $(id).classList.remove("hidden"); }
  function closeModal(id) { $(id).classList.add("hidden"); }
  document.querySelectorAll("[data-close]").forEach(function (btn) {
    btn.addEventListener("click", function () { Sounds.key(); closeModal(btn.getAttribute("data-close")); });
  });

  $("badgesBtn").addEventListener("click", function () {
    Sounds.key();
    const d = state.data;
    if (!d) return;
    const unlocked = tierOf(d);
    $("badgeGrid").innerHTML = d.milestones.map(function (m, i) {
      const got = i < unlocked;
      const isNext = i === unlocked;
      return '<div class="badge ' + (got ? "unlocked" : "") + (isNext ? " next" : "") + '">' +
        Mascot.badgeSvg(m.icon, got) +
        '<div class="b-name">' + esc(m.name) + '</div>' +
        '<div class="b-amt">' + shortMoney(m.cents) + '</div>' +
        '<div class="b-state">' + (got ? "Unlocked" : (isNext ? money(m.cents - d.total_cents) + " to go" : "Locked")) + '</div>' +
        '</div>';
    }).join("");
    openModal("badgesModal");
  });

  function fmtWhen(iso) {
    const d = new Date(iso);
    if (isNaN(d.getTime())) return esc(iso);
    return d.toLocaleDateString("en-US", { month: "short", day: "numeric" }) + ", " +
      d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
  }
  const METHOD_NAMES = { bill: "Bill", coin: "Coin", manual_match: "Parent Mode", manual_deposit: "Parent Mode" };

  $("historyBtn").addEventListener("click", async function () {
    Sounds.key();
    openModal("historyModal");
    try {
      const res = await api("/api/transactions?limit=40");
      const rows = res.transactions || [];
      if (!rows.length) {
        $("historyList").innerHTML = '<div class="h-empty">No deposits yet. Insert your first bill or coin!</div>';
        return;
      }
      $("historyList").innerHTML = rows.map(function (t) {
        const who = t.source === "jaxon" ? childName() : "Parent Match";
        return '<div class="h-row ' + esc(t.source) + '"><div class="bar"></div>' +
          '<div><div class="h-label">' + esc(t.label || who) + '</div>' +
          '<div class="h-sub">' + esc(who) + " · " + esc(METHOD_NAMES[t.method] || t.method) + " · " + fmtWhen(t.created_at) + '</div></div>' +
          '<div></div>' +
          '<div class="h-amt">' + (t.amount_cents >= 0 ? "+" : "") + money(t.amount_cents) + '</div></div>';
      }).join("");
    } catch (e) {
      $("historyList").innerHTML = '<div class="h-empty">' + esc(e.message) + '</div>';
    }
  });

  // ---------------------------------------------------------------- parent mode
  let parentIdleTimer = null;
  function parentTouch() {
    clearTimeout(parentIdleTimer);
    parentIdleTimer = setTimeout(closeParent, 120000);
  }

  function openParent() {
    Sounds.key();
    toggleDemo(false);
    state.pin = "";
    $("pinMsg").textContent = "";
    updatePinDots();
    const valid = state.parentToken && Date.now() < state.parentExpiresAt;
    showParentStep(valid ? "controls" : "pin");
    openModal("parentModal");
    parentTouch();
  }
  function closeParent() {
    closeModal("parentModal");
    clearTimeout(parentIdleTimer);
  }
  function showParentStep(step) {
    $("pinView").classList.toggle("hidden", step !== "pin");
    $("parentView").classList.toggle("hidden", step !== "controls");
    if (step === "controls") renderParentInfo(state.data);
  }
  function parentSessionExpired() {
    state.parentToken = null;
    if (!$("parentModal").classList.contains("hidden")) {
      showParentStep("pin");
      $("pinMsg").textContent = "Session expired. Enter the PIN again.";
    }
  }
  $("parentBtn").addEventListener("click", openParent);
  $("parentClose").addEventListener("click", function () { Sounds.key(); closeParent(); });
  $("parentModal").addEventListener("pointerdown", parentTouch);

  function updatePinDots() {
    const dots = $("pinDots").children;
    for (let i = 0; i < dots.length; i++) dots[i].classList.toggle("on", i < state.pin.length);
  }

  $("pinPad").addEventListener("click", async function (e) {
    const btn = e.target.closest("button");
    if (!btn) return;
    const key = btn.getAttribute("data-key");
    Sounds.unlock();
    Sounds.key();
    if (key === "clear") state.pin = "";
    else if (key === "back") state.pin = state.pin.slice(0, -1);
    else if (state.pin.length < 4) state.pin += key;
    updatePinDots();
    $("pinMsg").textContent = "";
    if (state.pin.length === 4) {
      const pin = state.pin;
      try {
        const res = await api("/api/parent/verify", { method: "POST", body: { pin: pin } });
        state.parentToken = res.token;
        state.parentExpiresAt = Date.now() + res.expires_in * 1000;
        state.pin = "";
        updatePinDots();
        showParentStep("controls");
      } catch (err) {
        Sounds.error();
        state.pin = "";
        updatePinDots();
        $("pinMsg").textContent = err.message;
        const dots = $("pinDots");
        dots.classList.remove("shake"); void dots.offsetWidth; dots.classList.add("shake");
      }
    }
  });

  setInterval(function () {
    if (!state.parentToken) { $("sessionTimer").textContent = ""; return; }
    const left = Math.max(0, Math.round((state.parentExpiresAt - Date.now()) / 1000));
    $("sessionTimer").textContent = $("parentView").classList.contains("hidden") ? "" :
      "Session: " + Math.floor(left / 60) + ":" + String(left % 60).padStart(2, "0");
  }, 1000);

  function parentMsg(text, err) {
    const el = $("parentMsg");
    el.textContent = text || "";
    el.classList.toggle("err", !!err);
  }

  function renderParentInfo(d) {
    if (!d) return;
    const last = d.last_unmatched_jaxon;
    $("matchTarget").textContent = last
      ? "Last unmatched: " + money(last.amount_cents) + " (" + (last.label || "deposit") + ")  →  match " + money(Math.floor(last.amount_cents * state.matchPct / 100))
      : "Nothing waiting to be matched";
    $("matchLastBtn").disabled = !last;
    document.querySelectorAll("#autoSeg button").forEach(function (b) {
      b.classList.toggle("active", Number(b.getAttribute("data-auto")) === d.auto_match_pct);
    });
    $("defaultPinWarning").classList.toggle("hidden", !(d.settings && d.settings.pin_is_default));
  }

  $("matchPctSeg").addEventListener("click", function (e) {
    const b = e.target.closest("button");
    if (!b) return;
    Sounds.key();
    state.matchPct = Number(b.getAttribute("data-pct"));
    this.querySelectorAll("button").forEach(function (x) { x.classList.toggle("active", x === b); });
    renderParentInfo(state.data);
  });

  $("matchLastBtn").addEventListener("click", async function () {
    Sounds.key();
    try {
      const res = await api("/api/parent/match-last", { method: "POST", parent: true, body: { percent: state.matchPct } });
      parentMsg("Matched " + money(res.transaction.amount_cents) + ".");
    } catch (e) { parentMsg(e.message, true); }
  });

  $("manualSourceSeg").addEventListener("click", function (e) {
    const b = e.target.closest("button");
    if (!b) return;
    Sounds.key();
    state.manualSource = b.getAttribute("data-source");
    this.querySelectorAll("button").forEach(function (x) { x.classList.toggle("active", x === b); });
  });

  $("manualPad").addEventListener("click", function (e) {
    const b = e.target.closest("button");
    if (!b) return;
    Sounds.key();
    const k = b.getAttribute("data-key");
    if (k === "back") state.manualCents = Math.floor(state.manualCents / 10);
    else {
      const next = state.manualCents * Math.pow(10, k.length) + Number(k);
      if (next <= 100000) state.manualCents = next;
    }
    $("manualAmount").textContent = money(state.manualCents);
  });

  $("manualAddBtn").addEventListener("click", async function () {
    Sounds.key();
    if (state.manualCents <= 0) { parentMsg("Enter an amount first.", true); return; }
    try {
      const res = await api("/api/parent/deposit", { method: "POST", parent: true,
        body: { amount_cents: state.manualCents, source: state.manualSource } });
      parentMsg("Added " + money(res.transaction.amount_cents) + (res.auto_match ? " (+ auto-match " + money(res.auto_match.amount_cents) + ")" : "") + ".");
      state.manualCents = 0;
      $("manualAmount").textContent = money(0);
    } catch (e) { parentMsg(e.message, true); }
  });

  $("autoSeg").addEventListener("click", async function (e) {
    const b = e.target.closest("button");
    if (!b) return;
    Sounds.key();
    try {
      const res = await api("/api/parent/settings", { method: "POST", parent: true,
        body: { auto_match_pct: Number(b.getAttribute("data-auto")) } });
      render(res.state);
      const pct = res.settings.auto_match_pct;
      parentMsg(pct === 0 ? "Auto-Match is off." : "Auto-Match set to " + pct + "% of every " + childName() + " deposit.");
    } catch (err) { parentMsg(err.message, true); }
  });

  function renderNewPin() {
    $("newPinDisplay").textContent = state.newPin ? "● ".repeat(state.newPin.length).trim() : "New 4-digit PIN";
  }
  $("newPinPad").addEventListener("click", function (e) {
    const b = e.target.closest("button");
    if (!b) return;
    Sounds.key();
    const k = b.getAttribute("data-key");
    if (k === "clear") state.newPin = "";
    else if (k === "back") state.newPin = state.newPin.slice(0, -1);
    else if (state.newPin.length < 4) state.newPin += k;
    renderNewPin();
  });
  $("savePinBtn").addEventListener("click", async function () {
    Sounds.key();
    if (state.newPin.length !== 4) { parentMsg("Enter a new 4-digit PIN first.", true); return; }
    try {
      const res = await api("/api/parent/settings", { method: "POST", parent: true, body: { new_pin: state.newPin } });
      state.newPin = "";
      renderNewPin();
      render(res.state);
      parentMsg("PIN changed.");
    } catch (e) { parentMsg(e.message, true); }
  });

  let undoArmed = false;
  let undoTimer = null;
  $("undoBtn").addEventListener("click", async function () {
    Sounds.key();
    if (!undoArmed) {
      undoArmed = true;
      this.textContent = "Tap again to undo";
      clearTimeout(undoTimer);
      undoTimer = setTimeout(() => { undoArmed = false; $("undoBtn").textContent = "Undo Last"; }, 4000);
      return;
    }
    undoArmed = false;
    clearTimeout(undoTimer);
    this.textContent = "Undo Last";
    try {
      const res = await api("/api/parent/undo", { method: "POST", parent: true });
      render(res.state);
      const total = res.deleted.reduce(function (s, t) { return s + t.amount_cents; }, 0);
      parentMsg("Removed " + res.deleted.length + " entr" + (res.deleted.length === 1 ? "y" : "ies") + " (" + money(total) + ").");
    } catch (e) { parentMsg(e.message, true); }
  });

  $("exportBtn").addEventListener("click", async function (e) {
    e.preventDefault();
    Sounds.key();
    try {
      const res = await fetch("/api/parent/export.csv", { headers: { "X-Parent-Token": state.parentToken || "" } });
      if (res.status === 401) { parentSessionExpired(); throw new Error("Session expired."); }
      if (!res.ok) throw new Error("Export failed.");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "jaxon-atm-ledger.csv";
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
      parentMsg("Ledger exported.");
    } catch (err) { parentMsg(err.message, true); }
  });

  // ---------------------------------------------------------------- keyboard (laptop demo)
  document.addEventListener("keydown", function (e) {
    if (!$("parentModal").classList.contains("hidden") && !$("pinView").classList.contains("hidden")) {
      let key = null;
      if (/^[0-9]$/.test(e.key)) key = e.key;
      else if (e.key === "Backspace") key = "back";
      if (key) {
        const btn = $("pinPad").querySelector('[data-key="' + key + '"]');
        if (btn) btn.click();
      }
    }
    if (e.key === "Escape") {
      ["badgesModal", "historyModal", "parentModal"].forEach(closeModal);
      if (state.celebrating) closeCelebration();
    }
    if (e.key.toLowerCase() === "d" && state.data && state.data.demo_mode) toggleDemo();
  });

  // ---------------------------------------------------------------- boot
  refresh().then(function () {
    if (state.data) say(idleLine(), 8000);
  });
  connectEvents();
})();
