/* Penny, the animated piggy-bank buddy. Drawn as inline SVG (works offline).
   Accessories upgrade as Jaxon unlocks saver tiers:
     0 none           1 First Deposit: star sticker
     2 Rising Saver:  bow tie          3 Super Saver: round glasses
     4 Professional Saver: briefcase + tie
     5 Great Saver:   cape (new outfit!)
     6 Master Saver:  gold medal       7 Vault Legend: crown + sparkles */
(function () {
  "use strict";

  let uid = 0;

  function star(cx, cy, r, fill) {
    const pts = [];
    for (let i = 0; i < 10; i++) {
      const rad = i % 2 === 0 ? r : r * 0.45;
      const a = -Math.PI / 2 + (i * Math.PI) / 5;
      pts.push((cx + rad * Math.cos(a)).toFixed(1) + "," + (cy + rad * Math.sin(a)).toFixed(1));
    }
    return '<polygon points="' + pts.join(" ") + '" fill="' + fill + '" stroke="#b45309" stroke-width="2"/>';
  }

  function svg(tier, opts) {
    opts = opts || {};
    tier = Math.max(0, Math.min(7, tier | 0));
    const id = "mg" + (++uid);
    const trophy = !!opts.trophy;
    const body = tier >= 6 ? ["#fcd9ea", "#f9a8d4"] : ["#fbcfe8", "#f472b6"];
    let s = '<svg class="mascot" viewBox="0 0 300 360" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Penny the piggy bank mascot">';
    s += '<defs><linearGradient id="' + id + '" x1="0" y1="0" x2="0" y2="1">' +
         '<stop offset="0" stop-color="' + body[0] + '"/><stop offset="1" stop-color="' + body[1] + '"/></linearGradient>' +
         '<radialGradient id="' + id + 's" cx=".35" cy=".3"><stop offset="0" stop-color="#fff" stop-opacity=".7"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient></defs>';

    s += '<ellipse cx="150" cy="340" rx="95" ry="12" fill="#0f1f3d" opacity=".12"/>';
    s += '<g class="m-all">';

    // Cape (Great Saver and up) - behind the body
    if (tier >= 5) {
      s += '<path class="m-cape" d="M92 190 C50 230 40 300 58 330 C90 312 110 318 150 330 C190 318 210 312 242 330 C260 300 250 230 208 190 Z" fill="' +
           (tier >= 7 ? "#7c3aed" : "#ef4444") + '" stroke="#0f1f3d" stroke-width="4" stroke-linejoin="round"/>';
      s += '<path d="M100 205 C75 240 70 285 78 312" stroke="#fff" stroke-opacity=".25" stroke-width="8" fill="none" stroke-linecap="round"/>';
    }

    // Legs
    s += '<rect x="100" y="296" width="34" height="38" rx="14" fill="#ec4899" stroke="#0f1f3d" stroke-width="4"/>';
    s += '<rect x="166" y="296" width="34" height="38" rx="14" fill="#ec4899" stroke="#0f1f3d" stroke-width="4"/>';

    // Left arm (waves)
    s += '<g class="m-arm"><ellipse cx="62" cy="232" rx="20" ry="30" transform="rotate(30 62 232)" fill="#f9a8d4" stroke="#0f1f3d" stroke-width="4"/></g>';
    // Right arm
    if (trophy) {
      s += '<ellipse cx="236" cy="214" rx="20" ry="30" transform="rotate(-40 236 214)" fill="#f9a8d4" stroke="#0f1f3d" stroke-width="4"/>';
    } else {
      s += '<ellipse cx="240" cy="236" rx="20" ry="30" transform="rotate(-30 240 236)" fill="#f9a8d4" stroke="#0f1f3d" stroke-width="4"/>';
    }

    s += '<g class="m-body">';
    // Ears
    s += '<path d="M92 118 L80 70 L126 96 Z" fill="#f9a8d4" stroke="#0f1f3d" stroke-width="4" stroke-linejoin="round"/>';
    s += '<path d="M91 108 L86 82 L114 98 Z" fill="#f472b6"/>';
    s += '<g class="m-ear"><path d="M208 118 L222 70 L174 96 Z" fill="#f9a8d4" stroke="#0f1f3d" stroke-width="4" stroke-linejoin="round"/>' +
         '<path d="M209 108 L215 82 L186 98 Z" fill="#f472b6"/></g>';

    // Body
    s += '<ellipse cx="150" cy="212" rx="98" ry="92" fill="url(#' + id + ')" stroke="#0f1f3d" stroke-width="5"/>';
    s += '<ellipse cx="150" cy="212" rx="98" ry="92" fill="url(#' + id + 's)"/>';
    // Coin slot
    s += '<rect x="120" y="124" width="60" height="11" rx="5.5" fill="#0f1f3d"/>';
    // Belly
    s += '<ellipse cx="150" cy="250" rx="58" ry="42" fill="#fff" opacity=".28"/>';

    // Eyes
    s += '<g class="m-eyes">' +
         '<ellipse cx="116" cy="180" rx="15" ry="18" fill="#fff" stroke="#0f1f3d" stroke-width="3"/>' +
         '<ellipse cx="184" cy="180" rx="15" ry="18" fill="#fff" stroke="#0f1f3d" stroke-width="3"/>' +
         '<circle cx="119" cy="183" r="8" fill="#0f1f3d"/><circle cx="187" cy="183" r="8" fill="#0f1f3d"/>' +
         '<circle cx="122" cy="179" r="3" fill="#fff"/><circle cx="190" cy="179" r="3" fill="#fff"/></g>';
    // Cheeks
    s += '<ellipse cx="94" cy="208" rx="13" ry="8" fill="#fb7185" opacity=".55"/>';
    s += '<ellipse cx="206" cy="208" rx="13" ry="8" fill="#fb7185" opacity=".55"/>';
    // Snout + smile
    s += '<ellipse cx="150" cy="216" rx="30" ry="21" fill="#fbcfe8" stroke="#0f1f3d" stroke-width="4"/>';
    s += '<ellipse cx="140" cy="216" rx="4.5" ry="6.5" fill="#9d174d"/><ellipse cx="160" cy="216" rx="4.5" ry="6.5" fill="#9d174d"/>';
    s += '<path d="M128 252 Q150 272 172 252" stroke="#0f1f3d" stroke-width="4.5" fill="none" stroke-linecap="round"/>';
    s += '</g>'; // m-body

    // ---- Accessories ----
    if (tier >= 1) { // star sticker
      s += '<g transform="rotate(-12 104 262)">' + star(104, 262, 15, "#fbbf24") + '</g>';
    }
    if (tier === 2 || tier === 3) { // bow tie
      s += '<path d="M150 282 L128 270 L128 294 Z M150 282 L172 270 L172 294 Z" fill="#38bdf8" stroke="#0f1f3d" stroke-width="3" stroke-linejoin="round"/>' +
           '<circle cx="150" cy="282" r="6" fill="#0ea5e9" stroke="#0f1f3d" stroke-width="3"/>';
    }
    if (tier >= 3 && tier < 7) { // glasses
      s += '<g fill="rgba(56,189,248,.18)" stroke="#0f1f3d" stroke-width="4">' +
           '<circle cx="116" cy="181" r="25"/><circle cx="184" cy="181" r="25"/></g>' +
           '<path d="M141 181 Q150 173 159 181 M91 178 L80 172 M209 178 L220 172" stroke="#0f1f3d" stroke-width="4" fill="none" stroke-linecap="round"/>';
    }
    if (tier >= 7) { // legend: shades
      s += '<path d="M90 170 h52 v10 a26 18 0 0 1 -52 0 Z M158 170 h52 v10 a26 18 0 0 1 -52 0 Z" fill="#0f1f3d"/>' +
           '<path d="M142 176 h16 M90 172 L78 168 M210 172 L222 168" stroke="#0f1f3d" stroke-width="4"/>' +
           '<path d="M98 176 l10 8" stroke="#fff" stroke-width="3" stroke-linecap="round" opacity=".7"/>';
    }
    if (tier >= 4) { // professional: tie
      s += '<path d="M138 278 L162 278 L156 290 L144 290 Z" fill="#0f1f3d"/>' +
           '<path d="M144 290 L156 290 L162 322 L150 332 L138 322 Z" fill="#10b981" stroke="#0f1f3d" stroke-width="3" stroke-linejoin="round"/>';
    }
    if (tier >= 4 && !trophy) { // briefcase
      s += '<g><rect x="222" y="262" width="58" height="42" rx="7" fill="#92400e" stroke="#0f1f3d" stroke-width="4"/>' +
           '<path d="M240 262 v-8 h22 v8" fill="none" stroke="#0f1f3d" stroke-width="4"/>' +
           '<rect x="246" y="278" width="10" height="8" rx="2" fill="#fbbf24"/></g>';
    }
    if (tier >= 5) { // cape clasp
      s += '<path d="M112 196 Q150 214 188 196" stroke="#fbbf24" stroke-width="6" fill="none" stroke-linecap="round"/>' +
           '<circle cx="150" cy="208" r="8" fill="#fbbf24" stroke="#0f1f3d" stroke-width="3"/>';
    }
    if (tier >= 6) { // gold medal
      s += '<path d="M128 232 L140 262 L150 256 L160 262 L172 232" fill="none" stroke="#38bdf8" stroke-width="0"/>' +
           '<path d="M134 236 L146 262 L136 266 L126 242 Z" fill="#ef4444"/><path d="M166 236 L154 262 L164 266 L174 242 Z" fill="#3b82f6"/>' +
           '<circle cx="150" cy="274" r="16" fill="#fbbf24" stroke="#b45309" stroke-width="3"/>' +
           star(150, 274, 9, "#fff7cc");
    }
    if (tier >= 7 && !trophy) { // crown
      s += '<g transform="rotate(0 150 100)"><path d="M112 104 L106 62 L130 82 L150 50 L170 82 L194 62 L188 104 Z" fill="#fbbf24" stroke="#b45309" stroke-width="4" stroke-linejoin="round"/>' +
           '<rect x="110" y="100" width="80" height="12" rx="4" fill="#f59e0b" stroke="#b45309" stroke-width="3"/>' +
           '<circle cx="150" cy="90" r="5" fill="#ef4444"/><circle cx="126" cy="94" r="4" fill="#38bdf8"/><circle cx="174" cy="94" r="4" fill="#10b981"/></g>';
    }

    // Trophy during celebrations
    if (trophy) {
      s += '<g class="m-trophy">' +
           '<path d="M214 150 h52 v14 a26 26 0 0 1 -52 0 Z" fill="#fbbf24" stroke="#b45309" stroke-width="4"/>' +
           '<path d="M214 154 h-12 a12 12 0 0 0 14 20 M266 154 h12 a12 12 0 0 1 -14 20" fill="none" stroke="#b45309" stroke-width="4"/>' +
           '<rect x="234" y="190" width="12" height="14" fill="#f59e0b" stroke="#b45309" stroke-width="3"/>' +
           '<rect x="222" y="202" width="36" height="10" rx="3" fill="#f59e0b" stroke="#b45309" stroke-width="3"/>' +
           star(240, 168, 9, "#fff7cc") + '</g>';
      if (tier >= 7) {
        s += '<path d="M112 104 L106 62 L130 82 L150 50 L170 82 L194 62 L188 104 Z" fill="#fbbf24" stroke="#b45309" stroke-width="4" stroke-linejoin="round"/>';
      }
    }

    // Sparkles
    const sparkles = [[40, 120], [262, 110], [30, 300], [270, 300], [150, 30]];
    sparkles.forEach(function (p, i) {
      if (tier < 7 && i > 2) return;
      s += '<g class="spark" style="transform-origin:' + p[0] + 'px ' + p[1] + 'px; animation-delay:' + (i * 0.1) + 's">' +
           '<path d="M' + p[0] + ' ' + (p[1] - 12) + ' L' + (p[0] + 4) + ' ' + (p[1] - 4) + ' L' + (p[0] + 12) + ' ' + p[1] +
           ' L' + (p[0] + 4) + ' ' + (p[1] + 4) + ' L' + p[0] + ' ' + (p[1] + 12) + ' L' + (p[0] - 4) + ' ' + (p[1] + 4) +
           ' L' + (p[0] - 12) + ' ' + p[1] + ' L' + (p[0] - 4) + ' ' + (p[1] - 4) + ' Z" fill="#fde68a" stroke="#f59e0b" stroke-width="1.5"/></g>';
    });

    s += '</g>'; // m-all
    s += '</svg>';
    return s;
  }

  function render(container, tier, opts) {
    if (container) container.innerHTML = svg(tier, opts);
    return container ? container.querySelector("svg") : null;
  }

  function animate(container, cls, ms) {
    const el = container && container.querySelector("svg.mascot");
    if (!el) return;
    el.classList.remove(cls);
    void el.getBoundingClientRect();
    el.classList.add(cls);
    if (cls !== "dance") setTimeout(function () { el.classList.remove(cls); }, ms || 1000);
  }

  /* Small badge medal used in the Badge Cabinet. */
  function badgeSvg(icon, unlocked) {
    const ring = unlocked ? "#f59e0b" : "#cbd5e1";
    const face = unlocked ? "#fde68a" : "#e2e8f0";
    const ink = unlocked ? "#92400e" : "#94a3b8";
    let inner = "";
    switch (icon) {
      case "star": inner = star(50, 46, 20, unlocked ? "#f59e0b" : "#cbd5e1"); break;
      case "rocket": inner = '<path d="M50 22 C60 32 62 46 56 60 L44 60 C38 46 40 32 50 22 Z" fill="' + ink + '"/><circle cx="50" cy="40" r="4.5" fill="' + face + '"/><path d="M44 58 L36 68 L45 64 M56 58 L64 68 L55 64" fill="' + ink + '"/><path d="M47 62 L50 72 L53 62 Z" fill="' + (unlocked ? "#ef4444" : "#cbd5e1") + '"/>'; break;
      case "shield": inner = '<path d="M50 24 L68 31 V45 C68 57 60 65 50 70 C40 65 32 57 32 45 V31 Z" fill="' + ink + '"/><path d="M42 46 L48 52 L59 39" stroke="' + face + '" stroke-width="4" fill="none" stroke-linecap="round"/>'; break;
      case "briefcase": inner = '<rect x="30" y="36" width="40" height="28" rx="4" fill="' + ink + '"/><path d="M42 36 v-6 h16 v6" stroke="' + ink + '" stroke-width="4" fill="none"/><rect x="46" y="46" width="8" height="6" fill="' + face + '"/>'; break;
      case "cape": inner = '<circle cx="50" cy="30" r="7" fill="' + ink + '"/><path d="M38 40 H62 L70 68 L56 63 L50 70 L44 63 L30 68 Z" fill="' + (unlocked ? "#ef4444" : "#cbd5e1") + '"/><rect x="42" y="40" width="16" height="20" rx="5" fill="' + ink + '"/>'; break;
      case "medal": inner = '<path d="M38 24 L48 48 L40 51 L31 28 Z" fill="' + (unlocked ? "#ef4444" : "#cbd5e1") + '"/><path d="M62 24 L52 48 L60 51 L69 28 Z" fill="' + (unlocked ? "#3b82f6" : "#cbd5e1") + '"/><circle cx="50" cy="56" r="13" fill="' + ink + '"/>' + star(50, 56, 7, face); break;
      case "crown": inner = '<path d="M28 62 L25 34 L40 46 L50 28 L60 46 L75 34 L72 62 Z" fill="' + ink + '"/><rect x="28" y="60" width="44" height="7" rx="2" fill="' + ink + '"/>'; break;
      default: inner = star(50, 46, 20, ink);
    }
    let out = '<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">';
    out += '<path d="M36 70 L30 96 L42 89 L50 97 L50 72 Z" fill="' + (unlocked ? "#ef4444" : "#cbd5e1") + '"/>';
    out += '<path d="M64 70 L70 96 L58 89 L50 97 L50 72 Z" fill="' + (unlocked ? "#3b82f6" : "#cbd5e1") + '"/>';
    out += '<circle cx="50" cy="46" r="34" fill="' + ring + '"/><circle cx="50" cy="46" r="27" fill="' + face + '"/>';
    out += inner;
    if (!unlocked) {
      out += '<g transform="translate(62 60)"><rect x="0" y="8" width="22" height="17" rx="3" fill="#64748b"/><path d="M4 8 V5 a7 7 0 0 1 14 0 V8" stroke="#64748b" stroke-width="3" fill="none"/></g>';
    }
    out += '</svg>';
    return out;
  }

  window.Mascot = { svg: svg, render: render, animate: animate, badgeSvg: badgeSvg };
})();
