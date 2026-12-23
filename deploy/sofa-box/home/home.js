/* Sofa Box home screen: the box's apps, Sofa's "continue watching", the store, games, files, the browser's
   start page and the settings, worked with a TV remote, a game controller, or a keyboard and mouse.
   It runs in the box's first tab (http://127.0.0.1:8091/box/home); the agent opens apps as other tabs. */
(function () {
  "use strict";
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => [...(r || document).querySelectorAll(s)];
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const view = $("#view");
  const BUILTIN_ICON = { sofa: "#i-sofa", live: "#i-live", browser: "#i-browser", store: "#i-store", games: "#i-games", files: "#i-files", settings: "#i-settings" };
  const WATCH = new Set(["watch", "stream", "video", "media"]);              // the store's sections that are for watching
  const THEMES = [["street", "Street", "#0D0D10", "#FF2E88", "#E8FF3A"], ["terminal", "Terminal", "#020604", "#39FF88", "#00E0FF"],
                  ["pirate", "Pirate", "#0A1220", "#E6B450", "#C0392B"], ["sofa", "Sofa", "#0A0E1A", "#F4B740", "#3CC8D8"]];
  let data = { apps: [], running: [], devices: { drives: [], disc: null, n: 0 } }, sofa = null, storeData = null, games = null, boxInfo = null, servers = null;

  async function api(path, body) {
    const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json", "X-Sofa-Box": "1" }, body: JSON.stringify(body) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || "That didn't work.");
    return j;
  }
  let toastTimer = 0;
  function toast(text, ms) { const t = $("#toast"); t.textContent = text; t.classList.add("on"); clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("on"), ms || 2800); }
  const untoast = () => { clearTimeout(toastTimer); $("#toast").classList.remove("on"); };
  const mono = () => performance.now();          // milliseconds that never jump, for this page's own "how long since"
  const icon = (id, cls) => `<svg${cls ? ` class="${cls}"` : ""}><use href="${id === "#mark" ? "#m-" + (document.documentElement.dataset.theme || "street") : id}"/></svg>`;

  // ---------------------------------------------------------------- the look
  let themeNow = null;
  function applyTheme(name) {
    const t = THEMES.some(x => x[0] === name) ? name : (["midnight", "cinema", "ocean", "forest", "grape", "oled"].includes(name) ? "sofa" : "street");
    if (t === themeNow) return;               // (asked every 5 s: only a change touches the page)
    themeNow = t;
    document.documentElement.dataset.theme = t;
    $$("use[href^='#mark']").forEach(u => u.setAttribute("href", "#m-" + t));
    $$("svg use").forEach(u => { if (u.getAttribute("href") === "#mark") u.setAttribute("href", "#m-" + t); });
  }
  const greeting = h => h < 5 ? "Good night" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
  function clockParts(d) {                  // "5:55" and "AM" (or "17:55" and nothing, where the clock is 24-hour)
    const t = d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }), m = t.match(/^(.*?)\s*([AaPp])\.?\s?[Mm]\.?$/);
    return m ? [m[1], m[2].toUpperCase() + "M"] : [t, ""];
  }
  // (every 10 s, but the page is touched only when the minute changes: each change is drawn again, over the art)
  const put = (el, text, html) => { if (el && el.textContent !== text) { if (html) el.innerHTML = html; else el.textContent = text; } };
  function tick() {
    const d = new Date(), [hm, ap] = clockParts(d), clock = esc(hm) + (ap ? "<small>" + ap + "</small>" : "");
    put($("#sClock"), hm + ap, clock);
    put($("#clock"), hm + ap, clock);                // (one way of writing the time on every page: "5:49 AM")
    put($("#sptClock"), hm + ap, clock);
    const big = $("#mClock");
    if (!big) return;
    put(big, hm + ap, clock);
    put($("#mDate"), d.toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" }));
    put($("#mHi").firstChild, greeting(d.getHours()));
  }
  setInterval(tick, 10000); tick();

  // The pointer hides when it's still (a TV), and shows when the mouse moves.
  let still = 0;
  document.addEventListener("mousemove", e => {
    // (the box putting the pointer in its corner, out of sight: not a mouse moving)
    if (document.documentElement.hasAttribute("data-nocursor") && e.clientX >= innerWidth - 2 && e.clientY >= innerHeight - 2) return;
    document.documentElement.removeAttribute("data-nocursor");
    clearTimeout(still); still = setTimeout(() => document.documentElement.setAttribute("data-nocursor", ""), 3000);
  });
  still = setTimeout(() => document.documentElement.setAttribute("data-nocursor", ""), 3000);

  // ---------------------------------------------------------------- data
  let devicesN = null;
  async function loadApps() {
    const before = data.devices;
    try { data = await api("/box/api/apps"); } catch (e) { /* the agent is restarting */ }
    data.devices = data.devices || { drives: [], disc: null, n: 0 };
    if (devicesN !== null && data.devices.n !== devicesN && before) {        // something plugged in (or a disc put in)
      const newDrive = data.devices.drives.find(d => !(before.drives || []).some(b => b.dev === d.dev));
      if (newDrive) toast("USB drive " + newDrive.label + " is ready.");
      else if (data.devices.disc && !before.disc) toast("A " + DISC[data.devices.disc.kind] + " is in.");
    }
    devicesN = data.devices.n;
    applyTheme(data.theme);
    document.documentElement.classList.toggle("lite", !!data.slow);
    return data;
  }
  const artSrc = (p, w) => {
    if (!p) return "";
    const [path, v] = p.split("?");
    return ((sofa && sofa.base) || "") + path.split("/").map((s, i) => i < 3 ? s : encodeURIComponent(s)).join("/") + "?w=" + w + "&r=2" + (v ? "&" + v : "");
  };
  const DISC = { dvd: "DVD", bluray: "Blu-ray", cd: "music CD", data: "disc" };
  async function loadSofa() {        // what you were watching, from the Sofa it opens with (the agent asks it)
    try { sofa = await api("/box/api/sofa/continue"); } catch (e) { sofa = { found: false }; }
    return sofa;
  }

  // ---------------------------------------------------------------- opening things
  // While an app loads (behind Home: the agent brings it forward once it has something to show), Home says so: its
  // icon on its colour, not a blank page. One that's open already comes straight back, with nothing in between.
  let openingTimer = 0;
  function opening(app, text) {
    const el = $("#opening");
    clearTimeout(openingTimer);
    if (app) powerGone();                         // (an app in front: Home's power note has been seen)
    if (!app) { el.classList.remove("on"); openingTimer = setTimeout(() => { el.hidden = true; }, 300); return; }
    if ((data.running || []).some(r => r.app === app.id)) return;
    el.style.setProperty("--c", app.color || "var(--a)");
    const ic = $(".op-ic", el);
    ic.className = "op-ic" + icCls(app);
    ic.innerHTML = appIcon(app);
    $("b", el).textContent = text || "Opening " + app.name + "…";
    el.hidden = false; void el.offsetWidth; el.classList.add("on");
    openingTimer = setTimeout(() => opening(null), 70000);                    // never left up
  }
  // The press is answered first: the opening card is drawn, and only then does the box start loading the app (on a Pi 3
  // loading a page takes the processor and the graphics chip for seconds, and the card could wait for that: an OK on
  // Home took up to 4.8 s to show anything on a Pi 3, which fits).
  const drawnFirst = () => new Promise(r => afterFrame(r));
  async function open(body) {
    opening(body.id && data.apps.find(a => a.id === body.id));
    await drawnFirst();
    try {
      const r = await api("/box/api/open", body);
      if (r.url) { opening(null); window.open(r.url, "_blank"); }          // a preview on a computer: a tab of its own
      else setTimeout(() => opening(null), 800);                            // (Home is behind the app by then)
    } catch (e) { opening(null); toast(e.message); }
  }
  async function openSofa(body) {
    // Sofa on this box starts the first time it's opened (up to a minute on a small board): say so, not a still screen
    const app = data.apps.find(a => a.id === (body && body.live ? "live" : "sofa"));
    opening(app);
    const slow = setTimeout(() => opening(app, "Starting Sofa… the first time takes up to a minute."), 1500);
    await drawnFirst();
    try {
      const r = await api("/box/api/sofa/open", body || {});
      clearTimeout(slow);
      if (r.ask && body && body.live) { opening(null); toast("Live TV isn't on this box yet: Settings → Software, Update the box."); return; }
      if (r.ask) { opening(null); location.hash = "#/sofa" + (body && body.hash ? "?then=" + encodeURIComponent(body.hash) : ""); return; }
      if (r.url) { opening(null); window.open(r.url, "_blank"); } else setTimeout(() => opening(null), 800);
    } catch (e) { clearTimeout(slow); opening(null); toast(e.message); }
  }
  const openApp = (app, hash) => {
    if (app.id === "sofa") return openSofa(hash ? { hash } : {});
    if (app.id === "live") return openSofa({ hash: "#/live", live: true });
    if (app.kind === "builtin") { location.hash = app.url.split("#")[1] || "/"; return; }
    open(hash ? { id: app.id, hash } : { id: app.id });
  };

  // ---------------------------------------------------------------- pieces
  // An app's picture: its own icon (fetched from the site and kept), drawn icons for the box's own, else its
  // first letter. Tiles carry the app's colour: a glow of it behind the icon, and the frame when focused.
  // Every app icon, as it loads: a small one sits in the middle of its tile; a light one (a white logo on clear,
  // which vanishes on the tile's white) gets the app's colour behind it.
  // Which of those an icon is, worked out once per icon (its pixels read back from a 16-pixel copy), remembered for as
  // long as the box is on, and not in the middle of a press: icons arriving while the rows scroll waited for it.
  let looks = {};
  try { looks = JSON.parse(sessionStorage.getItem("sofaIconLooks") || "{}"); } catch (e) { /* none yet */ }
  const idle = f => (window.requestIdleCallback ? requestIdleCallback(f, { timeout: 1500 }) : setTimeout(f, 300));
  // An app's first letter, in an element of its own: the glossy (and other) frames paint around it in plain order, so an
  // icon is no stacking context of its own (each one was a layer of its own on the graphics chip: 22 in the store)
  const letter = ch => `<span class="ic-l">${esc(ch)}</span>`;
  const letterEl = ch => Object.assign(document.createElement("span"), { className: "ic-l", textContent: ch });
  function iconLook(img, box, look) {            // look: "m" (empty), or any of "t" (tiny) and "l" (light), or "-"
    if (look === "m") {                           // nothing in it (some sites' icons are empty): the app's first letter
      if (!img.isConnected) return;
      const b = box.closest("button") && box.closest("button").querySelector("b");
      box.classList.add("mono"); box.classList.remove("tiny");
      img.replaceWith(letterEl(((b && b.textContent) || "").replace(/^the\s+/i, "").charAt(0).toUpperCase()));
      return;
    }
    if (look.includes("t")) box.classList.add("tiny");
    if (look.includes("l")) box.classList.add("light");
  }
  window.sofaIcon = img => {
    const box = img.parentNode, key = img.getAttribute("src");
    if (!box) return;
    if (looks[key]) return iconLook(img, box, looks[key]);
    idle(() => {
      let look = img.naturalWidth && img.naturalWidth < 64 ? "t" : "";
      try {
        const c = document.createElement("canvas"), g = c.getContext("2d", { willReadFrequently: true });   // (read here, not on the chip)
        c.width = c.height = 16; g.drawImage(img, 0, 0, 16, 16);
        const px = g.getImageData(0, 0, 16, 16).data;
        let solid = 0, light = 0;
        for (let i = 0; i < px.length; i += 4) if (px[i + 3] > 40) { solid++; if (px[i] + px[i + 1] + px[i + 2] > 690) light++; }
        if (solid < 6) look = "m";
        else if (solid < 230 && light / solid > 0.7) look += "l";
      } catch (e) { /* an icon from elsewhere: as it is */ }
      looks[key] = look || "-";
      try { sessionStorage.setItem("sofaIconLooks", JSON.stringify(looks)); } catch (e) { /* full: worked out again next time */ }
      iconLook(img, box, looks[key]);
    });
  };
  // The box's copies of the apps' icons at about the size the tiles draw them (it keeps each site's own, often 512 or
  // 1024 pixels; a 4K TV gets twice the size)
  const ICON_W = innerWidth > 2600 ? 384 : 192;
  const iconSrc = u => /^\/box\/(store-)?icons\//.test(u || "") ? u + (u.includes("?") ? "&" : "?") + "w=" + ICON_W : u;
  // The box's own apps and EdgeVenture's have icons made for the box, in five styles to pick from (Settings → Home
  // screen → Icons), or the apps' own. tools/box-icons draws them and bakes them to pictures: a Pi only shows a picture,
  // none of the gloss or glow is drawn here. (Other companies' apps keep their own icons, fetched from their sites.)
  const OWN_ICONS = new Set(["sofa", "live", "browser", "store", "games", "files", "settings", "edge-music", "lj-showroom", "lj-manager",
    "lj-fragrances", "edgeventure", "gold-toilet"]);
  const ICON_STYLES = [["glossy", "Glossy"], ["drawn", "Drawn"], ["sticker", "Sticker"], ["phosphor", "Phosphor"], ["pixel", "Pixel"], ["original", "The apps' own"]];
  const iconStyle = () => ICON_STYLES.some(t => t[0] === data.icon_style) ? data.icon_style : "glossy";
  const ownPic = (id, big, style) => `/box/home/art/icons/${style || iconStyle()}/${big || ICON_W > 192 ? 512 : 192}/${id}.webp`;
  const drawnIcon = (id, big) => `<img class="drawn-ic" decoding="async" src="${ownPic(id, big)}" alt="">`;
  const isDrawn = a => !!(a && OWN_ICONS.has(a.id) && iconStyle() !== "original");
  // Other companies' apps fit the style too, their logos untouched: each app's own icon (or its first letter) sits in
  // that style's housing, a picture behind it and one on it (tools/box-icons/frames.js), drawn once like any picture.
  const isFramed = a => !!(a && iconStyle() !== "original" && !OWN_ICONS.has(a.id) && !a.emoji && !a.game && !a.input);
  const icCls = a => isDrawn(a) ? " drawn" : (isFramed(a) ? " framed" : "") + (!a.icon_url && !BUILTIN_ICON[a.id] ? " mono" : "");
  function appIcon(a) {
    if (isDrawn(a)) return drawnIcon(a.id);
    if (a.icon_url) return `<img decoding="async" src="${esc(iconSrc(a.icon_url))}" alt="" loading="lazy" onload="sofaIcon(this)" onerror="this.parentNode.classList.add('mono');this.outerHTML='<span class=&quot;ic-l&quot;>${esc((a.name || "?")[0].replace(/[\\'"<>&]/g, "?"))}</span>'">`;
    if (BUILTIN_ICON[a.id]) return icon(BUILTIN_ICON[a.id]);
    return letter((a.name || "?").replace(/^the\s+/i, "")[0].toUpperCase());
  }
  function appTile(a, wide) {
    const running = (data.running || []).some(r => r.app === a.id);
    return `<button class="tile app${wide ? " wide" : ""}${a.hidden ? " off" : ""}${a.kind === "builtin" ? " own" : ""}" style="--c:${esc(a.color || "")}" data-app="${esc(a.id)}">
      ${running ? `<i class="dot" title="Open"></i>` : ""}<span class="ic${icCls(a)}">${appIcon(a)}</span><b>${esc(a.name)}</b>${wide && a.about ? `<small>${esc(a.about)}</small>` : ""}</button>`;
  }
  function hint(parts) {
    $("#hint").innerHTML = parts.map(p => `<span><kbd>${esc(p[0])}</kbd>${esc(p[1])}</span>`).join("");
  }

  // ---------------------------------------------------------------- views
  const ABOUT = { sofa: "Your shows and films", live: "Free channels, no setup" };
  function inputsRow() {
    const dv = data.devices || {}, drives = dv.drives || [], disc = dv.disc;
    if (!drives.length && !disc) return "";
    return `<h2 class="row-title">Plugged in <small>USB drives and discs</small></h2><div class="rail inputs-row">
      ${disc ? `<button class="tile app wide input" style="--c:#7C5CFF" data-disc="${esc(disc.kind)}"><span class="ic">${icon("#i-disc")}</span>
        <b>${esc(disc.label)}</b><small>${disc.kind === "data" ? "Open in Files" : "Play the " + esc(DISC[disc.kind])}</small></button>
        <button class="tile app wide input" style="--c:#E5484D" data-go-disc="1"><span class="ic">${icon("#i-disc")}</span>
        <b>Save this disc</b><small>To Movies, Shows or Music on this box</small></button>` : ""}
      ${drives.map(d => `<button class="tile app wide input" style="--c:#2BB673" data-drive="${esc(d.root)}" data-dev="${esc(d.dev)}"><span class="ic">${icon("#i-usb")}</span>
        <b>${esc(d.label)}</b><small>${d.size ? size(d.size) + " · " : ""}Open in Files</small></button>`).join("")}</div>`;
  }
  // The Pi short of power, or hot (the agent reads the Pi's own record): a calm note on Home, each problem once (the agent
  // keeps what was told across starts: a box on a weak supply doesn't say it at every start). It stays while Home is on
  // the TV and is gone once you leave Home (Settings → Help says it all along). Short of power is told even after a note
  // about heat. Not a button: the remote's first press on Home still goes where it always does.
  const powerShown = { note: null, done: [], at: 0 };
  const POWER_ICON = { power: `<path d="M13.5 2.5 5 13.5h6l-1 8 8.5-11h-6z"/>`,
    heat: `<path d="M10 4.5a2 2 0 0 1 4 0v9a4 4 0 1 1-4 0z"/><path d="M12 9v7"/>` };
  const powerNew = () => !!(data.power && !powerShown.note && !powerShown.done.includes(data.power.kind));
  function powerLine() {
    if (powerNew()) { powerShown.note = data.power; powerShown.at = 0; }
    if (powerShown.note && !powerShown.at && !document.hidden && !document.documentElement.classList.contains("asleep")) powerShown.at = mono();
    const p = powerShown.note;
    return p ? `<div class="power-note ${esc(p.kind)}" role="status"><svg viewBox="0 0 24 24" aria-hidden="true">${POWER_ICON[p.kind] || POWER_ICON.power}</svg>
      <p><b>${esc(p.title)}.</b> ${esc(p.text)}</p></div>` : "";
  }
  // Leaving Home: the note has been told if it was on the TV for a few seconds (not drawn behind an app, or with the box
  // asleep): then the box keeps it as told, across starts. Otherwise it's there again the next time Home is.
  function powerGone(asleep) {
    const p = powerShown.note;
    if (!p) return;
    powerShown.note = null;
    if (asleep || !powerShown.at || mono() - powerShown.at < 3000) return;
    powerShown.done.push(p.kind);
    api("/box/api/power/seen", { kind: p.kind }).catch(() => {});
  }
  // Home's top: the time and day, a hello, what to do next (resume, Sofa, Live TV), and the weather.
  function masthead(watch) {
    const s = sofa || {}, first = s.items && s.items[0], d = new Date(), [hm, ap] = clockParts(d);
    const who = s.found && s.signedIn && s.user ? ", " + s.user : "";
    const sub = first ? `Pick up where you left off: <b>${esc(first.title)}</b>${first.sub ? " · " + esc(first.sub) : ""}`
      : s.found && s.signedIn ? "Pick something in Sofa, or open an app." : s.found ? "Open Sofa and sign in with your phone."
      : data.servers ? "Sofa, Live TV and your apps are all here." : "Open Sofa to pick where it plays from, or watch free Live TV straight away.";
    const noApps = !watch.some(a => a.kind !== "builtin");
    return `<section class="mast${first && first.backdrop ? " has-art" : ""}">
      ${first && first.backdrop ? `<img decoding="async" class="mast-art" src="${esc(artSrc(first.backdrop, 1280))}" alt="" onerror="this.remove()">` : `<div class="mast-logo">${icon("#mark")}</div>`}
      <div class="mast-main">
        <div class="mast-date" id="mDate">${esc(d.toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" }))}</div>
        <div class="mast-clock" id="mClock">${esc(hm)}${ap ? "<small>" + ap + "</small>" : ""}</div>
        <h2 class="mast-hi" id="mHi">${greeting(d.getHours())}<span>${esc(who)}</span></h2>
        <p class="mast-sub">${sub}</p>${powerLine()}
        ${first ? `<div class="bar"><i style="width:${first.pct}%"></i></div>` : ""}
        <div class="row-actions">${first ? `<button class="btn primary" data-sofa-hash="${esc(first.play || first.hash)}">${icon("#i-play")}Resume</button>
          <button class="btn" data-app="sofa">${icon("#i-sofa")}Open Sofa</button>` : `<button class="btn primary" data-app="sofa">${icon("#i-sofa")}Open Sofa</button>`}
          <button class="btn" data-app="live">${icon("#i-live")}Live TV</button>${noApps ? `<button class="btn" data-go="#/store">${icon("#i-store")}Get your apps</button>` : ""}</div>
      </div>
      <div class="wx" id="wx">${weatherCard()}</div></section>`;
  }

  // ---------------------------------------------------------------- the weather (the agent asks MET Norway)
  let weather = null, wxFound = [];
  const WX = [[/thunder/, "Thunder", "bolt"], [/sleet/, "Sleet", "sleet"], [/snow/, "Snow", "snow"], [/heavyrain/, "Heavy rain", "rain"],
              [/rainshowers/, "Showers", "rain"], [/lightrain/, "Light rain", "rain"], [/rain/, "Rain", "rain"], [/fog/, "Fog", "fog"],
              [/^cloudy/, "Cloudy", "cloud"], [/partlycloudy/, "Partly cloudy", "part"], [/fair/, "Mostly clear", "fair"], [/clearsky/, "Clear", "clear"]];
  const wxOf = sym => WX.find(w => w[0].test(sym || "")) || [null, "", "cloud"];
  function wxIcon(sym, cls) {                 // drawn here: a sun or moon, a cloud, and what falls from it
    const kind = wxOf(sym)[2], night = /_night|_polartwilight/.test(sym || "");
    const sky = (x, y, r) => night ? `<path class="m" d="M${x + r * .35} ${y - r}a${r} ${r} 0 1 0 ${r * .65} ${r * 1.75} ${r * .82} ${r * .82} 0 0 1-${r * .65}-${r * 1.75}z"/>`
      : `<g class="sun"><circle class="s" cx="${x}" cy="${y}" r="${r * .62}"/><path class="r" d="${[0, 45, 90, 135, 180, 225, 270, 315].map(a => {
          const c = Math.cos(a * Math.PI / 180), s = Math.sin(a * Math.PI / 180);
          return `M${(x + c * r * .9).toFixed(1)} ${(y + s * r * .9).toFixed(1)}L${(x + c * r * 1.22).toFixed(1)} ${(y + s * r * 1.22).toFixed(1)}`; }).join("")}"/></g>`;
    const cloud = (dy, c) => `<path class="${c || "c"}" transform="translate(0 ${dy})" d="M19 46h25a9 9 0 0 0 1-18 13 13 0 0 0-25-3 10.5 10.5 0 0 0-1 21z"/>`;
    const fall = { rain: `<path class="d" d="M24 51l-2 6M33 51l-2 6M42 51l-2 6"/>`, snow: `<g class="n"><circle cx="23" cy="54" r="2"/><circle cx="32" cy="57" r="2"/><circle cx="41" cy="54" r="2"/></g>`,
                   sleet: `<path class="d" d="M24 51l-2 6M40 51l-2 6"/><circle class="n" cx="32" cy="56" r="2"/>`, bolt: `<path class="b" d="M33 46l-7 10h6l-3 8 9-12h-6l3-6z"/>` };
    const art = kind === "clear" ? sky(32, 32, 14) : kind === "fair" ? sky(26, 26, 12) + cloud(6, "c2")
      : kind === "part" ? sky(24, 24, 11) + cloud(4) : kind === "fog" ? cloud(-6, "c2") + `<path class="f" d="M14 46h36M18 53h28M22 60h20"/>`
      : kind === "cloud" ? cloud(-8, "c2") + cloud(0) : cloud(-6) + (fall[kind] || "");
    return `<svg class="wxi${cls ? " " + cls : ""}" viewBox="0 0 64 64" aria-hidden="true">${art}</svg>`;
  }
  function weatherCard() {
    const w = weather;
    if (!w || w.off) return "";
    if (!w.ok) return `<div class="wx-card quiet"><p>${esc(w.message || "No weather just now.")}</p></div>`;
    const hour = t => new Date(t * 1000).toLocaleTimeString([], { hour: "numeric" }).replace(/\s?([AP])\.?\s?M\.?/i, (m, x) => x.toLowerCase() + "m");
    return `<div class="wx-card">
      <div class="wx-now">${wxIcon(w.symbol, "big")}<div><div class="wx-temp">${w.temp}°<small>${esc(w.units)}</small></div><div class="wx-text">${esc(wxOf(w.symbol)[1])}</div></div></div>
      <div class="wx-meta"><span class="wx-place">${esc(w.place)}</span><span>↑ ${w.high}°&nbsp;&nbsp;↓ ${w.low}°</span></div>
      ${w.hours && w.hours.length ? `<div class="wx-hours">${w.hours.map(h => `<div><small>${esc(hour(h.t))}</small>${wxIcon(h.symbol)}<b>${h.temp}°</b></div>`).join("")}</div>` : ""}</div>`;
  }
  async function loadWeather() {
    try { weather = await api("/box/api/weather"); } catch (e) { return; }
    const el = $("#wx");
    if (el) el.innerHTML = weatherCard();
    const sw = $("#sptWx");
    if (sw && weather && weather.ok) sw.innerHTML = wxIcon(weather.symbol) + "<b>" + weather.temp + "°</b>";
  }
  setInterval(() => { if (!document.hidden) loadWeather(); }, 15 * 60000);
  // ---------------------------------------------------------------- the mini player: music an app plays behind Home
  // (Edge Music, or any music app that tells the browser what it plays). The box reads it from the app and presses the
  // app's own buttons for it; the app keeps playing behind Home, the browser, Sofa and the games.
  const NP_SVG = {
    previoustrack: '<svg viewBox="0 0 24 24"><path d="M6 5h2v14H6zM20 5v14L9 12z" fill="currentColor"/></svg>',
    nexttrack: '<svg viewBox="0 0 24 24"><path d="M16 5h2v14h-2zM4 5v14l11-7z" fill="currentColor"/></svg>',
    pause: '<svg viewBox="0 0 24 24"><path d="M7 5h4v14H7zM13 5h4v14h-4z" fill="currentColor"/></svg>',
    play: '<svg viewBox="0 0 24 24"><path d="M7 4.5v15l12-7.5z" fill="currentColor"/></svg>'
  };
  const npSig = n => n && !n.front && (n.title || n.playing) ? [n.target, n.title, n.artist, !!n.playing, (n.can || []).join()].join("|") : "";
  function nowPlayer() {
    const n = data.now;
    if (!npSig(n)) return "";
    const can = n.can || [];
    return `<section class="np" id="np" style="--c:${esc(n.color || "")}" aria-label="Now playing">
      <span class="np-art">${n.art ? `<img decoding="async" src="${esc(n.art)}" alt="" referrerpolicy="no-referrer" onerror="this.remove()">` : ""}<i>${NP_SVG.play}</i></span>
      <span class="np-what"><small>${n.playing ? "Playing in" : "Paused in"} ${esc(n.name)}</small><b>${esc(n.title || n.name)}</b>${n.artist ? `<em>${esc(n.artist)}</em>` : ""}</span>
      <span class="np-keys">${can.includes("previoustrack") ? `<button class="btn np-k" data-music="previoustrack" aria-label="Previous track">${NP_SVG.previoustrack}</button>` : ""}
        <button class="btn primary np-k" data-music="toggle" aria-label="${n.playing ? "Pause" : "Play"}">${n.playing ? NP_SVG.pause : NP_SVG.play}</button>
        ${can.includes("nexttrack") ? `<button class="btn np-k" data-music="nexttrack" aria-label="Next track">${NP_SVG.nexttrack}</button>` : ""}
        <button class="btn" data-music="open">Open ${esc(n.name)}</button></span></section>`;
  }


  // ---------------------------------------------------------------- Spotlight: Home as a TV's own home screen
  // The picture behind Home is whatever the remote is on: the show you were watching, a game playing, an app's own
  // colour and icon. Its name and a line about it sit over the picture, rows of things below: the apps, Continue
  // watching, what's open, what's plugged in, the games. (Classic, the Home before it, is a choice in Settings.)
  // On a Pi 3 (the light look) the picture and its words change once the remote has rested, not on every press: a
  // press itself draws only the ring around the tile it reaches, as before, and the picture is drawn once you stop.
  const spot = { shelf: null, timer: 0, layer: 0, bgKey: "" };
  const isSpot = () => data.home_layout !== "classic";
  // the box's own web games, photographed playing themselves (deploy/sofa-box/home/art/games)
  const GAME_ART = new Set(["neon-dodge", "pair-up", "sky-hop", "gloamwell", "cinder-knight", "shadow-heist", "rune-tactics",
                            "micro-drifters", "neon-brawler", "void-drifter", "cosmic-cascade", "tidewing", "ironmaw", "wyrd", "halogen"]);
  const SPT_ABOUT = { browser: "The web on the TV. Search, or type an address.", store: "Streaming, music, kids, news, and EdgeVenture's own.",
                      games: "The box's own games, and the ones you add. Plug in a controller and press A.",
                      files: "USB drives, discs, and what you've downloaded.", settings: "Wi-Fi, picture and sound, remotes and controllers.",
                      live: "Free channels, Classic Cinema and the decades, on the clock.", sofa: "Your shows and films." };
  const backW = () => data.slow ? 960 : 1600;
  const sptRow = (id, title, inner, cls) => `<section class="spt-row" data-row="${id}"><h2 class="row-title">${title}</h2><div class="rail spt-track${cls ? " " + cls : ""}">${inner}</div></section>`;
  // An open app's name: an app on the box goes by its own (Sofa's tab is titled by its address until its page names
  // itself: 1.1.73 showed "sofa-2eebdd.lo…"); a site in the browser by its title, or its address's name.
  function runName(r, a) {
    if (a && a.id !== "browser" && data.apps.some(x => x.id === a.id)) return a.name;
    const t = String(r.title || "").trim(), url = String(r.url || "");
    if (t && !url.replace(/^\w+:\/\//, "").startsWith(t.replace(/\/$/, "")) && !/^\w+:\/\//.test(t)) return t;
    try { return new URL(url).hostname.replace(/^www\./, "") || t || r.app; } catch (e) { return t || r.app || "App"; }
  }
  // Menu on an app in Open now: back to it, or close it (the remote's way to the X a mouse has)
  function openNowMenu(target) {
    const r = (data.running || []).find(x => x.target === target);
    if (!r) return;
    const a = data.apps.find(x => x.id === r.app) || { id: r.app, name: r.title || r.app }, name = runName(r, a);
    sheet(`<h3>${esc(name)}</h3><button class="btn primary" data-sheet="front">Back to it</button>
      <button class="btn danger" data-sheet="quit">Close it</button><button class="btn" data-sheet="close">Cancel</button>`, async act => {
      closeSheet();
      if (act === "front") await api("/box/api/front", { target }).catch(() => open({ id: r.app || "browser" }));
      else if (act === "quit") { await api("/box/api/close", { target }).catch(() => {}); toast(name + " is closed."); await loadApps(); render(true); }
    });
  }
  function sptApp(a, extra) {
    const running = (data.running || []).some(r => r.app === a.id);
    return `<button class="tile app spt-app${a.kind === "builtin" ? " own" : ""}" style="--c:${esc(a.color || "")}" ${extra || `data-app="${esc(a.id)}"`}>
      ${running ? `<i class="dot" title="Open"></i>` : ""}<span class="ic${icCls(a)}">${appIcon(a)}</span><b>${esc(a.name)}</b></button>`;
  }
  const sptArt = (attrs, src, title, pct) => `<button class="tile spt-art" ${attrs}><span class="spt-pic">${src ? `<img decoding="async" loading="lazy" src="${esc(src)}" alt="" onerror="this.remove()">` : ""}${pct != null ? `<span class="bar"><i style="width:${pct}%"></i></span>` : ""}</span><b>${esc(title)}</b></button>`;
  function viewSpotlight() {
    const apps = data.apps.filter(a => !a.hidden), s = sofa || {}, items = s.items || [];
    const running = (data.running || []).filter(r => r.app !== "home");
    const rows = [sptRow("apps", "Apps", apps.map(a => sptApp(a)).join("") +
      `<button class="tile app spt-app" data-go="#/store"><span class="ic plus">${icon("#i-plus")}</span><b>Get more</b></button>`)];
    if (items.length) rows.push(sptRow("continue", `Continue watching <small>${esc(s.name || "Sofa")}</small>`,
      items.map(it => sptArt(`data-sofa-hash="${esc(it.play || it.hash)}" data-cw="${esc(it.id)}"`, artSrc(it.art, 480), it.title, it.pct)).join("")));
    if (running.length) rows.push(sptRow("open", "Open now <small>what's playing carries on; the rest close by themselves after a moment</small>", running.map(r => {
      const a = data.apps.find(x => x.id === r.app) || { id: r.app, name: r.title || r.app, color: "var(--a)" };
      return sptApp(Object.assign({}, a, { name: runName(r, a) }), `data-target="${esc(r.target)}"`).replace("</button>", `<span class="x" data-close="${esc(r.target)}" title="Close">${icon("#i-close")}</span></button>`);
    }).join("")));
    const plugged = inputsRow();
    if (plugged) rows.push(`<section class="spt-row" data-row="plugged">${plugged}</section>`);
    if (games && games.games.length) rows.push(sptRow("games", "Games", (games.native || []).filter(g => g.installed).map(g => `<button class="tile app spt-app" style="--c:${esc(g.color)}" data-play="${esc(g.id)}"><span class="ic emoji">${gameIc(g)}</span><b>${esc(g.name)}</b></button>`).join("")
      + gamesInOrder().map(g => GAME_ART.has(g.id) ? sptArt(`data-game="${esc(g.id)}"`, "/box/home/art/games/small/" + g.id + ".jpg", g.name)
        : `<button class="tile app spt-app" style="--c:${esc(g.color)}" data-game="${esc(g.id)}"><span class="ic emoji">${esc(g.emoji || g.name[0])}</span><b>${esc(g.name)}</b></button>`).join("")
      + `<button class="tile app spt-app" data-go="#/games"><span class="ic plus">${icon("#i-plus")}</span><b>More games</b></button>`));
    return `<div class="spt view-in"><div class="spt-detail">${powerLine()}<div class="spt-text" id="sptText">${sptText(spot.shelf)}</div></div>
      <div class="spt-rows" id="sptRows">${rows.join("")}</div></div>`;
  }
  // What the remote is on: the picture behind Home and the words over it
  function shelfOf(el) {
    if (el.closest(".gp")) return gameShelf(el);                 // (the Games page's own: see viewGames)
    const d = el.dataset, s = sofa || {}, items = s.items || [];
    const field = (key, a, kicker, title, meta, ok) => ({ key, c: (a && a.color) || "var(--a)", app: a, kicker, title, meta, ok });
    if (d.cw) {
      const it = items.find(x => x.id === d.cw);
      if (it) return { key: "cw:" + it.id, art: artSrc(it.backdrop || it.art, backW()), kicker: "Continue watching", title: it.title, meta: it.sub, pct: it.pct, ok: "Resume" };
    }
    if (d.game && games) {
      const g = games.games.find(x => x.id === d.game);
      const w = g && whereIs(g.id);
      if (g) return GAME_ART.has(g.id) ? { key: "game:" + g.id, art: "/box/home/art/games/" + g.id + ".jpg", kicker: g.kind || "Game", title: g.name, meta: g.about || "", chips: Shelf.facts(g), ok: w ? "Continue: " + w.line : "Play" }
        : field("game:" + g.id, { name: g.name, color: g.color, emoji: g.emoji || g.name[0] }, "Game", g.name, g.about || "", "Play");
    }
    if (d.play && games) {
      const g = (games.native || []).find(x => x.id === d.play);
      if (g) return field("native:" + g.id, { name: g.name, color: g.color, game: g }, "Game", g.name, g.about || "Plays full screen. Home ends it.", "Play");
    }
    if (d.drive || d.disc) return field("in:" + (d.drive || d.disc), { name: "", color: d.disc ? "#7C5CFF" : "#2BB673", input: d.disc ? "#i-disc" : "#i-usb" },
      "Plugged in", (el.querySelector("b") || {}).textContent || "", (el.querySelector("small") || {}).textContent || "", d.disc && d.disc !== "data" ? "Play" : "Open in Files");
    if (d.go === "#/store") return field("go:store", data.apps.find(a => a.id === "store"), "Store", "Get more apps", SPT_ABOUT.store, "Open the Store");
    if (d.go === "#/games") return field("go:games", data.apps.find(a => a.id === "games"), "Games", "More games", "Download more for the box: Sofa Craft, SuperTuxKart, and others.", "Open Games");
    const run = d.target ? (data.running || []).find(r => r.target === d.target) : null;
    const id = d.app || (run && run.app);
    if (!id) return null;
    const a = data.apps.find(x => x.id === id) || { id, name: run ? runName(run, null) : id };
    const now = data.now && !data.now.front && data.now.app === id ? data.now : null;
    if (id === "sofa") {
      const it = items[0];
      if (it) return { key: "app:sofa:" + it.id, art: artSrc(it.backdrop || it.art, backW()), kicker: s.name || "Sofa", title: it.title, meta: "Pick up where you left off: " + it.sub, pct: it.pct, ok: "Open Sofa" };
      return field("app:sofa", a, "Sofa", "Sofa", s.found && s.signedIn ? "Pick something to watch." : s.found ? "Open it, and sign in with your phone." : "Open it to pick where it plays from, or watch free Live TV.", "Open");
    }
    if (now) return { key: "app:" + id + ":" + now.title, art: now.art || null, c: a.color || "var(--a)", app: a, kicker: (now.playing ? "Playing in " : "Paused in ") + a.name,
                      title: now.title || a.name, meta: now.artist || "", ok: "Open " + a.name };
    return field("app:" + id, a, a.kind === "builtin" ? "On the box" : a.category === "ours" ? "From EdgeVenture" : "App", a.name,
      run ? "Open now. Home brings you back to where you were." : SPT_ABOUT[id] || "Opens full screen. Home brings you back here.", run ? "Back to it" : id === "live" ? "Watch" : "Open");
  }
  function sptText(sh) {
    if (!sh) return "";
    return `<div class="spt-kicker">${esc(sh.kicker)}</div><h1 class="spt-title">${esc(sh.title)}</h1>${sh.meta ? `<p class="spt-meta">${esc(sh.meta)}</p>` : ""}
      ${sh.chips && sh.chips.length ? `<p class="spt-chips">${sh.chips.map(c => `<span>${esc(c)}</span>`).join("")}</p>` : ""}
      ${sh.pct != null ? `<div class="spt-bar"><i style="width:${Math.max(2, sh.pct)}%"></i></div>` : ""}<p class="spt-ok"><kbd>OK</kbd>${esc(sh.ok)}</p>`;
  }
  function sptBig(a) {                             // an app's own icon, big, on its colour: the picture for an app
    if (!a) return "";
    if (a.input) return icon(a.input);
    if (a.game) return gameIc(a.game);
    if (a.emoji) return esc(a.emoji);
    if (isDrawn(a)) return drawnIcon(a.id, true);
    if (a.icon_url) return `<img decoding="async" src="${esc(iconSrc(a.icon_url))}" alt="">`;
    if (BUILTIN_ICON[a.id]) return icon(BUILTIN_ICON[a.id]);
    return letter((a.name || "?").replace(/^the\s+/i, "")[0].toUpperCase());
  }
  function sptBackdrop(sh) {
    const bg = $("#sptBg");
    if (!bg) return;
    const key = sh ? sh.key + "|" + (sh.art || "") : "";
    if (key === spot.bgKey) return;
    spot.bgKey = key;
    const layers = $$(".spt-layer", bg), next = layers[(spot.layer + 1) % 2], prev = layers[spot.layer % 2];
    const field = () => `<div class="spt-field" style="--c:${esc((sh && sh.c) || "var(--a)")}"><span class="spt-big${sh && sh.app ? icCls(sh.app) : ""}">${sptBig(sh && sh.app)}</span></div>`;
    next.innerHTML = !sh ? "" : sh.art ? `<img decoding="async" src="${esc(sh.art)}" alt="">` : field();
    const done = () => {
      if (spot.bgKey !== key) return;
      next.classList.add("on"); prev.classList.remove("on"); spot.layer++;
      setTimeout(() => { if (spot.bgKey === key) prev.innerHTML = ""; }, data.slow ? 0 : 600);   // (the picture behind goes: its memory too)
    };
    const img = $("img", next);
    if (img && !img.complete) { img.onload = done; img.onerror = () => { if (spot.bgKey === key) { next.innerHTML = field(); done(); } }; } else done();
  }
  function sptShelf(el, now) {
    if (!el || !el.closest(".spt, .top-extra")) return;
    const sh = el.closest(".top-extra") ? null : shelfOf(el);
    if (!sh) return;
    clearTimeout(spot.timer);
    const apply = () => {
      spot.shelf = sh;
      const t = $("#sptText");
      if (t && t.dataset.key !== sh.key + "|" + sh.meta) { t.innerHTML = sptText(sh); t.dataset.key = sh.key + "|" + sh.meta; }
      sptBackdrop(sh);
    };
    // (a Pi 3: 1.2 s after the last press. The picture is a full screen to draw, about 40 pieces; drawn while the remote
    // is still moving, the next press would wait for it. A Pi 4 or 5 draws it at once.)
    if (now) apply(); else spot.timer = setTimeout(apply, data.slow ? 1200 : 180);
  }
  function sptTop() {                                  // the top bar's right end: the weather, the time, the music
    const n = data.now, d = new Date(), [hm, ap] = clockParts(d), w = weather && weather.ok ? weather : null;
    const can = (n && n.can) || [];
    return `${w ? `<span class="spt-wx" id="sptWx">${wxIcon(w.symbol)}<b>${w.temp}°</b></span>` : `<span class="spt-wx" id="sptWx"></span>`}
      <span class="spt-clock" id="sptClock">${esc(hm)}${ap ? "<small>" + ap + "</small>" : ""}</span>
      ${npSig(n) ? `<span class="spt-np" id="np" style="--c:${esc(n.color || "")}">${n.art ? `<img decoding="async" src="${esc(n.art)}" alt="" referrerpolicy="no-referrer" onerror="this.remove()">` : ""}
        <span class="spt-np-t"><b>${esc(n.title || n.name)}</b><small>${n.playing ? esc(n.artist || "Playing in " + n.name) : "Paused in " + esc(n.name)}</small></span>
        ${can.includes("previoustrack") ? `<button class="np-k" data-music="previoustrack" aria-label="Previous track">${NP_SVG.previoustrack}</button>` : ""}
        <button class="np-k play" data-music="toggle" aria-label="${n.playing ? "Pause" : "Play"}">${n.playing ? NP_SVG.pause : NP_SVG.play}</button>
        ${can.includes("nexttrack") ? `<button class="np-k" data-music="nexttrack" aria-label="Next track">${NP_SVG.nexttrack}</button>` : ""}</span>` : ""}`;
  }

  function viewHome() {
    if (isSpot()) return viewSpotlight();
    const apps = data.apps.filter(a => !a.hidden);
    const watch = apps.filter(a => WATCH.has(a.category)).map(a => Object.assign({ about: ABOUT[a.id] }, a));
    const rest = apps.filter(a => !WATCH.has(a.category));
    const s = sofa || {};
    const running = (data.running || []).filter(r => r.app !== "home");
    return `<div class="home view-in">${masthead(watch)}${nowPlayer()}
      <h2 class="row-title">Watch</h2><div class="rail watch-row">${watch.map(a => appTile(a, true)).join("")}
        <button class="tile app wide add" data-go="#/store"><span class="ic">${icon("#i-plus")}</span><b>Add apps</b><small>Netflix, YouTube, Prime…</small></button></div>
      ${inputsRow()}
      ${s.items && s.items.length > 1 ? `<h2 class="row-title">Continue watching <small>${esc(s.name || "Sofa")}</small></h2><div class="rail">${s.items.slice(1).map(it => `<button class="tile poster" data-sofa-hash="${esc(it.play || it.hash)}">
          <img decoding="async" src="${esc(artSrc(it.art, 480))}" alt="" loading="lazy" onerror="this.style.visibility='hidden'"><span class="bar"><i style="width:${it.pct}%"></i></span>
          <span class="meta"><b>${esc(it.title)}</b><small>${esc(it.sub)}</small></span></button>`).join("")}</div>` : ""}
      ${running.length ? `<h2 class="row-title">Open now <small>what's playing carries on; the rest close by themselves after a moment</small></h2><div class="rail open-now">${running.map(r => {
          const a = data.apps.find(x => x.id === r.app) || { id: r.app, name: r.title || r.app, color: "var(--a)" };
          return `<button class="tile app" style="--c:${esc(a.color || "")}" data-target="${esc(r.target)}"><span class="ic${icCls(a)}">${appIcon(a)}</span>
            <b>${esc(runName(r, a))}</b><small>${esc(a.name || "")}</small><span class="x" data-close="${esc(r.target)}" title="Close">${icon("#i-close")}</span></button>`; }).join("")}</div>` : ""}
      <h2 class="row-title">Your apps <small>${rest.length}</small></h2><div class="rail">${rest.map(a => appTile(a)).join("")}
        <button class="tile app" data-go="#/store"><span class="ic plus">${icon("#i-plus")}</span><b>Get more</b></button></div>
      ${games && games.games.length ? `<h2 class="row-title">Games</h2><div class="rail">${(games.native || []).filter(g => g.installed).map(g => `<button class="tile app" style="--c:${esc(g.color)}" data-play="${esc(g.id)}"><span class="ic emoji">${gameIc(g)}</span><b>${esc(g.name)}</b></button>`).join("")}${gamesInOrder().map(g => `<button class="tile app" style="--c:${esc(g.color)}" data-game="${esc(g.id)}"><span class="ic emoji game-face">${GAME_ART.has(g.id) ? `<img decoding="async" loading="lazy" src="/box/home/art/games/icon/${esc(g.id)}.jpg" alt="" onerror="this.replaceWith('${esc(g.emoji || g.name[0])}')">` : esc(g.emoji || g.name[0])}</span><b>${esc(g.name)}</b></button>`).join("")}
        <button class="tile app" data-go="#/games"><span class="ic plus">${icon("#i-plus")}</span><b>More games</b></button></div>` : ""}
    </div>`;
  }

  function viewStore() {
    if (!storeData) { api("/box/api/store").then(st => { storeData = st; render(true); setTimeout(refreshStoreIcons, 6000); }).catch(e => toast(e.message)); return `<h1 class="page">App Store</h1><p class="lede">Loading…</p>`; }
    const tile = e => `<button class="tile app${e.installed ? " have" : ""}" style="--c:${esc(e.color)}" data-store="${esc(e.id)}">
        ${e.installed ? `<i class="badge">On Home</i>` : e.drm ? `<i class="badge warn" title="Uses DRM">DRM</i>` : ""}<span class="ic${icCls(e)}">${appIcon(e)}</span><b>${esc(e.name)}</b></button>`;
    return `<div class="view-in"><h1 class="page">App Store</h1>
      <p class="lede">Apps open full screen, with no browser around them. Press OK to put one on Home.</p>
      <div class="store-detail" id="storeDetail"></div>
      ${storeData.sections.map(sec => `<h2 class="row-title">${esc(sec.name)}${sec.about ? ` <small>${esc(sec.about)}</small>` : ""}</h2><div class="rail">${sec.apps.map(tile).join("")}</div>`).join("")}
      <h2 class="row-title">Any website</h2>
      <div class="add-site"><input class="field" id="siteUrl" aria-label="A site's address" placeholder="Type an address: radio.example.com" spellcheck="false">
        <button class="btn primary" data-add-site="1">Add to Home</button></div></div>`;
  }
  async function refreshStoreIcons() {        // the store's icons arrive one by one: show the new ones
    if (!location.hash.startsWith("#/store")) return;
    try {
      const st = await api("/box/api/store");
      const had = storeData ? storeData.sections.flatMap(x => x.apps).filter(e => e.icon_url).length : 0;
      if (st.sections.flatMap(x => x.apps).filter(e => e.icon_url).length > had) { storeData = st; render(true); setTimeout(refreshStoreIcons, 6000); }
    } catch (e) {}
  }
  // The app the remote is on, above the rows: drawn in place (its words, its icon, its buttons), in a box of one size.
  // (It was made anew on every press, and a line about DRM made it taller for some apps and not others: every row
  // under it moved, and the whole page was drawn again. On a Pi 3, 38 of 55 presses in the store took over 0.1 s.)
  function storeDetail(id) {
    const box = $("#storeDetail"); if (!box || !storeData) return;
    const e = storeData.sections.flatMap(s => s.apps).find(x => x.id === id); if (!e) return;
    const acts = e.installed ? `<button class="btn primary" data-app="${esc(e.id)}">Open</button> <button class="btn" data-remove="${esc(e.id)}">Remove</button>`
      : `<button class="btn primary" data-install="${esc(e.id)}">Add to Home</button>`;
    if (box.dataset.id === id && box.dataset.acts === acts) return;          // (the same app: nothing to draw)
    if (!box.firstElementChild) box.innerHTML = `<span class="ic"></span><div class="sd-text"><h3></h3><p><span class="sd-about"></span> <span class="warn"></span></p>
      <p class="addr"></p></div><div class="sd-acts"></div>`;
    box.dataset.id = id;
    box.style.setProperty("--c", e.color);
    const ic = $(".ic", box), cls = "ic" + icCls(e), pic = appIcon(e);
    if (ic.className !== cls) ic.className = cls;
    if (ic.dataset.pic !== pic) { ic.dataset.pic = pic; ic.innerHTML = pic; }
    put($("h3", box), e.name);
    put($(".sd-about", box), e.about || "");
    put($(".warn", box), e.drm ? "Uses DRM: on a Pi 3 the picture may be smaller, and some services may not play." : "");
    put($(".addr", box), e.url.replace(/^https?:\/\//, ""));
    if (box.dataset.acts !== acts) { box.dataset.acts = acts; $(".sd-acts", box).innerHTML = acts; }
  }

  // ---- Sofa: where it plays from
  const KIND = { sofa: "Sofa", jellyfin: "Jellyfin", emby: "Emby", plex: "Plex" };
  async function loadServers(scan) {
    try { servers = await api(scan ? "/box/api/sofa/scan" : "/box/api/sofa", scan ? {} : undefined); } catch (e) { servers = { error: e.message }; }
    if (location.hash.startsWith("#/sofa") || location.hash.startsWith("#/settings")) render(true);
  }
  // A Sofa at home, told apart from another: its computer (the name it goes by at home, and what kind it is), what
  // it holds, and its address in small type. (Two found Sofas used to show as "Sofa" and an address each.)
  const plural = (n, one, many) => n + " " + (n === 1 ? one : many);
  function serverWho(x) {
    const lib = x.library || {}, holds = [lib.movies != null ? plural(lib.movies, "film", "films") : "", lib.shows != null ? plural(lib.shows, "show", "shows") : ""].filter(Boolean).join(" · ");
    const title = x.host ? (x.name && x.name !== "Sofa" ? x.name + " · " + x.host : x.host) : x.name;
    const kind = x.machine && !(x.host || "").toLowerCase().includes(x.machine.toLowerCase()) ? x.machine : "";
    return { title, about: [kind, holds].filter(Boolean).join(" · "), where: (x.url || "").replace(/^https?:\/\//, "") };
  }
  const serverBtn = (x, extra) => {
    const w = x.kind === "sofa" && x.where === "home" ? serverWho(x) : null;
    const pills = (servers && servers.default === x.id && !servers.ask ? `<i class="pill">Opens</i>` : "")
      + (servers && servers.last === x.id && !(servers.default === x.id && !servers.ask) ? `<i class="pill last">Last opened</i>` : "");
    return `<button class="srv" data-server="${esc(x.id)}"${extra || ""}><span class="srv-ic k-${esc(x.kind)}">${x.where === "box" ? icon("#i-box") : x.kind === "sofa" ? icon("#i-sofa") : esc(KIND[x.kind][0])}</span>
    <span><b>${esc(w ? w.title : x.name)}</b><small>${esc(w ? (w.about || "Sofa") : x.about || (KIND[x.kind] + " · " + (x.url || "").replace(/^https?:\/\//, "")))}</small>${w && w.where ? `<small class="addr">${esc(w.where)}</small>` : ""}</span>${pills}</button>`;
  };
  let sofaLookAgain = 0;
  function viewSofa() {
    if (servers && !servers.error && mono() > sofaLookAgain) {     // (computers' names come in a few seconds later)
      sofaLookAgain = mono() + 60000; setTimeout(() => { if (location.hash.startsWith("#/sofa")) loadServers(); }, 5000);
    }
    if (!servers) { loadServers(true); return `<div class="chooser view-in"><h1 class="page">Where's your Sofa?</h1><p class="lede">Looking around your home…</p></div>`; }
    if (servers.error) return `<h1 class="page">Sofa</h1><p class="lede">${esc(servers.error)}</p>`;
    const added = servers.servers || [];
    const home = added.filter(x => x.kind === "sofa" && x.where === "home"), net = added.filter(x => x.kind === "sofa" && x.where === "internet");
    const other = added.filter(x => x.kind !== "sofa");
    const card = (cls, ic, title, about, body) => `<section class="choose-card ${cls}"><div class="cc-head"><span class="cc-ic">${icon(ic)}</span><div><h3>${title}</h3><p>${about}</p></div></div><div class="cc-body">${body}</div></section>`;
    const foundBtn = x => { const w = x.kind === "sofa" ? serverWho(x) : null;
      return `<button class="srv found" data-add-found="${esc(x.url)}" data-kind="${esc(x.kind)}"><span class="srv-ic k-${esc(x.kind)}">${x.kind === "sofa" ? icon("#i-sofa") : esc(KIND[x.kind][0])}</span>
      <span><b>${esc(w ? w.title : x.name)}</b><small>${esc(w ? (w.about || "Found at home") : "Found")}</small><small class="addr">${esc(x.url.replace(/^https?:\/\//, ""))}</small></span><i class="pill new">New</i></button>`; };
    return `<div class="chooser view-in"><h1 class="page">Where's your Sofa?</h1>
      <p class="lede">Pick where Sofa plays from. Add as many as you like and switch any time: Sofa remembers you on each one.</p>
      <div class="choose-grid">
        ${card("c-home", "#i-house", "Sofa at home", "A Sofa computer on this network.",
          home.map(x => serverBtn(x)).join("") + (servers.found || []).map(foundBtn).join("") +
          (home.length || (servers.found || []).length ? "" : `<p class="none">None found yet. Is the Sofa computer on?</p>`) +
          `<button class="mini" data-type-server="home">Type its address</button>`)}
        ${card("c-net", "#i-globe", "Sofa on the internet", "A share link someone sent you, or your own Sofa from outside.",
          net.map(x => serverBtn(x)).join("") + (servers.featured || []).map(x => serverBtn(Object.assign({}, x, { about: x.about || "Free to watch" }), ` data-featured="${esc(x.url)}"`)).join("") +
          `<button class="mini" data-type-server="internet">Paste a link</button>`)}
        ${servers.local ? card("c-box", "#i-box", "This box", "No server? Sofa runs right here.",
          serverBtn({ id: "box", kind: "sofa", where: "box", name: "Sofa on this box", about: "Free Live TV, and videos on this box and USB drives." })) : ""}
        ${card("c-other", "#i-server", "Other servers", "Jellyfin, Emby or Plex, if that's what you use.",
          other.map(x => serverBtn(x)).join("") + (servers.others || []).map(foundBtn).join("") +
          `<button class="mini" data-type-server="other">Type its address</button><button class="mini" data-scan="1">Look again</button>`)}
      </div>
      <div class="ask-row"><span>When Sofa opens</span><div class="choices"><button class="choice" data-ask="1" aria-pressed="${!!servers.ask}">Ask me each time</button>
        <button class="choice" data-ask="0" aria-pressed="${!servers.ask}">Go straight to ${servers.default ? "the one it opens with" : "the one I pick"}</button></div></div></div>`;
  }
  async function pickServer(id) {
    const x = (servers.servers || []).find(s => s.id === id) || { id, name: "Sofa on this box" };
    sheet(`<h3>Open Sofa from ${esc(x.name)}</h3><p class="sheet-note">Every time, or should the box ask each time you open Sofa?</p>
      <button class="btn primary" data-sheet="always">Every time</button><button class="btn" data-sheet="ask">Ask me each time</button>
      <p class="sheet-note small">You can change this in Settings → Sofa.</p>`, async a => {
      closeSheet();
      try {
        await api("/box/api/sofa/choose", { id, remember: a === "always" });
        servers = null; await loadApps();
        const then = decodeURIComponent((location.hash.split("?then=")[1] || ""));
        if (location.hash.startsWith("#/sofa")) location.hash = "#/";
        await openSofa({ id, hash: then });
      } catch (e) { toast(e.message); }
    });
  }
  async function addServer(body) {
    toast("Checking…");
    const r = await api("/box/api/sofa/add", body);
    servers = null; await loadServers();
    return r.server;
  }

  // ---------------------------------------------------------------- asleep: the screensaver (the phone's power button)
  // The time and the weather, over the art of what you've been watching, crossfading; the card drifts to a new spot
  // every minute so nothing burns into the TV. Any key, the mouse, or a touch on the phone wakes the box.
  let sleepTimer = 0;
  function viewSleep() {
    document.documentElement.classList.add("asleep");
    const arts = [...new Set(((sofa || {}).items || []).map(i => i.backdrop).filter(Boolean))].slice(0, 8);
    const d = new Date(), [hm, ap] = clockParts(d), w = weather && weather.ok ? weather : null;
    clearInterval(sleepTimer);
    let n = 0;
    sleepTimer = setInterval(() => {
      if (!location.hash.startsWith("#/sleep")) return clearInterval(sleepTimer);
      n++;
      const imgs = Array.from(document.querySelectorAll(".sleep-art"));
      if (imgs.length > 1 && n % 3 === 0) {
        const on = imgs.findIndex(i => i.classList.contains("on"));
        imgs.forEach((im, i) => im.classList.toggle("on", i === (on + 1) % imgs.length));
      }
      const card = $(".sleep-card");
      if (card && n % 6 === 0) { card.style.left = (5 + Math.random() * 52) + "vw"; card.style.bottom = (8 + Math.random() * 46) + "vh"; }
    }, 10000);
    return `<div class="sleep">${arts.map((a, i) => `<img decoding="async" class="sleep-art${i ? "" : " on"}" src="${esc(artSrc(a, 1280))}" alt="" onerror="this.remove()">`).join("")}
      <div class="sleep-card"><div class="sleep-clock" id="sClock">${esc(hm)}${ap ? "<small>" + ap + "</small>" : ""}</div>
        <div class="sleep-date">${esc(d.toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" }))}</div>
        ${w ? `<div class="sleep-wx">${wxIcon(w.symbol)}<b>${w.temp}°</b><span>${esc(w.place)}</span></div>` : ""}
        <div class="sleep-mark">${icon("#mark")}<b>Sofa</b><span>Box</span></div></div>
      <p class="sleep-hint">Press any key, or touch your phone, to wake it</p></div>`;
  }
  function wakeUp(e) {
    if (!location.hash.startsWith("#/sleep")) return;
    if (e) { e.preventDefault(); e.stopPropagation(); }
    api("/box/api/sleep", { wake: true }).catch(() => {});
    location.hash = "#/";
  }
  for (const ev of ["keydown", "mousedown", "wheel", "touchstart"]) window.addEventListener(ev, wakeUp, { capture: true, passive: false });

  // ---------------------------------------------------------------- Games: the small ones in the page, and games
  // that run on the box itself (installed from the list when asked, played offline with a controller)
  const PAD_NAMES = { xbox: "Xbox controller", playstation: "PlayStation controller", nintendo: "Nintendo controller", "8bitdo": "8BitDo controller", phone: "Phone", generic: "Controller" };
  const PAD_HOME = { xbox: "the Xbox button", playstation: "the PS button", phone: "the phone's Home" };
  // a game's own picture (games/icons/), or its emoji
  function gameIc(g) { return g.icon ? `<img decoding="async" class="game-ic" src="/box/games/${esc(g.icon)}" alt="">` : esc(g.emoji || g.name[0]); }
  // The Games page is a store, in Spotlight's way: behind it, the game the remote is on (its picture, taken from the
  // game playing: tools/game-art.mjs; for a game from Debian its icon on its colour) with its name, a line about it,
  // its kind, 2D or 3D, who plays and with what, and where it was left; rows below. Continue (what was played last on
  // this box, each with where it stands), then the box's own by kind, Play together, from Debian, more to get,
  // controllers, and the page's look. A row's pictures are small copies (art/games/small: 640 × 360, a tile's size on
  // the TV), each loaded when it comes near the screen; the big one is only the one behind. On a Pi 3 the picture
  // behind changes once the remote rests, as on Home, and stands still; elsewhere it drifts a little.
  const RECENT = "sofa:games:recent";
  function recentGames() { try { const r = JSON.parse(localStorage.getItem(RECENT) || "[]"); return Array.isArray(r) ? r : []; } catch (e) { return []; } }
  function notePlayed(id) {
    try { const r = recentGames().filter(x => x && x.id !== id); r.unshift({ id }); localStorage.setItem(RECENT, JSON.stringify(r.slice(0, 8))); } catch (e) { /* not kept */ }   // (newest first: the order is all it needs)
  }
  const whoPlays = n => n >= 4 ? "1 to 4 players" : n >= 2 ? "1 or 2 players" : "1 player";
  // The box's own games are shelved by kind, and a card says what the game is: its kind, 2D or 3D, who plays and with
  // what, and where you left it (the game's own save, read by the games' shelf.js: the same file Sofa's list in a
  // browser uses). A save is read for the game the remote rests on and for Continue's few, never for the whole list.
  const Shelf = window.SofaShelf || { KINDS: [], rows: () => [], facts: g => [whoPlays(g.players || 1)], where: () => null };
  const GP_ROWS = Object.assign({ continue: "Continue", featured: "Featured", together: "Play together", debian: "From Debian, on the box",
                                  get: "Get it, free", pads: "Controllers", remove: "Remove a game", look: "This page's look" },
                                Object.fromEntries(Shelf.KINDS));
  const stands = {};                                  // where each game was left, read once a page (viewGames clears it)
  function whereIs(id) {
    if (!(id in stands)) { try { stands[id] = Shelf.where(id, k => localStorage.getItem(k)); } catch (e) { stands[id] = null; } }
    return stands[id];
  }
  // Three looks, one markup (home.css, .gp[data-look]): Marquee (wide pictures), Shelf (covers), Index (a list). The
  // last row of the page changes it; it's kept on the box.
  const GP_LOOKS = [["marquee", "Marquee", "Wide pictures, a line under each."], ["shelf", "Shelf", "Covers, side by side: more games to a row."],
                    ["index", "Index", "A list: small pictures, the facts beside them."]], GP_LOOK = "marquee", LOOK_KEY = "sofa:games:look";
  function gpLook() { let v = ""; try { v = localStorage.getItem(LOOK_KEY) || ""; } catch (e) { /* the default */ } return GP_LOOKS.some(l => l[0] === v) ? v : GP_LOOK; }
  const gpFacts = g => [g.kind, g.dim, whoPlays(g.players || 1)].filter(Boolean).join(" · ");
  // Home's row of games: the ones played last, then the featured one, then the newest
  function gamesInOrder() {
    const all = games.games, seen = new Set(), out = [];
    const add = g => { if (g && !seen.has(g.id)) { seen.add(g.id); out.push(g); } };
    recentGames().forEach(r => add(r && all.find(g => g.id === r.id)));
    add(all.find(g => g.id === games.featured));
    all.slice().sort((x, y) => String(y.added || "").localeCompare(String(x.added || ""))).forEach(add);
    return out;
  }
  function gpPoster(g) {                             // a game with no photograph: its icon on its colour, its name
    const w = Math.max(...g.name.split(" ").map(x => x.length)), size = w > 10 ? " xlong" : w > 7 || g.name.length > 14 ? " long" : "";   // (a long word can't wrap)
    return `<span class="gp-poster${size}" style="--c:${esc(g.color || "")}"><span class="gp-poster-ic">${gameIc(g)}</span><span class="gp-poster-name">${esc(g.name)}</span></span>`;
  }
  function gpTile(g, attrs, line, off) {
    const pic = GAME_ART.has(g.id) ? `<img decoding="async" loading="lazy" src="/box/home/art/games/small/${esc(g.id)}.jpg" alt="" onerror="this.remove()">` : gpPoster(g);
    return `<button class="tile spt-art gp-tile${off ? " off" : ""}" style="--gc:${esc(g.color || "")}" ${attrs}${off ? " disabled" : ""}><span class="spt-pic">${pic}${g.playing ? `<i class="gp-on">Playing now</i>` : ""}${g.dim ? `<i class="gp-dim">${esc(g.dim)}</i>` : ""}</span>
      <b>${esc(g.name)}</b><small>${esc(line)}</small></button>`;
  }
  function viewGames() {
    if (!games) return `<div class="spt gp view-in"><div class="spt-detail"><div class="spt-text" id="sptText"><div class="spt-kicker">Games</div>
      <h1 class="spt-title">Games</h1><p class="spt-meta">Getting the list…</p></div></div><div class="spt-rows" id="sptRows"></div></div>`;
    setupLive();
    const job = games.job && games.job.state === "working" ? games.job : null;
    const native = games.native || [], have = native.filter(g => g.installed), more = native.filter(g => !g.installed);
    const all = have.concat(games.games), act = g => native.includes(g) ? `data-play="${esc(g.id)}"` : `data-game="${esc(g.id)}"`;
    for (const k in stands) delete stands[k];
    const tile = g => gpTile(g, act(g), gpFacts(g));
    const left = g => gpTile(g, act(g), (whereIs(g.id) || {}).line || gpFacts(g));     // Continue: where it was left
    const row = (id, inner, small) => inner ? sptRow(id, GP_ROWS[id] + (small ? ` <small>${small}</small>` : ""), inner) : "";
    const recent = recentGames().map(r => r && all.find(g => g.id === r.id)).filter(Boolean).slice(0, 6);
    // nothing played yet: the featured game first, then the newest (a row of one would leave Right nowhere to go)
    const first = recent.length ? "" : row("featured", gamesInOrder().slice(0, 5).map(tile).join(""), "and the newest");
    const look = gpLook(), pads = games.pads || [];
    const getLine = g => job && job.id === g.id ? (job.action === "install" ? "Getting it: a few minutes" : "Removing it…")
      : !g.fits ? `Needs a Raspberry Pi ${g.pi} or 5` : `Free · about ${g.mb >= 1000 ? (g.mb / 1000).toFixed(1) + " GB" : g.mb + " MB"}`;
    const rows = [
      row("continue", recent.map(left).join("")), first]
      .concat(Shelf.rows(games.games).map(r => row(r.id, r.games.map(tile).join("")))).concat([
      row("together", all.filter(g => (g.players || 1) >= 2).map(tile).join(""), "on one screen, a controller each"),
      row("debian", have.map(tile).join("")),
      row("get", more.map(g => gpTile(g, `data-game-get="${esc(g.id)}"`, getLine(g), !g.fits)).join(""), "each one's licence is in Settings → This box → Credits"),
      sptRow("pads", GP_ROWS.pads + (pads.length ? ` <small>${pads.map(p => esc(PAD_NAMES[p.kind] || "Controller")).join(" · ")}: ready</small>` : " <small>none yet</small>"),
        `<button class="tile app spt-app gp-pad" data-bt-look="1"><span class="ic plus">${icon("#i-games")}</span><b>${pads.length ? "Another one" : "Connect one"}</b></button>
        <div id="btList" class="bt-list gp-bt">${btList()}</div>`),
      row("remove", have.map(g => `<button class="tile app spt-app gp-remove" data-game-remove="${esc(g.id)}"><span class="ic" style="--c:${esc(g.color)}">${gameIc(g)}</span><b>${esc(g.name)}</b></button>`).join(""),
        games.free_mb != null ? `${(games.free_mb / 1024).toFixed(1)} GB free on the box` : ""),
      sptRow("look", GP_ROWS.look, GP_LOOKS.map(([v, name]) => `<button class="tile app spt-app gp-look" data-gp-look="${v}" aria-pressed="${v === look}"><span class="ic"><i class="gp-look-ic ${v}"></i></span><b>${name}</b></button>`).join(""))
    ]);
    return `<div class="spt gp view-in" data-look="${look}"><div class="spt-detail"><div class="spt-text" id="sptText">${sptText(spot.shelf)}</div></div>
      <div class="spt-rows" id="sptRows">${rows.join("")}</div></div>`;
  }
  // what the remote is on, on the Games page: the picture behind and the words over it
  function gameShelf(el) {
    const d = el.dataset, rowId = (el.closest(".spt-row") || { dataset: {} }).dataset.row, kicker = GP_ROWS[rowId] || "Games";
    const native = (games && games.native) || [], pads = (games && games.pads) || [];
    const sh = (key, g, more) => Object.assign({ key, c: (g && g.color) || "var(--a)", kicker, title: g ? g.name : "", meta: (g && g.about) || "" }, more);
    if (d.game && games) {
      const g = games.games.find(x => x.id === d.game); if (!g) return null;
      const w = whereIs(g.id);
      return sh("gp:" + g.id, g, { art: GAME_ART.has(g.id) ? "/box/home/art/games/" + g.id + ".jpg" : null, app: { name: g.name, color: g.color, emoji: g.emoji || g.name[0] },
        kicker: rowId === "continue" ? "Pick up where you left it" : kicker, chips: Shelf.facts(g), pct: w && w.pct != null ? w.pct : null,
        ok: w ? "Continue: " + w.line : "Play" });
    }
    const n = native.find(x => x.id === (d.play || d.gameGet || d.gameRemove));
    if (n && d.play) return sh("gp:" + n.id, n, { app: { name: n.name, color: n.color, game: n },
      chips: [whoPlays(n.players || 1), n.mouse ? "The stick is its mouse" : "Controller", n.playing ? "Playing now" : "On the box"], ok: n.playing ? "Back to it" : "Play" });
    if (n && d.gameGet) return sh("gp-get:" + n.id, n, { app: { name: n.name, color: n.color, game: n }, meta: n.about + (n.note ? " " + n.note : ""),
      chips: [whoPlays(n.players || 1), n.fits ? `Free · about ${n.mb >= 1000 ? (n.mb / 1000).toFixed(1) + " GB" : n.mb + " MB"}` : `Needs a Raspberry Pi ${n.pi} or 5`],
      ok: n.fits ? "Get it: a few minutes, then it plays offline" : "Not on this box" });
    if (n && d.gameRemove) return sh("gp-rm:" + n.id, n, { app: { name: n.name, color: n.color, game: n }, title: "Remove " + n.name,
      meta: `Frees about ${n.mb} MB. You can get it again any time, from the row above.`, ok: "Remove (press twice)" });
    if (d.gpLook) { const l = GP_LOOKS.find(x => x[0] === d.gpLook) || GP_LOOKS[0];
      return sh("gp-look:" + l[0], null, { app: { name: "", color: "var(--a)", input: "#i-games" }, title: l[1], meta: l[2], ok: l[0] === gpLook() ? "This is the look now" : "Use this look" }); }
    if (d.btLook) return sh("gp-pads", null, { app: { name: "", color: "var(--a)", input: "#i-games" }, title: pads.length ? "Another controller" : "Connect a controller",
      meta: pads.length ? `Ready: every game here works with it. To come back from a game, hold ${PAD_HOME[pads[0].kind] || "Home"} for a second. Another one: put it in pairing mode, then OK.`
        : "Put it in pairing mode, then OK here: the box finds it and knows which kind it is. A cable works as soon as it's in.",
      chips: ["Xbox: hold the pair button on top", "PlayStation: Create and the PS button", "8BitDo: the pair button", "A phone: its remote, then Controller"],
      ok: "Look for controllers" });
    if (d.bt) return sh("gp-bt:" + d.bt, null, { app: { name: "", color: "var(--a)", input: "#i-games" }, title: (el.querySelector("b") || {}).textContent || "Controller",
      meta: (el.querySelector("small") || {}).textContent || "", ok: "Pair" });
    return null;
  }
  async function loadGames() {
    const g = await api("/box/api/games").catch(() => null);
    if (!g) return false;
    // (the room left moves by a few MB all the time, whatever the box is writing: the page isn't drawn again for that)
    if (games && games.free_mb != null && g.free_mb != null && Math.abs(g.free_mb - games.free_mb) < 200) g.free_mb = games.free_mb;
    const changed = JSON.stringify(g) !== JSON.stringify(games);
    games = g;
    return changed;
  }
  // A native game has the TV (the box's helper says so, and again when it's over): Home stops asking the box around
  // meanwhile, so the game has the box to itself. (The helper used to freeze this page instead: the browser then had
  // it down as hidden for good, and the TV was white after every game.) Any key ends the rest too, and so does a look
  // every half minute at whether a game is still open, in case the helper's word never came.
  let resting = false, restLooks = 0;
  window.sofaBoxRest = on => { resting = !!on; restLooks = 0; };
  document.addEventListener("keydown", () => { resting = false; }, true);
  setInterval(async () => {
    if (!resting || ++restLooks % 6) return;
    const g = await api("/box/api/games").catch(() => null);
    if (g && !g.playing) resting = false;
  }, 5000);
  setInterval(async () => {                    // Games: a game on its way, controllers coming and going
    if (resting || document.hidden || $(".sheet-back") || location.hash !== "#/games") return;
    if (await loadGames()) render(true);
  }, 3000);

  // The Browser's start, as a TV's browser has it: search or an address, the sites from lately and the most visited
  // (the box remembers the browser's own; Clear forgets them), picks, the sites on Home, each with its own icon in the
  // style picked. On a site, Menu opens the Sofa bar: Home, Back, Reload, smaller and bigger, the address, Add to Home.
  let browserStart = null, browserAt = 0;
  function loadBrowserStart() {
    browserAt = mono();
    api("/box/api/browser").then(b => { browserStart = b; if (location.hash.startsWith("#/browser")) render(true); }).catch(() => {});
  }
  const SITE_COLOURS = ["#FF2E88", "#2BB673", "#4C8DFF", "#9D4EDD", "#FF8A3D", "#00A7B5", "#E5484D"];
  const siteColour = host => SITE_COLOURS[[...String(host)].reduce((n, c) => (n * 31 + c.charCodeAt(0)) >>> 0, 7) % SITE_COLOURS.length];
  function siteTile(s) {
    const a = { id: s.id, name: s.title, icon_url: s.icon_url, color: s.color || siteColour(s.host) };
    return `<button class="tile app site" style="--c:${esc(a.color)}" data-url="${esc(s.url)}"><span class="ic${icCls(a)}">${appIcon(a)}</span><b>${esc(s.title)}</b><small>${esc(s.host)}</small></button>`;
  }
  function viewBrowser() {
    if (!browserStart || mono() - browserAt > 20000) loadBrowserStart();
    const b = browserStart || { recent: [], top: [], picks: [], shield: !$("#shield").hidden };
    const web = data.apps.filter(a => a.kind === "web" && !a.hidden).slice(0, 12);
    const row = (title, sites, small) => sites.length ? `<h2 class="row-title">${title}${small ? ` <small>${small}</small>` : ""}</h2><div class="rail">${sites.map(siteTile).join("")}</div>` : "";
    const recentHosts = new Set(b.recent.map(x => x.host));
    return `<div class="browser-start view-in">
      <div class="bs-top"><h1 class="page">Browser</h1><span class="bs-shield${b.shield ? "" : " off"}">${icon("#i-shield")}<b>Sofa Shield ${b.shield ? "on" : "off"}</b></span></div>
      <div class="bs-search"><svg class="bs-glass" viewBox="0 0 24 24" aria-hidden="true"><path d="M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM20 20l-4.8-4.8"/></svg>
        <input class="field big" id="address" aria-label="Search, or type an address" placeholder="Search, or type an address" spellcheck="false" autocomplete="off"></div>
      <div class="bs-rows">${row("Recent", b.recent)}${row("Most visited", b.top.filter(x => !recentHosts.has(x.host)))}
        ${row(b.recent.length ? "More to try" : "Start here", b.picks)}
        ${web.length ? `<h2 class="row-title">On Home <small>sites you added</small></h2><div class="rail">${web.map(a => appTile(a)).join("")}</div>` : ""}</div>
      <div class="hint-card">On any site, press <b>Menu</b> for the Sofa bar: <b>Home</b>, <b>Back</b>, <b>Reload</b>, <b>smaller</b> and <b>bigger</b>,
        the address, and <b>Add to Home</b> to make the site an app. Sofa Shield keeps known ad and tracker sites out.
        ${b.recent.length ? `<button class="mini" data-browser-forget="1">Clear recent sites</button>` : ""}</div></div>`;
  }
  function go(text) {
    text = (text || "").trim(); if (!text) return;
    const url = /^[a-z]+:\/\//i.test(text) ? text
      : /^(localhost|\d{1,3}(\.\d{1,3}){3})(:\d+)?(\/|$)/i.test(text) ? "http://" + text           // a computer at home
      : /^[^\s]+\.[a-z]{2,}(:\d+)?(\/|$)/i.test(text) ? "https://" + text : "https://duckduckgo.com/?q=" + encodeURIComponent(text);
    open({ url });
  }

  // ---- files
  let filesAt = { root: "downloads", path: "" }, filesData = null, roots = null;
  async function loadFiles() {
    try {
      if (!roots) roots = (await api("/box/api/files")).roots;
      filesData = await api("/box/api/files/list?root=" + encodeURIComponent(filesAt.root) + "&path=" + encodeURIComponent(filesAt.path));
    } catch (e) { filesData = { error: e.message }; }
    if (location.hash.startsWith("#/files")) render(true);
  }
  const size = n => n == null ? "" : n > 1e9 ? (n / 1e9).toFixed(1) + " GB" : n > 1e6 ? Math.round(n / 1e6) + " MB" : Math.max(1, Math.round(n / 1e3)) + " KB";
  const KIND_ICON = { folder: "#i-folder", video: "#i-video", audio: "#i-audio", image: "#i-image", file: "#i-file", archive: "#i-file" };
  function viewFiles() {
    if (!filesData) { loadFiles(); return `<h1 class="page">Files</h1><p class="lede">Loading…</p>`; }
    const parts = filesAt.path ? filesAt.path.split("/") : [];
    return `<div class="view-in"><h1 class="page">Files</h1><div class="files">
      <div class="places">${(roots || []).map(r => `<button class="place" data-root="${esc(r.id)}" aria-current="${r.id === filesAt.root}">${icon(r.drive ? "#i-usb" : "#i-folder")}<b>${esc(r.name)}</b></button>`).join("")}</div>
      <div>${filesData.error ? `<p class="empty">${esc(filesData.error)}</p>` : `
        <div class="crumbs"><button data-crumb="">${esc(filesData.root.name)}</button>${parts.map((p, i) => `› <button data-crumb="${esc(parts.slice(0, i + 1).join("/"))}">${esc(p)}</button>`).join("")}
          <span class="free">${size(filesData.free)} free</span> <button class="mini" data-newfolder="1">New folder</button></div>
        <div class="flist">${filesData.items.length ? filesData.items.map(it => `<button class="fitem ${it.dir ? "folder" : ""}" data-file="${esc(it.name)}" data-kind="${it.kind}">
          ${icon(KIND_ICON[it.kind] || "#i-file")}<b>${esc(it.name)}</b><span class="size">${it.dir ? "" : size(it.size)}</span>
          <span class="when">${new Date(it.mtime * 1000).toLocaleDateString()}</span></button>`).join("") : `<p class="empty">Nothing here yet. Downloads from the browser land in Downloads; plug in a USB drive and it shows on the left.</p>`}</div>`}
      </div></div></div>`;
  }
  const filePath = name => (filesAt.path ? filesAt.path + "/" : "") + name;
  function fileOpen(name, kind) {
    if (kind === "folder") { filesAt.path = filePath(name); loadFiles(); return; }
    if (kind === "video" || kind === "audio") { api("/box/api/files/play", { root: filesAt.root, path: filePath(name) }).catch(e => toast(e.message)); return; }
    if (kind === "image") {
      const v = document.createElement("div"); v.className = "viewer";
      v.innerHTML = `<img decoding="async" src="/box/files/raw?root=${encodeURIComponent(filesAt.root)}&path=${encodeURIComponent(filePath(name))}" alt="">`;
      v.addEventListener("click", () => v.remove()); document.body.appendChild(v); return;
    }
    fileMenu(name, kind);
  }
  function fileMenu(name, kind) {
    sheet(`<h3>${esc(name)}</h3>
      ${kind !== "file" && kind !== "archive" ? `<button class="btn primary" data-sheet="open">${kind === "folder" ? "Open" : kind === "image" ? "Look" : "Play"}</button>` : ""}
      <button class="btn" data-sheet="rename">Rename</button><button class="btn" data-sheet="move">Move to…</button>
      <button class="btn danger" data-sheet="delete">Delete</button><button class="btn" data-sheet="close">Cancel</button>`, async a => {
      if (a === "open") { closeSheet(); fileOpen(name, kind); }
      else if (a === "rename") askText("New name", name, async v => { await fileDo("rename", { name: v }); });
      else if (a === "move") pickPlace(async to => { await fileDo("move", { to_root: to, to_path: "" }); });
      else if (a === "delete") confirmSheet("Delete " + name + "?" + (kind === "folder" ? " Everything in it goes too." : ""), async () => { await fileDo("delete", {}); });
      else closeSheet();
    });
    async function fileDo(action, extra) {
      try { await api("/box/api/files/" + action, Object.assign({ root: filesAt.root, path: filePath(name) }, extra)); closeSheet(); toast("Done."); loadFiles(); }
      catch (e) { toast(e.message); }
    }
  }

  // ---- save this disc: the disc in the box's drive, into Sofa on this box (the box's own Sofa reads and files it)
  let discData = null, discAsk = null, discTimer = 0;
  const longTime = sec => { const m = Math.round(sec / 60); return m >= 60 ? Math.floor(m / 60) + " h " + (m % 60) + " min" : m >= 1 ? m + " min" : Math.round(sec) + " s"; };
  const clockTime = sec => Math.floor(sec / 60) + ":" + String(Math.floor(sec % 60)).padStart(2, "0");
  const tidyName = t => String(t || "").replace(/[_.]+/g, " ").replace(/\s+/g, " ").trim().toLowerCase().replace(/(^|\s)\S/g, c => c.toUpperCase());
  async function loadDisc() {
    clearTimeout(discTimer);
    try {
      discData = await api("/box/api/disc");
      if (discData.stopped) { await api("/box/api/disc", { action: "start" }); discData = await api("/box/api/disc"); }   // (Sofa on this box, started for this)
    } catch (e) { discData = { error: e.message }; }
    if (!location.hash.startsWith("#/disc")) return;
    if (!$(".sheet-back")) render(true);
    const busy = !discData.error && ((discData.jobs || []).some(j => j.state === "working") || (discData.drives || []).some(x => x.reading));
    discTimer = setTimeout(loadDisc, busy ? 2000 : 5000);
  }
  function discIn() { return ((discData || {}).drives || []).find(x => x.state === "disc") || null; }
  function discStart(x) {                      // what Save will ask for, first filled in from the disc itself
    const k = x.disc, key = x.id + "|" + x.label + "|" + k.kind;
    if (discAsk && discAsk.key === key) return discAsk;
    discAsk = { key, drive: x.id, kind: k.kind };
    if (k.kind === "cd") Object.assign(discAsk, { artist: k.artist || "", album: k.album || "", year: "", names: {}, out: {} });
    else if (k.kind === "dvd") { const best = k.titles.filter(t => !t.cant).sort((a, b) => b.seconds - a.seconds)[0];
      Object.assign(discAsk, { to: "movies", name: tidyName(k.label), year: "", season: "1", episode: "1", titles: best ? [best.n] : [] }); }
    else discAsk.name = tidyName(k.label);
    return discAsk;
  }
  function viewDisc() {
    const head = `<h1 class="page">Save this disc</h1>`;
    if (!discData) { loadDisc(); return head + `<p class="lede">Looking at the disc…</p>`; }
    if (discData.error) return `<div class="view-in">${head}<p class="empty">${esc(discData.error)}</p></div>`;
    const x = discIn(), job = (discData.jobs || []).slice(-1)[0], k = x && x.disc;
    let body = "";
    if (job && job.state === "working") {
      const pct = job.total ? Math.min(100, Math.round(job.done / job.total * 100)) : 0;
      body = `<div class="disc-card"><h2>${esc(job.name)}</h2><div class="inst-bar"><i style="width:${pct}%"></i></div>
        <p>${esc(job.step)}${job.items > 1 ? " (" + job.item + " of " + job.items + ")" : ""} · ${pct}%</p>
        <p class="disc-note">Leave the disc in. You can go Home and watch something meanwhile: it carries on.</p>
        <button class="btn" data-disc-do="stop">Stop</button></div>`;
    } else {
      if (job) body += `<p class="disc-last ${esc(job.state)}">${job.state === "done" ? "Saved " + esc(job.name) + " to " + esc(job.to) + (job.to === "Inbox" ? ". Sofa files it in a minute." : ". It's in Sofa on this box.")
        : job.state === "cancelled" ? "Stopped." + (job.files.length ? " What was already saved is kept." : "") : esc(job.error || "It didn't work.")}${(job.notes || []).map(n => "<br>" + esc(n)).join("")}</p>`;
      if (!x) body += `<p class="empty">Put a DVD or CD in the disc drive.</p>`;
      else if (!k) body += `<p class="lede">Reading the disc…</p>`;
      else if (k.problem) body += `<div class="disc-card"><h2>${esc(x.label)}</h2><p>${esc(k.problem)}</p></div>`;
      else {
        const a = discStart(x), row = (key, label, value, hint) => `<button class="fitem disc-set" data-disc-set="${key}"><b>${esc(label)}</b><span class="size">${esc(value || hint || "")}</span><span class="when">Change</span></button>`;
        if (k.kind === "dvd") {
          const shows = a.to === "shows";
          body += `<p class="lede">${esc(x.label)} · DVD · ${k.titles.length} ${k.titles.length === 1 ? "title" : "titles"}. The picture and sound are kept as they are on the disc, with every sound and subtitle track.</p>
            <div class="disc-to"><button class="btn" data-disc-to="movies" aria-pressed="${!shows}">Movies</button><button class="btn" data-disc-to="shows" aria-pressed="${shows}">Shows</button></div>
            <div class="flist">${row("name", shows ? "Show's name" : "Movie's name", a.name, "Give it a name")}
              ${shows ? row("season", "Season", a.season) + row("episode", "First episode", a.episode) : row("year", "Year", a.year, "optional")}</div>
            <h2 class="row-title">${shows ? "Which are episodes" : "Which is the movie"}</h2>
            <div class="flist">${k.titles.map(t => `<button class="fitem disc-title${t.cant ? " cant" : ""}" data-disc-title="${t.n}" aria-pressed="${a.titles.includes(t.n)}">
              <span class="tick"></span><b>Title ${t.n} · ${longTime(t.seconds)}${t.chapters.length > 1 ? " · " + t.chapters.length + " chapters" : ""}
              <small>${esc(t.cant || [t.audio.length ? "Sound: " + t.audio.map(s => s.name || "no name").join(", ") : "", t.subs.length ? "Subtitles: " + t.subs.map(s => s.name || "no name").join(", ") : ""].filter(Boolean).join(" · "))}</small></b>
              <span class="size">${size(t.size)}</span></button>`).join("")}</div>`;
        } else if (k.kind === "cd") {
          body += `<p class="lede">Music CD · ${k.tracks.length} ${k.tracks.length === 1 ? "track" : "tracks"}, ${longTime(k.tracks.reduce((n, t) => n + t.seconds, 0))}. Each becomes a FLAC file with every bit of the disc's sound, in Music.</p>
            <div class="flist">${row("artist", "Artist", a.artist, "Who it's by")}${row("album", "Album", a.album, "What it's called")}${row("year", "Year", a.year, "optional")}</div>
            ${discData.lookup ? `<div class="disc-to"><button class="btn" data-disc-do="names">Look the names up</button><span class="disc-note">Asks MusicBrainz, sending only where this disc's tracks start.</span></div>` : ""}
            <h2 class="row-title">Tracks <small>OK: its name, or leave it out</small></h2>
            <div class="flist">${k.tracks.map(t => `<button class="fitem disc-title" data-disc-track="${t.n}" aria-pressed="${!a.out[t.n]}">
              <span class="tick"></span><b>${t.n}. ${esc(a.names[t.n] !== undefined ? a.names[t.n] || "Track " + t.n : t.title || "Track " + t.n)}</b><span class="size">${clockTime(t.seconds)}</span></button>`).join("")}</div>`;
        } else {
          body += `<p class="lede">${esc(x.label)} · ${k.files.length} ${k.files.length === 1 ? "file" : "files"} to copy. They go to the Inbox, where Sofa names and files them.</p>
            <div class="flist">${row("name", "Name", a.name)}${k.files.slice(0, 8).map(f => `<div class="fitem">${icon("#i-file")}<b>${esc(f.path)}</b><span class="size">${size(f.size)}</span><span class="when"></span></div>`).join("")}
            ${k.files.length > 8 ? `<div class="fitem"><span></span><b>and ${k.files.length - 8} more</b><span></span><span></span></div>` : ""}</div>`;
        }
        body += `<div class="disc-go"><button class="btn primary big" data-disc-do="save">Save</button></div>`;
      }
    }
    return `<div class="view-in">${head}<div class="disc-page">${body}</div></div>`;
  }
  async function discClick(d) {
    const x = discIn(), k = x && x.disc, a = discAsk;
    if (d.discDo === "stop") { const job = (discData.jobs || []).slice(-1)[0]; if (job) await api("/box/api/disc", { action: "stop", job: job.id }); return loadDisc(); }
    if (!k || !a) return;
    if (d.discTo) { a.to = d.discTo; if (a.to === "movies") a.titles = a.titles.slice(0, 1); return render(true); }
    if (d.discSet) { const key = d.discSet, labels = { name: "Its name", year: "The year (like 1999)", season: "The season's number", episode: "The first episode's number", artist: "Who it's by", album: "The album's name" };
      return askText(labels[key], a[key] || "", v => { a[key] = v.trim(); closeSheet(); render(true); }); }
    if (d.discTitle) { const n = +d.discTitle, t = k.titles.find(v => v.n === n);
      if (t.cant) return toast(t.cant, 5000);
      a.titles = a.to === "movies" ? [n] : a.titles.includes(n) ? a.titles.filter(v => v !== n) : a.titles.concat(n).sort((p, q) => p - q);
      return render(true); }
    if (d.discTrack) { const n = +d.discTrack, t = k.tracks.find(v => v.n === n);
      return sheet(`<h3>Track ${n}</h3><button class="btn primary" data-sheet="name">Its name</button><button class="btn" data-sheet="out">${a.out[n] ? "Save it too" : "Leave it out"}</button><button class="btn" data-sheet="close">Cancel</button>`, act => {
        if (act === "name") askText("Track " + n + "'s name", a.names[n] !== undefined ? a.names[n] : t.title || "", v => { a.names[n] = v.trim(); closeSheet(); render(true); });
        else { if (act === "out") a.out[n] = !a.out[n]; closeSheet(); render(true); }
      }); }
    if (d.discDo === "names") {
      const r = await api("/box/api/disc", { action: "names", drive: a.drive });
      if (!r.found) return toast("MusicBrainz doesn't know this disc. Type the names in.", 5000);
      Object.assign(a, { artist: r.artist, album: r.album, year: r.year || a.year }); Object.keys(r.titles).forEach(n => { a.names[n] = r.titles[n]; });
      return render(true);
    }
    if (d.discDo === "save") {
      const ask = { action: "save", drive: a.drive };
      if (k.kind === "cd") { ask.artist = a.artist; ask.album = a.album; ask.year = a.year; ask.tracks = {};
        k.tracks.forEach(t => { if (!a.out[t.n]) ask.tracks[t.n] = a.names[t.n] !== undefined ? a.names[t.n] : t.title; }); }
      else if (k.kind === "dvd") Object.assign(ask, { to: a.to, name: a.name, year: a.year, season: a.season, episode: a.episode, titles: a.titles });
      else ask.name = a.name;
      await api("/box/api/disc", ask);
      toast("Saving the disc. Leave it in the drive."); return loadDisc();
    }
  }

  // ---- the terminal: a small window over the page, a shell on the box (the agent's Terminal)
  let termAt = 0, termTimer = 0, termHist = [], termHi = 0, termText = "";
  function termApply(add) {                  // what the shell said, as a screen shows it: a return goes back along the line
    let lines = termText.split("\n"), line = lines.pop();
    for (const ch of add) {
      if (ch === "\n") { lines.push(line); line = ""; }
      else if (ch === "\r") line = "";
      else if (ch === "\b") line = line.slice(0, -1);
      else if (ch === "\x07") continue;
      else line += ch;
    }
    lines.push(line);
    termText = lines.slice(-3000).join("\n");
  }
  function termOpen() {
    if ($(".term-win")) return focusTerm();
    const w = document.createElement("div");
    w.className = "term-win"; w.setAttribute("role", "dialog"); w.setAttribute("aria-label", "Terminal");
    w.innerHTML = `<div class="term-bar"><b>Terminal</b><span>Runs on this box. A wrong command can stop it working.</span>
      <button class="mini" data-term-key="ctrl-c">Ctrl-C</button><button class="mini" data-term-close="1">Close</button></div>
      <pre class="term-out" aria-live="polite"></pre>
      <div class="term-in"><span>›</span><input class="term-line" spellcheck="false" autocomplete="off" autocapitalize="off" aria-label="Type a command, then Enter"></div>`;
    document.body.appendChild(w);
    termAt = 0; termText = "";
    const input = $(".term-line", w);
    input.addEventListener("keydown", e => {
      e.stopPropagation();                   // (the page's own keys, the arrows and Back, stay out of it)
      const send = body => api("/box/api/term", body).then(termPoll).catch(err => toast(err.message));
      if (e.key === "Enter") { e.preventDefault(); const v = input.value; if (v.trim() && input.type !== "password") termHist.push(v); termHi = termHist.length; input.value = ""; send({ action: "input", text: v + "\n" }); }
      else if (e.key === "ArrowUp" && input.type !== "password") { e.preventDefault(); if (termHi > 0) input.value = termHist[--termHi]; }
      else if (e.key === "ArrowDown" && input.type !== "password") { e.preventDefault(); termHi = Math.min(termHist.length, termHi + 1); input.value = termHist[termHi] || ""; }
      else if (e.key === "Escape" || e.key === "BrowserBack" || e.key === "GoBack") { e.preventDefault(); termClose(); }
      else if (e.ctrlKey && (e.key === "c" || e.key === "d" || e.key === "z")) { e.preventDefault(); send({ action: "key", key: "ctrl-" + e.key }); }
    });
    w.addEventListener("click", e => {
      const k = e.target.closest("[data-term-key]"), c = e.target.closest("[data-term-close]");
      if (k) { api("/box/api/term", { action: "key", key: k.dataset.termKey }).then(termPoll).catch(err => toast(err.message)); focusTerm(); }
      else if (c) termClose();
      else focusTerm();
    });
    api("/box/api/term", { action: "open" }).then(termPoll).catch(err => { $(".term-out", w).textContent = err.message; });
    focusTerm();
  }
  function focusTerm() { const i = $(".term-win .term-line"); if (i) { if (cur) cur.classList.remove("f"); i.focus(); } }
  async function termPoll() {
    clearTimeout(termTimer);
    const w = $(".term-win");
    if (!w) return;
    try {
      const r = await api("/box/api/term?from=" + termAt);
      termAt = r.at;
      if (r.out) {
        termApply(r.out);
        const o = $(".term-out", w); o.textContent = termText; o.scrollTop = o.scrollHeight;
        const last = termText.split("\n").pop();
        $(".term-line", w).type = /(password|passphrase)[^:]*:\s*$/i.test(last) ? "password" : "text";   // (what's typed for sudo isn't shown)
      }
      w.classList.toggle("ended", !r.running);
      if (!r.running) $(".term-line", w).placeholder = "It has ended. Close, then open it again for a new one.";
    } catch (e) {}
    termTimer = setTimeout(termPoll, $(".term-win") && document.activeElement === $(".term-win .term-line") ? 300 : 1200);
  }
  function termClose() {
    clearTimeout(termTimer);
    api("/box/api/term", { action: "close" }).catch(() => {});
    const w = $(".term-win"); if (w) w.remove();
    const b = $("[data-term-open]"); if (b) focus(b);
  }
  document.addEventListener("click", e => { const t = e.target.closest && e.target.closest("[data-term-open]"); if (t) termOpen(); });

  // ---- settings
  async function loadInfo() {
    try { const [info, shield] = await Promise.all([api("/box/api/info"), api("/box/api/shield")]); info.shield = shield; boxInfo = info; }
    catch (e) { boxInfo = { error: e.message }; }
    if (location.hash.startsWith("#/settings")) refreshPane(); else if (location.hash.startsWith("#/welcome")) render(true);
    if (boxInfo && boxInfo.shield) { shieldChip(boxInfo.shield); if (boxInfo.shield.busy) shieldLook(1); }
  }
  // Sofa on this box, from anywhere: the box opens its own Sofa to the internet (an address, the router, a certificate,
  // the internet let in, a look from outside), the way Sofa does on any computer, in a few presses.
  let thisBox = null, thisBoxTimer = 0;
  async function loadThisBox() {
    try { thisBox = await api("/box/api/thisbox/internet"); } catch (e) { thisBox = { error: e.message }; }
    const busy = thisBox.progress && thisBox.progress.busy;
    const card = $("#thisBoxCard");
    if (card) card.outerHTML = thisBoxCard();
    clearTimeout(thisBoxTimer);
    if (busy || (thisBox.internet && thisBox.internet.outside && thisBox.internet.outside.busy)) thisBoxTimer = setTimeout(loadThisBox, 3000);
  }
  function thisBoxCard() {
    if (!thisBox) { setTimeout(loadThisBox, 0); return `<section class="card" id="thisBoxCard"><h3>Sofa on this box, from anywhere</h3><p class="small">Loading…</p></section>`; }
    const t = thisBox, n = t.internet || {}, h = n.https || {}, o = n.outside || {}, pr = t.progress || {};
    const head = `<section class="card" id="thisBoxCard"><h3>Sofa on this box, from anywhere</h3>`;
    if (!t.available) return "";
    if (!t.running) return head + `<p>Sofa on this box (This box) plays your USB drives and free Live TV. ${t.public ? "It's open to the internet; it starts with the box." : "Open it once (Sofa → This box), and it can be opened to the internet from here too, so you can watch it anywhere."}</p></section>`;
    const tick = (v, yes, no) => v === true ? `<li class="okay">✓ ${yes}</li>` : v === false ? `<li class="bad">✗ ${no}</li>` : "";
    const open = n.remote === "public", where = h.domain ? "https://" + h.domain : "";
    const lan = t.address || "the box";
    return head + `<p>${open ? `Open to the internet at <b>${esc(where)}</b>: sign in there from anywhere (everyone needs their own account; the Server page stays home-only).`
        : "Watch Sofa on this box away from home, from a phone or a computer, at your own address: a free one from duckdns.org, or your own domain. Everything goes over HTTPS, and everyone signs in."}</p>
      ${pr.busy ? `<p class="small looking"><i class="spin"></i><span>${esc(pr.step || "Working")}…</span></p>` : ""}${pr.error ? `<p class="small bad">${esc(pr.error)}</p>` : ""}
      ${open ? "" : `<p class="small">Your address: on your phone, sign in at <b>duckdns.org</b>, make a name, and copy its token. Or use a domain you own (point it at your home).</p>
        <div class="add-site"><input class="field" id="tbDomain" aria-label="Your address (yourname.duckdns.org)" value="${esc(h.domain || "")}" placeholder="yourname.duckdns.org" spellcheck="false" autocomplete="off">
          <input class="field" id="tbToken" aria-label="DuckDNS token" type="password" placeholder="${n.duckdns_token ? "DuckDNS token: saved" : "DuckDNS token"}" autocomplete="off"></div>`}
      <ul class="tb-checks">${h.domain && n.public_ip ? tick(n.points_here, esc(h.domain) + " points at your home", esc(h.domain) + " doesn't point at your home yet") : ""}
        ${n.upnp && n.upnp.at ? tick(n.upnp.ok, "The router sends the ports to the box", "The router didn't take the request: in its settings, forward port <b>443</b> to " + esc(lan) + ":" + esc(t.https_port) + (n.dns_check ? "" : " and <b>80</b> to " + esc(lan) + ":" + esc(t.port))) : ""}
        ${h.mode === "letsencrypt" && (h.trusted || h.error) ? tick(h.trusted, "Certificate from Let's Encrypt", "No certificate yet") : ""}
        ${o.at && o.reach ? tick(o.reach.ok, "Answers from the internet", esc(o.reach.message)) : ""}
        ${o.shared ? `<li class="bad">✗ Your internet provider shares one address between homes: no port can be opened. Ask them for a public address, or use Tailscale.</li>` : ""}</ul>
      <div class="choices">${open ? `<button class="btn" data-tb="check">Check from outside</button><button class="btn danger" data-tb="close">Make it home only</button>`
        : `<button class="btn primary" data-tb="open"${pr.busy ? " disabled" : ""}>Open it to the internet</button>`}</div></section>`;
  }
  // Install on this computer: a PC started from the Sofa Box OS USB stick puts it on one of its own drives (erased), with
  // everything on the stick, and starts from that drive after. The drive is picked here and said twice before anything
  // happens; the agent checks it's the same drive, and the installer (sofa-box install-to-disk) checks it all again.
  let inst = null, instTimer = 0, instStarted = 0, instAsked = 0;
  const driveSize = n => n >= 1e12 ? (n / 1e12).toFixed(1) + " TB" : Math.round(n / 1e9) + " GB";
  const driveName = d => `${d.model} (${driveSize(d.size)}${d.usb ? ", USB" : ""})`;
  const driveHas = d => d.has && d.has.length ? "On it now: " + d.has.join(", ") + (d.more ? ` and ${d.more} more` : "") : "Nothing on it that the box can see";
  async function loadInstall() {
    try { inst = await api("/box/api/install"); } catch (e) { inst = { error: e.message }; }
    const card = $("#installCard");
    if (card) { const had = cur && card.contains(cur) ? keyOf(cur) : null; card.outerHTML = installCard(); if (had && $(had)) focus($(had)); }
    clearTimeout(instTimer);
    const st = inst.status || {};
    if (st.state === "running" || instWaiting()) instTimer = setTimeout(loadInstall, 2000);
  }
  function instWaiting() {                     // (started, and the installer hasn't said so yet: half a minute at most)
    const st = (inst && inst.status) || {};
    return instStarted && !(st.at >= instStarted) && mono() - instAsked < 30000;
  }
  function installCard() {
    const head = `<section class="card" id="installCard"><h3>Install on this computer</h3>`;
    if (!inst) { setTimeout(loadInstall, 0); return head + `<p class="small">Loading…</p></section>`; }
    if (inst.error) return head + `<p class="small bad">${esc(inst.error)}</p></section>`;
    const st = inst.status || {}, fresh = !instStarted || st.at >= instStarted, done = (inst.drives || []).find(d => d.installed);
    const dvd = inst.medium === "DVD", it = dvd ? "disc" : "stick";
    if (st.state === "running" || instWaiting()) {
      const pct = st.state === "running" ? Math.max(1, Math.min(100, +st.percent || 0)) : 1;
      return head + `<p>Installing. Leave the ${it} in and the PC on: it takes a few minutes, and the TV works as usual meanwhile.</p>
        <div class="bar inst-bar"><i style="width:${pct}%"></i></div><p class="small">${esc(st.state === "running" ? st.message : "Starting…")}</p></section>`;
    }
    if (st.state === "done" && fresh || done && st.state !== "failed")
      return head + `<p class="okay">✓ ${esc(st.state === "done" ? st.message : "Sofa Box OS is on " + driveName(done) + ".")}</p>
        <p>Take the ${it} out, then restart the PC: it starts from its own drive, with everything as it is now.</p>
        <div class="choices"><button class="btn primary" data-action="reboot">Restart the PC</button><button class="btn" data-inst="pick">Another drive</button></div></section>`;
    return head + `${st.state === "failed" && fresh ? `<p class="small bad">${esc(st.message)}</p>` : ""}
      ${dvd ? `<p>Sofa Box OS runs from the DVD now, and forgets what's set up here when the PC restarts. Put on one of this PC's own
        drives, it starts without the disc, quicker, and keeps everything: what's set up now goes with it.</p>`
      : `<p>Sofa Box OS runs from the USB stick now. Put on one of this PC's own drives, it starts without the stick, and quicker.
        Everything on the stick goes with it: settings, apps, sign-ins and Wi-Fi.</p>`}
      <p class="small">The drive you pick is erased: whatever is on it now goes (Windows too).</p>
      <div class="choices"><button class="btn" data-inst="pick">Choose a drive</button></div></section>`;
  }
  function instPick() {
    const ds = (inst && inst.drives) || [], ok = ds.filter(d => !d.why_not), no = ds.filter(d => d.why_not);
    sheet(`<h3>Which drive?</h3><p class="sheet-note">The one you pick is erased.</p>
      ${ok.map(d => `<button class="btn" data-sheet="d${ds.indexOf(d)}">${esc(driveName(d))}</button><p class="sheet-note small">${esc(driveHas(d))}</p>`).join("")
        || `<p class="sheet-note">No drive on this PC that it can go on${ds.length ? "" : " (only the stick)"}.</p>`}
      ${no.map(d => `<p class="sheet-note small">${esc(driveName(d))}: ${esc(d.why_not)}</p>`).join("")}
      <button class="btn" data-sheet="close">Cancel</button>`, a => { if (a[0] === "d" && ds[+a.slice(1)]) instSure(ds[+a.slice(1)], 1); else closeSheet(); });
  }
  function instSure(d, n) {                    // twice, naming the drive; the second starts on No
    sheet(n === 1 ? `<h3>Erase ${esc(driveName(d))}?</h3><p class="sheet-note">${esc(driveHas(d))}. All of it goes, and Sofa Box OS goes on it.</p>
        <button class="btn danger" data-sheet="yes">Erase it and install</button><button class="btn" data-sheet="close">No</button>`
      : `<h3>Sure? Nothing on ${esc(driveName(d))} can be got back after this.</h3>
        <button class="btn" data-sheet="close">No, keep it</button><button class="btn danger" data-sheet="yes">Yes, erase ${esc(d.model)}</button>`,
      async a => {
        if (a !== "yes") return closeSheet();
        if (n === 1) return instSure(d, 2);
        closeSheet();
        try {
          const r = await api("/box/api/install", { disk: d.disk, serial: d.serial, size: d.size });
          if (r.ok) { instStarted = r.started; instAsked = mono(); } else toast(r.message || "That didn't work.", 8000);
        } catch (e) { toast(e.message); }
        loadInstall();
      });
  }
  // Settings, as on a TV: what there is to set down the left, the one you're on beside it. Only that one is drawn, so
  // the page stays small and every press quick on a Pi 3 (all of it on one page was 13 cards and 5,000 pixels tall).
  // Moving along the list shows each; OK or Right goes into it; Back comes out to the list.
  const SET_TABS = [["network", "Wi-Fi and network", "#i-globe"], ["remotes", "Remotes and Bluetooth", "#i-games"],
    ["sofa", "Sofa", "#i-sofa"], ["picture", "Picture and sound", "#i-video"], ["home", "Home screen", "#i-house"],
    ["shield", "Sofa Shield", "#i-shield"], ["box", "This box", "#i-box"], ["software", "Software", "#i-settings"],
    ["help", "Help", "#i-file"]];
  let setTab = "network", setTabTimer = 0, wifiNets = null, wifiAt = -1e9;
  function viewSettings() {
    if (!servers) loadServers();
    if (!setup) loadSetup().then(() => { if (location.hash.startsWith("#/settings")) refreshPane(); });
    setupLive();
    const want = location.hash.split("/")[2];
    if (want && SET_TABS.some(t => t[0] === want)) setTab = want;
    if (setTab === "shield") shieldLook(0);         // (what's kept from the last visit may be old)
    return `<div class="settings view-in"><h1 class="page">Settings</h1><div class="set-grid">
      <nav class="set-nav" aria-label="Settings">${SET_TABS.map(([id, label, ic]) => `<button class="set-tab" data-set-tab="${id}" aria-current="${id === setTab}">${icon(ic)}<span>${label}</span></button>`).join("")}</nav>
      <div class="set-pane" id="setPane">${setPane()}</div></div></div>`;
  }
  function showTab(id) {
    if (id === setTab || !$("#setPane")) return;
    setTab = id;
    $$(".set-tab").forEach(t => t.setAttribute("aria-current", t.dataset.setTab === id));
    $("#setPane").innerHTML = setPane();
    if (scrollY > 0) window.scrollTo(0, 0);
    history.replaceState(null, "", "#/settings/" + id);
    if (id === "shield") shieldLook(0);
  }
  function refreshPane(next) {                // new data for Settings: only the part on screen is drawn again (next: where
                                               // the remote goes when what it was on has gone with the press)
    const pane = $("#setPane");
    if (!pane) return render(true);
    const had = cur && pane.contains(cur) ? keyOf(cur) : null;
    pane.innerHTML = setPane();
    if (had && $(had)) focus($(had));
    else if (!cur || !document.contains(cur)) focus((next && $(next)) || $(`[data-set-tab="${setTab}"]`));
  }
  // Settings → Sofa Shield: on or off and how it is, the sites let through (Home's apps a press each), its lists.
  // It says what is so now, never what was only asked for: "on" is said once its list is in.
  let shieldAsked = "", shieldLetting = false, shieldWrong = "", shieldTurn = 0, shieldTimer = 0;
  const shieldSites = sh => (sh.sites || 0).toLocaleString();
  function shieldSays(sh) {
    const day = sh.day ? new Date(sh.day + "T12:00:00Z") : null, old = day && boxNow() * 1000 - day > 15 * 864e5;
    const when = day ? day.toLocaleDateString(undefined, { day: "numeric", month: "long", year: old ? "numeric" : undefined }) : "";
    if (shieldAsked === "off") return ["Switching off…", "Taking its list out."];
    if (shieldAsked === "on" || (sh.wanted && !sh.on && sh.busy)) return ["Switching on…", "Getting its list. Ad and tracker sites are kept out once it's here."];
    if (sh.on && !sh.wanted) return ["Still on", "The box couldn't take its list out just now. It tries again by itself."];
    if (sh.on) return ["On", `${shieldSites(sh)} sites kept out.${when ? ` Its list is from ${when}${old ? ": the weekly update hasn't come lately (is the box online?)" : ", brought up to date every week"}.` : ""}`];
    if (sh.wanted) return ["Not on yet", "Its list hasn't come yet: the box tries again every hour while it's online."];
    return ["Off", "Switch it on to keep known ad and tracker sites out."];
  }
  function shieldChip(sh) {                    // the top bar's: how many sites are kept out, gone when it's off
    const el = $("#shield");
    el.hidden = !sh.on;
    $("b", el).textContent = sh.sites > 999 ? Math.round(sh.sites / 1000) + "k" : sh.sites || 0;
    el.title = `Sofa Shield is on: ${shieldSites(sh)} sites kept out`;
    el.setAttribute("aria-label", el.title);
  }
  function shieldShow() {                      // how it is, put into the card that is there: the rest of the page, the
    const sh = (boxInfo || {}).shield || {}, card = $("#shieldState");   // remote's place and what's being typed stay as they are
    shieldChip(sh);
    if (!card) return;
    const [title, text] = shieldSays(sh), sw = $(".switch", card);
    $("h3", card).textContent = title;
    $("p", card).textContent = (shieldWrong ? shieldWrong + " " : "") + text;
    sw.setAttribute("aria-checked", shieldAsked ? shieldAsked === "on" : !!sh.wanted);
    sw.setAttribute("aria-busy", !!shieldAsked);
  }
  function shieldPane(sh) {
    const [title, text] = shieldSays(sh), allowed = sh.allowed || [], offer = sh.apps || [];
    return `<section class="card" id="shieldState"><div class="toggle-row"><div role="status"><h3>${title}</h3><p>${esc((shieldWrong ? shieldWrong + " " : "") + text)}</p></div>
        <button class="switch" role="switch" aria-checked="${shieldAsked ? shieldAsked === "on" : !!sh.wanted}" aria-busy="${!!shieldAsked}" data-shield="1" aria-label="Sofa Shield"></button></div></section>
      <section class="card" id="shieldAllow"><h3>Sites let through</h3><p>If an app or a sign-in doesn't work with Sofa Shield on, let its site through:
        Shield then leaves that site and everything under it alone, everywhere on the box.</p>
        <div class="applist"><ul>${allowed.map(x => `<li><span class="name">${esc(x)}</span><button class="mini" data-unallow="${esc(x)}" aria-label="Keep out again: ${esc(x)}">Keep out again</button></li>`).join("") || `<li><span class="name">None yet.</span></li>`}</ul></div>
        ${offer.length ? `<p style="margin-top:1rem">Your apps on Home:</p><div class="choices">${offer.map(a => `<button class="choice" data-allow="${esc(a.site)}" title="${esc(a.site)}">${esc(a.name)}</button>`).join("")}</div>` : ""}
        <div class="add-site"><input class="field" id="shieldSite" aria-label="A site to let through" aria-describedby="shieldSaid" maxlength="100" placeholder="Another site: example.com" spellcheck="false" autocomplete="off"><button class="btn" data-allow-typed="1">Let through</button></div>
        <p class="said" id="shieldSaid" role="status"></p></section>
      <section class="card"><h3>Its list</h3><p>StevenBlack's hosts list, kept to the sites that lists whose licences let us carry them name too:
        ${esc((sh.sources || []).map(x => `${x.name} (${x.licence})`).join(", "))}. A few names on it are always let through, because the box or its apps need them.</p></section>`;
  }
  async function shieldLook(tries) {           // how it is now; again while the box is at it (a list can take minutes on a slow line)
    clearTimeout(shieldTimer);
    if (!boxInfo || boxInfo.error || shieldAsked || shieldLetting) return;
    if (!tries) shieldWrong = "";
    const turn = shieldTurn;
    let sh = null;
    try { sh = await api("/box/api/shield"); } catch (err) { /* asked again below */ }
    if (turn !== shieldTurn || !boxInfo || boxInfo.error) return;               // (a press since then knows better)
    if (sh) {
      const came = tries && sh.on && sh.wanted && !(boxInfo.shield || {}).on;
      boxInfo.shield = sh;
      if (came) { browserStart = null; shieldWrong = ""; toast(`Sofa Shield is on: ${shieldSites(sh)} sites kept out.`); }
      shieldShow();
    }
    if ((!sh || sh.busy) && tries < 80) shieldTimer = setTimeout(() => shieldLook(tries + 1), tries < 4 ? 1500 : 4000);
  }
  async function shieldSwitch() {              // (one press at a time; off while its list is on its way is a press like any other)
    if (shieldAsked) return;
    const on = !(boxInfo.shield || {}).wanted;
    shieldAsked = on ? "on" : "off"; shieldWrong = ""; shieldTurn++; clearTimeout(shieldTimer); untoast(); shieldShow();
    try { const sh = await api("/box/api/shield", { on }); if (boxInfo) boxInfo.shield = sh; }
    catch (err) { shieldWrong = "That didn't work: try again."; }
    shieldAsked = ""; browserStart = null; shieldShow();
    if (!on && !shieldWrong && boxInfo && !boxInfo.shield.on) toast("Sofa Shield is off.");
    if (on || shieldWrong) shieldTimer = setTimeout(() => shieldLook(1), 1500);
  }
  async function shieldLet(site, out, typed, button) {      // a site let through, or kept out again: a few seconds on a Pi
    const said = (text, wrong) => { const p = $("#shieldSaid"), f = $("#shieldSite"); if (!p) return;
      p.textContent = text; p.classList.toggle("wrong", !!wrong); if (wrong && typed) f.setAttribute("aria-invalid", "true"); else f.removeAttribute("aria-invalid"); };
    if (shieldLetting) return;
    if (!site.trim()) { said("Type a site's name first, like example.com.", true); return focus($("#shieldSite")); }
    const was = (boxInfo.shield || {}).allowed || [];
    shieldLetting = true; shieldTurn++; clearTimeout(shieldTimer); button.setAttribute("aria-busy", "true");
    said(out ? `Keeping ${site} out again…` : `Letting ${site.trim()} through…`);
    try {
      const sh = await api("/box/api/shield", out ? { unallow: site } : { allow: site });
      if (boxInfo) boxInfo.shield = sh;
      const row = out ? sh.allowed[Math.min(was.indexOf(site), sh.allowed.length - 1)] : sh.allowed[0];
      if (setTab === "shield" && $("#setPane")) refreshPane(row ? `[data-unallow="${CSS.escape(row)}"]` : "#shieldAllow button");
      toast(out ? `${site} is kept out again.` : `Let through: ${sh.allowed[0]} and everything under it.`);
    } catch (err) {
      button.removeAttribute("aria-busy");
      said(err instanceof TypeError ? "That didn't work: try again." : err.message, true);
      if (typed && $("#shieldSite") && cur && cur.closest("#shieldAllow")) focus($("#shieldSite"));
    }
    shieldLetting = false;
    if ((boxInfo || {}).shield && boxInfo.shield.busy) shieldLook(1);
  }
  function setPane() {
    if (!boxInfo) { loadInfo(); return `<p class="lede">Loading…</p>`; }
    if (boxInfo.error) return `<p class="lede">${esc(boxInfo.error)}</p>`;
    const b = boxInfo, s = b.settings || {}, sh = b.shield || {}, th = data.theme;
    const pick = (key, v, label) => `<button class="choice" data-set="${key}" data-value="${v}" aria-pressed="${String(s[key]) === v}">${label}</button>`;
    const head = (title, text) => `<h2 class="pane-title">${title}</h2>${text ? `<p class="lede">${text}</p>` : ""}`;
    if (setTab === "network") {
      if (!wifiNets || mono() - wifiAt > 60000) scanWifi();
      return head("Wi-Fi and network", b.wired ? "Connected with a cable: the best for video." : b.wifi ? `Connected to <b>${esc(b.wifi)}</b>.` : "Not connected yet.") +
        `<section class="card"><div class="row-head"><h3>Wi-Fi networks</h3><button class="mini" data-wifi-rescan="1">Look again</button></div>
        <div id="wifi" class="wifi-list">${wifiRows(wifiNets, b.wifi)}</div></section>
        <section class="card"><h3>This box on the network</h3><dl class="facts"><dt>Address</dt><dd>${esc(b.address || "?")}</dd>
          <dt>Name</dt><dd>${esc(s.boot_text || "Sofa Box")}</dd></dl></section>`;
    }
    if (setTab === "remotes") return head("Remotes and Bluetooth", "Your phone, a Bluetooth remote, a game controller, a keyboard, speakers or headphones.") +
      `<section class="card"><div class="remote-row"><div id="phoneBox" class="phone-mini">${phoneBox()}</div>
        <div><p><b>Your phone is a remote:</b> scan the code with its camera (iPhone or Android). It works the box like a remote, types into it, and has a touchpad. Add it to the phone's Home Screen to keep it handy.</p>
        ${secureLine()}</div></div></section>
      <section class="card"><h3>Bluetooth</h3><p>Put it in pairing mode (a Fire TV remote: hold Home for 10 seconds), then <b>Look for devices</b>. A 2.4 GHz keyboard and mouse work as soon as their USB dongle is in.</p>
        <div class="choices"><button class="btn primary" data-bt-look="1">Look for devices</button><button class="btn" data-action="tv-on">Turn the TV on</button><button class="mini" data-phones-forget="1">Forget phones</button></div>
        <div id="btList" class="bt-list">${btList()}</div></section>`;
    if (setTab === "sofa") return head("Sofa", "Where Sofa plays from. Open one, make it the one Sofa opens with, or remove it.") +
      `<section class="card" id="sofaCard"><div class="choices"><button class="choice" data-ask="0" aria-pressed="${!!(servers && !servers.ask)}">Open the same one</button><button class="choice" data-ask="1" aria-pressed="${!!(servers && servers.ask)}">Ask each time</button></div>
        ${servers && !servers.error ? `<div class="srv-list">${(servers.servers || []).map(x => `<div class="srv-row">${serverBtn(x)}
          <button class="mini" data-default="${esc(x.id)}"${servers.default === x.id && !servers.ask ? " disabled" : ""}>Opens with this</button>
          ${x.where === "box" ? "" : `<button class="mini" data-forget-server="${esc(x.id)}">Remove</button>`}</div>`).join("") || `<p>None yet.</p>`}</div>` : `<p>Loading…</p>`}
        <div class="choices" style="margin-top:.8rem"><button class="btn" data-go="#/sofa">${icon("#i-plus")}Add a server</button></div></section>
      ${thisBoxCard()}`;
    if (setTab === "picture") return head("Picture and sound", (b.learned_720 && s.quality === "auto" ? "Videos come as 720p: 1080p dropped frames here. " : "") + "Sofa sends what the box plays smoothly.") +
      `<section class="card"><h3>Picture</h3><div class="choices">${pick("quality", "auto", "Automatic")}${pick("quality", "1080", "1080p")}${pick("quality", "720", "720p")}</div></section>
      ${b.board && b.board.gen ? `<section class="card"><h3>Decoding</h3><p>How the Pi's video chip hands each picture to the screen. Straight to the screen skips copying every picture through memory, which slows a Pi 3 at 1080p. If a video shows no picture, set it back to Automatic.</p>
        <div class="choices">${pick("hwdec", "auto", "Automatic")}${pick("hwdec", "v4l2m2m", "Straight to the screen")}</div></section>` : ""}
      <section class="card"><h3>Sound</h3><div class="choices">${pick("audio", "auto", "TV or soundbar")}${pick("audio", "passthrough", "AV receiver (surround)")}</div>
        <div class="choices" style="margin-top:.6rem">${pick("boot_sound", "on", "Sound at start: on")}${pick("boot_sound", "off", "Off")}</div></section>
      <section class="card"><h3>Performance: ${b.light ? "light" : "full"}</h3><p>${s.performance === "auto" ? (b.learned_lite ? "The box chose it: the full look answered the remote slowly here. " : "Chosen for this board. ") : ""}The light look leaves out the effects that are slow to draw, and keeps fewer apps open. Automatic measures how quickly the box answers and picks the light look when it needs to.</p>
        <div class="choices">${pick("performance", "auto", "Automatic")}${pick("performance", "light", "Light")}${pick("performance", "full", "Full")}</div></section>`;
    if (setTab === "home") return head("Home screen", "Its look, the weather, and which apps it shows.") +
      `<section class="card"><h3>Layout</h3><p>Spotlight: the picture behind Home is whatever the remote is on, with its name over it, and rows below. Classic: the clock, the weather and rows of tiles.</p>
        <div class="choices">${pick("home_layout", "spotlight", "Spotlight")}${pick("home_layout", "classic", "Classic")}</div></section>
      <section class="card"><h3>Look</h3><div class="themes">${THEMES.map(t => `<button class="theme" data-theme-pick="${t[0]}" aria-pressed="${th === t[0]}" style="--sw-bg:${t[2]};--sw-a:${t[3]};--sw-a2:${t[4]}"><i></i><b>${t[1]}</b></button>`).join("")}</div></section>
      <section class="card"><h3>Icons</h3><p>How the apps look on Home. The box's own and EdgeVenture's are made in each style; other apps keep their own logo, set in the same style.</p>
        <div class="iconsets">${ICON_STYLES.map(([v, label]) => `<button class="iconset" data-set="icon_style" data-value="${v}" aria-pressed="${iconStyle() === v}"><i>${["sofa", "live", "games"].map(id =>
          v === "original" ? `<span class="ic-o">${icon(BUILTIN_ICON[id])}</span>` : `<img decoding="async" src="${ownPic(id, false, v)}" alt="">`).join("")}</i><b>${label}</b></button>`).join("")}</div></section>
      <section class="card"><h3>Weather</h3><p>${s.weather === "off" ? "Off: Home shows no weather." : b.weather_place
          ? `For <b>${esc(b.weather_place.name)}</b>${b.weather_picked ? "" : " (the city of the box's time zone)"}, from MET Norway, every half hour.` : "Pick a town or city for it."}</p>
        <div class="choices">${pick("weather", "on", "On")}${pick("weather", "off", "Off")}<span class="gap"></span>${pick("weather_units", "auto", "°C or °F: automatic")}${pick("weather_units", "c", "°C")}${pick("weather_units", "f", "°F")}</div>
        <div class="add-site" style="margin-top:.8rem"><input class="field" id="wxPlace" aria-label="A town or city" maxlength="80" placeholder="Another town or city: Miami" spellcheck="false"><button class="btn" data-wx-find="1">Find</button>
          ${b.weather_picked ? `<button class="mini" data-wx-reset="1">The time zone's city</button>` : ""}</div>
        <div class="choices" id="wxFound" style="margin-top:.6rem"></div></section>
      <section class="card"><h3>Apps on Home</h3><p>Hide the ones you don't use, or move them. (Menu on an app on Home does it too.)</p><div class="applist"><ul>${data.apps.map((a, i) => `<li>
        <span class="name">${esc(a.name)}</span><button class="mini" data-move="${esc(a.id)}" data-by="-1"${i ? "" : " disabled"}>←</button>
        <button class="mini" data-move="${esc(a.id)}" data-by="1"${i === data.apps.length - 1 ? " disabled" : ""}>→</button>
        <button class="mini" data-hide="${esc(a.id)}">${a.hidden ? "Show" : "Hide"}</button>${a.kind === "web" ? `<button class="mini" data-remove="${esc(a.id)}">Remove</button>` : ""}</li>`).join("")}</ul></div></section>`;
    if (setTab === "shield") return head("Sofa Shield", "Keeps known ad and tracker sites out of every app and the browser. It goes by the sites' names, so ads from the same site as what you watch still show.") +
      shieldPane(sh);
    if (setTab === "box") return head("This box", "Its name, its clock, and what it is.") + (b.from_stick ? installCard() : "") +
      `<section class="card"><h3>Its name</h3><p>On the boot screen, and to phones looking for it.</p>
        <div class="add-site"><input class="field" id="boxName" aria-label="The box's name" maxlength="30" value="${esc(s.boot_text || "")}" placeholder="Living room"><button class="btn" data-save-name="1">Save</button></div></section>
      <section class="card"><h3>Time zone: ${esc(((setup || {}).timezone || "UTC").replace(/_/g, " "))}</h3>
        <div class="choices zones">${ZONES.map(z => `<button class="choice" data-tz="${z}" aria-pressed="${z === (setup || {}).timezone}">${esc(z.split("/").pop().replace(/_/g, " "))}</button>`).join("")}</div></section>
      <section class="card"><h3>About</h3><dl class="facts"><dt>Model</dt><dd>${esc(b.model)}</dd><dt>Memory</dt><dd>${b.memory ? Math.round(b.memory / 1048576) + " MB" : "?"}</dd>
        <dt>Picture</dt><dd>${b.board && b.board.tv_height ? "TV at " + b.board.tv_height + "p · " : ""}videos up to ${b.max_height}p${b.max_height >= 2160 ? " (4K)" : ""}</dd>
        <dt>Temperature</dt><dd>${b.temperature != null ? b.temperature + " °C" : "?"}</dd><dt>Software</dt><dd>Sofa Box OS ${esc(b.version)}</dd>
        ${b.from_stick ? `<dt>Runs from</dt><dd>${b.from_stick === "DVD" ? "a DVD (what's set up is forgotten when it restarts)" : "a USB stick"}</dd>`
          : b.installed ? `<dt>Installed</dt><dd>${esc(b.installed)}</dd>` : ""}</dl>
        <p class="credits-line">Built on ${esc(b.os || "Raspberry Pi OS")}, Chromium, mpv, FFmpeg and more free software, with games like Luanti. <button class="mini" data-go="#/credits">Credits and licences</button></p>
        <div class="choices" style="margin-top:1rem"><button class="btn" data-action="restart">Restart Sofa Box</button><button class="btn" data-action="reboot">Restart the box</button>
        <button class="btn" data-go="#/welcome">Setup steps again</button></div></section>
      <section class="card"><h3>Terminal</h3><p>Type commands that run on the box itself, as you would at a Linux computer's own keyboard. A keyboard, or the phone remote's Keyboard tab, types in it.</p>
        <div class="choices"><button class="btn" data-term-open="1">${icon("#i-file")}Open the terminal</button></div></section>`;
    if (setTab === "software") return head("Software", `This is <b>Sofa Box OS ${esc(b.version)}</b>${softwareIs(b.software || {})}.`) +
      `<section class="card">${b.newest ? `<p class="update-ready"><b>Sofa Box OS ${esc(b.newest)} is ready.</b> Update the box to get it.</p>` : ""}
        <p>${s.channel === "testing" ? "It comes from GitHub: the newest Sofa Box OS, before it's been tried on a real box."
          : "It comes from GitHub, and only once it's been tried on a real box (stable)."} The box restarts by itself when it's done.</p>
        <div class="choices"><button class="btn${b.newest ? " primary" : ""}" data-action="update">Update the box</button></div></section>
      ${softwareCards(b, s, pick)}
      <section class="card"><h3>Reset to how it came</h3><p>Your apps, sign-ins, Wi-Fi, Bluetooth devices and the files in Downloads, Videos, Music and Pictures go,
        and it starts at the setup steps (for a new owner, or a fresh start).</p><div class="choices"><button class="btn danger" data-action="factory-reset">Reset to how it came</button></div></section>`;
    const pw = b.power;                       // the Pi's own record of power and heat, since the box started
    return head("Help", "Something not working?") +
      (pw ? `<section class="card power-help ${esc(pw.kind)}"><h3>Power and heat</h3><p>${pw.kind === "ok" ? "All fine since the box started."
        : `<b>${esc(pw.title)}</b> (since it started). ${esc(pw.text)}`} <span class="small">(${esc(pw.bits)})</span></p></section>` : "") +
      `<section class="card"><h3>If the TV ever stops answering</h3><p>A screen stuck on one colour, or on a picture that no longer moves:
        <b>hold Home for 4 seconds</b> (the Xbox or PS button on a controller, Home on a remote or on your phone's remote). On a TV's own remote, press Home five times quickly instead.
        The TV's screen starts again, on Home, in about half a minute. Nothing is lost, and there's no need to unplug the box.</p></section>
      <section class="card"><p><b>Send a report</b> sends the Sofa Box team what the box checks and what it has logged since it started,
        so we can see what went wrong. It leaves out what the box plays, cuts web addresses short, and blanks passwords and codes. Send it before you restart the box: a restart clears the logs. (Your phone's remote has it too.)</p>
        <div class="choices"><button class="btn primary" data-action="send-report">Send a report</button></div><p class="small" id="reportNo">${lastReport ? "Last report: number <b>" + esc(lastReport) + "</b>." : ""}</p></section>
      <section class="card"><h3>Your TV's own tracking</h3><p>Many smart TVs work out what's on their screen, this box's picture too, and send it to their maker. It's in the TV's own settings: here's where, brand by brand.</p>
        <div class="choices"><button class="btn" data-go="#/tv-tracking">Turn off your TV's tracking</button></div></section>`;
  }

  // ---- Settings → Software: where updates come from (Stable, tried on a real box; or Testing, the newest), and the weekly
  // update by itself (Stable only).
  function softwareIs(w) {
    return w.is === "stable" ? ", the stable version" : w.is === "testing" ? `, a testing version${w.stable ? "" : " (none is marked stable yet)"}` : "";
  }
  function softwareCards(b, s, pick) {
    const w = b.software || {}, testing = s.channel === "testing", wk = w.weekly || {};
    const day = t => new Date(t * 1000).toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" });
    const now = w.looked ? `<p class="small">On GitHub now: Stable ${w.stable ? "<b>" + esc(w.stable) + "</b>" : "none yet"} · Testing <b>${esc(w.testing || "?")}</b></p>` : "";
    const last = wk.to && wk.to === b.version && wk.came_from !== wk.to ? ` It updated itself to Sofa Box OS ${esc(wk.to)} on ${esc(day(wk.at))}.` : "";
    return `<section class="card"><h3>Updates from</h3><p><b>Stable</b>: versions that have been tried on a real box first. <b>Testing</b>: the newest, as soon as it's made; for trying things out, and it may have problems.</p>
        <div class="choices">${pick("channel", "stable", "Stable")}${pick("channel", "testing", "Testing")}</div>${now}</section>
      <section class="card"><div class="toggle-row"><div><h3>Update by itself every week</h3><p>${testing
        ? "Only on Stable. On Testing, the box updates when you press Update the box."
        : "Once a week, at night, when nothing's playing: a new stable version, if there is one." + last}</p></div>
        ${testing ? "" : `<button class="switch" id="autoUpdate" role="switch" aria-checked="${s.auto_update === "weekly"}" data-auto-update="1" aria-label="Update by itself every week"></button>`}</div></section>`;
  }

  // ---- Wi-Fi: one list (Settings and the setup's Internet step), and joining from it: the password typed with the remote
  // on the TV's own keyboard, and how the joining goes, right there (the agent joins after answering; it takes a while).
  async function scanWifi() {
    wifiAt = mono();
    try { const r = await api("/box/api/action/wifi-scan", {}); wifiNets = r.networks || []; } catch (e) { wifiNets = wifiNets || []; }
    const el = $("#wifi");
    if (el) { const had = cur && el.contains(cur) ? keyOf(cur) : null; el.innerHTML = wifiRows(wifiNets, (boxInfo || {}).wifi); if (had && $(had)) focus($(had)); }
  }
  function wifiRows(nets, on) {
    if (!nets) return `<p class="small looking"><i class="spin"></i>Looking for Wi-Fi…</p>`;
    if (!nets.length) return `<p class="small">No Wi-Fi found. <b>Look again</b>, or plug in a network cable.</p>`;
    const list = nets.slice().sort((x, y) => (y.ssid === on) - (x.ssid === on) || y.signal - x.signal).slice(0, 14);
    return list.map(w => `<button class="wifi-row${w.ssid === on ? " on" : ""}" data-wifi-pick="${esc(w.ssid)}" data-secure="${w.secure ? 1 : 0}">
      <span class="bars b${Math.max(1, Math.min(4, Math.ceil(w.signal / 25)))}"><i></i><i></i><i></i><i></i></span><b>${esc(w.ssid)}</b>
      ${w.ssid === on ? `<i class="pill">Connected</i>` : w.secure ? `<small class="lock" aria-label="password">🔒</small>` : `<small>Open</small>`}</button>`).join("");
  }
  function joinWifi(ssid, secure) {
    if ((boxInfo || {}).wifi === ssid && location.hash.startsWith("#/settings")) return toast("The box is on " + ssid + " already.");
    // (the password shows as it's typed, as on other TV boxes: with a remote, each letter is a few presses away, and
    // dots hid the one that went wrong; Hide is on the keyboard)
    sheet(`<div class="kb-head">${icon("#i-wifi")}<div><h3>${esc(ssid)}</h3><p>${secure ? "Its password. Or type it on your phone: the remote's <b>Keyboard</b> tab." : "An open network: no password."}</p></div></div>
      ${secure ? `<div class="kb-field"><input class="field kb-target" id="kbText" type="text" autocomplete="off" spellcheck="false" placeholder="Password" maxlength="63">
        <span class="kb-count" id="kbCount"></span></div>
      <p class="small kb-msg" id="kbMsg" role="status"></p>${kbHtml("Join", "join", true)}`
      : `<p class="small kb-msg" id="kbMsg" role="status"></p><div class="sheet-row"><button class="btn primary" data-sheet="join">Join</button><button class="btn" data-sheet="close">Cancel</button></div>`}
      ${secure ? `<p class="kb-hint"><kbd>Back</kbd> cancels</p>` : ""}`, async a => {
      if (a !== "join") return closeSheet();
      const msg = $("#kbMsg"), btn = $(".sheet [data-sheet='join']"), pw = ($("#kbText") || {}).value || "";
      if (secure && pw.length < 8) { msg.textContent = "A Wi-Fi password has at least 8 characters."; return; }
      btn.disabled = true; msg.innerHTML = `<i class="spin"></i> Joining ${esc(ssid)}… up to a minute.`;
      let r;
      try { r = await api("/box/api/action/wifi-connect", { ssid, password: pw }); } catch (e) { r = { ok: false, message: e.message }; }
      const end = mono() + 90000;
      while (r.ok && r.pending && mono() < end) {          // how it goes: the agent's answer comes before the joining
        await new Promise(res => setTimeout(res, 1500));
        const j = ((await loadSetup()) || {}).network ? setup.network.joining : null;
        if (j && j.ssid === ssid && j.state !== "joining") r = { ok: j.state === "joined", message: j.message };
      }
      if (!$(".sheet-back")) return;
      if (r.ok && !r.pending) {
        msg.innerHTML = `<b class="okay">✓ ${esc(r.message || "Connected.")}</b>`;
        boxInfo = null; wifiNets = null;
        setTimeout(() => { closeSheet(); if (location.hash.startsWith("#/settings")) loadInfo(); else render(true); }, 1400);
        return;
      }
      btn.disabled = false;
      msg.innerHTML = `<b class="bad">${esc(r.pending ? "It's taking longer than it should. Look again in a moment." : r.message || "That didn't work.")}</b>`;
      if ($(".sheet .kb-key")) focus($(".sheet [data-kb='q']") || $(".sheet .kb-key"));
    });
    if (secure) focus($(".sheet [data-kb='q']"));
  }

  // ---- the TV's own keyboard: typing with the remote (or a controller), in any field on the box's screens. OK on a
  // field opens it; a real keyboard types as before. Letters, numbers, and the symbols passwords use.
  const KB_ROWS = ["1234567890", "qwertyuiop", "asdfghjkl@", "zxcvbnm.-_"];
  const KB_SYMS = ["1234567890", "!@#$%^&*()", "-_=+[]{};:", "'\",.<>/?~`"];
  let kbShift = false, kbSym = false;
  // The keyboard's last row ends with what the sheet is for (Join, Done), so OK is a press or two away from any key
  // instead of below the whole keyboard; `hide`: a Hide/Show key for a password.
  function kbHtml(doneLabel, doneAct, hide) {
    kbShift = false; kbSym = false;
    return `<div class="kb" role="group" aria-label="Keyboard">${KB_ROWS.map(r => `<div class="kb-row">${[...r].map(c => `<button class="kb-key" data-kb="${esc(c)}">${esc(c)}</button>`).join("")}</div>`).join("")}
      <div class="kb-row last${hide ? " with-hide" : ""}"><button class="kb-key wide" data-kb="shift">⇧ abc</button><button class="kb-key wide" data-kb="sym">#+=</button>
        <button class="kb-key space" data-kb="space">space</button><button class="kb-key wide" data-kb="bksp">⌫</button>
        ${hide ? `<button class="kb-key wide" data-kb="show">Hide</button>` : ""}
        <button class="kb-key done" data-sheet="${doneAct || "ok"}">${esc(doneLabel || "Done")}</button></div></div>`;
  }
  function kbCount() {
    const f = $(".sheet .kb-target"), c = $("#kbCount"); if (!f || !c) return;
    c.textContent = f.value.length ? f.value.length + (f.value.length === 1 ? " character" : " characters") : "";
    c.classList.toggle("short", f.value.length > 0 && f.value.length < 8);
  }
  function kbLabels() {
    const rows = kbSym ? KB_SYMS : KB_ROWS;
    $$(".kb .kb-row").slice(0, 4).forEach((row, i) => [...row.children].forEach((b, j) => {
      const c = rows[i][j], ch = kbShift && !kbSym ? c.toUpperCase() : c;
      b.dataset.kb = ch; b.textContent = ch;
    }));
    const sh = $(".kb [data-kb='shift']"); if (sh) { sh.classList.toggle("on", kbShift); sh.textContent = kbShift ? "⇧ ABC" : "⇧ abc"; }
    const sy = $(".kb [data-kb='sym']"); if (sy) { sy.classList.toggle("on", kbSym); sy.textContent = kbSym ? "ABC" : "#+="; }
  }
  function kbPress(k) {
    const f = $(".sheet .kb-target"); if (!f) return;
    if (k === "shift") { kbShift = !kbShift; return kbLabels(); }
    if (k === "sym") { kbSym = !kbSym; kbShift = false; return kbLabels(); }
    if (k === "show") { f.type = f.type === "password" ? "text" : "password"; const b = $(".sheet [data-kb='show']"); if (b) b.textContent = f.type === "password" ? "Show" : "Hide"; return; }
    if (k === "bksp") f.value = f.value.slice(0, -1);
    else if (f.value.length < (+f.maxLength > 0 ? +f.maxLength : 128)) f.value += k === "space" ? " " : k;
    kbCount(); const m = $("#kbMsg"); if (m && m.querySelector(".bad")) m.textContent = "";
    if (kbShift && k.length === 1) { kbShift = false; kbLabels(); }
  }
  function typeSheet(input) {                  // a field on a page: its keyboard in a sheet, Done puts the text back
    const label = input.getAttribute("aria-label") || input.placeholder || "Type";
    sheet(`<h3>${esc(label.split(":")[0])}</h3><div class="kb-field"><input class="field kb-target" id="kbText" value="${esc(input.value)}" maxlength="${input.maxLength > 0 ? input.maxLength : 200}"
        type="${input.type === "password" ? "password" : "text"}" spellcheck="false" autocomplete="off"></div>${kbHtml("Done", "ok", input.type === "password")}
      <p class="kb-hint"><kbd>Back</kbd> cancels</p>`, a => {
      const v = ($("#kbText") || {}).value;
      closeSheet();
      if (a === "ok" && document.contains(input)) { input.value = v; input.dataset.typed = "1"; focus(input);
        if (input.id !== "tbDomain" && input.id !== "tbToken") submit(input); }
    });
    focus($(".sheet [data-kb='q']"));
  }

  // ---- the first start: how you'll work it, the internet, Bluetooth, the box itself, your apps; then Home.
  // A new box may have nothing to press with: the phone remote (a QR code), a Bluetooth remote held in
  // pairing mode (it pairs by itself) or a keyboard's dongle all work from the first screen.
  let step = 0, savedStep = 0, picks = null, setup = null, setupTimer = 0, wifiPick = null, quietUntil = 0;
  const STEPS = ["Hello", "Internet", "Your box", "Apps"];       // (more Bluetooth devices: Settings, or Games, later)
  // The setup's apps: the few most people use, all on one screen (the App Store has the rest)
  const POPULAR = ["netflix", "youtube-tv", "prime-video", "disney-plus", "max", "hulu", "apple-tv", "spotify"];
  const ZONES = ["America/New_York", "America/Chicago", "America/Denver", "America/Phoenix", "America/Los_Angeles", "America/Anchorage",
                 "Pacific/Honolulu", "America/Toronto", "America/Mexico_City", "America/Havana", "America/Puerto_Rico", "America/Bogota",
                 "America/Lima", "America/Sao_Paulo", "America/Argentina/Buenos_Aires", "Europe/London", "Europe/Dublin", "Europe/Madrid",
                 "Europe/Paris", "Europe/Berlin", "Europe/Rome", "Europe/Athens", "Europe/Moscow", "Africa/Lagos", "Africa/Johannesburg",
                 "Asia/Dubai", "Asia/Kolkata", "Asia/Shanghai", "Asia/Tokyo", "Australia/Sydney", "Pacific/Auckland", "UTC"];
  const BT_ICON = { remote: "📺", controller: "🎮", keyboard: "⌨", mouse: "🖱", audio: "🎧", other: "•" };
  const qrMade = new Map();                     // (the same few codes, asked for every 2.5 s: made once each)
  function qr(text) {
    if (!window.qrcode || !text) return "";
    if (!qrMade.has(text)) {
      const q = window.qrcode(0, "M"); q.addData(text); q.make();
      if (qrMade.size > 12) qrMade.clear();
      qrMade.set(text, q.createSvgTag({ cellSize: 4, margin: 2, scalable: true }));
    }
    return qrMade.get(text);
  }
  let setupFails = 0, setupAt = 0;
  async function loadSetup(scan) {
    try { setup = await api("/box/api/setup" + (scan ? "?scan=1" : "")); setupFails = 0; setupAt = mono(); } catch (e) { setupFails++; /* the agent is restarting */ }
    return setup;
  }
  // The time by the box's helper, in seconds, for "how long ago" against the times it sends (a join, a phone's last
  // look): its own steady clock, carried on from its last answer. Never this page's Date.now(): a new card's clock is
  // weeks behind until the box is first online, then set right in one step, seconds after it joins the home Wi-Fi.
  // "Joined a moment ago" turned into "a month ago", and the setup's last step into the plain code, on a real Pi 3.
  const boxNow = () => setup && setup.now ? setup.now + (mono() - setupAt) / 1000 : Date.now() / 1000;
  function setupLive() {                         // the parts that change by themselves, redrawn in place
    clearTimeout(setupTimer);
    if (!location.hash.startsWith("#/welcome") && !location.hash.startsWith("#/settings") && location.hash !== "#/games") return;
    setupTimer = setTimeout(async () => {
      if (resting) return setupLive();                             // (a game has the TV: nothing to keep fresh)
      await loadSetup(location.hash.startsWith("#/welcome") && step === 0 || btLooking > mono());
      autoStep();
      for (const [id, part] of [["phoneBox", phoneBox], ["btList", btList], ["netState", netState], ["setupPower", setupPower]]) {
        const el = $("#" + id); if (!el) continue;                 // (only what's on the screen is made)
        const html = part(); if (el.dataset.html === html) continue;
        const had = cur && el.contains(cur) ? keyOf(cur) : null;
        el.innerHTML = html; el.dataset.html = html;
        if (had && $(had)) focus($(had));
      }
      setupLive();
    }, 2500);
  }
  function phoneBox() {
    const r = (setup || {}).remote;
    if (!r) return setupFails > 3 ? `<p class="small">The box's helper isn't answering yet. If this stays, restart the box (unplug it for a moment).</p>`
      : `<p class="small looking"><i class="spin"></i>Getting ready…</p>`;
    const hs = r.hotspot;
    const n = (setup || {}).network || {}, sec = (setup || {}).secure || {}, now = boxNow();
    const j = n.joining && now - n.joining.at < 600 ? n.joining : null;
    const waiting = text => `<p class="small looking"><i class="spin"></i><span>${text}</span></p>`;
    // joining a home Wi-Fi: the codes for its own Wi-Fi are about to stop working, so none shows. (First: between its
    // own Wi-Fi and yours the box has no address for a moment, which isn't "no network yet, making its own".)
    // From here to the last code the TV says one thing at a time: joining, then "the box is on your Wi-Fi" (what
    // happened) with the last code as soon as it's ready (what to do next), then "your phone is the remote".
    const onWifi = j && j.state === "joined" ? `<p class="okay on-wifi">✓ The box is on <b>${esc(j.ssid)}</b></p>` : "";
    if (j && j.state === "joining") return codeSteps(2) + waiting(`The box is joining <b>${esc(j.ssid)}</b>: looking for it, then connecting. Up to a minute.`);
    if (!r.url && j && j.state === "joined" && now - j.at < 120)
      return codeSteps(3) + onWifi + waiting("Getting the last code ready for your phone… a few seconds.");
    if (!r.url && j && j.state === "failed" && now - j.at < 120)
      return codeSteps(2) + `<p class="small"><b>${esc(j.message || "That didn't work.")}</b></p>` + waiting("The box's own Wi-Fi is coming back, so your phone can try again…");
    if (!r.url && r.problem) return `<p class="small"><b>The box couldn't make its own Wi-Fi for your phone.</b> It tries again by itself.</p>
      <p class="small">The quickest way on: <b>plug a network cable</b> from your router into the box, and the code to scan shows here.
      Or plug in a USB keyboard and press <b>Start</b>, then choose your Wi-Fi.</p><p class="small">(${esc(r.problem)})</p>`;
    if (!r.url) return `<p class="looking small"><i class="spin"></i>No network yet: in a few seconds the box makes its own Wi-Fi, and a code to scan shows here.</p>`;
    // where a phone types the code instead: the box's own address at home, never the relay's (which takes only the QR
    // code from the internet); with only the relay's known, no typing line
    const address = r.home_url ? esc(r.home_url.replace(/^http:\/\//, "")) : "";
    // without a cable or Wi-Fi: one code at a time, each gone once its step is done
    if (hs) return setupCodes(r, hs, n, address, waiting, j);
    const fresh = j && j.state === "joined" && now - j.at < 600;
    // just joined: the secure (https) code follows within seconds (the box asks every 5 seconds), so not the plain one
    // first and then a swap under the phone's camera. A minute at most: with the Sofa Box service out of reach, the
    // plain code is the way on (it was five minutes with no code at all).
    if (fresh && now - j.at < 60 && !/^https:/.test(r.url) && (sec.state === "working" || sec.state === "error"))
      return codeSteps(3) + onWifi + waiting("Getting the last code ready for your phone… a few seconds.");
    const open = r.home_at && now - r.home_at < 15;              // a remote open on the home Wi-Fi now
    // the setup's first screen, and the phone is the remote: nothing left to scan (autoStep goes on from here)
    if (open && data.welcomed === false && location.hash.startsWith("#/welcome") && step === 0)
      return codeSteps(4) + `<p class="okay big">✓ Your phone is the remote, and the box is online.</p>`;
    const mine = fresh && n.from_phone && now - n.from_phone < 900;   // the phone that gave the box its Wi-Fi
    return (fresh ? codeSteps(3) : "") + qrRow(r.pair_url, `${fresh ? onWifi : ""}
      <b>${mine ? "Last step: scan this with your phone's camera" : fresh ? "Scan this with your phone's camera to use it as the remote" : "Scan with your phone's camera"}</b>${mine
        ? `<small>It keeps your phone as the remote.${/^https:/.test(r.url) ? " (Nothing to scan if the Setup Assistant carried on by itself on your phone.)" : ""}</small>`
        : address ? `<small>or open <b>${address}</b> and type <b>${esc(r.code)}</b>${r.word && !fresh ? `; away from home, type <b>${esc(r.word)}</b>` : ""}</small>` : ""}
      ${open ? `<p class="okay small">✓ Your phone is the remote</p>` : waiting(mine ? "Waiting for your phone…" : "Waiting for your phone to scan this…")}
      ${/^https:/.test(r.url) ? "" : `<p class="small">iPhone says it isn't secure? Settings → Apps → Safari → turn off <b>Not Secure Connection Warning</b>.</p>`}`);
  }
  // A code to scan with what to do beside it (not under it: the setup's first step fits on the TV)
  const qrRow = (text, beside) => `<div class="qr-row"><span class="qr big">${qr(text)}</span><div class="qr-text">${beside}</div></div>`;
  // The phone's way in at the setup, as steps: join the box's Wi-Fi, open the remote, give the box your Wi-Fi, keep
  // the remote (a new code once it's on your Wi-Fi). Each shows only its own code, and says what the box waits for.
  // (the phone's side is the Sofa Setup Assistant: it connects to the box, opens, takes your Wi-Fi, then stays as the remote)
  const CODE_STEPS = ["Connect your phone", "Open the Setup Assistant", "Choose your Wi-Fi", "Keep the remote"];
  let codesShown = null, joinedAt = 0;                      // "wifi" | "remote", shown again on request for a minute
  function codeSteps(at) {
    return `<ol class="code-steps">${CODE_STEPS.map((t, i) => `<li class="${i < at ? "done" : i === at ? "on" : ""}"><em>${i < at ? "✓" : i + 1}</em>${t}</li>`).join("")}</ol>`;
  }
  function setupCodes(r, hs, n, address, waiting, j) {
    const now = boxNow(), asked = codesShown && codesShown.until > mono() ? codesShown.which : null;
    const remote = n.phone_at && now - n.phone_at < 15;      // a remote open on a phone on the box's Wi-Fi
    const joined = (n.clients || 0) > 0;                      // a phone (or something) on the box's Wi-Fi
    if (!joined) joinedAt = 0; else if (!joinedAt) joinedAt = now;
    const stage = asked || (remote ? "details" : joined ? "remote" : "wifi");
    // a home Wi-Fi that didn't take (a wrong password, most often): the box's own Wi-Fi is back, and the TV keeps
    // saying why, with what to do about it. (It said so only until its own Wi-Fi was back, a few seconds.)
    const failed = j && j.state === "failed" && now - j.at < 300 ? `<p class="small bad join-failed"><b>✗ ${esc(j.message || "That didn't work.")}</b></p>` : "";
    // (the phone's sign-in sheet opens the Setup Assistant by itself on most phones, but not all: one that has been on
    // this Wi-Fi before may not, so its code shows at once rather than after a wait for a sheet that may never come)
    if (stage === "wifi") return codeSteps(0) + qrRow(hs.wifi_qr, `${failed}
      <b>${failed ? "The box's own Wi-Fi is back. Scan this to connect your phone to it again" : "Scan with your phone's camera: it connects your phone to the box"}</b><small>(the box's own Wi-Fi, ${esc(hs.ssid)} · password ${esc(hs.password)})</small>
      ${waiting("Waiting for your phone to join…")}`);
    if (stage === "remote") return codeSteps(1) + qrRow(r.pair_url, `${failed}
      ${joined ? `<p class="okay">✓ Your phone is on the box's Wi-Fi</p>` : ""}
      <b>Scan this: the Sofa Setup Assistant opens on your phone</b><small>${joined ? "(if a <b>Sofa Box</b> sheet opened by itself, carry on there instead)" : ""}${joined && address ? " · " : ""}${address ? `or open ${address} and type ${esc(r.code)}` : ""}</small>
      ${waiting("Waiting for the Setup Assistant to open on your phone…")}<button class="mini" data-codes="wifi">Show the Wi-Fi code again</button>`);
    return codeSteps(2) + (failed ? failed + `<p class="small">On your phone: put the password right, then <b>Join</b>.</p>`
      : `<p class="okay big">✓ The Setup Assistant is open on your phone</p>
      <p class="small">On your phone: pick your home Wi-Fi, type its password, <b>Join</b>.</p>`) + `
      ${waiting("Waiting for your Wi-Fi details…")}<button class="mini" data-codes="remote">Show the remote's code again</button>`;
  }
  function secureLine() {                // the phone remote over https: through the relay (or the box's own certificate)
    const sec = (setup || {}).secure;
    if (!sec) return "";
    if (sec.relay) {
      const what = { ready: `on, through <b>${esc(sec.where || "the Sofa Box service")}</b>: phones open it from anywhere`,
        working: "connecting to the Sofa Box service…", error: "the Sofa Box service can't be reached now; the box keeps trying, and phones at home use plain http:// meanwhile",
        off: "off" }[sec.state] || "";
      return `<p class="small"><b>Secure phone remote:</b> ${what}. A secure (https) address for the remote, for any phone, at home or away. Your phone's taps and typing pass through the Sofa Box service on their way to the box (what you tap and type isn't kept), and it still needs the code on the TV.
        <button class="mini" data-secure="${sec.state === "off" ? 1 : 0}">${sec.state === "off" ? "Switch on" : "Switch off"}</button></p>`;
    }
    const what = { ready: `on, at <b>${esc(sec.name || "")}</b>`, working: "getting the box its name and certificate…",
      router: "on, but this router won't let the box's name point at it (\"DNS rebinding protection\"), so the remote stays plain http://",
      error: "the certificate service can't be reached now; the box tries again by itself, and the remote stays plain http:// meanwhile",
      off: "off" }[sec.state] || "";
    return `<p class="small"><b>Secure phone remote:</b> ${what}. It's for phones whose browser only opens secure (https) pages. The box gets its own name and certificate from the Sofa Box certificate service, sending only the random id it was given, its address on this network and the request for its certificate.
      <button class="mini" data-secure="${sec.state === "off" ? 1 : 0}">${sec.state === "off" ? "Switch on" : "Switch off"}</button></p>`;
  }
  let btLooking = 0;
  function btList() {
    const b = (setup || {}).bluetooth || { devices: [] };
    const rows = b.devices.map(d => `<button class="bt-row${d.paired ? " paired" : ""}" data-bt="${esc(d.mac)}"><span class="bt-ic">${BT_ICON[d.kind] || "•"}</span>
      <span><b>${esc(d.name)}</b><small>${d.state === "pairing" ? "Pairing…" : d.paired ? (d.connected ? "Connected" : "Paired") : d.state === "failed" ? "Didn't pair: put it in pairing mode, then OK" : "OK to pair"}</small></span>
      ${d.paired ? `<i class="pill">✓</i>` : ""}</button>`).join("");
    return (rows || (b.scanning ? "" : `<p class="small">Nothing found yet.</p>`)) + (b.scanning ? `<p class="small looking"><i class="spin"></i>Looking for devices in pairing mode…</p>` : "");
  }
  // The Pi short of power, at the setup (Home says it once the setup is done): a weak supply shows in the first minutes,
  // when the Wi-Fi chip starts sending, and the box can freeze or restart in the middle of the setup because of it.
  function setupPower() {
    const p = (setup || {}).power;
    return p ? `<div class="power-note ${esc(p.kind)}" role="status"><svg viewBox="0 0 24 24" aria-hidden="true">${POWER_ICON[p.kind] || POWER_ICON.power}</svg>
      <p><b>${esc(p.title)}.</b> ${esc(p.text)}</p></div>` : "";
  }
  function netState() {
    const n = (setup || {}).network || {};
    const j = n.joining && boxNow() - n.joining.at < 600 ? n.joining : null;   // a home Wi-Fi it was just asked to join
    if (j && j.state === "joining") return `<p class="small looking"><i class="spin"></i><span>Joining <b>${esc(j.ssid)}</b>… It takes up to a minute.
      A phone on the box's own Wi-Fi goes back to yours now: when this says connected, scan the new code here.</span></p>`;
    const failed = j && j.state === "failed" ? `<p class="small"><b>${esc(j.message)}</b> ${n.hotspot ? `The box's own Wi-Fi (${esc(n.hotspot.ssid)}) is back:
      your phone can join it again with code 1 on the first screen, or pick the Wi-Fi again below.` : "Pick it again below."}</p>` : "";
    // just joined: the phone that was on the box's own Wi-Fi needs the box's new address, so the code is right here
    const rescan = j && j.state === "joined" && (setup || {}).remote && setup.remote.url ? `<div class="qr-again">${phoneBox()}
      <small>Your phone again: scan this code (the box is on your Wi-Fi now).</small></div>` : "";
    return failed + (n.wired ? `<p class="okay big">✓ Connected with a cable</p>` : n.wifi ? `<p class="okay big">✓ Connected to ${esc(n.wifi)}</p>${rescan}`
      : n.hotspot ? `<p class="small">On its own Wi-Fi for now (${esc(n.hotspot.ssid)}). Pick your home Wi-Fi below, or on your phone (Wi-Fi tab).</p>` : `<p class="small">Not connected yet.</p>`);
  }
  // The setup goes on by itself once a step is done: the phone has the remote on your Wi-Fi (Hello's four codes), or
  // the box got online at the Internet step. Only when it happens there (not on coming back to a step done already).
  const notYet = {};
  function autoStep() {
    if (!location.hash.startsWith("#/welcome") || data.welcomed !== false || $(".sheet-back") || $(".auto-next")) return;
    const n = (setup || {}).network || {}, r = (setup || {}).remote || {}, now = boxNow();
    const online = !!(n.wired || n.wifi);
    // (a phone with the remote on the home network: the box is on it too)
    const done = step === 0 ? !r.hotspot && !!r.home_at && now - r.home_at < 15 : step === 1 ? online : false;
    if (!done) { if (step <= 1) notYet[step] = true; return; }
    if (!notYet[step]) return;
    notYet[step] = false;
    const from = step, body = $(".setup-body");
    if (body) body.insertAdjacentHTML("beforeend", from === 0 ? `<p class="lede auto-next">Next: your box…</p>`   // (its ✓ line is in the phone's box)
      : `<p class="okay big auto-next">✓ Online. Next: your box…</p>`);
    setTimeout(() => { if (location.hash.startsWith("#/welcome") && step === from) { step = 2; render(); } }, 1800);   // (focus: Next)
  }
  function viewWelcome() {
    document.documentElement.classList.add("setup");
    if (data.welcomed === false && step !== savedStep) {           // (kept on the box: a restart goes on from here)
      savedStep = step; api("/box/api/settings", { setup_step: step }).catch(() => {});
    }
    if (!setup) { loadSetup(true).then(() => render(true)); }
    setupLive();
    const steps = `<div class="setup-steps">${STEPS.map((n, i) => `<i class="${i < step ? "done" : i === step ? "on" : ""}"><em>${i < step ? "✓" : i + 1}</em><b>${n}</b></i>`).join("")}</div>`;
    const top = `<div class="setup-top"><span class="setup-brand">${icon("#mark")}<b>Sofa</b><span>Box</span></span>${steps}</div>`;
    const online = !!(setup && setup.network && (setup.network.wired || setup.network.wifi));   // Start skips Internet then
    const nav = (back, next, label) => `<div class="setup-nav">${back ? `<button class="btn" data-step="${step === 2 && online ? 0 : step - 1}">Back</button>` : "<span></span>"}
      <div class="setup-power" id="setupPower">${setupPower()}</div><button class="btn primary big" ${next}>${label}</button></div>`;
    if (step === 0) return `<div class="setup view-in">${top}<div class="setup-body hello">
        <div class="hello-head"><h1>Let's set up your Sofa Box.</h1><p>About two minutes. Use whatever's in your hand.</p></div>
        <div class="ways">
          <section class="way phone"><h3>${icon("#i-phone")}With your phone<i class="pill">Easiest</i></h3><div id="phoneBox">${phoneBox()}</div></section>
          <div class="ways-side">
            <section class="way"><h3>${icon("#i-remote")}A remote or controller</h3>
              <p><b>Fire TV remote:</b> hold <b>Home</b> for 10 seconds. <b>Controller:</b> its pairing mode. Either pairs by itself.</p>
              <div id="btList" class="bt-list small-list">${btList()}</div></section>
            <section class="way"><h3>${icon("#i-keyboard")}A keyboard</h3><p>Plug its USB dongle into the box, then press <b>Enter</b>.</p></section>
          </div>
        </div></div>${nav(false, `data-step="${online ? 2 : 1}"`, "Start")}</div>`;
    if (step === 1) {
      const n = (setup || {}).network || {};
      const nets = (n.networks || []).slice(0, 12);
      return `<div class="setup view-in">${top}<div class="setup-body"><h1>Internet</h1>
        <div id="netState">${netState()}</div>
        ${n.wired || n.wifi ? "" : `<div class="wifi-list" id="wifi">${wifiRows(nets.length ? nets : wifiNets, null)}</div>
          <p class="small">Pick yours: its password goes in with the remote, or from your phone (the remote's <b>Keyboard</b> tab).
            <button class="mini" data-wifi-rescan="1">Look again</button></p>`}
        </div>${nav(true, `data-step="2"`, n.wired || n.wifi ? "Next" : "Skip for now")}</div>`;
    }
    if (step === 2) {
      const sz = (setup || {}).timezone || "UTC";
      return `<div class="setup view-in">${top}<div class="setup-body"><h1>Your box</h1>
        <div class="box-grid"><section><h3>Its name</h3><p class="small">On the boot screen, and to phones looking for it.</p>
            <div class="add-site"><input class="field" id="boxName" aria-label="The box's name" maxlength="30" value="${esc((setup || {}).name || "")}" placeholder="Living room"><button class="btn" data-save-name="1">Save</button></div>
          <h3>Time zone</h3><p class="small">${(setup || {}).tz_set ? "Set" + (sz ? ": <b>" + esc(sz.replace(/_/g, " ")) + "</b>" : "") + ". " : ""}${(setup || {}).tz_set ? "" : "Your phone sets it when it connects. Or pick:"}</p>
            <div class="choices zones">${ZONES.map(z => `<button class="choice" data-tz="${z}" aria-pressed="${z === sz}">${esc(z.split("/").pop().replace(/_/g, " "))}</button>`).join("")}</div></section>
          <section><h3>Its look</h3><div class="themes two">${THEMES.map(t => `<button class="theme" data-theme-pick="${t[0]}" aria-pressed="${data.theme === t[0]}" style="--sw-bg:${t[2]};--sw-a:${t[3]};--sw-a2:${t[4]}"><i></i><b>${t[1]}</b></button>`).join("")}</div></section></div>
        </div>${nav(true, `data-step="3"`, "Next")}</div>`;
    }
    if (!storeData) { api("/box/api/store").then(st => { storeData = st; render(true); }).catch(() => {}); return `<div class="setup view-in">${top}<div class="setup-body"><h1>Your apps</h1><p class="lede">Loading…</p></div></div>`; }
    const all = storeData.sections.flatMap(x => x.apps), have = new Set(data.apps.map(a => a.id));
    if (!picks) picks = new Set(all.filter(e => have.has(e.id)).map(e => e.id));
    const list = POPULAR.map(id => all.find(e => e.id === id)).filter(Boolean);
    return `<div class="setup view-in">${top}<div class="setup-body"><h1>What do you watch?</h1>
      <p class="lede">Pick the ones you use: they go on Home, ready to sign in. Sofa and free Live TV are there already; the App Store has many more, any time.</p>
      <div class="pick-grid">${list.map(e => `<button class="tile app pick${picks.has(e.id) ? " on" : ""}" style="--c:${esc(e.color)}" data-pick="${esc(e.id)}" aria-pressed="${picks.has(e.id)}">
        <i class="tick">${icon("#i-check")}</i><span class="ic${icCls(e)}">${appIcon(e)}</span><b>${esc(e.name)}</b></button>`).join("")}</div>
      </div>${nav(true, `data-done="1"`, (n => n ? "Add " + n + " and finish" : "Finish")([...picks].filter(id => !have.has(id)).length))}</div>`;
  }

  // ---------------------------------------------------------------- sheets (menus over the page)
  let sheetHandler = null, sheetReturn = null;
  function sheet(html, handler) {
    closeSheet();
    sheetReturn = cur;
    const back = document.createElement("div"); back.className = "sheet-back";
    back.innerHTML = `<div class="sheet">${html}</div>`;
    back.addEventListener("click", e => { if (e.target === back) closeSheet(); });
    document.body.appendChild(back);
    sheetHandler = handler;
    focus($(".sheet button, .sheet input", back));
  }
  function closeSheet() {
    const s = $(".sheet-back"); if (!s) return false;
    s.remove(); sheetHandler = null;
    if (sheetReturn && document.contains(sheetReturn)) focus(sheetReturn);
    return true;
  }
  function askText(label, value, then) {
    sheet(`<h3>${esc(label)}</h3><div class="kb-field"><input class="field kb-target" id="sheetText" value="${esc(value)}" spellcheck="false" autocomplete="off"></div>${kbHtml("OK", "ok")}
      <p class="kb-hint"><kbd>Back</kbd> cancels</p>`,
      a => { if (a === "ok") then($("#sheetText").value); else closeSheet(); });
    focus($(".sheet [data-kb='q']"));
  }
  function confirmSheet(text, then) {
    sheet(`<h3>${esc(text)}</h3><button class="btn danger" data-sheet="yes">Yes</button><button class="btn" data-sheet="close">No</button>`, a => { if (a === "yes") then(); else closeSheet(); });
  }
  function pickPlace(then) {
    sheet(`<h3>Move to</h3>${(roots || []).filter(r => r.id !== filesAt.root).map(r => `<button class="btn" data-sheet="${esc(r.id)}">${esc(r.name)}</button>`).join("")}<button class="btn" data-sheet="close">Cancel</button>`,
      a => { if (a === "close") closeSheet(); else then(a); });
  }
  function appMenu(id) {
    const a = data.apps.find(x => x.id === id); if (!a) return;
    const i = data.apps.indexOf(a);
    sheet(`<h3>${esc(a.name)}</h3><button class="btn primary" data-sheet="open">Open</button>
      ${i > 0 ? `<button class="btn" data-sheet="left">Move left</button>` : ""}${i < data.apps.length - 1 ? `<button class="btn" data-sheet="right">Move right</button>` : ""}
      <button class="btn" data-sheet="hide">Hide from Home</button>${a.kind === "web" ? `<button class="btn danger" data-sheet="remove">Remove</button>` : ""}
      <button class="btn" data-sheet="close">Cancel</button>`, async act => {
      closeSheet();
      if (act === "open") openApp(a);
      else if (act === "left" || act === "right") await moveApp(id, act === "left" ? -1 : 1);
      else if (act === "hide") await hideApp(id);
      else if (act === "remove") { await api("/box/api/apps/remove", { id }); toast(a.name + " is off Home."); await loadApps(); render(true); }
    });
  }
  async function moveApp(id, by) {
    const ids = data.apps.map(a => a.id), i = ids.indexOf(id), j = i + by;
    if (j < 0 || j >= ids.length) return;
    [ids[i], ids[j]] = [ids[j], ids[i]];
    await api("/box/api/apps/arrange", { order: ids }); await loadApps(); render(true);
    focus($(`[data-app="${CSS.escape(id)}"], [data-move="${CSS.escape(id)}"][data-by="${by}"]`));
  }
  async function hideApp(id) {
    const hidden = data.apps.filter(a => a.hidden).map(a => a.id);
    const now = hidden.includes(id) ? hidden.filter(x => x !== id) : hidden.concat(id);
    await api("/box/api/apps/arrange", { hidden: now }); await loadApps(); render(true);
  }

  // ---------------------------------------------------------------- what the box is made of, and the TV's own tracking
  // Two pages drawn from data files beside this one: Credits and licences (Settings → This box → About; credits.json,
  // which the tests check against the games and the packages the box installs) and Your TV's own tracking (Settings →
  // Help; tv-tracking.json, each TV maker's own steps). OK on a line shows the rest, with its page as a code to scan.
  let credits = null, tvTrack = null;
  async function pageJson(name) {
    const r = await fetch("/box/home/" + name + ".json", { cache: "no-cache" });
    if (!r.ok) throw new Error("That page didn't load. Try again in a moment.");
    return r.json();
  }
  function viewCredits() {
    if (!credits) {
      pageJson("credits").then(c => { credits = c; if (location.hash.startsWith("#/credits")) render(true); }).catch(e => toast(e.message));
      return `<h1 class="page">Credits and licences</h1><p class="lede">Loading…</p>`;
    }
    const tags = p => p.game || p.free === false ? `<span class="tags">${p.game ? `<i class="tag">${p.on_card === false ? "Get more games" : "On the box"}</i>` : ""}${
      p.free === false ? `<i class="tag warn">${p.game ? "Its data isn't free software" : "Not open source"}</i>` : ""}</span>` : "";
    return `<div class="view-in credits"><h1 class="page">Credits and licences</h1><p class="lede">${esc(credits.about)}</p>
      ${credits.groups.map(g => `<h2 class="row-title">${esc(g.name)}</h2><div class="credit-list">${g.parts.map((p, i) => `<button class="credit" id="cr-${esc(g.id)}-${i}" data-credit="${esc(g.id)}/${i}">
          <b>${esc(p.name)}${p.shown_as ? ` <em>${esc(p.shown_as)}</em>` : ""}</b><small>${esc(p.what)}</small><span class="lic">${esc(p.licence)}</span>${tags(p)}</button>`).join("")}</div>`).join("")}
      <p class="small">${esc(credits.more)}</p></div>`;
  }
  function creditSheet(key) {
    const [gid, i] = String(key).split("/"), g = credits && credits.groups.find(x => x.id === gid), p = g && g.parts[+i];
    if (!p) return;
    sheet(`<h3>${esc(p.name)}</h3>${p.shown_as ? `<p class="sheet-note">${esc(p.shown_as)}</p>` : ""}
      <dl class="facts credit-facts"><dt>On the box</dt><dd>${esc(p.what)}</dd><dt>By</dt><dd>${esc(p.by)}</dd><dt>Licence</dt><dd>${esc(p.licence)}</dd>
        ${p.note ? `<dt>Good to know</dt><dd>${esc(p.note)}</dd>` : ""}</dl>
      ${qrRow(p.source, `<b>${p.free === false ? "Where it comes from" : "Its source code"}</b><small class="addr">${esc(p.source.replace(/^https?:\/\//, ""))}</small>
        <small>Scan it with your phone's camera to open it there.</small>`)}
      <div class="sheet-row"><button class="btn" data-sheet="close">Close</button></div>`, () => closeSheet());
  }
  function viewTvTracking() {
    if (!tvTrack) {
      pageJson("tv-tracking").then(t => { tvTrack = t; if (location.hash.startsWith("#/tv-tracking")) render(true); }).catch(e => toast(e.message));
      return `<h1 class="page">Your TV's own tracking</h1><p class="lede">Loading…</p>`;
    }
    const t = tvTrack;
    return `<div class="view-in tv-track"><h1 class="page">Your TV's own tracking</h1><p class="lede">${esc(t.about)}</p>
      <div class="grid brands">${t.brands.map(b => `<button class="tile brand" id="tv-${esc(b.id)}" data-tv-brand="${esc(b.id)}"><b>${esc(b.name)}</b><small>${esc(b.kind)}</small></button>`).join("")}</div>
      <p class="small caveat">${esc(t.caveat)}</p>
      <section class="card"><h3>${esc(t.offline.title)}</h3><p>${esc(t.offline.text)}</p></section></div>`;
  }
  function tvSheet(id) {
    const b = tvTrack && tvTrack.brands.find(x => x.id === id);
    if (!b) return;
    const page = i => { const s = b.sources[i], el = $("#tvPage"); if (!s || !el) return;
      el.innerHTML = qrRow(s.url, `<b>${esc(s.title)}</b><small>Scan it with your phone's camera to read it there.</small>`);
      $$(".sheet [data-sheet^='page:']").forEach(x => x.setAttribute("aria-pressed", x.dataset.sheet === "page:" + i)); };
    sheet(`<h3>${esc(b.name)}</h3><p class="sheet-note">${esc(b.kind)}</p>
      <ol class="tv-steps">${b.steps.map(s => `<li>${esc(s)}</li>`).join("")}</ol>
      ${b.note ? `<p class="small">${esc(b.note)}</p>` : ""}<p class="small">${esc(tvTrack.caveat.split(". ")[0])}.</p>
      <div id="tvPage" class="tv-page"></div>
      ${b.sources.length > 1 ? `<div class="choices">${b.sources.map((s, i) => `<button class="choice" data-sheet="page:${i}">${esc(s.title)}</button>`).join("")}</div>` : ""}
      <div class="sheet-row"><button class="btn" data-sheet="close">Close</button></div>`, a => { if (a.startsWith("page:")) page(+a.slice(5)); else closeSheet(); });
    page(0);
  }

  // ---------------------------------------------------------------- the remote, the keyboard, the mouse
  let cur = null;
  // The phone remote's way in, as a sheet over Home: a phone without a sign-in is waiting (the agent brings Home
  // forward and calls sofaPhoneWaiting), or Menu on Home. The code to scan, the four numbers for home and the eight
  // letters for anywhere; it goes when the phone is in (sofaPhonePaired) or with Back.
  let phoneSheetOn = false;
  async function phoneSheet() {
    const st = await loadSetup(), r = st && st.remote;
    if (!r || !r.pair_url) return toast("The box isn't on a network yet: the phone remote needs one.");
    const home = r.home_url ? esc(r.home_url.replace(/^https?:\/\//, "")) : "";
    sheet(`<h3>Your phone as the remote</h3><div class="qr-row phone-qr"><span class="qr big">${qr(r.pair_url)}</span><div class="qr-text">
        <p><b>Scan this with your phone's camera.</b></p>
        ${home ? `<small>At home: open <b>${home}</b> and type <b class="code">${esc(r.code)}</b></small>` : ""}
        ${r.word ? `<small>Anywhere: type <b class="code">${esc(r.word)}</b> on the remote's page</small>` : ""}</div></div>
      <button class="btn primary" data-sheet="close">Done</button>`, () => closeSheet());
    phoneSheetOn = true;
  }
  window.sofaPhoneWaiting = () => phoneSheet();
  window.sofaPhonePaired = name => { if (phoneSheetOn && $(".phone-qr")) closeSheet(); phoneSheetOn = false; toast((name || "Your phone") + " is a remote now."); };
  // Home, pressed anywhere (the agent calls this when the remote's Home brings Home forward): no sheet left open, and
  // Home's own first page
  window.sofaHomeKey = () => { closeSheet(); if (location.hash !== "#/") location.hash = "#/"; };
  const focusables = () => {
    const sheetEl = $(".sheet");
    if (sheetEl) return $$("button:not([disabled]), input", sheetEl);
    return $$(".tabs a, .top-extra button").concat($$("#view button:not([disabled]), #view input, #view a[href]"));
  };
  function focus(el) {
    if (!el) return;
    const prev = cur;
    if (cur) cur.classList.remove("f");
    cur = el; el.classList.add("f");
    if (el.tagName === "INPUT") el.focus({ preventScroll: true }); else { if (document.activeElement && document.activeElement.tagName === "INPUT") document.activeElement.blur(); el.focus({ preventScroll: true }); }
    reveal(el, prev);
    sptShelf(el);
    if (el.dataset.store) storeDetail(el.dataset.store);
    // Settings: the list's highlight moves at once; the pane beside it follows once that has been drawn. (On a slow
    // board both could land in one frame, the highlight waiting for a whole new pane to be laid out and drawn.)
    if (el.dataset.setTab) { clearTimeout(setTabTimer); setTabTimer = setTimeout(() => afterFrame(() => { if (cur === el) showTab(el.dataset.setTab); }), 110); }
  }
  // After the frame that's on its way has been drawn: the next frame's start but one. (A page that isn't in front gets
  // no frames: then after a moment, all the same.)
  function afterFrame(fn) {
    let done = false;
    const go = () => { if (!done) { done = true; fn(); } };
    requestAnimationFrame(() => requestAnimationFrame(go));
    setTimeout(go, 300);
  }
  // Scrolling the way a TV's home screen does, smoothly (it's the compositor's work, light even on a Pi 3): a new row
  // comes up under the top bar with its title, the same place every time; along a row, the next tile peeks in;
  // anything else just clears the top bar and the hints at the bottom.
  function reveal(el, prev) {
    const how = { behavior: "smooth" };
    if (el.closest(".sheet, .viewer")) return el.scrollIntoView(Object.assign({ block: "nearest", inline: "nearest" }, how));
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
    const rail = el.closest(".rail");
    if (rail) {
      const r = rail.getBoundingClientRect(), b = el.getBoundingClientRect(), pad = Math.min(r.width * .12, 9 * rem);
      const dx = b.left < r.left + pad ? b.left - r.left - pad : b.right > r.right - pad ? b.right - r.right + pad : 0;
      if (Math.abs(dx) > 1) rail.scrollBy(Object.assign({ left: dx }, how));
    }
    if (el.closest(".spt")) {                                                            // Spotlight: the row in focus on its line
      const rows = $("#sptRows"), row = el.closest(".spt-row");
      if (rows && row && Math.abs(rows.scrollTop - row.offsetTop) > 1) rows.scrollTo(Object.assign({ top: row.offsetTop }, how));
      return;
    }
    if (!el.closest("#view")) return;
    if (el.closest(".set-nav")) { if (scrollY > 0) window.scrollTo(Object.assign({ top: 0 }, how)); return; }    // (it stays put: sticky)
    const bar = $(".top"), top = (bar && getComputedStyle(bar).display !== "none" ? bar.getBoundingClientRect().bottom : 0) + .6 * rem;
    const hint = $("#hint"), bottom = innerHeight - (hint && getComputedStyle(hint).display !== "none" ? hint.offsetHeight : 0) - .6 * rem;
    if (el.closest(".mast")) {                                                            // Home's top: all the way up
      if (scrollY > 0) window.scrollTo(Object.assign({ top: 0 }, how));
      return;
    }
    if (rail && prev && prev.closest && prev.closest(".rail") === rail) return;          // along the same row
    const title = rail && rail.previousElementSibling && rail.previousElementSibling.classList.contains("row-title") ? rail.previousElementSibling : null;
    const box = (title || rail || el).getBoundingClientRect(), end = (rail || el).getBoundingClientRect().bottom;
    const dy = rail ? box.top - top : box.top < top ? box.top - top : end > bottom ? Math.min(end - bottom, box.top - top) : 0;
    if (Math.abs(dy) > 1) window.scrollBy(Object.assign({ top: dy }, how));
  }
  function move(dx, dy) {
    const list = focusables().filter(e => e.offsetParent !== null);
    if (!cur || !document.contains(cur) || !list.includes(cur)) return focus(list.find(e => e.closest("#view")) || list[0]);
    const a = cur.getBoundingClientRect(), ax = a.left + a.width / 2, ay = a.top + a.height / 2;
    const nearest = among => {
      let best = null, bestScore = Infinity;
      among.forEach(el => {
        if (el === cur) return;
        const b = el.getBoundingClientRect(), bx = b.left + b.width / 2, by = b.top + b.height / 2;
        const along = dx ? (bx - ax) * dx : (by - ay) * dy, across = dx ? Math.abs(by - ay) : Math.abs(bx - ax);
        if (along <= 4) return;
        const score = along + across * 2.4;
        if (score < bestScore) { bestScore = score; best = el; }
      });
      return best;
    };
    // Within the page first: the top bar stays on screen while rows above have scrolled away, and Up from a row
    // means the row above it (the top bar only from the first one)
    const inPage = cur.closest("#view") ? nearest(list.filter(e => e.closest("#view"))) : null;
    let best = inPage || nearest(list);
    // Down from the last thing of a Settings page: the rest of the page comes up; the list on the left is Left's and Back's
    if (dy > 0 && cur.closest("#setPane") && !(best && best.closest("#setPane"))) return window.scrollTo({ top: document.documentElement.scrollHeight, behavior: "smooth" });
    if (best && best.closest(".set-nav") && cur.closest("#setPane")) best = $(".set-tab[aria-current='true']") || best;
    if (best) focus(best);
  }
  function back() {
    if ($(".viewer")) { $(".viewer").remove(); return; }
    if (location.hash.startsWith("#/welcome")) { if (closeSheet()) return; if (step > 0) { step--; render(true); } return; }   // (a sheet first: Back closes the Wi-Fi password)
    if (closeSheet()) return;
    if (cur && cur.closest("#setPane")) { focus($(".set-tab[aria-current='true']")); return; }
    if (location.hash.startsWith("#/files") && filesAt.path) { filesAt.path = filesAt.path.split("/").slice(0, -1).join("/"); loadFiles(); return; }
    if (location.hash.startsWith("#/credits") || location.hash.startsWith("#/tv-tracking")) {      // (back to where it was opened)
      location.hash = location.hash.startsWith("#/credits") ? "#/settings/box" : "#/settings/help"; return; }
    if (location.hash && location.hash !== "#/") { location.hash = "#/"; return; }
  }
  document.addEventListener("keydown", e => {
    const k = e.key, typing = document.activeElement && document.activeElement.tagName === "INPUT", field = typing ? document.activeElement : null;
    const kb = $(".sheet .kb-target");
    if (kb && !typing && !e.ctrlKey && !e.metaKey && !e.altKey && (k.length === 1 || k === "Backspace")) {   // a real keyboard, the TV's open
      e.preventDefault(); return kbPress(k === "Backspace" ? "bksp" : k === " " ? "space" : k);
    }
    if (k === "ArrowLeft" || k === "ArrowRight") { if (typing && field.value && field.dataset.typed) return; e.preventDefault(); move(k === "ArrowRight" ? 1 : -1, 0); }
    else if (k === "ArrowUp" || k === "ArrowDown") { e.preventDefault(); move(0, k === "ArrowDown" ? 1 : -1); }
    else if (k === "Enter" && !typing) { e.preventDefault(); if (cur && mono() >= quietUntil) cur.click(); }
    else if (k === "Enter" && typing) { e.preventDefault();
      if (!field.dataset.typed && !field.closest(".sheet") && field.type !== "file") typeSheet(field); else submit(field); }
    else if ((k === "Escape" || k === "BrowserBack" || (k === "Backspace" && !typing))) { e.preventDefault(); back(); }
    else if (k === "BrowserHome" || k === "F1" || k === "HomePage") { e.preventDefault(); sofaHomeKey(); }
    else if ((k === "ContextMenu" || k === "F2") && cur && cur.dataset.target) { e.preventDefault(); openNowMenu(cur.dataset.target); }
    else if ((k === "ContextMenu" || k === "F2") && cur && cur.dataset.app) { e.preventDefault(); appMenu(cur.dataset.app); }
    else if ((k === "ContextMenu" || k === "F2") && !$(".sheet-back") && (location.hash === "" || location.hash === "#/")) { e.preventDefault(); phoneSheet(); }
    else if (!typing && k.length === 1 && /\S/.test(k) && !e.ctrlKey && !e.metaKey && !e.altKey && (location.hash === "" || location.hash === "#/")) {
      e.preventDefault(); location.hash = "#/browser"; setTimeout(() => { const a = $("#address"); if (a) { a.value = k; focus(a); } }, 60);   // type to search
    }
  });
  document.addEventListener("input", e => { if (e.target.tagName === "INPUT") e.target.dataset.typed = "1"; });
  document.addEventListener("mouseover", e => { const t = e.target.closest("button, .tabs a, input"); if (t && t !== cur && !t.closest(".sheet-back") === !$(".sheet-back")) { if (cur) cur.classList.remove("f"); cur = t; t.classList.add("f"); if (t.dataset.store) storeDetail(t.dataset.store); sptShelf(t); } });
  document.addEventListener("contextmenu", e => { const t = e.target.closest("[data-app]"); if (t) { e.preventDefault(); appMenu(t.dataset.app); } });
  function submit(input) {
    if (input.classList.contains("kb-target")) { const ok = $(".sheet [data-sheet='join'], .sheet [data-sheet='ok']"); if (ok) ok.click(); }
    else if (input.id === "address") go(input.value);
    else if (input.id === "siteUrl") $("[data-add-site]").click();
    else if (input.id === "boxName") $("[data-save-name]").click();
    else if (input.id === "shieldSite") $("[data-allow-typed]").click();
    else if (input.id === "wxPlace") $("[data-wx-find]").click();
    else if (input.id === "tbDomain" || input.id === "tbToken") $("[data-tb='open']").click();
    else if (input.id === "sheetText") $("[data-sheet='ok']").click();
  }

  // ---------------------------------------------------------------- what the buttons do
  document.addEventListener("click", async e => {
    const t = e.target.closest("button, a"); if (!t) return;
    if (t.dataset.kb !== undefined) { e.preventDefault(); return kbPress(t.dataset.kb); }
    if (t.dataset.sheet && sheetHandler) { e.preventDefault(); return sheetHandler(t.dataset.sheet); }
    if (t.dataset.music && data.now) {
      e.preventDefault();
      const act = t.dataset.music === "toggle" ? (data.now.playing ? "pause" : "play") : t.dataset.music;
      try { await api("/box/api/music", { act, target: data.now.target }); }
      catch (err) { toast(err.message || "That app isn't playing any more."); }
      if (act === "open") return;
      await new Promise(r => setTimeout(r, 450));          // (the app's own player takes a moment)
      await loadApps(); npShown = npSig(data.now); return render(true);
    }
    const closeBtn = e.target.closest("[data-close]");
    if (closeBtn) { e.preventDefault(); e.stopPropagation(); await api("/box/api/close", { target: closeBtn.dataset.close }).catch(() => {}); await loadApps(); return render(true); }
    const d = t.dataset;
    try {
      if (d.setTab) { showTab(d.setTab); const f = $("#setPane button:not([disabled]), #setPane input"); if (f) focus(f); }
      else if (d.app) { const a = data.apps.find(x => x.id === d.app) || { id: d.app, kind: "web" }; openApp(a); }
      else if (d.go) location.hash = d.go;
      else if (d.sofaHash) open({ id: "sofa", hash: d.sofaHash });
      else if (d.target) await api("/box/api/front", { target: d.target }).catch(() => open({ id: (data.running.find(r => r.target === d.target) || {}).app || "browser" }));
      else if (d.url) open({ url: d.url });
      else if (d.browserForget) { await api("/box/api/browser/forget", {}); browserStart = null; toast("Recent sites cleared."); loadBrowserStart(); }
      else if (d.credit) creditSheet(d.credit);
      else if (d.tvBrand) tvSheet(d.tvBrand);
      else if (d.gpLook) { try { localStorage.setItem(LOOK_KEY, d.gpLook); } catch (e) { /* not kept */ } render(true); }
      else if (d.game) { notePlayed(d.game); delete stands[d.game]; open({ url: location.origin + "/box/games/" + d.game + "/" }); }
      else if (d.play) { const g = (games.native || []).find(x => x.id === d.play) || { name: d.play }; notePlayed(d.play);
        await api("/box/api/games", { action: "play", id: d.play });
        toast("Starting " + g.name + "… To come back, hold Home for a second."); }
      else if (d.gameGet) { const g = games.native.find(x => x.id === d.gameGet);
        if (games.job && games.job.state === "working") return toast("One game at a time: the other is on its way.");
        const r = await api("/box/api/games", { action: "install", id: d.gameGet }); games.job = r.job;
        toast("Getting " + g.name + ": a few minutes. You can keep using the box."); render(true); }
      else if (d.gameRemove) { const g = games.native.find(x => x.id === d.gameRemove);
        if (armed !== "game-" + g.id) { armed = "game-" + g.id; t.innerHTML = "Press again to remove " + esc(g.name); return; }
        armed = ""; const r = await api("/box/api/games", { action: "remove", id: g.id }); games.job = r.job; render(true); }
      else if (d.store) { const e2 = storeData.sections.flatMap(s => s.apps).find(x => x.id === d.store);
        if (e2.installed) openApp(data.apps.find(a => a.id === e2.id) || { id: e2.id, kind: "web" }); else await install({ store_id: e2.id }, e2.name); }
      else if (d.install) await install({ store_id: d.install }, d.install);
      else if (d.remove) { await api("/box/api/apps/remove", { id: d.remove }); storeData = null; await loadApps(); toast("Removed from Home."); render(true); }
      else if (d.addSite) { const u = $("#siteUrl").value; if (u.trim()) await install({ url: u }, u); }
      else if (d.root) { filesAt = { root: d.root, path: "" }; loadFiles(); }
      else if (d.crumb !== undefined) { filesAt.path = d.crumb; loadFiles(); }
      else if (d.file) { if (d.kind === "folder" || d.kind === "video" || d.kind === "audio" || d.kind === "image") fileOpen(d.file, d.kind); else fileMenu(d.file, d.kind); }
      else if (d.newfolder) askText("New folder", "", async v => { await api("/box/api/files/folder", { root: filesAt.root, path: filesAt.path, name: v }); closeSheet(); loadFiles(); });
      else if (d.themePick) { await api("/box/api/settings", { theme: d.themePick }); data.theme = d.themePick; applyTheme(d.themePick);
        $$("[data-theme-pick]").forEach(b => b.setAttribute("aria-pressed", b === t)); api("/box/api/action/apply-boot", {}).catch(() => {}); }
      else if (d.saveName) { await api("/box/api/settings", { boot_text: $("#boxName").value }); api("/box/api/action/apply-boot", {}).catch(() => {}); toast("Saved: the boot screen shows it from the next start."); }
      else if (d.set) { boxInfo = Object.assign(boxInfo, await api("/box/api/settings", { [d.set]: d.value })); boxInfo.shield = await api("/box/api/shield");
        if (d.set === "performance") { await loadApps(); toast("The browser takes it fully from the box's next start."); }
        if (d.set === "home_layout" || d.set === "icon_style") await loadApps();
        if (d.set.startsWith("weather")) loadWeather();
        refreshPane(); }
      else if (d.wxFind) { const q = ($("#wxPlace") || {}).value || ""; $("#wxFound").innerHTML = `<p class="small">Looking…</p>`;
        const r = await api("/box/api/weather/places?q=" + encodeURIComponent(q)); wxFound = r.places || [];
        $("#wxFound").innerHTML = wxFound.length ? wxFound.map((p, i) => `<button class="choice" data-wx-pick="${i}">${esc(p.name)}<small> ${esc(p.where)}</small></button>`).join("")
          : `<p class="small">${esc(r.message || "Nothing by that name. Try the nearest town or city.")}</p>`; focus($("#wxFound button")); }
      else if (d.wxPick) { const p = wxFound[+d.wxPick]; boxInfo = Object.assign(boxInfo, await api("/box/api/settings", { weather_place: p }));
        toast("The weather is for " + p.name + " now."); loadWeather(); render(true); }
      else if (d.inst) { inst = await api("/box/api/install"); instPick(); }
      else if (d.tb) {
        const body = { action: d.tb };
        if (d.tb === "open") { body.domain = ($("#tbDomain") || {}).value || ""; body.token = ($("#tbToken") || {}).value || ""; }
        if (d.tb === "close" && armed !== "tb-close") { armed = "tb-close"; t.textContent = "Press again: home only"; return; }
        armed = "";
        const r = await api("/box/api/thisbox/internet", body); toast(r.message || (r.ok ? "Done." : "That didn't work."));
        setTimeout(loadThisBox, 1500); }
      else if (d.wxReset) { boxInfo = Object.assign(boxInfo, await api("/box/api/settings", { weather_place: null })); loadWeather(); render(true); }
      else if (d.shield) await shieldSwitch();
      else if (d.allow || d.unallow || d.allowTyped) await shieldLet(d.allowTyped ? ($("#shieldSite") || {}).value || "" : d.allow || d.unallow, !!d.unallow, !!d.allowTyped, t);
      else if (d.autoUpdate) { const on = t.getAttribute("aria-checked") !== "true";
        boxInfo = Object.assign(boxInfo, await api("/box/api/settings", { auto_update: on ? "weekly" : "off" })); refreshPane();
        toast(on ? "The box updates itself once a week, at night, to a new stable version." : "The box updates only when you press Update the box."); }
      else if (d.move) await moveApp(d.move, +d.by);
      else if (d.hide) await hideApp(d.hide);
      else if (d.action) await action(d.action, t);
      else if (d.step) {
        step = +d.step; render(true);
        if (step === 1 && setup && !(setup.network.wired || setup.network.wifi) && !(setup.network.networks || []).length) {
          const r = await api("/box/api/action/wifi-scan", {}).catch(() => ({}));
          setup.network.networks = wifiNets = r.networks || []; wifiAt = mono(); render(true);
        }
      }
      else if (d.wifiPick) joinWifi(d.wifiPick, d.secure === "1");
      else if (d.codes) { codesShown = { which: d.codes, until: mono() + 60000 }; render(true); }
      else if (d.wifiRescan) { wifiNets = null; const el = $("#wifi"); if (el) el.innerHTML = wifiRows(null); await scanWifi();
        if (setup && setup.network) setup.network.networks = wifiNets; if (location.hash.startsWith("#/welcome")) render(true); }
      else if (d.bt) { const dev = ((setup || {}).bluetooth || { devices: [] }).devices.find(x => x.mac === d.bt);
        if (dev && dev.paired) toast(dev.name + " is paired already."); else { await api("/box/api/bt/pair", { mac: d.bt }); toast("Pairing…"); } }
      else if (d.btForget) confirmSheet("Forget this device?", async () => { closeSheet(); await api("/box/api/bt/forget", { mac: d.btForget }); await loadSetup(); render(true); })
      else if (d.btLook) { btLooking = mono() + 30000; await loadSetup(true); render(true); toast("Looking for devices in pairing mode…"); }
      else if (d.tz) { const r = await api("/box/api/timezone", { tz: d.tz }); toast("Time zone: " + r.timezone.replace(/_/g, " ")); await loadSetup(); render(true); }
      else if (d.secure !== undefined) { await api("/box/api/settings", { secure_remote: d.secure === "1" }); await loadSetup(); render(true);
        toast(d.secure === "1" ? "Secure phone remote on: it takes a minute." : "Secure phone remote off: phones use http:// again."); }
      else if (d.phonesForget) confirmSheet("Every phone has to scan the code again. Go ahead?", async () => { closeSheet(); await api("/box/api/remote/forget", {}); await loadSetup(); render(true); });
      else if (d.pick) { picks.has(d.pick) ? picks.delete(d.pick) : picks.add(d.pick); t.classList.toggle("on", picks.has(d.pick)); t.setAttribute("aria-pressed", picks.has(d.pick));
        const done = $("[data-done]"); if (done) done.textContent = picks.size ? "Add " + picks.size + " and finish" : "Finish: to Home"; }
      else if (d.done) {
        const have = new Set(data.apps.map(a => a.id)), add = [...(picks || [])].filter(id => !have.has(id));
        t.disabled = true; t.textContent = add.length ? "Adding…" : "Here we go";
        for (const id of add) await api("/box/api/apps/install", { store_id: id }).catch(() => {});
        await api("/box/api/settings", { welcomed: true }); data.welcomed = true; storeData = null; await loadApps();
        document.documentElement.classList.remove("setup"); location.hash = "#/";
        quietUntil = mono() + 2000;                       // (an OK pressed again while it was adding apps doesn't open Sofa)
        toast((add.length ? (add.length === 1 ? "Your app is on Home. " : add.length + " apps are on Home. ") : "All set. ")
          + "Speakers, headphones or more controllers: Settings → Remotes and Bluetooth, or Games.");
      }
      else if (d.server) {
        if (location.hash.startsWith("#/sofa")) await pickServer(d.server); else await openSofa({ id: d.server });
      }
      else if (d.addFound) { const x = await addServer({ entry: { url: d.addFound, kind: d.kind } }); if (x) await pickServer(x.id); }
      else if (d.featured) { const x = await addServer({ entry: { url: d.featured, featured: true } }); if (x) await pickServer(x.id); }
      else if (d.typeServer) askText(d.typeServer === "internet" ? "Paste the link (a share link works)" : d.typeServer === "other" ? "Its address (Jellyfin, Emby or Plex)" : "Its address: 192.168.1.20",
        "", async v => { try { const x = await addServer({ url: v }); closeSheet(); if (x) await pickServer(x.id); } catch (ex) { toast(ex.message); } });
      else if (d.scan) { servers = null; render(true); await loadServers(true); }
      else if (d.ask !== undefined) { const st = servers || {}, id = st.default || st.last;
        await api("/box/api/sofa/choose", { id, remember: d.ask === "0" && !!id });
        if (d.ask === "0") toast(id ? "Sofa goes straight in from now on. (Change it here, or in Settings → Sofa.)" : "Pick one: Sofa goes straight to it from then on.");
        servers = null; await loadServers(); await loadApps(); }
      else if (d.default) { await api("/box/api/sofa/choose", { id: d.default, remember: true }); servers = null; await loadServers(); await loadApps(); toast("Sofa opens with that one now."); }
      else if (d.forgetServer) confirmSheet("Remove this server from the box?", async () => { closeSheet(); await api("/box/api/sofa/remove", { id: d.forgetServer }); servers = null; await loadServers(); await loadApps(); });
      else if (d.disc) { if (d.disc === "data") { location.hash = "#/files"; } else { await api("/box/api/disc/play", {}); } }
      else if (d.goDisc) { discData = null; location.hash = "#/disc"; }
      else if (d.discDo || d.discTo || d.discSet || d.discTitle || d.discTrack) await discClick(d);
      else if (d.drive) { filesAt = { root: d.drive, path: "" }; roots = null; filesData = null; location.hash = "#/files"; }
    } catch (ex) { toast(ex.message); }
  });
  async function install(body, name) {
    const r = await api("/box/api/apps/install", body);
    toast((r.app && r.app.name || name) + " is on Home.");
    storeData = null; await loadApps(); render(true);
  }
  let armed = "", lastReport = "";
  async function action(a, t) {
    if ((a === "restart" || a === "reboot" || a === "choose" || a === "factory-reset" || a === "update" || a === "send-report") && armed !== a) {
      armed = a; t.textContent = a === "factory-reset" ? "Everything goes: press again to reset" : a === "send-report" ? "Press again to send it" : "Press again to be sure"; return;
    }
    armed = "";
    if (a === "wifi-scan") { $("#wifi").innerHTML = `<p class="lede">Looking…</p>`; }
    if (a === "send-report") { t.textContent = "Send a report"; toast("Putting the report together and sending it…", 120000); }
    const r = await api("/box/api/action/" + a, {});
    if (a === "send-report") {
      if (r.ok && r.report) { lastReport = r.report; const n = $("#reportNo"); if (n) n.innerHTML = "Last report: number <b>" + esc(r.report) + "</b>."; }
      toast(r.message || "That didn't work.", 15000); return;
    }
    if (a === "wifi-scan") {
      $("#wifi").innerHTML = r.ok && r.networks.length ? `<div class="choices">${r.networks.map(n => `<button class="choice" data-wifi="${esc(n.ssid)}" data-secure="${n.secure ? 1 : 0}">${esc(n.ssid)} · ${n.signal}%</button>`).join("")}</div>`
        : `<p class="lede">${esc(r.message || "No networks found.")}</p>`;
      focus($("#wifi button"));
      return;
    }
    if (r.go) { location.href = r.go; return; }
    toast(r.message || (r.ok ? "Done." : "That didn't work."));
  }

  // ---------------------------------------------------------------- the router
  const TABS = { "": "home", store: "store", games: "games", files: "files", browser: "browser", settings: "settings", welcome: "", sofa: "home", sleep: "" };
  TABS.credits = TABS["tv-tracking"] = "settings"; TABS.disc = "home";               // (pages of Settings: Back goes there)
  function render(keep) {
    const name = (location.hash.replace(/^#\/?/, "").split(/[/?]/)[0]) || "";
    if (name) powerGone(name === "sleep");        // (another page: Home's power note has been seen, if it was on the TV)
    const html = name === "store" ? viewStore() : name === "games" ? viewGames() : name === "files" ? viewFiles()
      : name === "browser" ? viewBrowser() : name === "settings" ? viewSettings() : name === "welcome" ? viewWelcome()
      : name === "credits" ? viewCredits() : name === "tv-tracking" ? viewTvTracking()
      : name === "sofa" ? viewSofa() : name === "sleep" ? viewSleep() : name === "disc" ? viewDisc() : viewHome();
    if (name !== "sleep") document.documentElement.classList.remove("asleep");
    const keepKey = keep && cur && document.contains(cur) ? keyOf(cur) : null;
    if (name !== "welcome") document.documentElement.classList.remove("setup");
    view.innerHTML = html;
    if (keep) $$(".view-in", view).forEach(v => v.classList.remove("view-in"));
    $$(".tabs a").forEach(a => a.setAttribute("aria-current", TABS[name] === a.dataset.tab ? "page" : "false"));
    document.documentElement.dataset.page = name || "home";
    const spotOn = !!$(".spt", view);
    document.documentElement.classList.toggle("spt-on", spotOn);
    if (document.documentElement.dataset.icons !== iconStyle()) document.documentElement.dataset.icons = iconStyle();
    $("#topExtra").innerHTML = spotOn ? sptTop() : "";
    if (!spotOn && spot.bgKey) { spot.bgKey = ""; $$("#sptBg .spt-layer").forEach(l => { l.innerHTML = ""; l.classList.remove("on"); }); }
    const again = keepKey && $(keepKey);
    focus(again || $(name === "browser" ? "#address" : name === "store" ? "[data-store]" : name === "sofa" ? "#view .srv, #view .mini"
      : name === "welcome" ? "#view .btn.primary, #view .tile" : name === "settings" ? ".set-tab[aria-current='true']"
      : "#view .mast .btn, #view .tile, #view button, #view input") || $(".tabs a"));
    if (spotOn && cur) {                         // (drawn again: the rows where they were, the words and picture at once)
      const rows = $("#sptRows"), row = cur.closest(".spt-row");
      if (rows && row) rows.scrollTop = row.offsetTop;
      sptShelf(cur, true);
    }
    hint(name === "files" ? [["OK", "Open or play"], ["Menu", "Rename, move, delete"], ["Back", "Up a folder"]]
      : name === "sofa" ? [["OK", "Use this one"], ["Back", "Home screen"]]
      : name === "browser" ? [["OK", "Go"], ["Menu", "on a site: the Sofa bar"], ["Home", "Back here from any app"]]
      : TABS[name] === "settings" && name !== "settings" ? [["OK", "More, with a code for your phone"], ["Back", "Settings"]]
      : name === "" ? [["OK", "Open"], ["Menu", "Options, or the phone remote's code"], ["Home", "Back here from any app"], ["Type", "to search the web"]]
      : [["OK", "Choose"], ["Back", "Home screen"]]);
  }
  function keyOf(el) {
    for (const a of ["music", "cw", "app", "store", "game", "play", "gameGet", "gameRemove", "gpLook", "file", "root", "set", "themePick", "move", "hide", "action", "target", "go", "url", "server", "pick", "addFound", "drive", "disc", "goDisc", "discDo", "discTo", "discSet", "discTitle", "discTrack", "default", "forgetServer", "ask", "bt", "wifiPick", "tz", "step", "btLook", "setTab", "wifiRescan", "kb", "browserForget", "inst", "shield", "allow", "unallow", "allowTyped"]) {
      if (el.dataset[a] !== undefined) {
        const attr = "data-" + a.replace(/[A-Z]/g, c => "-" + c.toLowerCase());
        return `[${attr}="${CSS.escape(el.dataset[a])}"]` + (el.dataset.by ? `[data-by="${el.dataset.by}"]` : "") + (el.dataset.value ? `[data-value="${el.dataset.value}"]` : "");
      }
    }
    return el.id ? "#" + el.id : null;
  }
  window.addEventListener("hashchange", () => { closeSheet(); if (location.hash.startsWith("#/sofa")) servers = null; if (!location.hash.startsWith("#/disc")) clearTimeout(discTimer); render(); });
  let npShown = "";
  setInterval(async () => {                    // drives and discs come and go, and the music behind Home: Home shows them
    if (resting || document.hidden || $(".sheet-back")) return;
    const n = data.devices && data.devices.n;
    await loadApps();
    const note = powerNew();                                            // (the Pi's power or heat, just now: Home says so)
    const np = npSig(data.now), npNew = np !== npShown;
    npShown = np;
    if ((data.devices.n !== n || note || npNew) && (!location.hash || location.hash === "#/") && !document.hidden) render(true);
  }, 5000);

  // Back on Home (the agent brings this tab forward): fresh lists of apps and what's open.
  let lastRefresh = -1e9;
  document.addEventListener("visibilitychange", async () => {
    if (document.hidden || mono() - lastRefresh < 1500) return;
    lastRefresh = mono();
    opening(null);
    for (const k in stands) delete stands[k];        // (back from a game: where it stands now is read again)
    await loadApps(); await loadSofa();
    if (!$(".sheet-back")) render(true);
  });

  // ---------------------------------------------------------------- the opening
  function chime() {                    // the box's sound as it starts: four soft rising notes (Settings → Picture and sound)
    try {
      const ac = new (window.AudioContext || window.webkitAudioContext)(), t = ac.currentTime + 0.05;
      [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => {
        const o = ac.createOscillator(), g = ac.createGain(), at = t + i * 0.13;
        o.type = "triangle"; o.frequency.value = f;
        g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(0.16, at + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, at + 0.9);
        o.connect(g); g.connect(ac.destination); o.start(at); o.stop(at + 1);
      });
      setTimeout(() => ac.close(), 2200);
    } catch (e) { /* no sound: the box starts all the same */ }
  }
  async function intro() {
    const el = $("#intro");
    let seen = false;
    try { seen = sessionStorage.getItem("sofaBoxIntro"); sessionStorage.setItem("sofaBoxIntro", "1"); } catch (e) {}
    if (seen) { el.remove(); return; }
    if (data.boot_sound !== "off") chime();
    const lines = document.documentElement.dataset.theme === "terminal"
      ? ["> mount /media … ok", "> sofa-box-agent … up", "> shield: hosts loaded", "> handshake sofa … ok", "> launching home_"]
      : document.documentElement.dataset.theme === "pirate" ? ["Raising the flag…", "Charting the apps…", "All hands on deck."]
      : ["Waking up…", "Finding Sofa…", "Loading your apps…"];
    for (const l of lines) { $("#introTick").textContent = l; await new Promise(r => setTimeout(r, 320)); }
    el.classList.add("gone"); setTimeout(() => el.remove(), 800);
  }

  async function start() {
    try { history.scrollRestoration = "manual"; } catch (e) {}       // (a TV app: each page from its top, not where it was)
    await loadApps();
    // A new card's first start: the agent may not answer yet (a Pi 3 setting itself up), and without its answer Home
    // didn't know the box was new, so it showed Home instead of the setup. Ask again until it says.
    for (let i = 0; data.welcomed === undefined && i < 40; i++) { await new Promise(r => setTimeout(r, 1500)); await loadApps(); }
    const introDone = intro();
    loadWeather();
    api("/box/api/games").then(g => { games = g; if (!location.hash || location.hash === "#/" || location.hash === "#/games") render(true); }).catch(() => {});
    if (data.welcomed === false) { if (!location.hash.startsWith("#/welcome")) location.hash = "#/welcome"; step = savedStep = data.setup_step || 0; }
    if (data.welcomed === false) loadSofa(); else await loadSofa();   // (a new box: the setup doesn't wait for a Sofa it hasn't got)
    render();
    // the screen's own black arrow, drawn mid-screen from the start: to its corner, where this page hides it (twice:
    // the screen may pick the pointer up late)
    for (const ms of [3500, 20000]) setTimeout(() => api("/box/api/action/park-pointer", {}).catch(() => {}), ms);
    await introDone;
    api("/box/api/shield").then(shieldChip).catch(() => {});
  }
  start();
})();
