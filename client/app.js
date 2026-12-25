/* Sofa web client: library, player and server admin. Talks to the Sofa server's JSON API. */
(function () {
"use strict";

const $ = (s, el) => (el || document).querySelector(s);
const view = $("#view");

/* ---------- small helpers ---------- */
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// A clip's or a seek-bar sheet's address carries Sofa's version: a browser keeps them for a week, and ones made again
// after an update (1.5.28: an ffmpeg that drew lines across them) must not be the kept ones.
const madeBy = sep => (session && session.version ? sep + "v=" + encodeURIComponent(session.version) : "");
// &r=2: a new address so browsers drop images cached before the 2026-10-20 resize fix.
const artSrc = (p, w) => {            // p: "/art/<key>/<path>?v=<date of the picture>"
  if (!p) return "";
  const [path, v] = p.split("?");
  return path.split("/").map((s, i) => i < 3 ? s : encodeURIComponent(s)).join("/") + (w ? "?w=" + w + "&r=2" : "?r=2") + (v ? "&" + v : "");
};
const icon = id => `<svg><use href="#${id}"/></svg>`;
function clock(sec) {
  sec = Math.max(0, Math.floor(sec || 0));
  const h = Math.floor(sec / 3600), m = Math.floor(sec / 60) % 60, s = sec % 60;
  return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(s).padStart(2, "0");
}
const plural = (n, w) => n + " " + w + (n === 1 ? "" : "s");
const fmtDate = d => d ? new Date(d + "T12:00:00").toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" }) : "";
const dateOf = t => new Date(t).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
const ago = t => {
  const s = Math.max(1, Math.floor(Date.now() / 1000 - t));
  if (s < 60) return "just now";
  if (s < 3600) return Math.floor(s / 60) + " min ago";
  if (s < 86400) return Math.floor(s / 3600) + " h ago";
  return new Date(t * 1000).toLocaleDateString(undefined, { month: "short", day: "numeric" });
};
const bytes = n => n > 1e12 ? (n / 1e12).toFixed(1) + " TB" : n > 1e9 ? Math.round(n / 1e9) + " GB" : Math.round(n / 1e6) + " MB";
const seasonName = n => n === 0 ? "Specials" : n >= 1900 ? String(n) : "Season " + n;   // (a daily show's season: its year)
/* When an episode airs: "today", "tomorrow", "Friday" this week, otherwise the date. */
const airDay = d => {
  const days = Math.round((new Date(d + "T12:00:00") - new Date().setHours(12, 0, 0, 0)) / 864e5);
  return days === 0 ? "today" : days === 1 ? "tomorrow" : days > 1 && days < 7 ? new Date(d + "T12:00:00").toLocaleDateString(undefined, { weekday: "long" }) : fmtDate(d);
};
// A daily show's episode (the news, a talk show, a recording without an episode number) goes by its day: season the
// year, episode month and day ("S2026E1118" in its file's name). Its code is "Wed, Nov 18", not "S2026 E1118".
const datedEp = ep => !!ep && ep.s >= 1900 && /^\d{4}-\d\d-\d\d/.test(ep.aired || "");
const epDay = (ep, short) => new Date(ep.aired.slice(0, 10) + "T12:00:00").toLocaleDateString(undefined,
  short ? { month: "short", day: "numeric" } : { weekday: "short", month: "short", day: "numeric" });
const epCode = ep => ep.s == null ? "Extra" : datedEp(ep) ? epDay(ep) : (ep.s === 0 ? "Special " : "S" + ep.s + " ") + "E" + ep.e + (ep.e2 ? "–" + ep.e2 : "");

const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;     // the device asks for less motion
const prefs = {
  get(k, d) { try { const v = localStorage.getItem("sofa." + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem("sofa." + k, JSON.stringify(v)); } catch (e) {} }
};

/* ---------- API ---------- */
async function api(path, body, timeout) {
  const opts = body === undefined ? { credentials: "same-origin" }
    : { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json", "X-Sofa": "1" }, body: JSON.stringify(body) };
  let timer = 0;
  if (timeout && window.AbortController) {        // a request that takes too long gives up (the server may be busy)
    const ctl = new AbortController(); opts.signal = ctl.signal;
    timer = setTimeout(() => ctl.abort(), timeout);
  }
  let r;
  try { r = await fetch(path, opts); }
  catch (e) { throw new Error(e && e.name === "AbortError" ? "The server is taking too long to answer." : "Can't reach the server."); }
  finally { clearTimeout(timer); }
  let data = {};
  try { data = await r.json(); } catch (e) {}
  if (r.status === 401 && session && session.user) { location.reload(); }
  if (!r.ok) { const err = new Error(data.error || "Something went wrong (" + r.status + ")."); err.status = r.status; throw err; }
  return data;
}

/* TV mode: Fire TV (Silk), Android TV and smart-TV browsers get bigger targets, no blur/zoom effects,
   always-visible row arrows and a full-screen player. ?tv=1 / ?tv=0 forces it on this device. */
const tvParam = new URLSearchParams(location.search).get("tv");
if (tvParam === "1" || tvParam === "0") prefs.set("tv", tvParam === "1");
const NATIVE = window.SofaNative || null;      // inside the Fire TV app
const FIRE_TV = /\bAFT\w*\b/.test(navigator.userAgent);         // a Fire TV: Silk, or the app's own browser
const TV = NATIVE ? true : prefs.get("tv", /AFT[A-Z0-9]+|Android TV|GoogleTV|BRAVIA|SMART-TV|SmartTV|Tizen|Web0S|webOS|CrKey|HbbTV/i.test(navigator.userAgent));
if (TV) document.documentElement.classList.add("tv");
if (window.SofaBox) document.documentElement.classList.add("box");   // the remote's focus only (sofa.css)

let session = null, LIB = { shows: [], movies: [] }, progress = {};
const byId = new Map();
let shows = [], movies = [], adultShows = [], adultMovies = [], favs = new Set();

/* ---------- themes (per device; the server sets the default) ---------- */
const THEMES = [["street", "Street", "#0D0D10", "#FF2E88"], ["midnight", "Midnight", "#0A0E1A", "#F4B740"], ["cinema", "Cinema", "#0B0708", "#E5484D"],
  ["ocean", "Ocean", "#04131A", "#3CC8D8"], ["forest", "Forest", "#0A120D", "#8BD46E"],
  ["grape", "Grape", "#100A1A", "#C792FF"], ["oled", "Pure black", "#000000", "#F4B740"]];
/* On a Sofa box, Sofa starts in the box's own theme (its "Sofa" is Midnight here; Terminal and Pirate are the box's only). */
function boxTheme() {
  const t = window.SofaBox && (window.SofaBox.theme === "sofa" ? "midnight" : window.SofaBox.theme);
  return THEMES.some(x => x[0] === t) ? t : "";
}
const defaultTheme = () => boxTheme() || (session && session.theme) || "street";/* A choice about how Sofa looks: this device's own if it made one, else the profile's (made on any of
   its screens), else Sofa's. Choosing saves it for both. */
function lookPref(key, def) {
  const mine = prefs.get(key, null);
  if (mine !== null) return mine;
  const look = session && session.user && session.user.prefs && session.user.prefs.look;
  return look && look[key] != null ? look[key] : def;
}
function saveLook(key, value) {
  prefs.set(key, value);
  if (session && session.user && !session.user.guest)
    api("/api/me/prefs", { look: { [key]: value } }).then(r => { session.user.prefs = r.prefs; }).catch(() => {});
}
// An accent colour of your own on any theme: buttons, the progress bar, focus, the logo.
const ACCENTS = ["#F4B740", "#FF8A3D", "#E5484D", "#FF5CA8", "#C792FF", "#8B8CFF", "#4DA3FF", "#3CC8D8", "#2EC4A6", "#8BD46E", "#D7E35A", "#EDEFF6"];
function applyAccent(hex) {
  const st = document.documentElement.style;
  if (!/^#[0-9a-f]{6}$/i.test(hex || "")) { ["--amber", "--accent-rgb", "--amber-hi", "--amber-ink", "--fill", "--fill-hi"].forEach(k => st.removeProperty(k)); return; }
  const n = parseInt(hex.slice(1), 16), c = [n >> 16, (n >> 8) & 255, n & 255];
  const hi = c.map(v => Math.min(255, Math.round(v + (255 - v) * 0.18)));
  // (words on it: whichever reads better, worked out as the eye sees it: white on the lighter pinks and blues was 2.9:1)
  const lum = [0.2126, 0.7152, 0.0722].reduce((n, w, i) => { const v = c[i] / 255; return n + w * (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4); }, 0);
  const light = lum > 0.193;
  st.setProperty("--amber", hex); st.setProperty("--accent-rgb", c.join(","));
  st.setProperty("--amber-hi", "rgb(" + hi.join(",") + ")"); st.setProperty("--amber-ink", light ? "#1A1300" : "#FFFFFF");
  st.setProperty("--fill", hex); st.setProperty("--fill-hi", "rgb(" + hi.join(",") + ")");
}
// Animations: lively (everything), calm (no drifting, no rows sliding in), off.
function applyMotion(m) {
  document.documentElement.classList.toggle("motion-calm", m === "calm");
  document.documentElement.classList.toggle("motion-off", m === "off");
}
const motion = () => REDUCED ? "off" : lookPref("motion", "lively");
function applyLook() {
  applyTheme(lookPref("theme", defaultTheme()));
  applyAccent(lookPref("accent", ""));
  applyMotion(motion());
  try { localStorage.setItem("sofa.splashBoot", JSON.stringify(lookPref("splash", "full"))); } catch (e) {}  // for the next start
}
function applyTheme(name) {
  if (!THEMES.some(t => t[0] === name)) name = "street";
  if (name === "midnight") document.documentElement.removeAttribute("data-theme");
  else document.documentElement.setAttribute("data-theme", name);
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.content = THEMES.find(t => t[0] === name)[2];
  prefs.set("shownTheme", name);                       // for the next start's first moment (index.html)
  requestAnimationFrame(fitBar);                       // (a theme's own font is wider or narrower)
}
applyTheme(prefs.get("theme", boxTheme() || prefs.get("shownTheme", "street")));
applyAccent(prefs.get("accent", ""));
applyMotion(REDUCED ? "off" : prefs.get("motion", "lively"));
function appearanceDialog() {
  const cur = lookPref("theme", defaultTheme()), sub = prefs.get("subSize", "m");
  const accent = (lookPref("accent", "") || "").toUpperCase(), mo = motion(), splash = lookPref("splash", "full");
  const choice = (attr, v, label, on) => `<button ${attr}="${v}" aria-pressed="${on}">${label}</button>`;
  const d = openDialog(`<h2>Look and feel</h2><p>Yours, on every screen you use. Everyone can pick their own.</p>
    <div class="themes">${THEMES.map(t => `<button class="theme-swatch" data-theme-pick="${t[0]}" aria-pressed="${t[0] === cur}"
      style="--sw-bg:${t[2]};--sw-ac:${t[3]}"><i></i><span>${esc(t[1])}</span></button>`).join("")}</div>
    <h3 class="dlg-sub">Accent colour</h3>
    <div class="accents" role="group" aria-label="Accent colour">
      <button class="accent-dot theme-own" data-accent-pick="" aria-pressed="${!accent}" aria-label="The theme's own" title="The theme's own"></button>
      ${ACCENTS.map(a => `<button class="accent-dot" data-accent-pick="${a}" aria-pressed="${accent === a}" style="--dot:${a}" aria-label="${a}"></button>`).join("")}
      ${TV ? "" : `<label class="accent-dot custom" title="Any colour" style="--dot:${accent && !ACCENTS.includes(accent) ? accent : "transparent"}"><input type="color" data-accent-custom="1" value="${accent || "#F4B740"}" aria-label="Any colour"></label>`}
    </div>
    <h3 class="dlg-sub">Animations</h3>
    <div class="sorter inline" role="group" aria-label="Animations">${choice("data-motion", "lively", "Lively", mo === "lively")}${choice("data-motion", "calm", "Calm", mo === "calm")}${choice("data-motion", "off", "Off", mo === "off")}</div>
    <h3 class="dlg-sub">Loading screen</h3>
    <div class="sorter inline" role="group" aria-label="Loading screen">${choice("data-splash", "full", "Sofa's", splash === "full")}${choice("data-splash", "quick", "Quick", splash === "quick")}${choice("data-splash", "off", "None", splash === "off")}</div>
    <h3 class="dlg-sub">Subtitle size</h3>
    <div class="sorter inline" role="group" aria-label="Subtitle size">${[["s", "Small"], ["m", "Medium"], ["l", "Large"], ["xl", "Huge"]].map(x =>
      `<button data-sub-size="${x[0]}" aria-pressed="${x[0] === sub}">${x[1]}</button>`).join("")}</div>
    <h3 class="dlg-sub">Language</h3>
    <div class="sorter inline" role="group" aria-label="Language">${[["", "Device"], ["en", "English"], ["es", "Español"]].map(x =>
      `<button data-lang-pick="${x[0]}" aria-pressed="${(prefs.get("lang", null) || "") === x[0]}">${x[1]}</button>`).join("")}</div>
    <p class="hint">English, or Spanish for the pages you use every day. The Server pages are in English.</p>
    <h3 class="dlg-sub">Home</h3>
    ${session && session.user && !session.user.guest ? `<div class="toggle"><div><b>What's on Home</b><span>Which rows, in which order. Yours on every screen.</span></div><button class="btn" data-home-edit="1">Arrange</button></div>` : ""}
    <div class="toggle"><div><b>Play the banner</b><span>The featured title at the top of Home plays a few silent seconds.</span></div>
      <button class="switch" role="switch" aria-checked="${prefs.get("bannerClips", true) !== false}" data-banner-toggle="1" aria-label="Play the banner"></button></div>
    <div class="toggle"><div><b>Trailers</b><span>A show's or movie's page plays three minutes of it, from somewhere in the middle, behind the title.</span></div>
      <button class="switch" role="switch" aria-checked="${prefs.get("trailers", true) !== false}" data-trailer-toggle="1" aria-label="Trailers"></button></div>
    <div class="toggle"><div><b>Previews</b><span>Stopping on a title plays a few seconds of it.${SLOW_BOX ? " Off by itself on this box, where they slow everything else down." : ""}</span></div>
      <button class="switch" role="switch" aria-checked="${!!prefs.get("cardPreviews", !SLOW_BOX)}" data-preview-toggle="1" aria-label="Previews"></button></div>
    <div class="toggle"><div><b>Hide spoilers</b><span>Pictures and descriptions of episodes you haven't watched stay blurred until you point at them.</span></div>
      <button class="switch" role="switch" aria-checked="${!!prefs.get("noSpoilers", false)}" data-spoiler-toggle="1" aria-label="Hide spoilers"></button></div>
    <h3 class="dlg-sub">This device</h3>
    ${TV ? "" : `<div class="toggle"><div><b>Sofa as an app</b><span>${installHint()}</span></div>${installPrompt ? `<button class="btn" data-install-app="1">Install</button>` : ""}</div>`}
    <label class="field"><span>Its name, for playing on it from your phone</span><input data-screen-name="1" maxlength="40" value="${esc(prefs.get("screenName", ""))}" placeholder="${esc(Screens.defaultName())}"></label>
    <h3 class="dlg-sub">TV mode</h3>
    <div class="toggle"><div><b>Big buttons for a remote</b><span>Turns on by itself on Fire TV, Android TV and smart TVs.</span></div>
      <button class="switch" role="switch" aria-checked="${TV}" data-tv-toggle="1" aria-label="TV mode"></button></div>
    <div class="actions"><button class="btn primary" data-dismiss="1">Done</button></div>`);
  const custom = $("[data-accent-custom]", d);
  if (custom) custom.addEventListener("change", () => {
    saveLook("accent", custom.value.toUpperCase()); applyAccent(custom.value);
    custom.parentElement.style.setProperty("--dot", custom.value);
    d.querySelectorAll("[data-accent-pick]").forEach(b => b.setAttribute("aria-pressed", "false"));
  });
  const nameBox = $("[data-screen-name]", d);
  if (nameBox) nameBox.addEventListener("change", () => prefs.set("screenName", nameBox.value.trim()));
  d.addEventListener("click", e => {
    const t = e.target.closest("[data-lang-pick],[data-theme-pick],[data-sub-size],[data-tv-toggle],[data-banner-toggle],[data-trailer-toggle],[data-preview-toggle],[data-spoiler-toggle],[data-install-app],[data-accent-pick],[data-motion],[data-splash]"); if (!t) return;
    const pressOnly = (sel) => d.querySelectorAll(sel).forEach(b => b.setAttribute("aria-pressed", b === t));
    if (t.dataset.langPick !== undefined) { prefs.set("lang", t.dataset.langPick || null); location.reload(); return; }   // (client/es.js: loaded as the page loads)
    if (t.dataset.accentPick !== undefined) { saveLook("accent", t.dataset.accentPick || null); applyAccent(t.dataset.accentPick); pressOnly("[data-accent-pick]"); return; }
    if (t.dataset.motion) { saveLook("motion", t.dataset.motion); applyMotion(t.dataset.motion); pressOnly("[data-motion]"); return; }
    if (t.dataset.splash) { saveLook("splash", t.dataset.splash); applyLook(); pressOnly("[data-splash]"); return; }
    if (t.dataset.installApp && installPrompt) { installPrompt.prompt(); installPrompt.userChoice.finally(() => { installPrompt = null; t.remove(); }); return; }
    if (t.dataset.spoilerToggle) { const on = !prefs.get("noSpoilers", false); prefs.set("noSpoilers", on); t.setAttribute("aria-checked", on); applySpoilers(); return; }
    if (t.dataset.previewToggle) { const on = !prefs.get("cardPreviews", !SLOW_BOX); prefs.set("cardPreviews", on); t.setAttribute("aria-checked", on); if (!on) stopPreview(); return; }
    if (t.dataset.trailerToggle) { const on = prefs.get("trailers", true) === false; prefs.set("trailers", on); t.setAttribute("aria-checked", on);
      if (!on) stopTrailer(); return; }
    if (t.dataset.bannerToggle) { const on = prefs.get("bannerClips", true) === false; prefs.set("bannerClips", on); t.setAttribute("aria-checked", on);
      if (!on) document.querySelectorAll(".hero-clip").forEach(dropClip); return; }
    if (t.dataset.themePick) { saveLook("theme", t.dataset.themePick); applyTheme(t.dataset.themePick);
      d.querySelectorAll("[data-theme-pick]").forEach(b => b.setAttribute("aria-pressed", b === t)); }
    else if (t.dataset.subSize) { prefs.set("subSize", t.dataset.subSize); applySubSize();
      d.querySelectorAll("[data-sub-size]").forEach(b => b.setAttribute("aria-pressed", b === t)); }
    else { prefs.set("tv", !TV); location.reload(); }
  });
}
/* Sofa as an app: an icon on the home screen that opens it without the browser around it. */
let installPrompt = null;
window.addEventListener("beforeinstallprompt", e => { e.preventDefault(); installPrompt = e; });
const standalone = () => matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
if (standalone()) document.documentElement.classList.add("standalone");
function installHint() {
  const ua = navigator.userAgent;
  if (standalone()) return "Installed: you're using it now.";
  if (installPrompt) return "Put Sofa on this device's home screen or in its apps, with its own icon.";
  if (/iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1)) return "In Safari, press Share, then Add to Home Screen. Sofa then opens full screen, like an app.";
  if (/Android/.test(ua)) return "In the browser's menu, press Add to Home screen: Sofa gets its own icon.";
  return "In the browser's menu, look for Install Sofa or Create shortcut: Sofa gets its own icon and window.";
}
/* "Install Sofa": once on a phone or tablet (again after two weeks if they said not now), and on computers whose
   browser can install it. One tap where the browser allows it, otherwise the two steps for this device. */
function installOffer(asked) {
  const ua = navigator.userAgent, coarse = matchMedia("(pointer: coarse)").matches;
  if (standalone() || NATIVE || TV || /SofaBox|SofaApp/.test(ua) || !session || !session.user) return;
  if (!asked && !coarse && !installPrompt) return;
  if ((!asked && Date.now() - prefs.get("installAsk", 0) < 14 * 864e5) || document.querySelector(".install-sheet,.dialog-scrim")) return;
  const ios = /iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1);
  const share = `<svg viewBox="0 0 24 24" class="share-ico" aria-label="Share"><path d="M12 3v12M7.5 7.5 12 3l4.5 4.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M8 10H6.5A1.5 1.5 0 0 0 5 11.5v8A1.5 1.5 0 0 0 6.5 21h11a1.5 1.5 0 0 0 1.5-1.5v-8a1.5 1.5 0 0 0-1.5-1.5H16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>`;
  const how = installPrompt ? `<p>Sofa on your home screen, full screen, with its own icon.</p>`
    : ios && /CriOS|FxiOS|EdgiOS/.test(ua) ? `<ol><li>Tap ${share} <b>Share</b> (in the address bar or the menu)</li><li>Choose <b>Add to Home Screen</b></li></ol>`
    : ios ? `<ol><li>Tap ${share} <b>Share</b> ${/iPad/.test(ua) || /Macintosh/.test(ua) ? "at the top" : "at the bottom of the screen"}</li><li>Scroll down a little and choose <b>Add to Home Screen</b></li></ol>`
    : `<ol><li>Tap the browser's menu <b>⋮</b> (top right)</li><li>Choose <b>Add to Home screen</b> or <b>Install app</b></li></ol>`;
  const sheet = document.createElement("div");
  sheet.className = "install-sheet" + (ios && !installPrompt && !/iPad|Macintosh/.test(ua) ? " points-down" : "");
  sheet.setAttribute("role", "dialog"); sheet.setAttribute("aria-label", "Install Sofa");
  sheet.innerHTML = `<img decoding="async" src="/client/icons/icon-192.png" alt="" width="56" height="56"><div class="is-body"><b>Install Sofa</b>${how}
    <div class="row-actions">${installPrompt ? `<button class="btn primary" data-install-go="1">Install</button>` : ""}<button class="btn ghost" data-install-later="1">${installPrompt ? "Not now" : "Got it"}</button></div></div>`;
  document.body.appendChild(sheet);
  requestAnimationFrame(() => sheet.classList.add("on"));
  const close = () => { prefs.set("installAsk", Date.now()); sheet.classList.remove("on"); setTimeout(() => sheet.remove(), 400); };
  sheet.addEventListener("click", async e => {
    if (e.target.closest("[data-install-later]")) return close();
    if (e.target.closest("[data-install-go]") && installPrompt) {
      installPrompt.prompt();
      const choice = await installPrompt.userChoice.catch(() => ({}));
      installPrompt = null; close();
      if (choice.outcome === "accepted") toast("Sofa is on your home screen now.");
    }
  });
}
window.addEventListener("appinstalled", () => { prefs.set("installAsk", Date.now()); const s = $(".install-sheet"); if (s) s.remove(); });
function applySubSize() { document.documentElement.dataset.subs = prefs.get("subSize", "m"); document.documentElement.dataset.subStyle = prefs.get("subStyle", "box"); }
function applySpoilers() { document.documentElement.dataset.nospoil = prefs.get("noSpoilers", false) ? "1" : "0"; }
applySpoilers();
applySubSize();

/* ---------- index the library ---------- */
function indexLibrary(lib) {
  LIB = lib; shows = lib.shows; movies = lib.movies; byId.clear();
  adultShows = (lib.adult || {}).shows || []; adultMovies = (lib.adult || {}).movies || [];
  favs = new Set(lib.likes || []);
  shows.concat(adultShows).forEach(show => {
    byId.set(show.id, show);
    show.order = [];
    show.seasons.sort((a, b) => (a.n === 0) - (b.n === 0) || a.n - b.n);
    show.seasons.forEach(season => season.episodes.forEach(ep => {
      ep.show = show; ep.season = season;
      byId.set(ep.id, ep);
      if (ep.langs === undefined && show.langs && show.langs.each) ep.langs = show.langs.each;   // (said once, on the show)
      if (season.n !== 0) show.order.push(ep);
    }));
    show.extras.forEach(x => { x.show = show; byId.set(x.id, x); });
    show.count = show.seasons.reduce((n, s) => n + s.episodes.length, 0);
    show.regularSeasons = show.seasons.filter(s => s.n !== 0).length;
  });
  movies.concat(adultMovies).forEach(m => byId.set(m.id, m));
  const spoken = new Map();                       // the language most titles have: a card doesn't mark that one
  shows.concat(movies).forEach(x => langSet(x).forEach(c => spoken.set(c, (spoken.get(c) || 0) + 1)));
  LIB.mainLang = ([...spoken].sort((a, b) => b[1] - a[1])[0] || [""])[0];
  detailsSeen.clear();
  shows.concat(movies).forEach(x => { x.genres = normGenres(x.genres); });
  const week = Date.now() - 7 * 864e5;
  LIB.manyNew = shows.filter(s => s.added * 1000 > week).length > shows.length / 2;     // a new library: no "New" everywhere
}
/* Genres come from TVmaze, TMDB, the iTunes Store and .nfo files, each with its own names for the same
   thing: one name each, and pairs like "Action & Adventure" or "Sci-Fi & Fantasy" become both. */
const GENRE_NAMES = { "science-fiction": "Science Fiction", "sci-fi": "Science Fiction", "scifi": "Science Fiction", "sf": "Science Fiction",
  "children": "Kids", "kids": "Kids", "children's": "Kids", "musicals": "Musical", "music documentaries": "Documentary",
  "documentaries": "Documentary", "docuseries": "Documentary", "animated": "Animation", "cartoon": "Animation", "cartoons": "Animation",
  "romantic": "Romance", "suspense": "Thriller", "tv movie": "TV Movie", "film-noir": "Film Noir", "soap": "Soap Opera" };
function normGenres(list) {
  const out = [];
  (list || []).forEach(g => String(g).split(/\s*(?:&|\/|,|;|\band\b)\s*/i).forEach(part => {
    part = part.trim(); if (!part || part.length > 30) return;
    const k = part.toLowerCase();
    const name = GENRE_NAMES[k] || (k === "fi" ? "" : part.replace(/(^|[\s-])\w/g, c => c.toUpperCase()));
    if (name && !out.includes(name)) out.push(name);
  }));
  return out;
}
const notAdult = item => !(item.adult || (item.show && item.show.adult));

/* ---------- watch progress (kept on the server, per person) ---------- */
const prog = id => progress[id] || null;
const isDone = id => !!(progress[id] && progress[id].done);
const pct = id => { const p = prog(id); return p && p.d ? Math.min(100, (p.t / p.d) * 100) : 0; };
const inProgress = id => { const p = prog(id); return !!(p && !p.done && p.t > 30); };
const pending = {};
const visitorMode = () => !!(session && session.user && session.user.visitor);
function setProgress(id, rec, now) {
  if (rec) progress[id] = Object.assign(rec, { at: Date.now() }); else delete progress[id];
  clearTimeout(pending[id]);
  if (visitorMode()) { prefs.set("visitorProgress:" + location.host, progress); return; }
  const send = () => api("/api/progress/" + encodeURIComponent(id), rec ? { t: rec.t, d: rec.d, done: rec.done } : { clear: true }).catch(() => {});
  if (now) send(); else pending[id] = setTimeout(send, 1500);
}
function setWatched(id, on) {
  const p = progress[id] || { t: 0, d: 0 };
  if (!on && !p.d) return setProgress(id, null, true);
  setProgress(id, { t: on ? p.d || p.t : 0, d: p.d, done: on }, true);
}

function nextAfter(ep) {
  if (!ep.show || ep.kind !== "episode" || ep.season.n === 0) return null;
  const i = ep.show.order.indexOf(ep);
  return i >= 0 ? ep.show.order[i + 1] || null : null;
}
function upNext(show) {
  let resume = null, last = null;
  show.order.forEach(ep => {
    const p = prog(ep.id);
    if (!p) return;
    if (inProgress(ep.id) && (!resume || p.at > prog(resume.id).at)) resume = ep;
    if (p.done && (!last || p.at > prog(last.id).at)) last = ep;
  });
  if (resume && (!last || prog(resume.id).at >= prog(last.id).at)) return { ep: resume, resume: true };
  if (last) {
    let n = nextAfter(last);
    while (n && isDone(n.id)) n = nextAfter(n);
    return n ? { ep: n, resume: inProgress(n.id) } : null;
  }
  return show.order[0] ? { ep: show.order[0], resume: false, fresh: true } : null;
}
function lastTouched(show) {
  let t = 0;
  show.order.concat(show.extras).forEach(ep => { const p = prog(ep.id); if (p && p.at > t) t = p.at; });
  return t;
}
/* "Remove from Continue watching": the show or movie leaves Continue watching and Next up until it's
   watched again (kept with the watch progress, per person, as "hide:<id>"). */
const ownerOf = item => item.kind === "episode" && item.show ? item.show : item;
const touchedAt = x => x.seasons ? lastTouched(x) : (prog(x.id) || {}).at || 0;
function hiddenFromRows(item) {
  const x = ownerOf(item), h = progress["hide:" + x.id];
  return !!h && h.at >= touchedAt(x);
}
function inRows(item) {
  const x = ownerOf(item);
  if (hiddenFromRows(x)) return false;
  if (!x.seasons) return inProgress(x.id);
  const nx = upNext(x);
  return !!nx && !nx.fresh;
}
function forget(item) {
  const x = ownerOf(item);
  setProgress("hide:" + x.id, { t: 0, d: 0, done: false }, true);
  progress["hide:" + x.id].at = Math.max(Date.now(), touchedAt(x) + 1);      // a TV's clock may be behind the server's
}
/* New episodes: episodes of a show you watch that arrived after you last watched it. */
function newEpisodes(show) {
  const seen = lastTouched(show);
  if (!seen) return [];
  return show.order.filter(ep => ep.added * 1000 > seen && !prog(ep.id));
}
const title = item => item.title || (item.kind === "episode" ? (datedEp(item) ? epDay(item) : "Episode " + item.e) : "Untitled");
function subtitleFor(item) {
  if (item.kind === "episode") return datedEp(item) && !item.title ? epCode(item) : epCode(item) + ", " + title(item);
  if (item.kind === "extra") return title(item);
  if (item.kind === "musicvideo") return item.artist;
  return [item.year, item.collection].filter(Boolean).join(", ");
}

/* ---------- ambient room light ---------- */
let glowFront = $("#glowA"), glowBack = $("#glowB"), glowSrc = "";
function setGlow(path) {
  const s = artSrc(path, 240);   // it's blurred: tiny is plenty
  if (s === glowSrc) return;
  glowSrc = s;
  if (!s) { glowFront.classList.remove("on"); return; }
  const next = glowBack;
  next.onload = () => { next.classList.add("on"); glowFront.classList.remove("on"); glowBack = glowFront; glowFront = next; };
  next.src = s;
}

/* ---------- markup builders ---------- */
const hue = text => { let h = 0; for (const c of String(text || "")) h = (h * 31 + c.charCodeAt(0)) % 360; return h; };
/* A cover that's a still from the video (no service knew the title) is dressed as a poster: the whole
   frame over a soft copy of itself, with the title, instead of a wide picture cut down to a narrow slice. */
const dressed = x => x.poster_still && x.poster && !x.adult;
const stillPoster = (x, w) => `<img class="sp-bg" src="${esc(artSrc(x.poster, 240))}" alt="" loading="lazy" decoding="async" aria-hidden="true">
  <img class="sp-pic" src="${esc(artSrc(x.poster, w || 480))}" alt="${esc(x.name || x.title)}" loading="lazy" decoding="async">
  <span class="sp-text"><b>${esc(x.name || x.title)}</b>${yearOf(x) ? `<small>${yearOf(x)}</small>` : ""}</span>`;
function frameImg(path, alt, fallbackText, w) {
  return (path ? `<img src="${esc(artSrc(path, w || 360))}" alt="${esc(alt || "")}" loading="lazy" decoding="async">` : "") +
    `<span class="placeholder" style="--h:${hue(fallbackText || alt)}">${esc(fallbackText || "")}</span>`;
}
const quality = h => !h ? "" : h >= 2000 ? "4K" : h >= 1000 ? "HD" : h >= 700 ? "720p" : "SD";
const dur = s => s ? (s >= 3600 ? Math.floor(s / 3600) + " h " + Math.round(s % 3600 / 60) + " min" : Math.max(1, Math.round(s / 60)) + " min") : "";
/* "New" on a show's card: episodes that came after you last watched it, or a show that arrived this week. */
function newBadge(show) {
  if (!show.order) return "";
  const n = newEpisodes(show).length;
  if (n) return `<span class="new-badge">${n > 1 ? n + " new" : "New episode"}</span>`;
  return !LIB.manyNew && !lastTouched(show) && show.added * 1000 > Date.now() - 7 * 864e5 ? `<span class="new-badge">New</span>` : "";
}
function posterCard(show, sub) {
  return `<a class="card ${show.adult ? "scene" : "poster"}" href="#/show/${encodeURIComponent(show.id)}"${show.order && show.order[0] ? ` data-pv="${esc(show.order[0].id)}" data-pop="${esc(show.id)}"` : ""}>
    <span class="frame${show.poster ? "" : " noimg"}${dressed(show) ? " still-poster" : ""}">${dressed(show) ? stillPoster(show) : frameImg(show.poster, show.name, show.name)}${newBadge(show)}${langBadge(show)}</span>
    <span class="t1">${esc(show.name)}</span>
    <span class="t2">${typeof sub === "string" ? esc(sub) : plural(show.regularSeasons, "season") + ", " + plural(show.count, "episode")}</span></a>`;
}
function movieCard(m) {
  return `<a class="card ${m.adult ? "scene" : "poster"}" href="#/movie/${encodeURIComponent(m.id)}" data-pv="${esc(m.id)}" data-pop="${esc(m.id)}">
    <span class="frame${m.poster ? "" : " noimg"}${dressed(m) ? " still-poster" : ""}">${dressed(m) ? stillPoster(m) : frameImg(m.poster, m.title, m.title)}
      ${pct(m.id) && !isDone(m.id) ? `<span class="progress"><i style="width:${pct(m.id)}%"></i></span>` : ""}
      ${isDone(m.id) ? `<span class="seen-badge">${icon("i-check")}</span>` : ""}${langBadge(m)}
      ${m.adult && (m.duration || m.height) ? `<span class="dur-badge">${esc([quality(m.height), m.duration ? clock(m.duration) : ""].filter(Boolean).join(" · "))}</span>` : ""}
      ${m.adult && favs.has(m.id) ? `<span class="fav-badge">♥</span>` : ""}</span>
    <span class="t1">${esc(m.title)}</span>
    <span class="t2">${esc((m.adult ? [(m.performers || []).slice(0, 3).join(", "), m.studio, m.performers && m.performers.length ? "" : m.year] : [m.year, m.studio]).filter(Boolean).join(" · "))}</span>${m.adult ? sceneFacts(m) : ""}</a>`;
}
/* Under an Adult card: what the file is, at a glance (its size, its sound's languages, subtitles). The picture's size
   and the length are on the picture already. */
const sceneLangs = m => { const a = langSet(m); return a.length > 1 ? a.slice(0, 3).map(c => c.toUpperCase()).join(" + ") : a.length ? langName(a[0]) : (m.langs || {}).n > 1 ? m.langs.n + " audio" : ""; };
function sceneFacts(m) {
  const l = m.langs || {}, facts = [m.size ? bytes(m.size) : "", sceneLangs(m), (l.s || []).length || m.subs ? "CC" : ""].filter(Boolean);
  return facts.length ? `<span class="scene-facts">${facts.map(f => `<i>${esc(f)}</i>`).join("")}</span>` : "";
}
function collectionCard(name, list) {
  const art = list.find(m => m.poster);
  return `<a class="card ${list.some(m => m.adult) ? "scene" : "poster"} collection" href="#/collection/${encodeURIComponent(name)}">
    <span class="frame${art ? "" : " noimg"}">${art ? frameImg(art.poster, name, name) : `<span class="placeholder">${esc(name)}</span>`}
      <span class="stack-badge">${list.length}</span></span>
    <span class="t1">${esc(name)}</span><span class="t2">${plural(list.length, "movie")}</span></a>`;
}
function thumbFor(item) {
  const owner = item.show || item;
  const code = item.kind === "episode" ? epCode(item) : item.kind === "movie" ? "" : "Extra";
  if (item.thumb) return frameImg(item.thumb, title(item), "", 480) + (code ? `<span class="code-chip">${esc(code)}</span>` : "");
  const art = owner.backdrop || owner.poster;
  return (art ? `<img class="bg-art${owner.backdrop ? "" : " from-poster"}" src="${esc(artSrc(art, 480))}" alt="" loading="lazy" decoding="async">`
              : `<span class="placeholder" style="--h:${hue(owner.name || owner.title)}"></span>`) +
    (code ? `<span class="code-chip">${esc(code)}</span>` : "");
}
function wideCard(item, label) {
  const owner = item.show || item;
  return `<button class="card wide${item.kind === "episode" && !prog(item.id) ? " unseen" : ""}" data-play="${esc(item.id)}" data-pv="${esc(item.id)}" data-pop="${esc(item.id)}">
    <span class="frame">${thumbFor(item)}
      ${pct(item.id) && !isDone(item.id) ? `<span class="progress"><i style="width:${pct(item.id)}%"></i></span>` : ""}
      <span class="play-glyph">${icon("i-play")}</span></span>
    <span class="t1">${esc(owner.name || owner.title)}</span>
    <span class="t2">${esc(label || subtitleFor(item))}</span></button>`;
}
/* Long grids (hundreds of movies) draw the first cards straight away and the rest as you scroll
   near the end (the TV remote scrolls too), so pages open quickly on a TV stick or an old computer. */
let gridSeq = 0;
const gridRest = new Map();
const GRID_FIRST = 90, GRID_STEP = 120;
function grid(cards) {
  if (cards.length <= GRID_FIRST + 30) return `<div class="grid">${cards.join("")}</div>`;
  const id = ++gridSeq;
  gridRest.set(id, cards.slice(GRID_FIRST));
  return `<div class="grid" data-grid="${id}">${cards.slice(0, GRID_FIRST).join("")}</div><div class="grid-more" data-more="${id}" aria-hidden="true"></div>`;
}
const gridWatch = "IntersectionObserver" in window ? new IntersectionObserver(entries => entries.forEach(en => {
  if (!en.isIntersecting) return;
  const id = +en.target.dataset.more, rest = gridRest.get(id), g = document.querySelector(`[data-grid="${id}"]`);
  if (!rest || !g) { gridWatch.unobserve(en.target); en.target.remove(); return; }
  g.insertAdjacentHTML("beforeend", rest.splice(0, GRID_STEP).join(""));
  if (!rest.length) { gridRest.delete(id); gridWatch.unobserve(en.target); en.target.remove(); }
  else { gridWatch.unobserve(en.target); gridWatch.observe(en.target); }       // still in view: next batch
}), { rootMargin: "900px 0px" }) : null;
function watchGrids() {
  document.querySelectorAll(".grid-more").forEach(m => {
    if (gridWatch) gridWatch.observe(m);
    else { const g = document.querySelector(`[data-grid="${m.dataset.more}"]`); if (g) g.insertAdjacentHTML("beforeend", (gridRest.get(+m.dataset.more) || []).join("")); m.remove(); }
  });
}
/* Lively: a row's cards slide in, one after another, as it comes into view. */
const railSeen = "IntersectionObserver" in window ? new IntersectionObserver(entries => entries.forEach(en => {
  if (!en.isIntersecting) return;
  const r = en.target; r.classList.add("rail-in"); railSeen.unobserve(r);
  setTimeout(() => r.classList.remove("rail-watch"), 1500);      // done: the cards' own hover and focus effects again
}), { rootMargin: "0px 0px -8% 0px" }) : null;
function revealRails(root) {
  if (!railSeen || motion() !== "lively" || document.documentElement.classList.contains("box-lite")) {
    (root || document).querySelectorAll(".row:not(.rail-in)").forEach(r => r.classList.add("rail-in")); return;
  }
  (root || document).querySelectorAll(".row:not(.rail-in):not(.rail-watch)").forEach(r => {
    r.classList.add("rail-watch");
    r.querySelectorAll(".rail > *").forEach((c, i) => c.style.setProperty("--i", Math.min(i, 9)));
    railSeen.observe(r);
  });
}
function rail(titleText, kind, cards, link) {
  if (!cards.length) return "";
  return `<section class="row"><div class="row-head"><h2>${esc(titleText)}</h2>${link ? `<a href="${link}">See all</a>` : ""}</div>
    <div class="rail-wrap"><button class="nudge prev" data-nudge="-1" aria-label="Scroll left" tabindex="-1">${icon("i-back")}</button>
    <div class="rail ${kind}">${cards.join("")}</div>
    <button class="nudge next" data-nudge="1" aria-label="Scroll right" tabindex="-1">${icon("i-next-arrow")}</button></div></section>`;
}
function years(show) {
  if (!show.premiered) return "";
  const a = show.premiered.slice(0, 4), b = show.ended ? show.ended.slice(0, 4) : "now";
  return a === b ? a : a + " to " + b;
}
function demoAbout(d) {
  const link = (href, text) => href ? `<a href="${esc(href)}"${/^https:/.test(href) ? ` target="_blank" rel="noopener"` : ""}>${text}</a>` : "";
  const pages = [link(d.terms, "Terms"), link(d.privacy, "Privacy notice")].filter(Boolean);
  const chans = d.channels || [];
  return `<h2>Privacy</h2><p>No accounts, no ads and no trackers. A cookie keeps this browser signed in as a visitor; the server keeps neither your address nor your browser with it, and where you stopped in a video stays in this browser. Everything visitors leave behind is cleared each night.</p>
      <p>${d.serve_files ? "Films play from this server. Channels play" : "Films and channels play"} straight from the people who publish them, not from this server, so their servers see your address, as any website you visit does.</p>
      ${pages.length ? `<p>${pages.join(" · ")}</p>` : ""}
      <h2>What's free here, and why</h2><p>Every film and show here is in the public domain, a US government work, or under a Creative Commons licence that lets anyone show it (CC0, CC BY or CC BY-SA). Each title's page says which, who publishes it, and where that's stated.</p>
      ${chans.length ? `<h2>Channels</h2><ul class="about-chans">${chans.map(c => `<li><b>${esc(c.name)}</b>, from ${link(c.page, esc(c.publisher))}. ${esc(c.rights)}</li>`).join("")}</ul>` : ""}`;
}
function heroFor(show, short) {
  const nx = upNext(show);
  const facts = [
    show.network && years(show) ? `<span><b>${esc(show.network)}</b>, ${esc(years(show))}</span>` : "",
    `<span>${plural(show.regularSeasons, "season")}, ${plural(show.count, "episode")}</span>`,
    show.genres && show.genres.length ? `<span>${esc(show.genres.join(", "))}</span>` : "",
    show.rating ? `<span>Rated <b>${esc(show.rating)}</b> on TVmaze</span>` : "",
    show.next_air ? `<span class="next-air">New episode ${esc(airDay(show.next_air.aired))}</span>` : ""
  ].join("");
  let action = "";
  if (nx) {
    const verb = nx.resume ? "Resume" : nx.fresh ? "Play" : "Play next";
    action = `<button class="btn primary" data-play="${esc(nx.ep.id)}">${icon("i-play")}${verb} <small>${esc(epCode(nx.ep))}</small></button>`;
  }
  return `<section class="hero${short ? " short" : ""}"${short ? ` data-trailer="${esc(trailerFor(show))}"` : ""}>${short ? trailerCtl() : ""}
    ${show.backdrop || (show.poster_still && show.poster) ? `<img decoding="async" class="hero-bg" src="${esc(artSrc(show.backdrop || show.poster, 1280))}" alt="">`
      : show.poster ? `<img decoding="async" class="hero-bg blur" src="${esc(artSrc(show.poster, 480))}" alt="">` : ""}
    <div class="hero-body">
      ${show.logo ? `<img decoding="async" class="hero-logo" src="${esc(artSrc(show.logo, 720))}" alt="${esc(show.name)}">` : `<h1>${esc(show.name)}</h1>`}
      <p class="facts">${facts}</p>${short ? langLine(show) : ""}
      ${show.summary ? `<p class="summary${short ? "" : " clamp"}">${esc(show.summary)}</p>` : ""}
      ${rightsLine(show.rights)}
      <div class="actions">${action}${short ? "" : `<a class="btn" href="#/show/${encodeURIComponent(show.id)}">Episodes</a>`}${show.adult ? "" : listBtn(show.id)}${short && inRows(show) ? forgetBtn(show) : ""}
        ${short && session.user.admin ? `<button class="btn ghost" data-fix="${esc(show.id)}">${show.source ? "Fix details" : "Find details"}</button>
          <button class="btn ghost" data-manage="${esc(show.id)}">${icon("i-more")}Manage</button>${kidsBtn(show)}${shareBtn(show)}` : ""}</div>
    </div></section>`;
}

/* ---------- library views ---------- */
/* Home's featured carousel: what you're in the middle of first, then new arrivals with good artwork. */
function heroSlides() {
  const touched = shows.filter(s => lastTouched(s) && !hiddenFromRows(s)).sort((a, b) => lastTouched(b) - lastTouched(a)).slice(0, 2);
  const fresh = shows.concat(movies).filter(x => x.backdrop).sort((a, b) => b.added - a.added);
  const day = Math.floor(Date.now() / 864e5), pool = shows.concat(movies).filter(x => x.backdrop);
  const out = [];
  touched.concat(fresh.slice(0, 3), pool.length ? [pool[day % pool.length]] : []).forEach(x => { if (x && !out.includes(x) && out.length < 6) out.push(x); });
  if (!out.length) out.push(shows[0] || movies[0]);
  return out;
}
function heroSlide(x, i) {
  const isShow = !!x.seasons;
  let facts, action, more;
  if (isShow) {
    const nx = upNext(x);
    facts = [x.network && years(x) ? `<span><b>${esc(x.network)}</b> · ${esc(years(x))}</span>` : "", `<span>${plural(x.regularSeasons, "season")}</span>`,
             x.genres && x.genres.length ? `<span>${esc(x.genres.slice(0, 3).join(" · "))}</span>` : ""].join("");
    action = nx ? `<button class="btn primary" data-play="${esc(nx.ep.id)}">${icon("i-play")}${nx.resume ? "Resume" : nx.fresh ? "Play" : "Play next"} <small>${esc(epCode(nx.ep))}</small></button>` : "";
    more = `<a class="btn" href="#/show/${encodeURIComponent(x.id)}">Episodes</a>`;
  } else {
    facts = [x.year ? `<span><b>${esc(x.year)}</b></span>` : "", x.runtime ? `<span>${esc(dur(x.runtime * 60))}</span>` : "",
             x.genres && x.genres.length ? `<span>${esc(x.genres.slice(0, 3).join(" · "))}</span>` : ""].join("");
    action = `<button class="btn primary" data-play="${esc(x.id)}">${icon("i-play")}${inProgress(x.id) ? "Resume" : "Play"}</button>`;
    more = `<a class="btn" href="#/movie/${encodeURIComponent(x.id)}">More info</a>`;
  }
  const name = x.name || x.title, clipId = isShow ? (upNext(x) || { ep: x.order[0] || {} }).ep.id : x.id;
  return `<div class="slide${i ? "" : " on"}" data-glow="${esc(x.backdrop || x.poster || "")}"${clipId ? ` data-clip="${esc(clipId)}"` : ""} aria-hidden="${i ? "true" : "false"}">
    ${x.backdrop ? `<img decoding="async" class="hero-bg" src="${esc(artSrc(x.backdrop, 1280))}" alt=""${i ? ` loading="lazy"` : ""}>`
      : x.poster ? `<img decoding="async" class="hero-bg blur" src="${esc(artSrc(x.poster, 480))}" alt="">` : `<span class="hero-bg placeholder" style="--h:${hue(name)}"></span>`}
    <div class="hero-body"><p class="eyebrow">${isShow ? (lastTouched(x) ? "Continue the series" : "Series") : "Movie"}</p>
      ${x.logo ? `<img decoding="async" class="hero-logo" src="${esc(artSrc(x.logo, 720))}" alt="${esc(name)}">` : `<h1>${esc(name)}</h1>`}
      <p class="facts">${facts}</p>
      ${x.summary ? `<p class="summary clamp">${esc(x.summary)}</p>` : ""}
      <div class="actions">${action}${more}</div></div></div>`;
}
function heroCarousel() {
  const slides = heroSlides();
  return `<section class="hero carousel" aria-roledescription="carousel" aria-label="Featured">${slides.map(heroSlide).join("")}
    <div class="trailer-ctl banner-ctl" hidden><button class="round" data-trailer-sound="1" aria-label="Sound off" title="Sound">${icon("i-vol")}</button></div>
    ${slides.length > 1 ? `<div class="hero-dots" role="group" aria-label="Choose a featured title">${slides.map((x, i) =>
      `<button data-slide="${i}" aria-label="${esc(x.name || x.title)}" aria-pressed="${!i}" tabindex="-1"></button>`).join("")}</div>` : ""}</section>`;
}
let heroTimer = 0;
function showSlide(i) {
  const h = $(".hero.carousel"); if (!h) return;
  const slides = [...h.querySelectorAll(".slide")]; if (!slides.length) return;
  i = (i + slides.length) % slides.length;
  slides.forEach((s, n) => { s.classList.toggle("on", n === i); s.setAttribute("aria-hidden", n !== i); });
  h.querySelectorAll("[data-slide]").forEach((d, n) => d.setAttribute("aria-pressed", n === i));
  h.dataset.at = i;
  setGlow(slides[i].dataset.glow);
  heroClip(slides[i]);
}
/* The banner plays: after a moment, a few silent seconds of the featured title fade in behind it,
   then the next title comes on. */
let clipTimer = 0;
/* With nobody at the screen for ten minutes the titles still take turns, but no clips are played behind them: a page
   left open on Home read and decoded one every few seconds, for as long as it was open. */
let someoneAt = Date.now();
["pointerdown", "pointermove", "keydown", "wheel", "touchstart"].forEach(ev => window.addEventListener(ev, () => { someoneAt = Date.now(); }, { capture: true, passive: true }));
const nobodyHere = () => Date.now() - someoneAt > 10 * 60000;
function heroClip(slide) {
  clearTimeout(clipTimer);
  document.querySelectorAll(".hero-clip").forEach(v => { if (!slide.contains(v)) dropClip(v); });
  const h = slide.closest(".hero.carousel"); if (h) delete h.dataset.playing;
  const ctl = h && $(".banner-ctl", h); if (ctl) ctl.hidden = true;
  if (motion() === "off" || !slide.dataset.clip || clipless(slide.dataset.clip) || prefs.get("bannerClips", true) === false) return;
  clipTimer = setTimeout(() => {
    if (!document.contains(slide) || !slide.classList.contains("on") || Player.isOpen() || document.hidden || nobodyHere() || slide.querySelector(".hero-clip")) return;
    const v = clipVideo(slide.dataset.clip, true);
    v.className = "hero-clip"; v.loop = false;
    v.addEventListener("playing", () => {
      v.classList.add("on"); if (h) h.dataset.playing = "1";
      const ctl = h && $(".banner-ctl", h); if (ctl) ctl.hidden = false;
      trailerSoundBtn(v);
    }, { once: true });
    v.addEventListener("ended", () => {
      v.classList.remove("on");
      const ctl = h && $(".banner-ctl", h); if (ctl) ctl.hidden = true;
      setTimeout(() => { dropClip(v); if (h && document.contains(h)) { delete h.dataset.playing; if (h.querySelectorAll(".slide").length > 1) showSlide(+(h.dataset.at || 0) + 1); } }, 1200);
    });
    slide.querySelector(".hero-bg").after(v);
  }, 2600);
}
function startHero() {
  clearInterval(heroTimer);
  const h = $(".hero.carousel"); if (h && $(".slide.on", h)) heroClip($(".slide.on", h));
  if (!h || h.querySelectorAll(".slide").length < 2) return;
  heroTimer = setInterval(() => {
    if (!document.contains(h)) return clearInterval(heroTimer);
    if (h.matches(":hover") || h.contains(document.activeElement) || Player.isOpen() || document.hidden || h.dataset.playing) return;
    showSlide(+(h.dataset.at || 0) + 1);
  }, 9000);
}
/* Trailers: on a show's or movie's page, after a moment, three minutes of the title itself, from a random
   spot (not the opening, not the end), play behind the banner without sound until you turn it on.
   A file the device plays as it is costs the server nothing, and one in another container is repackaged
   on the fly (cheap); one that would need converting on a slow server plays its short preview clip instead.
   A show's trailer comes from a random episode of its first season, so it gives nothing away. */
const TRAILER_SECONDS = 180;
let trailerTimer = 0, trailerHash = "";
function trailerFor(x) {
  if (!x.seasons) return x.id;
  const season = x.seasons.find(s => s.n > 0 && s.episodes.length) || x.seasons.find(s => s.episodes.length);
  const eps = season ? season.episodes : [];
  return eps.length ? eps[Math.floor(Math.random() * eps.length)].id : "";
}
const trailerCtl = () => `<div class="trailer-ctl" hidden>
  <button class="round" data-trailer-sound="1" aria-label="Sound on" title="Sound">${icon("i-mute")}</button>
  <button class="round" data-trailer-replay="1" aria-label="Play the trailer again" title="Play the trailer again" hidden>${icon("i-repeat")}</button></div>`;
function stopTrailer() {
  clearTimeout(trailerTimer);
  document.querySelectorAll("video.trailer").forEach(dropClip);
  document.querySelectorAll(".hero.trailer-on").forEach(h => h.classList.remove("trailer-on"));
}
/* Clips play with sound unless it was turned off (one setting for trailers, the banner and hover previews).
   A browser that won't start sound before the first click or key gets the clip without it. */
const clipSound = () => prefs.get("trailerSound", true) !== false;
function playClip(v) {
  v.play().catch(() => { if (!v.muted) { v.muted = true; trailerSoundBtn(v); v.play().catch(() => {}); } });
}
function soloSound(v) {                 // one clip heard at a time: the newest
  if (v.muted) return;
  document.querySelectorAll("video.hero-clip, video.pv").forEach(o => { if (o !== v) o.muted = true; });
}
function trailerSoundBtn(v) {
  const b = $("[data-trailer-sound]"); if (!b) return;
  b.innerHTML = icon(v && !v.muted ? "i-vol" : "i-mute");
  b.setAttribute("aria-label", v && !v.muted ? "Sound off" : "Sound on");
}
function endTrailer(v) {
  const hero = v.closest(".hero"), ctl = hero && $(".trailer-ctl", hero);
  v.classList.remove("on");
  if (hero) hero.classList.remove("trailer-on");
  if (ctl) { $("[data-trailer-sound]", ctl).hidden = true; $("[data-trailer-replay]", ctl).hidden = false; }
  setTimeout(() => dropClip(v), 1300);
}
function keepTrailer(v) {
  const hero = $(".hero[data-trailer]");
  if (!hero) return dropClip(v);
  hero.dataset.trailer = v.dataset.id;
  const bg = $(".hero-bg", hero);
  if (bg) bg.after(v); else hero.prepend(v);
  if (!v.classList.contains("on")) return;
  hero.classList.add("trailer-on");
  const ctl = $(".trailer-ctl", hero);
  if (ctl) ctl.hidden = false;
  trailerSoundBtn(v);
}
function startTrailer(now) {
  stopTrailer();
  trailerHash = location.hash;
  const hero = $(".hero[data-trailer]");
  if (!hero || !hero.dataset.trailer || REDUCED || prefs.get("trailers", true) === false) return;
  trailerTimer = setTimeout(async () => {
    const id = hero.dataset.trailer;
    let plan;
    try { plan = await api("/api/play/" + encodeURIComponent(id) + "?trailer=1&" + Player.capsQuery()); } catch (e) { return; }
    if (!document.contains(hero) || Player.isOpen() || document.hidden || $("video.trailer", hero)) return;
    const d = plan.duration || 0;
    let src = "/media/" + encodeURIComponent(id) + "/preview.mp4?hd=1" + madeBy("&");
    if (d >= 8 * 60 && plan.trailer !== "clip" && plan.mode !== "unsupported") {
      const from = Math.round(Math.min(d * (0.12 + Math.random() * 0.5), d - TRAILER_SECONDS - 120));
      src = plan.trailer === "direct" ? plan.url + "?trailer=1#t=" + from
        : "/media/" + encodeURIComponent(id) + "/stream?trailer=1&mode=" + plan.mode + "&t=" + from + (plan.mode === "transcode" ? "&h=480" : "");
    }
    const v = document.createElement("video");
    v.className = "hero-clip trailer"; v.dataset.id = id; v.playsInline = true; v.preload = "auto"; v.setAttribute("playsinline", "");
    v.muted = !clipSound();
    const ctl = $(".trailer-ctl", hero);
    let start = null;
    v.addEventListener("playing", () => {
      v.classList.add("on"); hero.classList.add("trailer-on");
      if (ctl) { ctl.hidden = false; $("[data-trailer-sound]", ctl).hidden = false; $("[data-trailer-replay]", ctl).hidden = true; }
      trailerSoundBtn(v);
    }, { once: true });
    v.addEventListener("timeupdate", () => {
      if (start === null && v.currentTime > 0) start = v.currentTime;
      if (start !== null && v.currentTime - start >= TRAILER_SECONDS) endTrailer(v);
    });
    v.addEventListener("ended", () => endTrailer(v));
    v.addEventListener("error", () => { dropClip(v); hero.classList.remove("trailer-on"); }, { once: true });
    v.src = src;
    const bg = $(".hero-bg", hero);
    if (bg) bg.after(v); else hero.prepend(v);
    playClip(v);
  }, now ? 0 : 2500);
}
function viewHome() {
  if (!shows.length && !movies.length) return viewEmptyLibrary();
  const slides = heroSlides();
  setGlow(slides[0] && (slides[0].backdrop || slides[0].poster));
  const cont = Object.keys(progress).filter(id => byId.has(id) && inProgress(id) && notAdult(byId.get(id)) && !hiddenFromRows(byId.get(id)))
    .sort((a, b) => progress[b].at - progress[a].at).slice(0, 14).map(id => byId.get(id));
  const fresh = shows.map(s => ({ s, eps: newEpisodes(s) })).filter(x => x.eps.length && !hiddenFromRows(x.s))
    .sort((a, b) => Math.max(...b.eps.map(e => e.added)) - Math.max(...a.eps.map(e => e.added)));
  const freshShows = new Set(fresh.map(x => x.s));
  const nextUps = shows.map(s => ({ s, n: upNext(s) }))
    .filter(x => x.n && !x.n.fresh && !x.n.resume && !freshShows.has(x.s) && !hiddenFromRows(x.s)).sort((a, b) => lastTouched(b.s) - lastTouched(a.s))
    .map(x => wideCard(x.n.ep));
  const newEps = fresh.map(x => {                       // plays what comes next for you; says how many are new
    const nx = upNext(x.s), ep = nx && !nx.fresh ? nx.ep : x.eps[0];
    return wideCard(ep, (x.eps.length > 1 ? plural(x.eps.length, "new episode") : "New episode " + epCode(x.eps[0])) +
      (ep !== x.eps[0] ? " · next for you: " + epCode(ep) : ""));
  });
  const added = shows.flatMap(s => s.order).sort((a, b) => b.added - a.added).slice(0, 14);
  const newMovies = movies.slice().sort((a, b) => b.added - a.added).slice(0, 14);
  // A different few each day (the same all day, so rows don't jump about).
  const day = Math.floor(Date.now() / 864e5), mix = list => list.map(x => [x, hue(x.id + day)]).sort((a, b) => a[1] - b[1]).map(p => p[0]);
  const minutes = x => x.runtime || (x.duration ? x.duration / 60 : 0);
  const films = movies.filter(m => m.collection !== "Home Videos");
  const shortOnes = mix(films.filter(m => !prog(m.id) && minutes(m) && minutes(m) <= 95)
    .concat(shows.filter(s => !lastTouched(s) && s.runtime && s.runtime <= 30))).slice(0, 20);
  const unseenMovies = mix(films.filter(m => !prog(m.id) && !newMovies.includes(m))).slice(0, 20);
  const rows = {
    banner: heroCarousel,
    continue: () => rail("Continue watching", "wide", cont.map(i => wideCard(i))),
    "new-episodes": () => rail("New episodes", "wide", newEps),
    "coming-up": () => rail("Coming up", "posters", shows.filter(s => s.next_air && lastTouched(s) && (new Date(s.next_air.aired + "T12:00:00") - Date.now()) < 31 * 864e5)
      .sort((a, b) => a.next_air.aired.localeCompare(b.next_air.aired))
      .map(s => posterCard(s, epCode({ kind: "episode", s: s.next_air.s, e: s.next_air.e }) + " · " + airDay(s.next_air.aired)))),
    "next-up": () => rail("Next up", "wide", nextUps),
    "my-list": () => rail("My List", "posters", myList().map(x => x.seasons ? posterCard(x) : movieCard(x)), "#/mylist"),
    because: becauseYouWatched,
    shows: () => rail("Shows", "posters", shows.slice().sort((a, b) => lastTouched(b) - lastTouched(a) || b.added - a.added).slice(0, 30).map(posterCard), "#/shows"),
    "new-movies": () => rail("New movies", "posters", newMovies.map(movieCard), "#/movies"),
    short: () => shortOnes.length >= 4 ? rail("Something short", "posters", shortOnes.map(x => x.seasons ? posterCard(x) : movieCard(x))) : "",
    unseen: () => unseenMovies.length >= 6 ? rail("Movies you haven't seen", "posters", unseenMovies.map(movieCard), "#/movies") : "",
    "recent-episodes": () => rail("Recently added episodes", "wide", added.map(i => wideCard(i))),
    genres: () => [...genreMap(shows.concat(movies))].filter(([, l]) => l.length >= 3).slice(0, 6).map(([g, l]) =>
      rail(g, "posters", l.slice(0, 20).map(x => x.seasons ? posterCard(x) : movieCard(x)),
           (l.some(x => x.seasons) && !l.some(x => !x.seasons) ? "#/shows/" : "#/movies/") + encodeURIComponent(g))).join("")
  };
  const { order, hidden } = homeLayout();
  const waiting = session.user.admin && session.waiting ? `<section class="app-offer"><div><b>${session.waiting === 1 ? "Someone" : session.waiting + " people"} asked for an account</b>
    <span>They're waiting for you in Server → People.</span></div><div class="row-actions"><a class="btn primary" href="#/server/people">Have a look</a></div></section>` : "";
  const shown = order.filter(id => !hidden.has(id)), banner = shown[0] === "banner" ? rows.banner() : "";
  return banner + discHome() + waiting + appOffer() + boxGuestOffer() + shown.filter(id => id !== "banner").map(id => rows[id]()).join("") +   // notes under the banner (it reaches up under the header)
    (session.user.guest ? "" : `<div class="home-edit"><button class="btn ghost" data-home-edit="1">${icon("i-palette")}Arrange Home</button></div>`);
}
/* What's on Home, and in which order: each profile's own (on every screen), or Sofa's. The banner stays
   at the top when it's on. */
const HOME_ROWS = [["banner", "Featured banner"], ["continue", "Continue watching"], ["new-episodes", "New episodes"],
  ["coming-up", "Coming up"], ["next-up", "Next up"], ["my-list", "My List"], ["because", "Because you watched…"],
  ["shows", "Shows"], ["new-movies", "New movies"], ["short", "Something short"], ["unseen", "Movies you haven't seen"],
  ["recent-episodes", "Recently added episodes"], ["genres", "A row for each genre"]];
function homeLayout() {
  const mine = (session && session.user && session.user.prefs && session.user.prefs.home) || {};
  const known = HOME_ROWS.map(r => r[0]);
  const order = (mine.order || []).filter((id, i, a) => known.includes(id) && a.indexOf(id) === i && id !== "banner");
  known.forEach((id, i) => { if (id !== "banner" && !order.includes(id)) order.splice(Math.min(i, order.length), 0, id); });   // rows Sofa added since
  return { order: ["banner"].concat(order), hidden: new Set(mine.hidden || []) };
}
let homeSave = 0;
function saveHome(layout) {
  session.user.prefs = Object.assign({}, session.user.prefs, { home: layout ? { order: layout.order, hidden: [...layout.hidden] } : undefined });
  if (!layout) delete session.user.prefs.home;
  clearTimeout(homeSave);
  homeSave = setTimeout(() => api("/api/me/prefs", { home: layout ? session.user.prefs.home : null }).catch(e => toast(e.message)), 400);
}
function homeDialog() {
  const label = id => (HOME_ROWS.find(r => r[0] === id) || [id, id])[1];
  const list = () => { const { order, hidden } = homeLayout(); return order.map((id, i) => `<li class="home-row${hidden.has(id) ? " off" : ""}">
      <span class="grip">${i ? i : "★"}</span><b>${esc(label(id))}</b>
      ${id === "banner" ? `<span class="spacer"></span><span class="spacer"></span>` : `<button class="mini" data-row-move="${id}" data-by="-1" aria-label="Move ${esc(label(id))} up"${i <= 1 ? " disabled" : ""}>↑</button>
      <button class="mini" data-row-move="${id}" data-by="1" aria-label="Move ${esc(label(id))} down"${i === order.length - 1 ? " disabled" : ""}>↓</button>`}
      <button class="switch" role="switch" aria-checked="${!hidden.has(id)}" data-row-show="${id}" aria-label="Show ${esc(label(id))}"></button></li>`).join(""); };
  const d = openDialog(`<h2>Arrange Home</h2><p>What ${esc(session.user.name)} sees on Home, top to bottom, on every screen. Rows with nothing in them don't show.</p>
    <ol class="home-rows">${list()}</ol>
    <div class="actions"><button class="btn ghost" data-home-reset="1">Sofa's own</button><button class="btn primary" data-dismiss="1">Done</button></div>`);
  d.addEventListener("click", e => {
    const t = e.target.closest("[data-row-move],[data-row-show],[data-home-reset]"); if (!t) return;
    const lay = homeLayout(), key = t.dataset.rowMove ? `[data-row-move="${t.dataset.rowMove}"][data-by="${t.dataset.by}"]` : t.dataset.rowShow ? `[data-row-show="${t.dataset.rowShow}"]` : "[data-home-reset]";
    if (t.dataset.homeReset) saveHome(null);
    else if (t.dataset.rowShow) { const id = t.dataset.rowShow; if (lay.hidden.has(id)) lay.hidden.delete(id); else lay.hidden.add(id); saveHome(lay); }
    else {
      const i = lay.order.indexOf(t.dataset.rowMove), j = i + +t.dataset.by;
      if (j < 1 || j >= lay.order.length) return;
      [lay.order[i], lay.order[j]] = [lay.order[j], lay.order[i]]; saveHome(lay);
    }
    $(".home-rows", d).innerHTML = list();
    const again = $(key, d); (again && !again.disabled ? again : $("[data-dismiss]", d)).focus();
    if (location.hash === "#/" || !location.hash) rerender();
  });
}
document.addEventListener("click", e => {
  const t = e.target.closest("[data-signup-yes],[data-signup-no]"); if (!t) return;
  const yes = !!t.dataset.signupYes, id = t.dataset.signupYes || t.dataset.signupNo, name = t.dataset.userName;
  if (!yes && !confirm(`Turn down ${name}? Their request is deleted.`)) return;
  adminAction(async () => {
    await api(`/api/admin/users/${id}/${yes ? "approve" : "decline"}`, yes ? { kids: !!t.dataset.kids } : {});
    session.waiting = Math.max(0, (session.waiting || 1) - 1);
    toast(yes ? `${name} can sign in now.` : `${name}'s request is turned down.`);
  });
});
// By keyboard, the menu's dozen links are one press to pass on every page.
$("#skip").addEventListener("click", () => { $("#view").focus({ preventScroll: true }); $("#view").scrollIntoView(); });
document.addEventListener("click", e => { if (e.target.closest("[data-home-edit]")) { if (document.querySelector(".dialog-scrim")) history.back(); setTimeout(homeDialog, 60); } });
/* ---------- Sofa's Fire TV app ----------
   In Silk on a Fire TV: "Install the Sofa app". Sofa keeps the app on its computer and installs it on this
   Fire TV over the home network (it asks once, on the TV). Inside the app: "Update" when Sofa has a newer one. */
let appsInfo = null;
// Builds before 5 didn't say their number (they're 4 or older).
const appVersion = () => { try { return NATIVE && NATIVE.appVersion ? +NATIVE.appVersion() : 4; } catch (e) { return 4; } };
function appOffer() {
  if (!FIRE_TV || session.user.guest || Date.now() - prefs.get("appOfferHidden", 0) < 30 * 864e5) return "";
  const latest = appsInfo && appsInfo.firetv && appsInfo.firetv.version;
  if (NATIVE && !(latest && latest > appVersion())) return "";
  const [title, text, go] = NATIVE
    ? ["A newer Sofa app is ready", "It updates in a few seconds and opens again.", "Update the app"]
    : ["Sofa has an app for this Fire TV", "It plays your files as they are, so videos start straight away and never stop to convert. Sofa puts it on this Fire TV for you.", "Install the Sofa app"];
  return `<section class="app-offer"><div><b>${title}</b><span>${text}</span></div>
    <div class="row-actions"><button class="btn primary" data-app-install="1">${go}</button><button class="btn ghost" data-app-later="1">Not now</button></div></section>`;
}
/* A Sofa Box opens as Guest at home (something to watch straight away); Home offers signing in, gently: your own
   list and places, on every screen, from the phone (no typing). "Not now" puts it away for three days. */
function boxGuestOffer() {
  if (!window.SofaBox || !session.user.guest || Date.now() - prefs.get("boxSignInLater", 0) < 3 * 864e5) return "";
  return `<section class="app-offer box-offer"><div><b>Make this TV yours</b><span>You're watching as a guest. Sign in with your phone, no typing, and this TV shows your own list, picks up where you left off on any screen and keeps your favourite channels.</span></div>
    <div class="row-actions"><button class="btn primary" data-box-signin="1">Sign in with your phone</button><button class="btn ghost" data-box-later="1">Not now</button></div></section>`;
}
document.addEventListener("click", async e => {
  const b = e.target.closest && e.target.closest("[data-box-signin],[data-box-later]");
  if (!b) return;
  if (b.dataset.boxLater) { prefs.set("boxSignInLater", Date.now()); rerender(); return; }
  prefs.set("boxSignIn", Date.now());
  await api("/api/logout", {}).catch(() => {});
  boot();
});
function appInstallDialog() {
  const update = !!NATIVE;
  const d = openDialog(`<h2>${update ? "Update the Sofa app" : "Install the Sofa app"}</h2>
    ${update ? `<p>Sofa puts the newer app on this Fire TV, then opens it again.</p>` : `<ol class="app-steps">
      <li>On this Fire TV, turn on <b>ADB debugging</b>: Settings (⚙) → My Fire TV → Developer options → ADB debugging → On.
        <span class="hint">No Developer options? Settings → My Fire TV → About, press OK on the Fire TV's name 7 times, then go back.</span></li>
      <li>Come back here and press <b>Install</b>. The TV asks "Allow USB debugging?": tick <b>Always allow from this computer</b>, then <b>OK</b>.</li>
    </ol>`}
    <p class="app-progress" role="status" hidden></p><div class="up-bar app-bar" hidden><i></i></div>
    <div class="other-way" hidden><p class="hint">Or the other way: install <b>Downloader</b> from the Amazon Appstore, allow it under
      Settings → My Fire TV → Developer options → Install unknown apps, open it, and type <code>${esc(location.origin)}/firetv</code></p></div>
    <div class="actions"><button class="btn primary" data-app-go="1">${update ? "Update" : "Install"}</button><button class="btn ghost" data-dismiss="1">Close</button></div>`);
  const msg = $(".app-progress", d), bar = $(".app-bar", d), go = $("[data-app-go]", d);
  go.focus();
  const show = st => {
    msg.hidden = false; msg.textContent = st.message || "";
    msg.classList.toggle("bad", st.state === "failed"); msg.classList.toggle("good", st.state === "done");
    bar.hidden = st.progress == null || st.state !== "copying";
    if (!bar.hidden) $("i", bar).style.width = Math.round(st.progress * 100) + "%";
    $(".other-way", d).hidden = st.state !== "failed" || update;
  };
  go.addEventListener("click", async () => {
    go.disabled = true;
    let st;
    try { st = await api("/api/apps/firetv/install", {}); } catch (e) { show({ state: "failed", message: e.message }); go.disabled = false; return; }
    show(st);
    while (d.isConnected && !["done", "failed"].includes(st.state)) {
      await new Promise(r => setTimeout(r, 700));
      try { st = await api("/api/apps/firetv/install"); show(st); } catch (e) {}
    }
    go.disabled = false;
    if (st.state === "done") {
      prefs.set("appOfferHidden", Date.now()); document.querySelectorAll(".app-offer").forEach(x => x.remove());
      go.textContent = update ? "Update" : "Install again"; $("[data-dismiss]", d).focus();
    }
    else { go.textContent = "Try again"; go.focus(); }
  });
}
document.addEventListener("click", e => {
  const b = e.target.closest("[data-app-install],[data-app-later],[data-apps-fetch]"); if (!b) return;
  if (b.dataset.appLater) { prefs.set("appOfferHidden", Date.now()); const s = b.closest(".app-offer"); if (s) s.remove(); return; }
  if (b.dataset.appsFetch) {
    api("/api/admin/apps/fetch", {}).then(() => toast("Getting the newest Fire TV app. It shows here in a minute."), err => toast(err.message));
    return;
  }
  appInstallDialog();
});
/* Phones: the bottom bar has Home, Shows, Movies, My List and More; More has the rest. */
function viewMore() {
  setGlow("");
  const row = (href, ic, label, sub, attr) => `<${href ? `a href="${href}"` : `button ${attr}`} class="more-row">${icon(ic)}<span><b>${label}</b>${sub ? `<small>${sub}</small>` : ""}</span></${href ? "a" : "button"}>`;
  const u = session.user;
  return `<section class="more-page"><div class="more-me">${avatar(u, "")}<div><b>${esc(u.name)}</b><small>${u.guest ? "Guest" : u.kids ? "Kids profile" : u.admin ? "Runs this Sofa" : "Profile"}</small></div></div>
    <div class="more-list">
      ${visitorMode() ? "" : row("#/music", "i-music", "Music", "Albums, artists, stations")}
      ${u.kids || $('[data-nav="live"]').hidden ? "" : row("#/live", "i-live", "Live TV", "Free channels")}
      ${gamesOn() ? row("#/games", "i-games", "Games", "Free, with a keyboard or a controller") : ""}
      ${(u.adult || u.adult_ask) && !$("#navAdult").hidden ? row("#/adult", "i-lock", "Adult", "") : ""}
      ${row("#/search", "i-search", "Search", "")}
    </div>
    ${visitorMode() ? `<div class="more-list">${row("#/about", "i-info", "About this Sofa", "Privacy, copyright and who to write to")}</div>` : ""}
    ${window.SofaBox ? "" : `<a href="#/sofabox" class="more-row more-promo">${icon("i-sofabox")}<span><b>Get a Sofa Box</b><small>Your own TV box on a Raspberry Pi: Sofa, Live TV, apps and games</small></span></a>`}
    <div class="more-list">
      ${u.guest ? "" : row("", "i-palette", "Theme", "Colours, subtitles, this device", 'data-more="theme"')}
      ${u.guest ? "" : row("", "i-tv", "Pair a TV", "Sign a TV in with this phone", 'data-more="pair"')}
      ${standalone() ? "" : row("", "i-phone", "Install Sofa", "On the home screen, like an app", 'data-more="install"')}
      ${u.admin ? row("#/server", "i-gear", "Server", "Library, people, internet, updates") : ""}
      ${row("", "i-tv", "Servers", window.SofaBox ? "Switch to another server, or add one" : "Other Sofas you watch from", 'data-more="servers"')}
      ${window.SofaBox ? row("", "i-tv", "This Sofa box", "Picture, sound, Wi-Fi, controllers, apps", 'data-more="box"') : ""}
      ${row("", "i-exit", u.guest ? "Leave" : "Sign out", "", 'data-more="out"')}
    </div></section>`;
}
document.addEventListener("click", e => {
  const b = e.target.closest("[data-more]"); if (!b) return;
  const a = b.dataset.more;
  if (a === "theme") appearanceDialog();
  else if (a === "pair") location.hash = "#/pair";
  else if (a === "out") signOut();
  else if (a === "install") { prefs.set("installAsk", 0); installOffer(true); }
  else if (a === "servers") serversDialog();
  else if (a === "box") { if (/^(127\.0\.0\.1|localhost)(:|$)/.test(location.host)) location.hash = "#/box"; else boxGo("settings"); }
});
/* ---------- this Sofa box (a Raspberry Pi on the TV): its own settings, from the sofa ----------
   Only on the box: its agent (127.0.0.1:8091, the page's own address there) answers /box/api/... */
let boxData = null, boxNets = null, boxNet = null, boxMsg = "", boxArmed = "";
async function loadBox(after) {
  try { boxData = await (await fetch("/box/api/info")).json(); } catch (e) { boxData = { error: "The box doesn't answer." }; }
  if (after) after();
  if (location.hash === "#/box" && !Player.isOpen() && !document.querySelector(".dialog-scrim")) {
    const a = document.activeElement, key = a && a.dataset && a.dataset.boxKey;
    const y = scrollY; view.innerHTML = viewBox(); scrollTo(0, y);
    const again = key && $(`[data-box-key="${CSS.escape(key)}"]`); if (again) again.focus({ preventScroll: true });
  }
}
async function boxPost(path, body) {
  const r = await fetch("/box/api/" + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  return r.json();
}
function viewBox() {
  setGlow("");
  if (!boxData) { loadBox(); return `<section class="admin box-page"><div class="admin-head"><h1>This Sofa box</h1></div><p class="admin-lede">Loading…</p></section>`; }
  if (boxData.error) return `<section class="admin box-page"><div class="admin-head"><h1>This Sofa box</h1></div><p class="admin-lede">${esc(boxData.error)}</p></section>`;
  const b = boxData, s = b.settings;
  const pick = (key, value, label) => `<button data-box-set="${key}" data-box-value="${value}" data-box-key="${key}-${value}" aria-pressed="${String(s[key]) === String(value)}">${label}</button>`;
  const act = (a, label, cls) => `<button class="btn${cls ? " " + cls : ""}" data-box-act="${a}" data-box-key="act-${a}">${boxArmed === a ? "Press again to " + label.toLowerCase() : label}</button>`;
  const facts = [b.model, b.address, b.temperature != null ? b.temperature + " °C" : "", b.memory ? Math.round(b.memory / 1048576) + " MB" : ""].filter(Boolean);
  const themes = THEMES.map(t => `<button class="theme-swatch" data-box-set="theme" data-box-value="${t[0]}" data-box-key="theme-${t[0]}" aria-pressed="${s.theme === t[0]}"
      style="--sw-bg:${t[2]};--sw-ac:${t[3]}"><i></i><span>${esc(t[1])}</span></button>`).join("");
  return `<section class="admin box-page"><div class="admin-head"><h1>This Sofa box</h1><span class="pill">Version ${esc(b.version)}</span></div>
    <p class="admin-lede">${facts.map(esc).join(" · ")}${b.server ? ` · plays from ${esc(b.server_name || "Sofa")} (${esc(b.server.replace(/^https?:\/\//, ""))})` : ""}</p>
    ${boxMsg ? `<div class="box-msg" role="status">${esc(boxMsg)}</div>` : ""}
    <div class="panels">
      <div class="panel"><h2>Picture</h2>
        <p class="hint">Sofa sends videos the box can play smoothly. ${b.slow_board ? "A Raspberry Pi 3 plays up to 1080p H.264; Sofa converts the rest for it." : ""}</p>
        <div class="sorter inline" role="group" aria-label="Picture">${pick("quality", "auto", "Automatic")}${pick("quality", "1080", "1080p")}${pick("quality", "720", "720p")}</div>
        ${b.learned_720 && s.quality === "auto" ? `<p class="hint box-note">Videos come as 720p: at 1080p this box dropped frames.</p>${act("forget-720", "Try 1080p again")}` : ""}
      </div>
      <div class="panel"><h2>Sound</h2>
        <p class="hint">Surround goes as it is to an AV receiver or soundbar that decodes it; otherwise the box mixes it for the TV.</p>
        <div class="sorter inline" role="group" aria-label="Sound">${pick("audio", "auto", "TV or soundbar")}${pick("audio", "passthrough", "AV receiver (surround)")}</div>
      </div>
      <div class="panel wide"><h2>Boot screen</h2>
        <p class="hint">What the TV shows while the box starts: Sofa's own loading screen in a colour of your choice, with a name under it.</p>
        <div class="box-boot"><img decoding="async" src="/box/splash.png?phase=0.45&amp;v=${encodeURIComponent(s.theme + s.boot_text)}" alt="The boot screen">
          <div><div class="themes">${themes}</div>
            <label class="field"><span>Name under the logo</span><input data-box-text="boot_text" data-box-key="boot-text" maxlength="30" value="${esc(s.boot_text || "")}" placeholder="Living room"></label>
            ${act("apply-boot", "Use it from the next start", "primary")}</div></div>
      </div>
      <div class="panel"><h2>Wi-Fi</h2>
        <p class="hint">${b.wifi ? `Connected to <b>${esc(b.wifi)}</b>.` : "Not on Wi-Fi (a network cable works best for video)."}</p>
        ${boxNets ? (boxNets.length ? `<div class="box-nets">${boxNets.map(n => `<button class="box-net" data-box-net="${esc(n.ssid)}" data-box-key="net-${esc(n.ssid)}" aria-pressed="${boxNet === n.ssid}"><b>${esc(n.ssid)}</b><small>${n.signal}%${n.secure ? " · password" : ""}</small></button>`).join("")}</div>` : `<p class="hint">No networks found.</p>`) : ""}
        ${boxNet ? `<label class="field"><span>Password for ${esc(boxNet)}</span><input type="password" data-box-key="wifi-pass" id="boxWifiPass" autocomplete="off"></label>${act("wifi-connect", "Connect", "primary")}` : act("wifi-scan", boxNets ? "Look again" : "Find networks")}
      </div>
      <div class="panel"><h2>Controllers and remotes</h2>
        <p class="hint">${b.controllers.length ? "Paired: " + b.controllers.map(esc).join(", ") + "." : "No game controllers paired yet."} The TV's own remote works over HDMI when the TV's CEC is on (VIERA Link, Anynet+, SimpLink).</p>
        <div class="row-btns">${act("pair-controller", "Pair a controller")}${act("tv-on", "Turn the TV on")}</div>
      </div>
      <div class="panel wide"><h2>The box</h2>
        <p class="hint">To check everything over SSH: <code>sofa-box doctor</code>.</p>
        <div class="row-btns">${act("choose", "Use another Sofa")}${act("restart", "Restart Sofa")}${act("reboot", "Restart the box")}</div>
      </div>
    </div></section>`;
}
document.addEventListener("click", async e => {
  const t = e.target.closest("[data-box-set],[data-box-act],[data-box-net]"); if (!t) return;
  e.preventDefault();
  if (t.dataset.boxSet) {
    const v = t.dataset.boxValue;
    boxData = Object.assign(await boxPost("settings", { [t.dataset.boxSet]: v }), {});
    boxMsg = t.dataset.boxSet === "theme" ? "Colour chosen: press “Use it from the next start” to keep it." : "Saved.";
    return loadBox();
  }
  if (t.dataset.boxNet) { boxNet = t.dataset.boxNet; loadBox(() => {}); setTimeout(() => { const p = $("#boxWifiPass"); if (p) p.focus(); }, 300); return; }
  const a = t.dataset.boxAct;
  if ((a === "reboot" || a === "restart" || a === "choose") && boxArmed !== a) { boxArmed = a; return loadBox(); }   // twice, so a stray OK doesn't
  boxArmed = "";
  if (a === "apply-boot") {
    const input = $("[data-box-text]");
    if (input) await boxPost("settings", { boot_text: input.value });
  }
  boxMsg = a === "wifi-scan" ? "Looking for networks…" : a === "wifi-connect" ? "Connecting…" : "";
  if (boxMsg) loadBox();
  const body = a === "wifi-connect" ? { ssid: boxNet, password: ($("#boxWifiPass") || {}).value || "" } : {};
  let r;
  try { r = await boxPost("action/" + a, body); } catch (err) { r = { ok: false, message: "The box doesn't answer." }; }
  if (a === "wifi-scan") boxNets = r.networks || [];
  if (a === "wifi-connect" && r.ok) { boxNet = null; boxNets = null; }
  if (r.go) { location.href = r.go; return; }
  boxMsg = r.message || (r.ok ? (a === "restart" || a === "reboot" ? "Restarting…" : "Done.") : "That didn't work.");
  loadBox();
});
document.addEventListener("change", e => {
  const t = e.target.closest("[data-box-text]"); if (!t) return;
  boxPost("settings", { [t.dataset.boxText]: t.value }).then(d => { boxData = d; boxMsg = "Saved."; loadBox(); });
});
function viewEmptyLibrary() {
  setGlow("");
  if (LIB.reading) return `<section class="empty"><i class="reading-spin" aria-hidden="true"></i><h1>Sofa is reading your library</h1>
    <p>It just started. Your shows and movies appear here in a moment, by themselves.</p></section>`;
  if (LIB.away) return `<section class="empty"><h1>${LIB.away === "folder" ? "Sofa can't get to the library's folder" : "The library's drive isn't connected"}</h1>
    <p>${LIB.away === "folder" ? "The shows and movies in it come back by themselves when it can. Nothing you've watched is forgotten." : "The shows and movies on it come back by themselves when it is. Nothing you've watched is forgotten."}</p>
    ${session.user.admin ? `<p><a class="btn" href="#/server">Open the Server page</a></p>` : ""}</section>`;
  if (visitorMode()) return `<section class="empty"><h1>Nothing shared yet</h1>
    <p>${esc((session.share || {}).title || "This Sofa")} hasn't shared any shows or movies yet. Come back later.</p>${(session.share || {}).live || gamesOn() ? `<p class="row-actions">${(session.share || {}).live ? `<a class="btn primary" href="#/live">${icon("i-live")} Watch Live TV</a>` : ""}${gamesOn() ? `<a class="btn" href="#/games">${icon("i-games")} Play a game</a>` : ""}</p>` : ""}</section>`;
  if (!session.user.admin && session.retro_tv)          // a guest or a viewer: something on now, not the server's chores
    return boxGuestOffer() + (session.retro_eras ? `<section class="empty"><h1>Retro TV is on</h1>
    <p>Saturday mornings, Toonami, TRL, the 2000s as they aired, and every decade back to the 50s, on the clock like real TV. Your own shows and movies show up here once they're on this Sofa.</p>
    <p><a class="btn primary" href="#/live">Watch Retro TV</a></p></section>` : `<section class="empty"><h1>Classic Cinema is on</h1>
    <p>Old films and classic TV on the clock, like real TV: noir, westerns, silent films, cartoons and more. Your own shows and movies show up here once they're on this Sofa.</p>
    <p><a class="btn primary" href="#/live">Watch Classic Cinema</a></p></section>`);
  return `<section class="empty"><h1>Nothing to watch yet</h1>
    <p>Drop shows and movies into the <b>Inbox</b> folder on the server. Sofa names them, files them and adds artwork within a minute.</p>
    ${session.user.admin ? `<p><a class="btn" href="#/server">Open the Server page</a></p>` : ""}</section>`;
}
const SORTS = {
  name: ["Name", (a, b) => a.name.localeCompare(b.name)],
  added: ["Recently added", (a, b) => b.added - a.added],
  size: ["Most episodes", (a, b) => b.count - a.count],
  year: ["Premiered", (a, b) => (a.premiered || "9").localeCompare(b.premiered || "9")]
};
/* Genres: from TVmaze (shows), and TMDB, the iTunes Store or .nfo files (movies). */
function genreMap(list) {
  const m = new Map();
  list.forEach(x => (x.genres || []).forEach(g => { if (!m.has(g)) m.set(g, []); m.get(g).push(x); }));
  return new Map([...m].sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0])));
}
function genreChips(map, base, current) {
  if (!map.size) return "";
  return `<div class="chips genre-chips" role="group" aria-label="Genres"><a class="chip" href="${base}" aria-current="${!current}">All</a>${[...map].map(([g, l]) =>
    `<a class="chip" href="${base}/${encodeURIComponent(g)}" aria-current="${g === current}">${esc(g)} <small>${l.length}</small></a>`).join("")}</div>`;
}
/* ---------- languages ---------- */
/* Each title carries its sound's languages (langs.a: codes like "es" or "es-419") and its subtitles' (langs.s), read from
   the file's own tags and track names, or (langs.by === "name") from the file's name: sofa/languages.py. They're named
   in this device's language: Sofa's own names in English and Spanish, the browser's for the rest. */
const LANG_NAMES = { en: ["English", "Inglés"], es: ["Spanish", "Español"], fr: ["French", "Francés"], de: ["German", "Alemán"],
  it: ["Italian", "Italiano"], pt: ["Portuguese", "Portugués"], ja: ["Japanese", "Japonés"], ko: ["Korean", "Coreano"],
  zh: ["Chinese", "Chino"], ru: ["Russian", "Ruso"], ar: ["Arabic", "Árabe"], hi: ["Hindi", "Hindi"], ca: ["Catalan", "Catalán"],
  "es-419": ["Spanish (Latin America)", "Español (Latinoamérica)"], "es-ES": ["Spanish (Spain)", "Español (España)"],
  "es-MX": ["Spanish (Mexico)", "Español (México)"], "pt-BR": ["Portuguese (Brazil)", "Portugués (Brasil)"],
  "pt-PT": ["Portuguese (Portugal)", "Portugués (Portugal)"], "fr-CA": ["French (Canada)", "Francés (Canadá)"] };
const LANG3 = { eng: "en", spa: "es", fre: "fr", fra: "fr", ger: "de", deu: "de", ita: "it", por: "pt", jpn: "ja", kor: "ko", chi: "zh", zho: "zh", rus: "ru" };
const UI_LANG = String(prefs.get("lang", null) || navigator.language || "en"),      // (Theme → Language, else the device's)
       UI_ES = /^es\b/i.test(UI_LANG), UI_OURS = UI_ES || /^en\b/i.test(UI_LANG);
let langIntl = null;
try { langIntl = new Intl.DisplayNames([UI_LANG], { type: "language" }); } catch (e) {}
const langBase = c => String(c || "").split("-")[0];
function langName(code) {
  if (!code) return "";
  const ours = LANG_NAMES[code];
  if (ours && UI_OURS) return ours[UI_ES ? 1 : 0];
  let n = "";
  try { n = langIntl ? langIntl.of(code) : ""; } catch (e) {}
  if (!n || n === code) n = (ours || LANG_NAMES[langBase(code)] || [code.toUpperCase()])[0];
  return n.charAt(0).toUpperCase() + n.slice(1);
}
const FROM_NAME = "From the file's name: its tracks don't say";
const langSet = x => [...new Set(((x.langs || {}).a || []).map(langBase))];
/* The mark on a card: "EN + ES" for two or more, one language's code when it isn't the library's usual one, "2 AUDIO"
   when the file has tracks that don't say what they are. Nothing when there's nothing a glance needs. */
function langBadge(x) {
  const l = x.langs;
  if (!l || x.adult) return "";
  const a = langSet(x);
  let text = "";
  if (a.length > 1) text = a.slice(0, 3).map(c => c.toUpperCase()).join(" + ") + (a.length > 3 ? " +" + (a.length - 3) : "");
  else if (a.length === 1) text = l.dual ? a[0].toUpperCase() + " + ?" : a[0] !== LIB.mainLang ? a[0].toUpperCase() : "";
  else if (l.dual) text = "DUAL";
  else if (l.n > 1) text = l.n + " AUDIO";
  if (!text) return "";
  const names = a.map(langName).join(", ");
  return `<span class="lang-badge${l.by === "name" || (l.dual && a.length < 2) ? " by-name" : ""}" title="${esc((names ? "Audio: " + names : "More than one audio track") + (l.by === "name" ? ". " + FROM_NAME : ""))}">${esc(text)}</span>`;
}
/* The line on a title's page: "Audio English · Spanish (Latin America)   Subtitles Spanish · English". A show says in
   how many of its episodes when not in all. */
function langLine(x) {
  const l = x.langs;
  if (!l) return "";
  const some = l.some || {}, total = x.count || 0;
  const audio = (l.a || []).map(c => esc(langName(c)) + (some[c] && total ? ` <small>${some[c]} of ${total} episodes</small>` : ""));
  const subs = [...new Set((l.s || []).map(c => langName(c)))].map(esc);
  if (!audio.length && l.dual) audio.push("Two or more languages");
  else if (!audio.length && l.n > 1) audio.push(l.n + " tracks, not labelled");
  if (!audio.length && !subs.length) return "";
  return `<p class="facts lang-line">${audio.length ? `<span><b>Audio</b> ${audio.join(" · ")}${l.by === "name" ? ` <small class="by-name" title="${esc(FROM_NAME)}">from the file's name</small>` : ""}</span>` : ""}${subs.length ? `<span><b>Subtitles</b> ${subs.join(" · ")}</span>` : ""}</p>`;
}
/* A track's line in the player's menu, named in this device's language. */
function trackLabel(t) {
  if (!t.code) return t.label;
  const rest = t.codec !== undefined ? [t.title, [t.codec, t.layout].filter(Boolean).join(" ")] : [t.forced ? "forced" : "", t.sdh ? "SDH" : ""];
  return [langName(t.code)].concat(rest.filter(Boolean)).join(" · ");
}
/* The same language, however it was saved: this app used to keep the file's own tag ("spa"), and now keeps "es". */
const sameLang = (t, want) => !!want && (t.lang === want || (!!t.code && langBase(t.code) === (LANG3[want] || langBase(want))));
let langFilter = "";
function langChips(list) {
  const counts = new Map();
  list.forEach(x => langSet(x).forEach(c => counts.set(c, (counts.get(c) || 0) + 1)));
  const dual = list.filter(x => langSet(x).length > 1).length;
  if (counts.size < 2 && !dual) { langFilter = ""; return ""; }
  const rows = [...counts].sort((a, b) => b[1] - a[1]).slice(0, 8);
  if (langFilter && langFilter !== "2+" && !counts.has(langFilter)) langFilter = "";
  return `<div class="sorter lang-filter" role="group" aria-label="Audio language"><button data-lang-filter="" aria-pressed="${!langFilter}">Any audio</button>${rows.map(([c, n]) =>
    `<button data-lang-filter="${esc(c)}" aria-pressed="${c === langFilter}">${esc(langName(c))} <small>${n}</small></button>`).join("")}${dual ? `<button data-lang-filter="2+" aria-pressed="${langFilter === "2+"}">Two or more <small>${dual}</small></button>` : ""}</div>`;
}
const langMatch = x => !langFilter || (langFilter === "2+" ? langSet(x).length > 1 : langSet(x).includes(langFilter));

/* ---------- a title's file, in full ---------- */
/* Under a movie's page and under each episode (its Details button): the picture, each sound and subtitle track with its
   language, the file, and how this device gets it. Asked for after the page is drawn (/api/details reads the file once
   and keeps it), so the page never waits for it. */
const rateOf = n => n >= 1e6 ? (n / 1e6).toFixed(n >= 1e7 ? 0 : 1) + " Mbps" : Math.round(n / 1000) + " kbps";
const detailsSeen = new Map();
function detailsHtml(d) {
  if (!d || !d.read) return `<p class="fd-none">Sofa hasn't read this file yet.</p>`;
  const v = d.video, f = d.file || {}, L = d.languages || {}, aud = d.audio || [], subs = d.subs || [];
  const unknown = `<span class="fd-unknown" title="The file doesn't say, and neither does its name">Language not labelled</span>`;
  const by = t => t.by === "name" ? ` <small class="by-name" title="${esc(FROM_NAME)}">from the file's name</small>` : t.by === "title" ? ` <small class="by-name" title="The track has no language tag: this is from the track's own name">from the track's name</small>` : "";
  const best = aud.slice().sort((a, b) => (parseFloat(b.layout) || 0) - (parseFloat(a.layout) || 0))[0];
  const set = [...new Set(aud.map(a => langBase(a.code)).filter(Boolean))];
  const chips = [v && v.quality, v && v.hdr, v && v.codec, best && [best.codec, best.layout].filter(Boolean).join(" "),
                 set.length > 1 ? set.map(c => c.toUpperCase()).join(" + ") : set.length ? langName(set[0]) : ""].filter(Boolean);
  const play = d.play || {}, why = (play.why || []).join(", ");
  const how = play.mode === "direct" ? `<span class="fd-play ok">${icon("i-check")}Plays as it is on this device</span>`
    : play.mode === "remux" ? `<span class="fd-play">Repackaged for this device<small>${esc(why || "the picture and sound are sent as they are")}</small></span>`
    : play.mode === "transcode" ? `<span class="fd-play conv">Converted for this device<small>${esc(why)}${play.max_height ? " · sent at " + play.max_height + "p" : ""}</small></span>`
    : play.mode ? `<span class="fd-play conv">Can't play here yet<small>${esc(why)}</small></span>` : "";
  const named = (L.named || []).filter(c => !aud.some(a => a.code === c));
  const row = (label, body) => body ? `<div class="fd-row"><dt>${label}</dt><dd>${body}</dd></div>` : "";
  return `<div class="fd-top"><div class="fd-chips">${chips.map(c => `<span>${esc(c)}</span>`).join("")}</div>${how}</div>
    <dl class="fd-grid">
      ${row("Picture", v ? [v.width && v.height ? v.width + " × " + v.height : "", v.fps ? (Math.round(v.fps * 1000) / 1000) + " fps" : "", v.bit_rate ? rateOf(v.bit_rate) : "", v.hdr || (v.codec && /10-bit/.test(v.codec) ? "" : "SDR"), v.interlaced ? "interlaced" : ""].filter(Boolean).map(esc).join(" · ") : "")}
      ${row("Audio", aud.length ? `<ol class="fd-tracks">${aud.map(a => `<li><b>${a.code ? esc(langName(a.code)) : unknown}</b>${by(a)}<span>${esc([[a.codec, a.layout].filter(Boolean).join(" "), a.bit_rate ? rateOf(a.bit_rate) : "", a.title && a.code ? "“" + a.title + "”" : a.title, a.commentary ? "commentary" : "", a.described ? "audio description" : "", a.default && aud.length > 1 ? "plays first" : ""].filter(Boolean).join(" · "))}</span></li>`).join("")}</ol>${named.length ? `<p class="fd-note">The file's name says ${esc(named.map(langName).join(" and "))}. Its tracks aren't labelled, so Sofa can't say which is which.</p>` : ""}` : v ? "No sound" : "")}
      ${row("Subtitles", subs.length ? `<ul class="fd-subs">${subs.map(t => `<li>${t.code ? esc(langName(t.code)) : unknown}${by(t)}<small>${esc([t.forced ? "forced" : "", t.sdh ? "SDH" : "", t.kind === "file" ? "a file beside the video" : t.kind === "picture" ? "pictures (" + t.format + ")" : t.format].filter(Boolean).join(" · "))}</small></li>`).join("")}</ul>` : "None")}
      ${d.original ? row("Made in", esc(langName(d.original)) + ` <small>the title's original language, from its details: this file may be dubbed</small>`) : ""}
      ${row("File", [f.ext ? f.ext.toUpperCase() : "", f.size ? bytes(f.size) : "", f.duration ? dur(f.duration) : "", f.bit_rate ? rateOf(f.bit_rate) + " overall" : "", f.chapters ? plural(f.chapters, "chapter") : "", f.added ? "added " + dateOf(f.added * 1000) : ""].filter(Boolean).map(esc).join(" · ") +
        (d.has && (d.has.intro || d.has.scrub) ? `<small>${[d.has.intro ? "Skip Intro found" : "", d.has.scrub ? "scrubbing previews made" : ""].filter(Boolean).join(" · ")}</small>` : "") + (f.name ? `<small class="fd-name">${esc(f.name)}</small>` : ""))}
    </dl>`;
}
async function loadDetails(box) {
  const id = box.dataset.details;
  if (!id || box.dataset.loaded === id) return;
  box.dataset.loaded = id;
  const body = $(".fd-body", box);
  let d = detailsSeen.get(id);
  if (!d) {
    try { d = await api("/api/details/" + encodeURIComponent(id) + "?" + Player.capsQuery(!!(NATIVE && NATIVE.play))); } catch (e) { d = null; }
    if (d) detailsSeen.set(id, d);
  }
  if (!document.contains(box) || box.dataset.details !== id) return;
  body.innerHTML = d ? detailsHtml(d) : `<p class="fd-none">Sofa couldn't read this file's details just now.</p>`;
  box.classList.add("ready");
}
const detailsBox = (id, open) => `<section class="file-details${open ? "" : " in-row"}" data-details="${esc(id)}" aria-label="This file" tabindex="0"><h2>This file</h2><div class="fd-body"><p class="fd-none">Reading the file…</p></div></section>`;

/* Filters on the Shows and Movies pages: a genre, what you've watched, and a box that matches names,
   genres, networks, studios, collections and years. A genre also lists titles with its name in the title
   (Adventure Time under Adventure), apart, since the services don't always file them there. */
let pageFilter = "", seenFilter = "all", filterPage = "", toolsOpen = false;
const SEEN = { all: "All", new: "Not started", watching: "Watching", done: "Watched" };
function seenState(x) {
  if (x.seasons) {
    if (!lastTouched(x)) return "new";
    return x.order.length && x.order.every(ep => isDone(ep.id)) ? "done" : "watching";
  }
  return isDone(x.id) ? "done" : prog(x.id) ? "watching" : "new";
}
function filterMatch(x, q) {
  if (!q) return true;
  return [x.name, x.title, x.network, x.studio, x.collection, String(yearOf(x) || "")].concat(x.genres || [])
    .some(v => fold(v).includes(q));
}
/* On a phone these took most of the first screen (the sort, a box, what you've watched and the audio, a row each, under
   the genres: at 375 x 667 the first poster started 525 px down, and on a 320 px phone not at all), so there the box,
   Surprise me (its icon) and "Sort and filter" share one row, and the rest opens under it (sofa.css). The sort is
   drawn twice for that: by the page's name on a bigger screen, under "Sort and filter" on a phone. What's chosen
   while it's shut shows as a number on it. */
function filterTools(kind, sortRow) {
  const seen = seenFilter, langs = langChips(kind === "shows" ? shows : movies), on = (seen !== "all") + !!langFilter;
  return `<div class="filter-tools${toolsOpen ? " open" : ""}"><button class="btn" data-surprise="${kind}" title="Surprise me">${icon("i-shuffle")}<span>Surprise me</span></button><input id="pageFilter" type="search" placeholder="Filter by name, genre, network or year" aria-label="Filter ${kind}" value="${esc(pageFilter)}" autocomplete="off">
    <button class="btn tools-btn" data-tools aria-expanded="${toolsOpen}" aria-controls="toolsMore" title="Sort and filter">${icon("i-sliders")}<span>Sort and filter</span>${on ? `<b class="tools-n">${on}</b>` : ""}</button>
    <div class="tools-more" id="toolsMore">${sortRow ? sortRow.replace('class="sorter"', 'class="sorter sort-here"') : ""}<div class="sorter" role="group" aria-label="What you've watched">${Object.keys(SEEN).map(k =>
      `<button data-seen="${k}" aria-pressed="${k === seen}">${SEEN[k]}</button>`).join("")}</div>${langs}</div></div>`;
}
/* "No movies match": with a button that clears what's chosen, wherever it is (on a phone it can be shut away). */
const noMatch = words => `<p class="count no-match">${words}${pageFilter || seenFilter !== "all" || langFilter ? ` <button class="link-btn" data-clear-filters>Clear the filter</button>` : ""}</p>`;
function applyFilters(list) {
  const seen = seenFilter, q = fold(pageFilter).trim();
  return list.filter(x => (seen === "all" || seenState(x) === seen) && langMatch(x) && filterMatch(x, q));
}
function namedLike(all, genre, already) {
  const g = fold(genre).trim();
  if (!g) return [];
  return all.filter(x => !already.includes(x) && (" " + fold(x.name || x.title).replace(/[^a-z0-9]+/g, " ") + " ").includes(" " + g + " "));
}
function viewShows(genre) {
  const gm = genreMap(shows);
  if (genre && !gm.has(genre)) genre = null;
  const pool = genre ? gm.get(genre) : shows;
  setGlow(pool[0] && pool[0].backdrop);
  const sort = SORTS[prefs.get("sort", "name")] ? prefs.get("sort", "name") : "name";
  const list = applyFilters(pool).sort(SORTS[sort][1]);
  const named = genre ? applyFilters(namedLike(shows, genre, pool)).sort(SORTS[sort][1]) : [];
  const sortRow = `<div class="sorter" role="group" aria-label="Sort shows">${Object.keys(SORTS).map(k =>
      `<button data-sort="${k}" aria-pressed="${k === sort}">${SORTS[k][0]}</button>`).join("")}</div>`;
  return `<section class="page lib-page"><div class="page-head"><h1>${esc(genre || "Shows")}</h1><span class="count">${plural(list.length, "show")}</span>${keepOn() && !genre ? `<a class="btn keep-entry" href="#/free/shows">${icon("i-download")}Free to keep</a>` : ""}
    ${sortRow}</div>
    ${genreChips(gm, "#/shows", genre)}
    ${filterTools("shows", sortRow)}
    ${list.length ? grid(list.map(posterCard)) : noMatch("No shows match.")}
    ${named.length ? `<h2 class="collection-title">With "${esc(genre)}" in the name</h2><div class="grid">${named.map(posterCard).join("")}</div>` : ""}</section>`;
}
const MSORTS = {
  name: ["Name", (a, b) => a.title.localeCompare(b.title)],
  added: ["Recently added", (a, b) => b.added - a.added],
  year: ["Year", (a, b) => (b.year || 0) - (a.year || 0)]
};
function collections(list) {
  const groups = new Map();
  list.forEach(m => { if (m.collection) { if (!groups.has(m.collection)) groups.set(m.collection, []); groups.get(m.collection).push(m); } });
  return groups;
}
function viewMovies(list, heading, base, genre) {
  list = list || movies; heading = heading || "Movies"; base = base || "#/movies";
  const all = list, gm = genreMap(list);
  if (genre && gm.has(genre)) { list = gm.get(genre); heading = genre; } else genre = null;
  setGlow(list[0] && (list[0].backdrop || list[0].poster));
  const sort = MSORTS[prefs.get("msort", "name")] ? prefs.get("msort", "name") : "name";
  const filtering = !!pageFilter.trim() || seenFilter !== "all" || !!langFilter;
  const shown = applyFilters(list), groups = collections(shown);
  const sorted = shown.sort(MSORTS[sort][1]);
  const named = genre ? applyFilters(namedLike(all, genre, list)).sort(MSORTS[sort][1]) : [];
  const sortRow = `<div class="sorter" role="group" aria-label="Sort movies">${Object.keys(MSORTS).map(k =>
      `<button data-msort="${k}" aria-pressed="${k === sort}">${MSORTS[k][0]}</button>`).join("")}</div>`;
  let html = `<section class="page${list.length ? " lib-page" : ""}"><div class="page-head"><h1>${esc(heading)}</h1><span class="count">${plural(shown.length, "movie")}</span>${keepOn() && heading === "Movies" ? `<a class="btn keep-entry" href="#/free/movies">${icon("i-download")}Free to keep</a>` : ""}
    ${sortRow}</div>`;
  html += genreChips(gm, base, genre);
  if (list.length) html += filterTools("movies", sortRow);
  if (!list.length) html += `<p class="count">No movies yet. Drop one in the Inbox, named like "Title (1999)".</p>`;
  else if (!shown.length) html += noMatch("No movies match.");
  if (groups.size && !genre && !filtering) html += `<h2 class="collection-title">Collections</h2><div class="grid">${[...groups].sort((a, b) => a[0].localeCompare(b[0]))
    .map(([name, l]) => collectionCard(name, l)).join("")}</div><h2 class="collection-title">All movies</h2>`;
  return html + grid(sorted.map(movieCard)) +
    (named.length ? `<h2 class="collection-title">With "${esc(genre)}" in the name</h2><div class="grid">${named.map(movieCard).join("")}</div>` : "") + `</section>`;
}
function viewCollection(name) {
  const list = movies.concat(adultMovies).filter(m => m.collection === name).sort((a, b) => (a.year || 0) - (b.year || 0));
  if (!list.length) return viewMissing();
  const art = list.find(m => m.backdrop) || list.find(m => m.poster);
  setGlow(art && (art.backdrop || art.poster));
  const next = list.find(m => !isDone(m.id)) || list[0];
  return `<section class="hero short">${art && art.backdrop ? `<img decoding="async" class="hero-bg" src="${esc(artSrc(art.backdrop, 1280))}" alt="">` : ""}
    <div class="hero-body"><h1>${esc(name)}</h1><p class="facts"><span>${plural(list.length, "movie")}</span>
    <span>${esc([list[0].year, list[list.length - 1].year].filter(Boolean).filter((y, i, a) => a.indexOf(y) === i).join(" to "))}</span>
    <span>${list.filter(m => isDone(m.id)).length} watched</span></p>
    <div class="actions"><button class="btn primary" data-play="${esc(next.id)}">${icon("i-play")}${inProgress(next.id) ? "Resume" : "Play"} <small>${esc(next.title)}</small></button></div></div></section>
    <section class="page${list.some(m => m.adult) ? " adult-page" : ""}"><div class="grid">${list.map(movieCard).join("")}</div></section>`;
}
/* A title's rights record (sofa/rights.py): its licence, who publishes it and where that's said, the credit it asks
   for, and what was changed. Every public demo title has one; any Sofa shows one when it's there. */
function rightsLine(r) {
  if (!r || !r.licence) return "";
  const out = (href, text) => /^https:\/\//.test(href || "") ? `<a href="${esc(href)}" target="_blank" rel="noopener">${esc(text)}</a>` : esc(text);
  return `<dl class="rights">
    <div><dt>Licence</dt><dd>${r.licence_url ? out(r.licence_url, r.licence) : esc(r.licence)}${r.basis ? ` <span>${esc(r.basis)}</span>` : ""}</dd></div>
    ${r.publisher ? `<div><dt>From</dt><dd>${out(r.source, r.publisher)}${r.checked ? ` <span>checked ${esc(r.checked)}</span>` : ""}</dd></div>` : ""}
    ${r.credit ? `<div><dt>Credit</dt><dd>${esc(r.credit)}</dd></div>` : ""}
    ${r.changes ? `<div><dt>Changes</dt><dd>${esc(r.changes)}</dd></div>` : ""}</dl>`;
}
function viewMovie(id) {
  const m = byId.get(id);
  if (!m || m.kind !== "movie") return viewMissing();
  setGlow(m.adult ? "" : m.backdrop || m.poster);
  const p = prog(m.id), resume = inProgress(m.id);
  const link = (kind, v) => `<a href="#/adult/${kind}/${encodeURIComponent(v)}">${esc(v)}</a>`;
  const runtime = m.runtime || (p && p.d ? Math.round(p.d / 60) : null);
  const facts = [m.year ? `<span><b>${esc(m.year)}</b></span>` : "", runtime ? `<span>${Math.floor(runtime / 60) ? Math.floor(runtime / 60) + " h " : ""}${runtime % 60} min</span>` : "",
    m.certificate ? `<span class="cert">${esc(m.certificate)}</span>` : "", m.genres && m.genres.length ? `<span>${esc(m.genres.join(", "))}</span>` : "",
    m.studio ? `<span>${m.adult ? link("studio", m.studio) : esc(m.studio)}</span>` : "", m.date && m.adult ? `<span>${esc(fmtDate(m.date))}</span>` : "",
    m.adult && m.height ? `<span class="cert">${esc(quality(m.height))}</span>` : "",
    m.adult && m.category ? `<a href="#/adult/category/${encodeURIComponent(m.category)}">${esc(m.category)}</a>` : "",
    m.rating ? `<span>Rated <b>${esc(Number(m.rating).toFixed(1))}</b></span>` : "",
    m.collection ? `<a href="#/collection/${encodeURIComponent(m.collection)}">${esc(m.collection)}</a>` : ""].join("");
  const sibs = m.collection ? movies.concat(adultMovies).filter(x => x.collection === m.collection && x.id !== m.id)
    : m.adult && m.studio ? adultMovies.filter(x => x.studio === m.studio && x.id !== m.id).slice(0, 20) : [];
  return `<section class="hero movie-hero" data-trailer="${esc(m.id)}">${trailerCtl()}
    ${m.backdrop || ((m.adult || m.poster_still) && m.poster) ? `<img decoding="async" class="hero-bg" src="${esc(artSrc(m.backdrop || m.poster, 1280))}" alt="">` : m.poster ? `<img decoding="async" class="hero-bg blur" src="${esc(artSrc(m.poster, 480))}" alt="">` : ""}
    <div class="hero-body movie-body${m.adult ? " scene-body" : ""}">
      <span class="frame poster-frame${m.poster ? "" : " noimg"}${dressed(m) ? " still-poster" : ""}">${dressed(m) ? stillPoster(m, 720) : frameImg(m.poster, m.title, m.title, m.adult ? 720 : 480)}</span>
      <div>
        ${m.logo ? `<img decoding="async" class="hero-logo" src="${esc(artSrc(m.logo, 720))}" alt="${esc(m.title)}">` : `<h1>${esc(m.title)}</h1>`}
        ${m.tagline ? `<p class="tagline">${esc(m.tagline)}</p>` : ""}
        <p class="facts">${facts}</p>${langLine(m)}
        ${m.performers && m.performers.length ? `<p class="facts"><span>With ${m.adult ? m.performers.map(x => link("performer", x)).join(", ") : esc(m.performers.join(", "))}</span></p>` : ""}
        ${m.adult && m.genres && m.genres.length ? `<p class="tag-cloud small">${m.genres.slice(0, 12).map(g => `<a class="tag-chip" href="#/adult/tag/${encodeURIComponent(g)}">${esc(g)}</a>`).join("")}</p>` : ""}
        ${m.summary ? `<p class="summary">${esc(m.summary)}</p>` : ""}
        ${rightsLine(m.rights)}
        <div class="actions">
          <button class="btn primary" data-play="${esc(m.id)}">${icon("i-play")}${resume ? "Resume" : "Play"}${resume ? ` <small>${esc(clock(p.d - p.t))} left</small>` : ""}</button>
          ${resume ? `<button class="btn" data-play-start="${esc(m.id)}">Start over</button>` : ""}
          ${inRows(m) ? forgetBtn(m) : ""}
          <button class="btn ghost" data-watched="${esc(m.id)}" aria-pressed="${isDone(m.id)}">${icon("i-check")}${isDone(m.id) ? "Watched" : "Mark watched"}</button>
          ${TV || visitorMode() ? "" : `<button class="btn ghost" data-download="${esc(m.id)}">${icon("i-download")}Download</button>`}
          ${m.adult ? `<button class="btn ghost heart-btn" data-like="${esc(m.id)}" aria-pressed="${favs.has(m.id)}">♥ ${favs.has(m.id) ? "In Favorites" : "Favorite"}</button>` : listBtn(m.id)}
          ${session.user.admin ? `<button class="btn ghost" data-fix="${esc(m.id)}">${m.source ? "Fix details" : "Find details"}</button>
            <button class="btn ghost" data-manage="${esc(m.id)}">${icon("i-more")}Manage</button>${kidsBtn(m)}${shareBtn(m)}` : ""}
        </div>
        ${session.user.admin ? `<p class="fileline">${esc(m.file)}${m.source ? " · details from " + esc(m.source) : " · no details found yet"}</p>` : ""}
      </div></div></section>
    ${session.demo ? "" : detailsBox(m.id, true)}
    ${sibs.length ? rail("More " + (m.collection ? "in " + m.collection : "from " + m.studio), m.adult ? "scenes" : "posters", sibs.map(movieCard)) : ""}
    ${likeThisRail(m, sibs)}`;
}
/* ---------- Free to keep: films and TV shows anyone may download and keep ----------
   From the Internet Archive (sofa/freefilms.py): public domain, CC0, a Creative Commons licence, or a film made before
   1929. For admins, at home. A big film on top, then rows: what's being saved, most watched, by kind, by decade. A
   film's page shows its licence plainly, whose word it is, where it goes, and Save. Saved films go into Movies, a
   show's episodes into Shows, like any other file. Adult films are never here (they're in the Adult section's own). */
const KEEP = { movies: null, shows: null, one: new Map(), status: null, asking: new Set(), poll: 0 };
const keepOn = () => !!(session && session.user && session.user.admin && !session.demo && session.network !== "internet");
const keepee = () => location.hash.startsWith("#/free/");
async function keepAsk(key, url) {
  if (KEEP.asking.has(key)) return;
  KEEP.asking.add(key);
  let d;
  try { d = await api(url, undefined, 120000); } catch (e) { d = { error: e.message }; }
  KEEP.asking.delete(key);
  if (d && d.status) KEEP.status = d.status;
  if (key === "movies" || key === "shows") KEEP[key] = d; else KEEP.one.set(key, d);
  if (keepee()) rerender();
  keepWatch();
}
function keepWatch() {                                  // while something is being saved: how far, every few seconds
  clearTimeout(KEEP.poll);
  const busy = KEEP.status && KEEP.status.jobs.some(j => j.state === "queued" || j.state === "working");
  if (!busy || !keepee()) return;
  KEEP.poll = setTimeout(async () => {
    try { KEEP.status = await api("/api/free/status"); } catch (e) {}
    if (keepee() && !document.hidden) { const y = scrollY; route(false); scrollTo(0, y); }
    keepWatch();
  }, 3000);
}
const keepLic = why => why.startsWith("Public domain") ? "Public domain" : why;
function keepState(id) {
  const b = ((KEEP.status || {}).items || {})[id];
  if (!b) return null;
  if (b.left) return { pct: b.size ? Math.min(99, Math.round(100 * b.done / b.size)) : 0, text: b.files > 1 ? `Saving ${b.files - b.left + 1} of ${b.files}` : "Saving" };
  if (b.failed && b.failed === b.files) return { failed: true, text: "Didn't save" };
  return { done: true };
}
const keepHave = x => (x.items ? shows.some(s => fold(s.name) === fold(x.title)) : movies.some(m => fold(m.title) === fold(x.title) && (!x.year || !m.year || Math.abs(m.year - x.year) <= 1)));
function keepCard(x, kind) {
  const st = keepState(x.id), have = st && st.done || keepHave(x);
  return `<a class="card ${kind === "shows" ? "scene" : "poster"} keep-card" href="#/free/${kind === "shows" ? "show" : "movie"}/${encodeURIComponent(x.id)}">
    <span class="frame"><img src="${esc(x.image)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer"><span class="placeholder" style="--h:${hue(x.title)}">${esc(x.title)}</span>
      ${x.year ? `<span class="keep-year">${esc(x.year)}</span>` : ""}
      ${st && st.pct !== undefined ? `<span class="progress keep-prog"><i style="width:${st.pct}%"></i></span>` : ""}
      ${have ? `<span class="keep-have">${icon("i-check")}In ${kind === "shows" ? "Shows" : "Movies"}</span>` : ""}</span>
    <span class="t1">${esc(x.title)}</span>
    <span class="t2">${esc(st && st.text ? st.text + (st.pct !== undefined ? " · " + st.pct + "%" : "") : [kind === "shows" ? plural(x.items.length, "part") : x.kind, keepLic(x.why)].filter(Boolean).join(" · "))}</span></a>`;
}
function keepHero(x, kind) {
  if (!x) return "";
  return `<section class="hero keep-hero"><img decoding="async" class="hero-bg" src="${esc(x.image)}" alt="" referrerpolicy="no-referrer">
    <div class="hero-body"><p class="eyebrow">Free to keep · ${kind === "shows" ? "Shows" : "Movies"}</p><h1>${esc(x.title)}</h1>
      <p class="facts">${[x.year, kind === "shows" ? plural(x.items.length, "part") : x.kind].filter(Boolean).map(f => `<span>${esc(f)}</span>`).join("")}<span class="keep-lic">${icon("i-check")}${esc(keepLic(x.why))}</span></p>
      ${x.about ? `<p class="overview">${esc(x.about)}</p>` : ""}
      <div class="actions"><a class="btn primary" href="#/free/${kind === "shows" ? "show" : "movie"}/${encodeURIComponent(x.id)}">${icon("i-download")}${kind === "shows" ? "See the episodes" : "Save to Movies"}</a></div></div></section>`;
}
const KEEP_KINDS = ["Film noir", "Horror", "Science fiction", "Westerns", "Comedy", "Mystery", "Adventure", "War", "Musicals", "Silent films", "Drama", "Animation"];
function viewKeep(kind) {
  setGlow("");
  if (!keepOn()) return viewMissing();
  const d = KEEP[kind];
  const tabs = `<div class="chips keep-tabs" role="group" aria-label="Free to keep"><button data-keep-tab="movies" aria-pressed="${kind === "movies"}">Movies</button><button data-keep-tab="shows" aria-pressed="${kind === "shows"}">Shows</button></div>`;
  const head = `<div class="page-head"><h1>Free to keep</h1><span class="count">${kind === "shows" ? "TV shows" : "films"} anyone may download and keep, from the Internet Archive</span></div>`;
  if (!d) { keepAsk(kind, "/api/free/" + kind); return `<section class="page">${head}${tabs}<p class="count">Asking the Internet Archive…</p></section>`; }
  if (d.error || !d.items) return `<section class="page">${head}${tabs}<p class="count">${esc(d.error || "Nothing came back.")}</p></section>`;
  const list = d.items, card = x => keepCard(x, kind);
  const hero = list.find(x => x.about && x.about.length > 60) || list[0];
  const st = (KEEP.status || {}).items || {}, saving = list.filter(x => st[x.id]);
  const rows = [rail("Being saved and saved", kind === "shows" ? "scenes" : "posters", saving.map(card)),
    rail("Most watched", kind === "shows" ? "scenes" : "posters", list.slice(0, 24).map(card))];
  if (kind === "movies") {
    KEEP_KINDS.forEach(k => { const l = list.filter(x => x.kind === k); if (l.length >= 4) rows.push(rail(k, "posters", l.slice(0, 30).map(card))); });
    const dec = {};
    list.forEach(x => { if (x.year) { const k = x.year < 1930 ? "The silent era" : (Math.floor(x.year / 10) * 10) + "s"; (dec[k] = dec[k] || []).push(x); } });
    Object.keys(dec).sort((a, b) => (a === "The silent era" ? 0 : +a.slice(0, 4)) - (b === "The silent era" ? 0 : +b.slice(0, 4)))
      .forEach(k => { if (dec[k].length >= 4) rows.push(rail(k, "posters", dec[k].slice(0, 30).map(card))); });
  } else {
    const dec = {};
    list.forEach(x => { const k = x.year ? (Math.floor(x.year / 10) * 10) + "s" : "Undated"; (dec[k] = dec[k] || []).push(x); });
    Object.keys(dec).sort().forEach(k => { if (dec[k].length >= 3 && k !== "Undated") rows.push(rail(k, "scenes", dec[k].map(card))); });
  }
  rows.push(rail(kind === "shows" ? "Every show" : "Every film", kind === "shows" ? "scenes" : "posters", list.slice(24).map(card)));
  return `${keepHero(hero, kind)}<section class="page keep-page under-hero">${head}${tabs}${rows.join("")}
    <p class="count keep-note">Each film here is marked by the Internet Archive as free to keep: public domain, CC0 or a Creative Commons licence, or made before 1929. The mark is the word of whoever put it there; each film's page shows it. Saved ${kind === "shows" ? "episodes go into Shows" : "films go into Movies"}, named, with the details beside them. Adult films are never here.</p></section>`;
}
function viewKeepTitle(kind, id) {
  setGlow("");
  if (!keepOn()) return viewMissing();
  const key = kind + ":" + id, x = KEEP.one.get(key);
  if (x === undefined) { keepAsk(key, "/api/free/" + kind + "/" + encodeURIComponent(id)); return `<section class="page"><p class="count">Asking the Internet Archive…</p></section>`; }
  if (!x || x.error) return `<section class="page"><p class="count">${esc((x && x.error) || "That isn't free to keep any more.")} <a href="#/free/${kind === "show" ? "shows" : "movies"}">Back to Free to keep</a></p></section>`;
  const st = keepState(x.id), have = (st && st.done) || keepHave(x.episodes ? keepDict(x) : x);
  const poster = (x.poster && x.poster.poster) || x.image, back = (x.poster && x.poster.backdrop) || x.image;
  const len = x.length ? `${Math.floor(x.length / 3600) ? Math.floor(x.length / 3600) + " h " : ""}${Math.round(x.length % 3600 / 60)} min` : "";
  const size = x.files ? x.files.reduce((n, f) => n + f.size, 0) : (x.episodes || []).reduce((n, e) => n + e.size, 0);
  const goes = kind === "show" ? `Shows, as “${x.title}”, Season 1` : `Movies, as “${x.title}${x.year ? " (" + x.year + ")" : ""}”`;
  const save = st && st.pct !== undefined ? `<span class="btn primary keep-saving"><span class="progress"><i style="width:${st.pct}%"></i></span>${esc(st.text)} · ${st.pct}%</span>`
    : have ? `<span class="btn keep-done">${icon("i-check")}In ${kind === "show" ? "Shows" : "Movies"}</span>`
    : `<button class="btn primary" data-keep-save="${esc(kind)}" data-id="${esc(x.id)}">${icon("i-download")}${kind === "show" ? "Save all " + plural(x.episodes.length, "episode") : "Save to Movies"}</button>`;
  const eps = kind === "show" ? `<section class="keep-eps"><h2>Episodes</h2><ol>${x.episodes.map(e => `<li><span class="keep-ep-n">${e.n}</span><span class="keep-ep-t">${esc(e.name)}</span><small>${bytes(e.size)}</small>
      <button class="mini" data-keep-save="show" data-id="${esc(x.id)}" data-only="${esc(e.file)}">Save</button></li>`).join("")}</ol>
      <p class="count">Numbered as the Internet Archive names them, else in its order: not always the order they first aired.</p></section>` : "";
  return `<section class="hero movie-hero keep-title"><img decoding="async" class="hero-bg" src="${esc(back)}" alt="" referrerpolicy="no-referrer">
    <div class="hero-body movie-body"><span class="frame poster-frame"><img src="${esc(poster)}" alt="" referrerpolicy="no-referrer"></span>
      <div class="movie-text"><p class="eyebrow">Free to keep · ${kind === "show" ? "Shows" : "Movies"}</p><h1>${esc(x.title)}</h1>
        <p class="facts">${[x.year, x.kind, len, kind === "show" ? plural(x.episodes.length, "episode") : ""].filter(Boolean).map(f => `<span>${esc(f)}</span>`).join("")}</p>
        ${x.about ? `<p class="overview">${esc(x.about)}</p>` : ""}
        <div class="actions">${save}<a class="btn ghost" href="${esc(x.page || "https://archive.org")}" target="_blank" rel="noopener noreferrer">At the Internet Archive</a><a class="btn ghost" href="#/free/${kind === "show" ? "shows" : "movies"}">Back</a></div></div></div></section>
    <section class="page keep-page"><div class="keep-licence"><div class="keep-lic big">${icon("i-check")}${esc(keepLic(x.why))}</div>
      <p>${esc(x.words || (x.why === "Several licences" ? "Each part has its own licence, all of them free to keep." : ""))}</p>
      <dl><dt>Whose word</dt><dd>The Internet Archive's mark, set by whoever put it there${x.who ? " (" + esc(x.who) + ")" : ""}. Sofa saves that mark beside the file.</dd>
        <dt>Goes to</dt><dd>${esc(goes)}</dd>${size ? `<dt>Size</dt><dd>${bytes(size)}</dd>` : ""}</dl></div>${eps}</section>`;
}
const keepDict = o => Object.assign({}, o, { items: o.episodes || o.items || [] });
/* ---------- the Adult section ---------- */
let adultQuery = "", adultList = [];
const ASORTS = {
  newest: ["Newest", (a, b) => b.added - a.added],
  date: ["Release date", (a, b) => (b.date || String(b.year || "")).localeCompare(a.date || String(a.year || ""))],
  name: ["Name", (a, b) => a.title.localeCompare(b.title)],
  longest: ["Longest", (a, b) => (b.duration || 0) - (a.duration || 0)],
  largest: ["Largest", (a, b) => (b.size || 0) - (a.size || 0)],
  picture: ["Best picture", (a, b) => (b.height || 0) - (a.height || 0) || (b.size || 0) - (a.size || 0)]
};
/* Filters over an Adult list: the picture's size, the length, the sound's language, played or not. Each group shows
   only the choices this list has, with how many; a group with one choice isn't drawn. They last while the app is open. */
const aFilter = { pic: "", len: "", lang: "", seen: "" };
const A_PIC = [["4K", m => m.height >= 2000], ["1080p", m => m.height >= 1000 && m.height < 2000], ["720p", m => m.height >= 700 && m.height < 1000], ["SD", m => m.height > 0 && m.height < 700]];
const A_LEN = [["Under 10 min", m => m.duration > 0 && m.duration < 600], ["10 to 30", m => m.duration >= 600 && m.duration < 1800], ["Over 30", m => m.duration >= 1800]];
const A_SEEN = [["Not played", m => !prog(m.id)], ["Started", m => !!prog(m.id) && !isDone(m.id)], ["Played", m => isDone(m.id)]];
function adultFilters(list) {
  const langs = new Map();
  list.forEach(m => langSet(m).forEach(c => langs.set(c, (langs.get(c) || 0) + 1)));
  const groups = [["pic", "Picture", A_PIC], ["len", "Length", A_LEN],
    ["lang", "Audio", [...langs].sort((a, b) => b[1] - a[1]).slice(0, 6).map(([c]) => [c, m => langSet(m).includes(c), langName(c)])], ["seen", "Played", A_SEEN]];
  const tests = [];
  const bars = groups.map(([key, label, opts]) => {
    const rows = opts.map(o => [o[0], list.filter(o[1]).length, o[2] || o[0], o[1]]).filter(r => r[1]);
    const on = rows.find(r => r[0] === aFilter[key]);
    if (!on) aFilter[key] = "";
    else tests.push(on[3]);
    if (rows.length < 2 && !on) return "";
    return `<div class="sorter" role="group" aria-label="${label}"><button data-afilter="${key}" data-v="" aria-pressed="${!on}">${key === "seen" ? "All" : "Any " + label.toLowerCase()}</button>${rows.map(r =>
      `<button data-afilter="${key}" data-v="${esc(r[0])}" aria-pressed="${r === on}">${esc(r[2])} <small>${r[1]}</small></button>`).join("")}</div>`;
  }).join("");
  return { bars, test: m => tests.every(t => t(m)), on: tests.length };
}
/* The same videos as a list, a row each: who is in it and its tags, then the file in columns. */
function sceneRow(m) {
  const who = [(m.performers || []).join(", "), m.studio].filter(Boolean).join(" · ");
  return `<a class="scene-row" href="#/movie/${encodeURIComponent(m.id)}" data-pv="${esc(m.id)}">
    <span class="frame${m.poster ? "" : " noimg"}">${frameImg(m.poster, m.title, m.title)}${isDone(m.id) ? `<span class="seen-badge">${icon("i-check")}</span>` : ""}${favs.has(m.id) ? `<span class="fav-badge">♥</span>` : ""}</span>
    <span class="sr-name"><b>${esc(m.title)}</b><small>${esc(who || (m.year ? String(m.year) : ""))}</small></span>
    <span class="sr-tags">${(m.genres || []).slice(0, 3).map(g => `<i>${esc(g)}</i>`).join("")}</span>
    <span class="sr-n" data-l="Length" data-q="${esc([quality(m.height) === "HD" ? "1080p" : quality(m.height), m.size ? bytes(m.size) : ""].filter(Boolean).join(" · "))}">${m.duration ? clock(m.duration) : ""}</span><span class="sr-n" data-l="Picture">${esc(quality(m.height) === "HD" ? "1080p" : quality(m.height))}</span>
    <span class="sr-n" data-l="Size">${m.size ? bytes(m.size) : ""}</span><span class="sr-s" data-l="Audio">${esc(sceneLangs(m))}${(m.langs || {}).s && m.langs.s.length || m.subs ? " · CC" : ""}</span>
    <span class="sr-s" data-l="Added">${m.added ? esc(dateOf(m.added * 1000)) : ""}</span></a>`;
}
function adultGroups(key) {
  const m = new Map();
  adultMovies.forEach(x => {
    const vals = key === "studio" ? [x.studio] : key === "performer" ? x.performers || [] : x.genres || [];
    vals.filter(Boolean).forEach(v => { if (!m.has(v)) m.set(v, []); m.get(v).push(x); });
  });
  return m;
}
function groupCard(kind, name, list) {
  const art = list.find(x => x.poster);
  return `<a class="card scene group-card" href="#/adult/${kind}/${encodeURIComponent(name)}" data-pv="${esc((list.find(x => x.duration) || list[0]).id)}">
    <span class="frame${art ? "" : " noimg"}">${art ? frameImg(art.poster, name, name) : `<span class="placeholder">${esc(name)}</span>`}
      <span class="stack-badge">${list.length}</span>${favs.has((kind === "performer" ? "perf:" : "studio:") + name) ? `<span class="fav-badge">♥</span>` : ""}</span>
    <span class="t1">${esc(name)}</span><span class="t2">${plural(list.length, "video")}</span></a>`;
}
function adultHero(list) {
  if (!list.length) return "";
  const slide = (x, i) => {
    const isShow = !!x.seasons, nx = isShow ? upNext(x) : null, name = x.name || x.title;
    const facts = [x.category, isShow ? plural(x.count, "episode") : x.duration ? dur(x.duration) : "", isShow ? "" : quality(x.height),
      x.studio].filter(Boolean).map(f => `<span>${esc(f)}</span>`).join("");
    const play = isShow ? nx && nx.ep.id : x.id;
    const clipId = isShow ? (nx || { ep: x.order[0] || {} }).ep.id : x.id;
    return `<div class="slide${i ? "" : " on"}" data-glow=""${clipId ? ` data-clip="${esc(clipId)}"` : ""} aria-hidden="${i ? "true" : "false"}">
      <img decoding="async" class="hero-bg" src="${esc(artSrc(x.backdrop || x.poster, 1280))}" alt=""${i ? ` loading="lazy"` : ""}>
      <div class="hero-body"><p class="eyebrow">${isShow ? "Series" : "New in Adult"}</p><h1>${esc(name)}</h1>
        <p class="facts">${facts}</p>
        ${x.performers && x.performers.length ? `<p class="facts"><span>With ${esc(x.performers.slice(0, 4).join(", "))}</span></p>` : ""}
        <div class="actions">${play ? `<button class="btn primary" data-play="${esc(play)}">${icon("i-play")}${inProgress(play) ? "Resume" : "Play"}</button>` : ""}
          <a class="btn" href="#/${isShow ? "show" : "movie"}/${encodeURIComponent(x.id)}">More info</a></div></div></div>`;
  };
  return `<section class="hero carousel adult-hero" aria-roledescription="carousel" aria-label="Featured">${list.map(slide).join("")}
    ${list.length > 1 ? `<div class="hero-dots" role="group" aria-label="Choose a featured title">${list.map((x, i) =>
      `<button data-slide="${i}" aria-label="${esc(x.name || x.title)}" aria-pressed="${!i}" tabindex="-1"></button>`).join("")}</div>` : ""}</section>`;
}
function adultMatch(x) {
  const q = adultQuery.trim().toLowerCase();
  if (!q) return true;
  return [x.title, x.name, x.studio, x.category].concat(x.performers || [], x.genres || []).some(v => (v || "").toLowerCase().includes(q));
}
function adultGrid(list, shows_) {
  const sort = ASORTS[prefs.get("asort", "newest")] ? prefs.get("asort", "newest") : "newest";
  const found = list.filter(adultMatch), f = adultFilters(found), rows = prefs.get("aview", "grid") === "list";
  adultList = found.filter(f.test).sort(ASORTS[sort][1]);
  const sh = (shows_ || []).filter(adultMatch);
  const cards = rows ? `<div class="scene-list"><div class="scene-row sr-head" aria-hidden="true"><span></span><span>Title</span><span>Tags</span><span>Length</span><span>Picture</span><span>Size</span><span>Audio</span><span>Added</span></div>${adultList.map(sceneRow).join("")}</div>` : "";
  return `<div class="grid-tools"><div class="sorter" role="group" aria-label="Sort">${Object.keys(ASORTS).map(k =>
      `<button data-asort="${k}" aria-pressed="${k === sort}">${ASORTS[k][0]}</button>`).join("")}</div>
      <div class="sorter" role="group" aria-label="Shown as"><button data-aview="grid" aria-pressed="${!rows}">Cards</button><button data-aview="list" aria-pressed="${rows}">List</button></div>
      ${adultList.length ? `<button class="btn" data-adult-play="all">${icon("i-play")}Play all</button><button class="btn" data-adult-play="shuffle">${icon("i-shuffle")}Shuffle</button>` : ""}</div>
    ${f.bars ? `<div class="grid-tools scene-filters">${f.bars}${f.on ? `<span class="count">${adultList.length} of ${found.length}</span>` : ""}</div>` : ""}
    ${sh.length ? `<h2 class="collection-title">Series</h2><div class="grid">${sh.map(posterCard).join("")}</div>` : ""}
    ${sh.length && adultList.length ? `<h2 class="collection-title">Videos</h2>` : ""}
    ${rows ? cards : grid(adultList.map(movieCard))}
    ${!adultList.length && !sh.length ? `<p class="count">${f.on ? "Nothing matches those filters." : adultQuery ? `Nothing matches "${esc(adultQuery)}".` : "Nothing here yet."}</p>` : ""}`;
}
/* ---------- the Adult section: a site's top lists, and kept links ----------
   The 25 most watched videos of a category at a free site, read by Sofa from the site's own API (sofa/toplists.py; a
   site is off until an admin switches it on). A video plays in the site's own player, in this browser, straight from
   the site: Sofa never fetches, keeps or passes on the video. Under the player is the link to its page at the site.
   "Keep" keeps the link (title, picture's address, site, day), so a day's finds stay findable. Addresses here carry a
   video's id, never its title. */
const aTop = { sites: null, periods: [], lists: new Map(), kept: null, one: new Map(), polls: 0 };
const topDraw = () => { if (/^#\/adult\/(top|kept)/.test(location.hash) && !$(".top-player iframe")) rerender(); };
async function topSites(again) {
  if ((aTop.sites && !again) || aTop.sitesAsking) return;
  aTop.sitesAsking = true;
  try { const d = await api("/api/adult/top"); aTop.sites = d.sites; aTop.periods = d.periods; } catch (e) { aTop.sites = []; }
  aTop.sitesAsking = false; topDraw();
}
async function topList(site, cat, period) {
  const key = [site, cat, period].join("|"), had = aTop.lists.get(key);
  if (had && had.asking) return;
  aTop.lists.set(key, Object.assign(had || { state: "reading", items: [], cats: [] }, { asking: true }));
  let d = null;
  try { d = await api("/api/adult/top/" + site + "?cat=" + encodeURIComponent(cat) + "&period=" + encodeURIComponent(period)); } catch (e) {}
  aTop.lists.set(key, Object.assign(d || { state: "down", items: [], cats: (had || {}).cats || [] }, { asking: false, got: Date.now() }));
  topDraw();
  // (Sofa reads the site in the background: asked again a few times until the list is there)
  if (d && d.state === "reading" && aTop.polls++ < 12) setTimeout(() => { if (location.hash.startsWith("#/adult/top")) { aTop.lists.get(key).got = 0; topDraw(); } }, 1500);
}
async function keptLoad() { if (aTop.keptAsking) return; aTop.keptAsking = true; try { aTop.kept = await api("/api/adult/kept"); } catch (e) { aTop.kept = { kept: [], played: [] }; } aTop.keptAsking = false; topDraw(); }
const isKept = (site, id) => !!(aTop.kept && aTop.kept.kept.some(k => k.site === site && k.id === id));
const views_ = n => n >= 1e6 ? (n / 1e6).toFixed(n >= 1e7 ? 0 : 1) + "M" : n >= 1e3 ? Math.round(n / 1e3) + "K" : String(n || "");
function topCard(x, i) {
  const kept = isKept(x.site, x.id);
  return `<div class="top-item"><a class="card scene" href="#/adult/top/${esc(x.site)}/v/${esc(x.id)}">
      <span class="frame${x.thumb ? "" : " noimg"}">${x.thumb ? `<img decoding="async" loading="lazy" referrerpolicy="no-referrer" src="${esc(x.thumb)}" alt="">` : `<span class="placeholder">${esc(x.title)}</span>`}
        ${i !== undefined ? `<span class="rank-badge">${i + 1}</span>` : ""}<span class="dur-badge">${esc([x.quality, x.length ? clock(x.length) : ""].filter(Boolean).join(" · "))}</span></span>
      <span class="t1">${esc(x.title)}</span>
      <span class="t2">${esc([x.views ? views_(x.views) + " views" : "", x.rate ? "rated " + x.rate : "", x.site_name || ""].filter(Boolean).join(" · "))}</span></a>
    <button class="keep-btn" data-keep="${esc(x.site + ":" + x.id)}" aria-pressed="${kept}" title="${kept ? "Kept. Press to let it go" : "Keep the link"}">${kept ? "♥ Kept" : "♡ Keep"}</button></div>`;
}
const siteLine = s => `Sofa asks ${esc(s.name)} for its lists and shows them here. A video plays in ${esc(s.name)}'s own player, in your browser, straight from ${esc(s.name)}: Sofa doesn't fetch, keep or pass on the video. <a href="${esc(s.terms)}" target="_blank" rel="noopener noreferrer">${esc(s.name)}'s terms</a>`;
function viewTop(rest) {
  if (!aTop.sites) { topSites(); return `<p class="count">One moment…</p>`; }
  if (!aTop.kept) keptLoad();
  const live = aTop.sites.filter(x => x.on), admin = session.user.admin;
  const switches = admin ? `<div class="panel top-sites"><h2>Sites</h2><p class="hint">Off until you switch one on. On, it's here for the people of this Sofa who can see Adult, and for no one else: never visitors, guests or Kids profiles.</p>
      <ul class="list">${aTop.sites.map(x => `<li><span><b>${esc(x.name)}</b><br><span class="when">${siteLine(x)}</span></span>
        <button class="mini" data-top-site="${esc(x.id)}" aria-pressed="${x.on}">${x.on ? "On" : "Off"}</button></li>`).join("")}</ul></div>` : "";
  if (!live.length) return `<p class="count" style="max-width:64ch">${admin ? "The most watched videos of a category at a free site, 25 at a time. No site is switched on." : "No site's top lists are switched on. An admin can do that here."}</p>${switches}`;
  const site = live.find(x => x.id === rest[0]) || live[0];
  if (rest[1] === "v" && rest[2]) return viewTopVideo(site, rest[2]);
  const cat = rest[1] || "", period = (aTop.periods.find(p => p[0] === prefs.get("atop", "week")) || aTop.periods[0] || ["week"])[0];
  const key = [site.id, cat, period].join("|"), l = aTop.lists.get(key);
  if (!l || (!l.asking && Date.now() - (l.got || 0) > 10 * 60000) || (l.state === "reading" && !l.asking && !l.got)) { if (!l) aTop.polls = 0; topList(site.id, cat, period); }
  const d = l || { state: "reading", items: [], cats: [] };
  const cats = d.cats && d.cats.length ? d.cats : ((aTop.lists.get([site.id, "", period].join("|")) || {}).cats || []);
  const name = cat ? (cats.find(c => c.slug === cat) || { name: cat }).name : "Everything";
  return `<div class="grid-tools">${live.length > 1 ? `<div class="sorter" role="group" aria-label="Site">${live.map(x => `<button data-adult-nav="top/${esc(x.id)}" aria-pressed="${x === site}">${esc(x.name)}</button>`).join("")}</div>` : ""}
      <div class="sorter" role="group" aria-label="Most watched over">${aTop.periods.map(p => `<button data-atop="${esc(p[0])}" aria-pressed="${p[0] === period}">${esc(p[1])}</button>`).join("")}</div>
      <span class="count">from <a href="${esc(site.home)}" target="_blank" rel="noopener noreferrer">${esc(site.name)}</a>${d.old ? " · the last list it gave: it isn't answering" : ""}</span></div>
    <div class="top-layout"><nav class="top-cats" aria-label="Categories"><button data-adult-nav="top/${esc(site.id)}" aria-pressed="${!cat}">Everything</button>${cats.map(c =>
      `<button data-adult-nav="top/${esc(site.id)}/${esc(c.slug)}" aria-pressed="${c.slug === cat}">${esc(c.name)}</button>`).join("")}</nav>
    <div class="top-main"><h2 class="collection-title">Top ${d.items.length || 25}: ${esc(name)}</h2>
      ${d.items.length ? `<div class="grid">${d.items.map(topCard).join("")}</div>`
        : `<p class="count">${d.state === "reading" ? "Asking " + esc(site.name) + "…" : esc(site.name) + " isn't answering just now. Sofa will ask again in a few minutes."}</p>`}</div></div>${switches}`;
}
function viewTopVideo(site, id) {
  const key = site.id + ":" + id, x = aTop.one.get(key);
  if (x === undefined) {
    aTop.one.set(key, null);
    api("/api/adult/top/" + site.id + "/v/" + encodeURIComponent(id)).then(d => { aTop.one.set(key, d); api("/api/adult/kept", { site: site.id, id }).catch(() => {}); },
      () => aTop.one.set(key, false)).then(topDraw);
  }
  if (!x) return `<p class="count">${x === false ? "That video isn't in a list any more. " : "One moment… "}<a href="#/adult/top/${esc(site.id)}">Back to the lists</a></p>`;
  const kept = isKept(x.site, x.id);
  return `<div class="top-under"><div><h2>${esc(x.title)}</h2><p class="count">${esc([x.length ? clock(x.length) : "", x.quality].filter(Boolean).join(" · "))} · played by ${esc(site.name)}'s own player, straight from ${esc(site.name)}</p></div>
      <div class="actions"><a class="btn primary" href="${esc(x.url)}" target="_blank" rel="noopener noreferrer">Watch on ${esc(site.name)}</a>
        <button class="btn" data-keep="${esc(key)}" aria-pressed="${kept}">${kept ? "♥ Kept" : "♡ Keep the link"}</button>
        <a class="btn ghost" href="#/adult/top/${esc(site.id)}">Back to the lists</a></div></div>
    <div class="top-player"><iframe src="${esc(x.embed)}" title="${esc(site.name)}'s player" allowfullscreen allow="fullscreen; picture-in-picture; encrypted-media" frameborder="0" scrolling="no"></iframe></div>
    ${TV ? `<p class="count">A site's player is made for a mouse or a finger: on a TV it may not answer the remote.</p>` : ""}`;
}
/* Free to keep (sofa/freeadult.py): adult films from the Internet Archive marked public domain or Creative Commons,
   old enough to be free. Pick a kind and how many; Sofa saves them into Adult, one at a time. An admin's page. */
const aFree = { cat: prefs.get("freeCat", "vintage"), n: prefs.get("freeN", 25), data: null, key: "", loading: false, timer: 0 };
const mb = n => n >= 2 ** 30 ? (n / 2 ** 30).toFixed(1) + " GB" : Math.max(1, Math.round(n / 2 ** 20)) + " MB";
async function freeLoad() {
  const key = aFree.cat + ":" + aFree.n;
  if (aFree.loading === key) return;
  aFree.loading = key;
  try { aFree.data = await api("/api/adult/free?cat=" + encodeURIComponent(aFree.cat) + "&n=" + aFree.n, undefined, 120000); }
  catch (e) { aFree.data = { items: [], error: e.message, cats: [], counts: [] }; }
  aFree.key = key; aFree.loading = false;
  if (location.hash.startsWith("#/adult/free")) rerender();
}
function freeWatch() {                                    // while something saves: its progress, every few seconds
  clearTimeout(aFree.timer);
  const c = (aFree.data && aFree.data.saving && aFree.data.saving.counts) || {};
  if (!(c.queued || c.working)) return;
  aFree.timer = setTimeout(async () => {
    if (!location.hash.startsWith("#/adult/free") || document.hidden) return;
    try { aFree.data.saving = (await api("/api/adult/free?cat=" + encodeURIComponent(aFree.cat) + "&n=" + aFree.n)).saving; } catch (e) {}
    const box = $("#freeSaving");
    if (box) { box.outerHTML = freeSaving(); freeWatch(); }
  }, 3000);
}
function freeSaving() {
  const s = (aFree.data && aFree.data.saving) || { rows: [], counts: {} }, c = s.counts || {};
  const live = s.rows.filter(r => r.state === "working" || r.state === "queued" || r.state === "failed").slice(0, 12);
  const head = [c.working || c.queued ? `${(c.working || 0) + (c.queued || 0)} saving` : "", c.done ? `${c.done} saved` : "", c.failed ? `${c.failed} didn't work` : ""].filter(Boolean).join(" · ");
  if (!head) return `<div id="freeSaving"></div>`;
  return `<div id="freeSaving" class="free-saving"><h2 class="collection-title">Saving into Adult <small class="count">${esc(head)}</small></h2>
    <ul class="list">${live.map(r => `<li><span><b>${esc(r.title || "One moment…")}</b><br><span class="when">${r.state === "working" ? `Saving${r.progress ? " · " + Math.round(r.progress * 100) + "%" : "…"}`
      : r.state === "queued" ? "Waiting its turn" : "Didn't work: " + esc(r.error || "")}</span></span>
      <span class="row-actions">${r.state === "failed" ? `<button class="mini" data-free-retry="${r.id}">Try again</button>` : ""}</span></li>`).join("")}</ul>
    ${c.done ? `<p class="count">A saved film is filed in Adult a minute or two after it arrives, with New arrivals.</p>` : ""}</div>`;
}
function adultKeepState(i) {                              // (a film of the list in the saving queue: by its title)
  const r = (((aFree.data || {}).saving || {}).rows || []).find(r => r.title && (r.title === i.title || r.title.startsWith(i.title + " (")));
  if (!r) return null;
  if (r.state === "working") return { pct: Math.round((r.progress || 0) * 100), text: "Saving · " + Math.round((r.progress || 0) * 100) + "%" };
  if (r.state === "queued") return { pct: 0, text: "Waiting its turn" };
  return r.state === "done" ? { done: true } : { text: "Didn't save" };
}
function viewFree() {
  const key = aFree.cat + ":" + aFree.n, d = aFree.data;
  if (!d || aFree.key !== key) { freeLoad(); if (!d) return `<p class="count">Asking the Internet Archive… (the first time takes a few seconds)</p>`; }
  setTimeout(freeWatch, 0);
  const items = d.items || [], fresh = aFree.key === key;
  return `<p class="count" style="max-width:76ch">Adult films that anyone may download and keep: from the <a href="https://archive.org" target="_blank" rel="noopener">Internet Archive</a>, marked public domain or Creative Commons by whoever put them there, and old enough to be free (before 1978). Sofa leaves out anything that suggests someone under 18, family, no consent, or drawn characters. Saved films go into Adult, on this server, for you; nothing is posted anywhere.</p>
    ${d.tool === false ? `<div class="alert"><b>One step first: install yt-dlp.</b><span>Sofa saves through it. <a href="#/server/downloads">Server, Downloads</a> has the button.</span></div>` : ""}
    <div class="chips" role="group" aria-label="Kind">${(d.cats || []).map(c => `<button data-free-cat="${esc(c.id)}" aria-pressed="${c.id === aFree.cat}">${esc(c.name)}</button>`).join("")}</div>
    <div class="free-bar"><span class="count">How many</span>${(d.counts || [5, 10, 25, 50]).map(n => `<button class="mini" data-free-n="${n}" aria-pressed="${n === aFree.n}">${n}</button>`).join("")}
      <button class="btn primary" data-free-save="all"${items.length && fresh ? "" : " disabled"}>Save ${fresh ? items.length : ""} into Adult</button>
      <span class="count">${fresh ? (items.length ? mb(items.reduce((t, i) => t + i.size, 0)) + " in all" : "") : "Looking…"}</span></div>
    ${d.error ? `<p class="count">${esc(d.error)}</p>` : ""}
    ${freeSaving()}
    ${fresh ? (items.length ? `<div class="grid adult-keep">${items.map(i => {
        const item = (i.page || "").split("/details/")[1] || "", s = adultKeepState(i);
        return `<div class="card scene keep-card"><span class="frame">${item ? `<img src="https://archive.org/services/img/${esc(item)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">` : ""}<span class="placeholder" style="--h:${hue(i.title)}">${esc(i.title)}</span>
          ${i.year ? `<span class="keep-year">${esc(i.year)}</span>` : ""}${s && s.pct !== undefined ? `<span class="progress keep-prog"><i style="width:${s.pct}%"></i></span>` : ""}
          ${s && s.done ? `<span class="keep-have">${icon("i-check")}In Adult</span>` : s ? "" : `<button class="keep-save-one" data-free-one="${esc(i.url)}" aria-label="Save ${esc(i.title)} into Adult">${icon("i-download")}</button>`}</span>
          <span class="t1">${esc(i.title)}</span><span class="t2">${esc(s && s.text ? s.text : [i.licence, mb(i.size)].join(" · "))} · <a href="${esc(i.page)}" target="_blank" rel="noopener noreferrer">On the Archive</a></span></div>`;
      }).join("")}</div>`
      : d.error ? "" : `<p class="count">Nothing of this kind is free to keep just now. Try another kind.</p>`) : ""}`;
}
document.addEventListener("click", e => {                 // Free to keep: a kind, how many, save them
  const b = e.target.closest && e.target.closest("[data-free-cat],[data-free-n],[data-free-save],[data-free-one],[data-free-retry]");
  if (!b) return;
  if (b.dataset.freeCat) { aFree.cat = b.dataset.freeCat; prefs.set("freeCat", aFree.cat); rerender(); return; }
  if (b.dataset.freeN) { aFree.n = +b.dataset.freeN; prefs.set("freeN", aFree.n); rerender(); return; }
  if (b.dataset.freeRetry) {
    api("/api/admin/downloads", { retry: b.dataset.freeRetry }).then(() => { aFree.key = ""; freeLoad(); }, err => toast(err.message));
    return;
  }
  const one = b.dataset.freeOne;
  b.disabled = true;
  api("/api/adult/free", { cat: aFree.cat, n: aFree.n, only: one ? [one] : undefined }).then(r => {
    aFree.data.saving = r.saving; aFree.data.tool = r.tool;
    toast(r.queued ? `Saving ${plural(r.queued, "film")} into Adult, one at a time.${r.skipped ? ` ${r.skipped} saved before, skipped.` : ""}`
      : r.skipped ? "Saved before: nothing new to save." : "Nothing to save.");
    if (one) b.textContent = "Queued";
    rerender();
  }, err => { b.disabled = false; toast(err.message); });
});
function viewKept() {
  if (!aTop.sites) { topSites(); return `<p class="count">One moment…</p>`; }
  if (!aTop.kept) { keptLoad(); return `<p class="count">One moment…</p>`; }
  const days = new Map();
  aTop.kept.kept.forEach(k => { const d = new Date(k.at * 1000).toDateString(); if (!days.has(d)) days.set(d, []); days.get(d).push(k); });
  const today = new Date().toDateString(), yest = new Date(Date.now() - 86400000).toDateString();
  const dayName = d => d === today ? "Today" : d === yest ? "Yesterday" : dateOf(new Date(d).getTime());
  return `<p class="count" style="max-width:70ch">Links you kept, by the day you kept them: the title, the picture's address, the site and the day. The videos stay at their sites and play there. One a site removes goes from here too.</p>
    ${[...days].map(([d, l]) => `<h2 class="collection-title">${esc(dayName(d))} <small class="count">${l.length}</small></h2><div class="grid">${l.map(k => topCard(k)).join("")}</div>`).join("")
      || `<p class="count">Nothing kept yet. Press Keep on a video in Top lists.</p>`}
    ${aTop.kept.played.length ? `<h2 class="collection-title">Played lately, not kept <small class="count">forgotten after 30 days</small></h2><div class="grid">${aTop.kept.played.map(k => topCard(k)).join("")}</div>` : ""}`;
}
/* Before the Adult section opens for someone the first time: they say themselves that they're 18 or older. An admin's
   switch lets them be asked; until they answer, the server sends nothing adult to this profile. Asked once, kept
   with the day (Server, People shows it). */
function viewAdultAsk() {
  setGlow("");
  return `<section class="empty age-ask"><h1>Adults only</h1>
    <p>The Adult section holds material for adults. Going on, you say that you are <b>18 or older</b> (or of full age where you live, if that is older), and that it is legal for you to see adult material where you are.</p>
    <p class="actions"><button class="btn primary" data-adult-age="yes">I am 18 or older</button><a class="btn ghost" href="#/">Take me back</a></p>
    <p class="count">Asked once for each person. Sofa keeps the day you answered.</p></section>`;
}
function viewAdult(rest) {
  setGlow("");
  if (!session.user.adult) return viewMissing();
  rest = rest || [];
  const tab = rest[0] || "all", arg = rest.slice(1).join("/");
  if (tab === "live") return viewLive(true);            // (the Adult section's own channels: Live TV's page, theirs only)
  const cats = (LIB.adult && LIB.adult.categories) || [];
  const here = tab === "category" ? "category/" + arg : tab;
  if (tab !== "top" && tab !== "kept") aTop.one.clear();
  const chips = [["all", "All"]].concat(cats.map(c => ["category/" + c, c]), [["studios", "Studios"], ["performers", "Performers"], ["tags", "Tags"], ["favorites", "Favorites"]],
    session.user.kids || $('[data-nav="live"]').hidden ? [] : [["live", "Live TV"]],
    session.adult_top || (session.user.admin && !session.demo) ? [["top", "Top lists"]] : [], session.adult_top ? [["kept", "Kept"]] : [],
    session.user.admin && !session.demo ? [["free", "Free to keep"]] : []);
  const total = adultMovies.length + adultShows.reduce((n, s) => n + s.count, 0);
  let body = "", title = "Adult", sub = plural(total, "video"), hero = "";
  if (!total && !/^(top|kept|free)$/.test(tab)) body = `<p class="count" style="max-width:64ch">Nothing here yet. Drop adult videos into the <b>Inbox/XXX</b> folder on the server, or folders of them (keep your own folders like Hentai, Series, Collections: each becomes a category). ${session.user.admin ? `Or use <b>Send files</b> from this device, or <a href="#/adult/free">Free to keep</a>.` : ""} Only people allowed on the Server page can see this section; guests and TVs never can.</p>`;
  else if (tab === "all" && adultQuery) body = adultGrid(adultMovies, adultShows);
  else if (tab === "all") {
    const cont = Object.keys(progress).filter(id => byId.has(id) && inProgress(id) && !notAdult(byId.get(id)) && !hiddenFromRows(byId.get(id)))
      .sort((a, b) => progress[b].at - progress[a].at).slice(0, 14).map(id => byId.get(id));
    const fresh = adultMovies.concat(adultShows).sort((a, b) => b.added - a.added).slice(0, 20);
    const card = x => x.seasons ? posterCard(x) : movieCard(x);
    const perCat = cats.map(c => {
      const l = adultShows.filter(x => x.category === c).concat(adultMovies.filter(x => x.category === c).sort((a, b) => b.added - a.added));
      return rail(c, "scenes", l.slice(0, 24).map(card), "#/adult/category/" + encodeURIComponent(c));
    }).join("");
    const liked = adultMovies.filter(x => favs.has(x.id));
    const studios = [...adultGroups("studio")].sort((a, b) => b[1].length - a[1].length).slice(0, 16);
    const people = [...adultGroups("performer")].sort((a, b) => (favs.has("perf:" + b[0]) - favs.has("perf:" + a[0])) || b[1].length - a[1].length).slice(0, 16);
    hero = adultHero(fresh.filter(x => x.poster).slice(0, 6));
    body = rail("Continue watching", "wide", cont.map(i => wideCard(i))) +
      rail("New arrivals", "scenes", fresh.map(card)) + perCat +
      rail("Your favorites", "scenes", liked.map(movieCard), "#/adult/favorites") +
      rail("Studios", "scenes", studios.map(([n, l]) => groupCard("studio", n, l)), "#/adult/studios") +
      rail("Performers", "scenes", people.map(([n, l]) => groupCard("performer", n, l)), "#/adult/performers") +
      `<section class="row"><div class="row-head"><h2>Everything</h2></div>${adultGrid(adultMovies, [])}</section>`;
  } else if (tab === "category") {
    title = arg; const mv = adultMovies.filter(x => x.category === arg), sh = adultShows.filter(x => x.category === arg);
    sub = [sh.length ? sh.length + " series" : "", mv.length ? plural(mv.length, "video") : ""].filter(Boolean).join(" · ") || "Empty";
    const cols = collections(mv);
    body = (sh.length ? `<h2 class="collection-title">Series</h2><div class="grid">${sh.map(posterCard).join("")}</div>` : "") +
      (cols.size ? `<h2 class="collection-title">Collections</h2><div class="grid">${[...cols].map(([n, l]) => collectionCard(n, l)).join("")}</div>` : "") +
      (mv.length ? `<h2 class="collection-title">${sh.length || cols.size ? "Videos" : "All videos"}</h2>` + adultGrid(mv) : "");
  } else if (tab === "studios" || tab === "performers") {
    const kind = tab === "studios" ? "studio" : "performer", g = [...adultGroups(kind)].filter(([n, l]) => adultMatch({ title: n }) || l.some(adultMatch));
    g.sort((a, b) => (favs.has("perf:" + b[0]) - favs.has("perf:" + a[0])) || b[1].length - a[1].length || a[0].localeCompare(b[0]));
    body = g.length ? `<div class="grid">${g.map(([n, l]) => groupCard(kind, n, l)).join("")}</div>`
      : `<p class="count">No ${tab} yet. Sofa reads them from file names like <code>Studio.21.03.14.Jane.Doe.Title.mp4</code>, from .nfo files, from links you save, and from ThePornDB (Server, Settings).</p>`;
  } else if (tab === "tags") {
    const g = [...adultGroups("tag")].sort((a, b) => b[1].length - a[1].length);
    body = g.length ? `<div class="tag-cloud">${g.map(([n, l]) => `<a class="tag-chip" href="#/adult/tag/${encodeURIComponent(n)}">${esc(n)} <small>${l.length}</small></a>`).join("")}</div>`
      : `<p class="count">No tags yet. They come from links you save, .nfo files and ThePornDB.</p>`;
  } else if (tab === "top" && (session.adult_top || session.user.admin) && !session.demo) {
    title = "Top lists"; sub = "the most watched at a free site, played by the site"; body = viewTop(rest.slice(1));
  } else if (tab === "free" && session.user.admin && !session.demo) {
    title = "Free to keep"; sub = "adult films anyone may save"; body = viewFree();
  } else if (tab === "kept" && session.adult_top) {
    title = "Kept"; sub = "links to videos at their sites"; body = viewKept();
  } else if (tab === "favorites") {
    const mv = adultMovies.filter(x => favs.has(x.id)), people = [...adultGroups("performer")].filter(([n]) => favs.has("perf:" + n));
    body = (people.length ? `<h2 class="collection-title">Performers</h2><div class="grid">${people.map(([n, l]) => groupCard("performer", n, l)).join("")}</div><h2 class="collection-title">Videos</h2>` : "")
      + (mv.length ? adultGrid(mv) : `<p class="count">Press the ♥ on a video or a performer to keep it here.</p>`);
  } else if (tab === "studio" || tab === "performer" || tab === "tag") {
    const list = adultMovies.filter(x => tab === "studio" ? x.studio === arg : tab === "performer" ? (x.performers || []).includes(arg) : (x.genres || []).includes(arg));
    title = arg; sub = plural(list.length, "video") + " · " + { studio: "studio", performer: "performer", tag: "tag" }[tab];
    const key = (tab === "performer" ? "perf:" : tab === "studio" ? "studio:" : "");
    body = (key ? `<p><button class="btn ghost heart-btn" data-like="${esc(key + arg)}" aria-pressed="${favs.has(key + arg)}">♥ ${favs.has(key + arg) ? "In Favorites" : "Add to Favorites"}</button></p>` : "") + adultGrid(list);
  } else return viewMissing();
  return `${hero}<section class="page adult-page${hero ? " under-hero" : ""}"><div class="page-head"><h1>${esc(title)}</h1><span class="count">${esc(sub)}</span>
      <div class="adult-tools"${tab === "top" || tab === "kept" || tab === "free" ? " hidden" : ""}><input id="adultSearch" type="search" placeholder="Search titles, studios, people, tags" aria-label="Search the Adult section" value="${esc(adultQuery)}">
      ${TV || !prefs.get("cardPreviews", !SLOW_BOX) ? "" : `<button class="btn ghost" data-preview-sound aria-pressed="${clipSound()}" title="Pointing at a video plays a short preview of it: with its sound, or without">${icon(clipSound() ? "i-vol" : "i-mute")}Preview sound ${clipSound() ? "on" : "off"}</button>`}
      ${session.user.admin ? `<button class="btn" data-add-link="adult">+ Add a link</button><button class="btn" data-send-files="adult">+ Send files</button>` : ""}</div></div>
    <div class="chips" role="group" aria-label="Adult section">${chips.map(c => `<button data-adult-nav="${esc(c[0])}" aria-pressed="${c[0] === here}">${esc(c[1])}</button>`).join("")}</div>
    ${body}</section>`;
}
/* An episode's languages on its row, when they aren't simply its show's ("Japanese" on the one episode of a dubbed
   show that has no Spanish), and its subtitles' always. */
function epLangs(ep) {
  const l = ep.langs, show = ep.show;
  if (!l || !show) return "";
  const mine = langSet(ep), all = langSet(show), subs = [...new Set((l.s || []).map(langBase))];
  const differs = mine.length && (mine.length !== all.length || Object.keys((show.langs || {}).some || {}).length);
  return (differs ? `<span${l.by === "name" ? ` title="${esc(FROM_NAME)}"` : ""}>${esc(mine.map(langName).join(" + "))}</span>` : "") +
    (subs.length ? `<span>Subtitles: ${esc(subs.map(langName).join(", "))}</span>` : "");
}
function episodeRow(ep, label) {
  const p = prog(ep.id), done = isDone(ep.id);
  // (its number; a daily show's goes by its day, and none when the day is its title already)
  const num = ep.kind !== "episode" ? "" : datedEp(ep) ? (ep.title ? epDay(ep, true) : "") : (ep.s === 0 ? "S" : "") + ep.e + (ep.e2 ? "–" + ep.e2 : "");
  const runtime = ep.runtime || (p && p.d ? Math.round(p.d / 60) : null);
  const meta = [
    runtime ? `<span>${runtime} min</span>` : "",
    ep.aired && !(datedEp(ep) && !ep.title) ? `<span>Aired ${esc(fmtDate(ep.aired))}</span>` : "",
    inProgress(ep.id) ? `<span>${esc(clock(p.d - p.t))} left</span>` : "",
    ep.subs && !((ep.langs || {}).s || []).length ? `<span>Subtitles</span>` : "",
    epLangs(ep)
  ].join("");
  return `<article class="episode${done ? " watched" : p ? "" : " unseen"}">
    <button class="ep-thumb" data-play="${esc(ep.id)}" data-pv="${esc(ep.id)}" aria-label="Play ${esc(title(ep))}">${thumbFor(ep)}
      ${pct(ep.id) && !done ? `<span class="progress"><i style="width:${pct(ep.id)}%"></i></span>` : ""}
      ${done ? `<span class="seen-badge">${icon("i-check")}</span>` : ""}
      <span class="play-glyph">${icon("i-play")}</span></button>
    <div class="ep-text">
      ${label ? `<div class="t2">${esc(label)}</div>` : ""}
      <h3>${num ? `<span class="num">${esc(num)}</span>` : ""}${esc(title(ep))}</h3>
      <p class="ep-meta">${meta}${TV ? "" : `<button class="ep-dl" data-download="${esc(ep.id)}" aria-label="Download ${esc(title(ep))}">${icon("i-download")}Download</button>`}${ep.adult || session.demo ? "" : `<button class="ep-dl ep-info" data-ep-details="${esc(ep.id)}" aria-expanded="false" aria-label="This file's details: ${esc(title(ep))}">Details</button>`}</p>
      ${ep.summary ? `<p class="ep-sum clamp">${esc(ep.summary)}</p>` : ""}
    </div>
    <div class="ep-acts"><button class="tick" data-watched="${esc(ep.id)}" aria-pressed="${done}" aria-label="${done ? "Mark as not watched" : "Mark as watched"}" title="${done ? "Watched" : "Mark as watched"}">${icon("i-check")}</button>
    ${session.user.admin ? `<button class="tick" data-manage="${esc(ep.id)}" aria-label="Manage this episode" title="Move, delete or new picture">${icon("i-more")}</button>` : ""}</div>
  </article>`;
}
/* The episode guide under a season: episodes that have aired but aren't in the library, and the next one
   to air (from what TVmaze listed, so nothing is looked up for it). (Not guideRows: Live TV's guide has that name, and
   the later of two functions of one name is the one that runs.) */
function episodeGuide(show, season) {
  if (!season) return "";
  const gaps = (show.missing || []).filter(m => m.s === season.n);
  const next = show.next_air && show.next_air.s === season.n ? show.next_air : null;
  const others = season === show.seasons[show.seasons.length - 1] ? (show.seasons_absent || []) : [];
  if (!gaps.length && !next && !others.length) return "";
  const row = (m, when) => `<li><span class="num">${esc(m.e)}</span><span class="t">${esc(m.title || "Episode " + m.e)}</span><span class="when">${esc(when)}</span></li>`;
  return `<div class="guide">
    ${gaps.length ? `<h3>Not in your library <small>${plural(gaps.length, "episode")}</small></h3><ul>${gaps.slice(0, 60).map(m => row(m, "aired " + fmtDate(m.aired))).join("")}</ul>
      ${gaps.length > 60 ? `<p class="count">and ${gaps.length - 60} more</p>` : ""}` : ""}
    ${next ? `<h3>Coming up</h3><ul>${row(next, "airs " + airDay(next.aired))}</ul>` : ""}
    ${others.length ? `<p class="count">Also aired, not in your library: ${others.map(o => esc(seasonName(o.n)) + " (" + plural(o.count, "episode") + ")").join(", ")}.</p>` : ""}</div>`;
}
function viewShow(id, seasonKey) {
  const show = byId.get(id);
  if (!show || !show.seasons) return viewMissing();
  setGlow(show.adult ? "" : show.backdrop || show.poster);
  const tabs = show.seasons.map(s => ({ key: String(s.n), label: seasonName(s.n), season: s }));
  if (show.extras.length) tabs.push({ key: "extras", label: "Extras" });
  let current = tabs.find(t => t.key === seasonKey);
  if (!current) {
    const nx = upNext(show);
    current = (nx && tabs.find(t => t.season === nx.ep.season)) || tabs.find(t => t.key !== "0") || tabs[0];
  }
  const items = current.key === "extras" ? show.extras : current.season.episodes;
  const done = items.filter(i => isDone(i.id)).length;
  const poster = (current.season && current.season.poster) || show.poster;
  return heroFor(show, true) +
    `<div class="seasons" role="tablist" aria-label="Seasons">${tabs.map(t =>
      `<button role="tab" aria-selected="${t === current}" data-season="${esc(t.key)}">${esc(t.label)}</button>`).join("")}</div>
    <div class="season-body">
      <aside class="season-side">
        <span class="frame${poster ? "" : " noimg"}">${frameImg(poster, current.label, show.name)}</span>
        <h2>${esc(current.label)}</h2>
        <p>${plural(items.length, current.key === "extras" ? "video" : "episode")}, ${done} watched</p>
        <button class="btn" data-season-watched="${esc(current.key)}">${done === items.length ? "Mark all not watched" : "Mark all watched"}</button>
      </aside>
      <div class="episodes" role="tabpanel">${items.map(i => episodeRow(i)).join("")}${episodeGuide(show, current.season)}</div>
    </div>` + likeThisRail(show);
}
/* Search: accents and case don't matter; whole titles and word starts come first; genres, networks,
   collections and years count too. The Adult section has its own search, inside it. */
const fold = s => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
function searchAll(q) {
  const n = fold(q).trim();
  if (!n) return { sh: [], mv: [], eps: [] };
  const score = text => {
    const t = fold(text);
    if (!t) return 0;
    if (t === n) return 100;
    if (t.startsWith(n)) return 85;
    if (t.split(/[^a-z0-9]+/).some(w => w && w.startsWith(n))) return 60;
    return t.includes(n) ? 30 : 0;
  };
  const best = pairs => pairs.filter(p => p[1] > 0).sort((a, b) => b[1] - a[1]).map(p => p[0]);
  const sh = best(shows.map(s => [s, Math.max(score(s.name), score((s.genres || []).join(" ")) * .5, score(s.network) * .45,
    String(years(s) || "").includes(n) && /^\d{4}$/.test(n) ? 40 : 0)]));
  const mv = best(movies.map(m => [m, Math.max(score(m.title), score(m.collection) * .7, score((m.genres || []).join(" ")) * .5,
    String(m.year) === n ? 45 : 0, score(m.studio) * .4)]));
  const eps = [];
  shows.forEach(s => s.seasons.forEach(se => se.episodes.forEach(ep => { const v = score(ep.title) * .8; if (v) eps.push([ep, v]); })));
  shows.forEach(s => s.extras.forEach(x => { const v = score(x.title) * .6; if (v) eps.push([x, v]); }));
  return { sh, mv, eps: best(eps) };
}
/* The search page: results for the header's search box, and on a TV (no room for a box in the header)
   a big box of its own, with results as you type. */
function viewSearch(q) {
  setGlow("");
  return `<section class="page search-page"><div class="page-head"><h1>Search</h1></div>
    <input id="pageSearch" type="search" placeholder="Shows, movies, episodes, genres, years" aria-label="Search" value="${esc(q)}" autocomplete="off">
    <div id="searchResults">${searchResults(q)}</div></section>`;
}
function searchResults(q) {
  if (!q.trim()) return `<p class="count">Type part of a title, an episode name, a genre or a year.</p>`;
  const { sh, mv, eps } = searchAll(q);
  const total = sh.length + mv.length + eps.length;
  // (nothing found: one line that says so, not "0 results" and then "Nothing matches" under it)
  if (!total) return `<p class="count">Nothing matches "${esc(q.trim())}". Try fewer letters, or one word of the name.</p>`;
  return `<p class="count">${plural(total, "result")} for "${esc(q.trim())}"</p>
    ${sh.length || mv.length ? grid(sh.map(posterCard).concat(mv.map(movieCard))) : ""}
    ${eps.length ? `<div class="episodes" style="margin-top:28px">${eps.slice(0, 80).map(ep =>
      episodeRow(ep, ep.show.name + ", " + epCode(ep))).join("")}</div>` : ""}`;
}
let pageSearchTimer = 0;
function viewMyList() {
  const list = myList();
  setGlow(list[0] && (list[0].backdrop || list[0].poster));
  return `<section class="page"><div class="page-head"><h1>My List</h1><span class="count">${plural(list.length, "title")}</span></div>
    ${list.length ? `<div class="grid">${list.map(x => x.seasons ? posterCard(x) : movieCard(x)).join("")}</div>`
      : `<p class="count" style="max-width:56ch">Nothing here yet. Press <b>+ My List</b> on a show or a movie (or on the card that opens when you point at one) to keep it here for later.</p>`}</section>`;
}
/* ---------- Games: the Sofa Box's page games, in the browser off a box (a box has them on its own home screen) ---------- */
let gamesList = null;
const gamesOn = () => !window.SofaBox && !(visitorMode() && !(session.share || {}).games);
// The page is a shelf: the game you were last in (or the featured one) across the top, then the games row by row, by
// kind. A card is the game's own picture (taken from it playing: tools/game-art.mjs), its name, a line, what kind it
// is, who plays and with what, and where you left it, read from the game's own save. What the rows and the facts are
// comes from the games' own shelf.js, the same one the Sofa Box's Games page uses. Three looks, one markup: Marquee
// (wide pictures), Shelf (covers) and Index (a list), chosen at the top of the page and kept on this device.
const GAME_LOOKS = [["marquee", "Marquee"], ["shelf", "Shelf"], ["index", "Index"]], GAME_LOOK = "marquee";
const gameLook = () => { const v = prefs.get("gamesLook", GAME_LOOK); return GAME_LOOKS.some(l => l[0] === v) ? v : GAME_LOOK; };
const GAMES_RECENT = "sofa:games:recent";
function gamesRecent() { try { const r = JSON.parse(localStorage.getItem(GAMES_RECENT) || "[]"); return Array.isArray(r) ? r.map(x => x && x.id).filter(Boolean) : []; } catch (e) { return []; } }
function gamePlayed(id) { try { localStorage.setItem(GAMES_RECENT, JSON.stringify([id].concat(gamesRecent().filter(x => x !== id)).slice(0, 8).map(x => ({ id: x })))); } catch (e) { /* not kept */ } }
const gameWhere = g => { try { return window.SofaShelf ? SofaShelf.where(g.id, k => localStorage.getItem(k)) : null; } catch (e) { return null; } };
function gameCard(g) {
  const S = window.SofaShelf, w = gameWhere(g), facts = S ? S.facts(g) : [];
  return `<button class="game-card" style="--c:${esc(g.color || "#7A8BA8")}" data-game-play="${esc(g.id)}">
    <span class="game-pic"><img loading="lazy" decoding="async" width="640" height="360" src="/games/art/small/${esc(g.id)}.jpg" alt="" onerror="this.remove()">${g.dim ? `<i class="game-dim">${esc(g.dim)}</i>` : ""}</span>
    <span class="game-txt"><b>${esc(g.name)}</b><small class="game-line">${esc(g.line || g.about || "")}</small>
      <span class="game-facts">${facts.map((f, i) => `<i${i === 1 ? ` class="dim"` : ""}>${esc(f)}</i>`).join("")}</span>
      ${w ? `<span class="game-where">${w.pct != null ? `<span class="game-bar"><i style="width:${Math.max(3, w.pct)}%"></i></span>` : ""}${esc(w.line)}</span>` : ""}</span></button>`;
}
function viewGames() {
  setGlow("");
  if (!gamesList) {
    const shelf = new Promise(ok => {                    // (the rows and the facts: the games' own, beside the list)
      if (window.SofaShelf) return ok();
      const s = document.createElement("script"); s.src = "/games/shelf.js"; s.onload = s.onerror = ok; document.head.appendChild(s);
    });
    Promise.all([api("/games/games.json").then(d => { gamesList = d.games || []; gamesList.featured = d.featured || ""; }).catch(() => { gamesList = []; }), shelf])
      .then(() => { if (location.hash.startsWith("#/games")) rerender(); });
    return `<section class="page"><div class="page-head"><h1>Games</h1></div><p class="count">Loading…</p></section>`;
  }
  if (!gamesList.length) return `<section class="page games-page"><div class="page-head"><h1>Games</h1></div><p class="count">The games didn't load. Update Sofa (Server → Updates) and try again.</p></section>`;
  const S = window.SofaShelf, look = gameLook(), by = id => gamesList.find(g => g.id === id);
  const recent = gamesRecent().map(by).filter(Boolean);
  const top = recent[0] || by(gamesList.featured) || gamesList[gamesList.length - 1], w = gameWhere(top);
  const rows = (S ? S.rows(gamesList) : []).concat(S ? [] : [{ id: "all", title: "All of them", games: gamesList }]);
  const row = (id, title, list, small) => list.length ? `<section class="games-row" data-row="${esc(id)}"><h2>${esc(title)}${small ? ` <small>${esc(small)}</small>` : ""}</h2><div class="games-grid">${list.map(gameCard).join("")}</div></section>` : "";
  return `<section class="page games-page" data-look="${look}"><div class="page-head"><h1>Games</h1><span class="count">${gamesList.length} of our own, free, right here in the browser.</span>
      <span class="games-looks" role="group" aria-label="How the page looks">${GAME_LOOKS.map(([v, name]) => `<button data-games-look="${v}" aria-pressed="${v === look}">${name}</button>`).join("")}</span></div>
    <div class="game-hero" style="--c:${esc(top.color || "#7A8BA8")}" data-game-play="${esc(top.id)}">
      <img class="game-hero-pic" decoding="async" width="1280" height="720" src="/games/art/${esc(top.id)}.jpg" alt="" onerror="this.remove()">
      <span class="game-hero-txt"><i class="game-kicker">${recent[0] ? "Pick up where you left it" : "Featured"}</i><b>${esc(top.name)}</b>
        <span class="game-about">${esc(top.about || top.line || "")}</span>
        <span class="game-facts">${(S ? S.facts(top) : []).map((f, i) => `<i${i === 1 ? ` class="dim"` : ""}>${esc(f)}</i>`).join("")}</span>
        <span class="game-go"><button class="btn primary" data-game-play="${esc(top.id)}">${icon("i-play")} ${w ? "Continue" : "Play"}</button>${w ? `<span class="game-where">${w.pct != null ? `<span class="game-bar"><i style="width:${Math.max(3, w.pct)}%"></i></span>` : ""}${esc(w.line)}</span>` : ""}</span></span>
    </div>
    ${row("continue", "Continue", recent.slice(1, 7))}
    ${rows.map(r => row(r.id, r.title, r.games)).join("")}</section>`;
}
document.addEventListener("click", e => {
  const b = e.target.closest && e.target.closest("[data-games-look]");
  if (b) { prefs.set("gamesLook", b.dataset.gamesLook); rerender(); }
});
const GamePlayer = (() => {
  let el = null, back = null;
  function open(id) {
    const g = (gamesList || []).find(x => x.id === id);
    if (!g || el) return;
    back = document.activeElement;
    gamePlayed(g.id);
    el = document.createElement("div");
    el.className = "game-stage";
    el.setAttribute("role", "dialog"); el.setAttribute("aria-label", g.name);
    el.innerHTML = `<iframe src="/games/${encodeURIComponent(g.id)}/" title="${esc(g.name)}" allow="fullscreen; gamepad; autoplay"></iframe>
      <div class="game-tools"><button class="game-btn" data-game-full aria-label="Full screen">${icon("i-full")}</button><button class="game-btn" data-game-close aria-label="Close ${esc(g.name)}">${icon("i-close")}</button></div>`;
    document.body.appendChild(el);
    document.documentElement.classList.add("gaming");
    const frame = el.querySelector("iframe");
    frame.addEventListener("load", () => {
      try {
        frame.contentWindow.focus();
        // After the game's own keys: Back (Esc) that the game didn't use leaves it, as on the box.
        frame.contentWindow.addEventListener("keydown", e => {
          if (e.defaultPrevented || !/^(Escape|Backspace|BrowserBack|GoBack)$/.test(e.key)) return;
          if (/^(INPUT|TEXTAREA|SELECT)$/.test((e.target && e.target.tagName) || "") || frame.contentDocument.fullscreenElement) return;
          e.preventDefault(); history.back();
        });
      } catch (err) {}
    });
    el.addEventListener("click", e => {
      if (e.target.closest("[data-game-close]")) history.back();
      else if (e.target.closest("[data-game-full]")) {
        if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
        else if (el.requestFullscreen) el.requestFullscreen().then(() => { try { frame.contentWindow.focus(); } catch (err) {} }).catch(() => {});
      }
    });
    history.pushState({ sofaLayer: "game" }, "");
    frame.focus();
  }
  function close() {
    if (!el) return;
    if (document.fullscreenElement === el) document.exitFullscreen().catch(() => {});
    el.remove(); el = null;
    document.documentElement.classList.remove("gaming");
    if (location.hash.startsWith("#/games")) rerender();         // (the card says where the game was left)
    else if (back && back.isConnected) back.focus({ preventScroll: true });
  }
  window.addEventListener("popstate", close);
  document.addEventListener("click", e => {
    const b = e.target.closest && e.target.closest("[data-game-play]");
    if (b) open(b.dataset.gamePlay);
  });
  return { open, isOpen: () => !!el };
})();

/* ---------- About, for the public library's visitors: what this is, privacy, copyright, who to write to ---------- */
function viewAbout() {
  setGlow("");
  const sh = session.share || {}, c = sh.contact || "";
  const named = sh.title && !/^sofa$/i.test(sh.title.trim()), who = named ? esc(sh.title) : "this Sofa";
  const write = !c ? "whoever runs it" : /^https:/.test(c) ? `<a href="${esc(c)}" target="_blank" rel="noopener">${esc(c)}</a>`
    : `<a href="mailto:${esc(c)}">${esc(c)}</a>`;
  const here = [session.demo ? "films and shows that are free to show (each title's page says why)" : "shows and films its owners chose to share"];
  if (sh.live) here.push("free TV channels that play straight from the people who stream them (this Sofa doesn't host them or pass them on)");
  if (sh.games) here.push("games that run in your browser");
  const list = here.length > 1 ? here.slice(0, -1).join("; ") + "; and " + here[here.length - 1] : here[0];
  return `<section class="page about-page"><div class="page-head"><h1>About ${who}</h1></div>
    <div class="about-body">
      <p>${named ? who + " is a free Sofa" : "This is a free Sofa"}: anyone can watch what's here, with no account and no ads in Sofa's own screens.</p>
      <h2>What's here</h2><p>${list.charAt(0).toUpperCase() + list.slice(1)}.</p>
      ${session.demo ? demoAbout(session.demo) : `<h2>Privacy</h2><p>No ads and no trackers. A cookie keeps this browser signed in as a visitor, and where you stopped in a video is kept in this browser, not on the server. When you open the link, the server notes this browser's address and type with the visitor sign-in, as websites do.</p>`}
      <h2>Copyright</h2><p>If something here is yours and you want it taken down, write to ${write}, saying what it is and where it appears. It comes down while it's looked at.</p>
      <h2>Using it</h2><p>It's for watching, for yourself. Please don't copy what's here or put it up somewhere else.</p>
    </div></section>`;
}

/* ---------- Sofa Box: what it is and how to get one (shown everywhere but on a box) ---------- */
function viewSofaBox() {
  setGlow("");
  const feat = (ic, t, d) => `<div class="sbx-feat">${icon(ic)}<b>${t}</b><span>${d}</span></div>`;
  const step = (n, t, d) => `<li><i>${n}</i><div><b>${t}</b><span>${d}</span></div></li>`;
  return `<section class="page sbx">
    <div class="sbx-hero">
      <div class="sbx-copy"><span class="sbx-kicker">${icon("i-sofabox")} Sofa Box</span>
        <h1>Your own TV box, on a Raspberry Pi</h1>
        <p>It starts on its own home screen, with Sofa, ${session.demo ? "" : "free Live TV, "}your streaming apps, games and a file manager. No ads, no account, and nothing watching what you watch.</p>
        <div class="row-actions"><a class="btn primary" href="https://github.com/krintoxi/sofa/releases/tag/sofa-box" target="_blank" rel="noopener">${icon("i-download")} Download Sofa Box OS</a>
          <a class="btn ghost" href="https://github.com/krintoxi/sofa/tree/main/deploy/sofa-box#readme" target="_blank" rel="noopener">The full guide</a></div>
        <small class="sbx-free">Free for your own use, and source-available. The newest card is always on that page.</small></div>
      <img class="sbx-shot" src="/pictures/box-home.jpg" alt="The Sofa Box home screen: the time, Open Sofa and Live TV, the weather, and a row of apps" loading="lazy" decoding="async">
    </div>
    <div class="sbx-feats">
      ${feat("i-sofa", "Sofa, played properly", "Your own Sofa, a friend's, or one on the box itself. Its own player plays most files as they are.")}
      ${session.demo ? "" : feat("i-live", "Free Live TV", "Its own tile on the home screen, with or without a Sofa server.")}
      ${feat("i-tv", "Your streaming apps", "Netflix, YouTube, Prime Video, Disney+ and more open full screen, like apps. Home brings you back.")}
      ${feat("i-games", "Games", "Games made for the TV and a controller, and more to add from the box.")}
      ${feat("i-phone", "Your phone is the remote", "Scan the code on the TV: it's a remote, a keyboard and a touchpad. A controller or the TV's remote work too.")}
      ${feat("i-download", "Files and USB drives", "Videos, music and pictures from a USB drive, and DVDs from a USB disc drive.")}
    </div>
    <div class="sbx-cols">
      <div class="sbx-need"><h2>What you need</h2><ul>
        <li>A <b>Raspberry Pi 3 Model B+</b>, 4 or 5, and its own power supply</li>
        <li>A <b>microSD card</b>, 8 GB or more</li>
        <li>An <b>HDMI cable</b> to the TV, and a network cable if you can</li>
        <li>Your <b>phone</b>, a game controller, a keyboard, or the TV's remote</li></ul></div>
      <div class="sbx-steps"><h2>Three steps</h2><ol>
        ${step(1, "Download the card", "<b>sofa-box.img.xz</b>, from the download page above.")}
        ${step(2, "Write it", "In <b>Raspberry Pi Imager</b>: choose your Pi, then <b>Use custom</b> and the file, then the card.")}
        ${step(3, "Put it in and turn it on", "The TV walks you through the rest: Wi-Fi, your phone as the remote, and your Sofa.")}</ol></div>
    </div>
    ${session.user.admin ? `<p class="hint sbx-admin">Running this Sofa? The <b>Apps</b> panel on <a href="#/server/overview">the Server page</a> has a one-line install for a Pi you already have set up.</p>` : ""}
  </section>`;
}
function viewMissing() {
  return `<section class="empty"><h1>That page isn't here</h1><p>The show may have been renamed or removed.</p>
    <p><a class="btn" href="#/">Go home</a></p></section>`;
}

/* ---------- suggestions: "More like this" and "Because you watched" ----------
   Worked out here from what Sofa knows about each title (no service, nothing leaves the house):
   shared genres count most, then the same collection or TV network, then how close the years are.
   In the Adult section: the same studio, performers, tags and category. */
const yearOf = x => x.year || (x.premiered ? +String(x.premiered).slice(0, 4) : 0);
const setOf = list => new Set((list || []).map(fold));
function similarity(a, b) {
  if (a === b || !!a.adult !== !!b.adult) return 0;
  let s = 0;
  const ga = setOf(a.genres), gb = setOf(b.genres);
  if (ga.size && gb.size) {
    let both = 0; ga.forEach(g => { if (gb.has(g)) both++; });
    s += 4 * both / (ga.size + gb.size - both);
  }
  if (a.collection && a.collection === b.collection) s += 3;
  if (a.network && a.network === b.network) s += .8;
  const ya = yearOf(a), yb = yearOf(b);
  if (ya && yb) s += Math.abs(ya - yb) <= 4 ? .7 : Math.abs(ya - yb) <= 10 ? .3 : 0;
  if (!!a.seasons === !!b.seasons) s += .3;
  if (a.adult) {
    if (a.studio && a.studio === b.studio) s += 2.5;
    const pa = setOf(a.performers), pb = setOf(b.performers);
    pa.forEach(p => { if (pb.has(p)) s += 2; });
    if (a.category && a.category === b.category) s += .6;
  }
  if (b.seasons ? b.order.every(ep => isDone(ep.id)) : isDone(b.id)) s *= .6;          // seen it already: lower
  return s;
}
function similarTo(x, limit, skip) {
  const pool = x.adult ? adultShows.concat(adultMovies) : shows.concat(movies);
  const minimum = x.adult ? 1.6 : 1.2;                       // something real in common, not just "also a movie"
  return pool.filter(y => y !== x && !(skip || []).includes(y)).map(y => [y, similarity(x, y)])
    .filter(p => p[1] >= minimum).sort((a, b) => b[1] - a[1]).slice(0, limit || 18).map(p => p[0]);
}
function likeThisRail(x, skip) {
  const list = similarTo(x, 18, skip);
  return list.length >= 2 ? rail("More like this", x.adult ? "scenes" : "posters", list.map(y => y.seasons ? posterCard(y) : movieCard(y))) : "";
}
function becauseYouWatched() {
  const seen = [];                                          // the last titles someone watched (not adult), newest first
  Object.keys(progress).sort((a, b) => progress[b].at - progress[a].at).forEach(id => {
    const it = byId.get(id); if (!it || !notAdult(it)) return;
    const owner = it.kind === "episode" ? it.show : it;
    if (owner && (owner.seasons || owner.kind === "movie") && !seen.includes(owner)) seen.push(owner);
  });
  return seen.slice(0, 2).map(x => {
    const list = similarTo(x, 18);
    return list.length >= 4 ? rail("Because you watched " + (x.name || x.title), "posters", list.map(y => y.seasons ? posterCard(y) : movieCard(y))) : "";
  }).join("");
}

/* ---------- favorites (♥) ---------- */
const kidsBtn = x => session.user.admin && session.kids_profiles && !x.adult ? (on => `<button class="btn ghost" data-kids-title="${esc(x.id)}" aria-pressed="${on}" title="${(LIB.kids_choices || {})[x.id] !== undefined ? "Set by an admin" : "From its rating and genres"}">${on ? icon("i-check") : ""}For kids</button>`)((LIB.for_kids || []).includes(x.id)) : "";
const shareBtn = x => session.user.admin && !x.adult ? (on => `<button class="btn ghost" data-share-title="${esc(x.id)}" aria-pressed="${on}" title="${on ? "In the public library" : "Add to the public library"}">${icon(on ? "i-check" : "i-cast")}${on ? "Shared" : "Share"}</button>`)(
  !!(LIB.share && LIB.share.all) || (LIB.shared || []).includes(x.id)) : "";
const forgetBtn = x => `<button class="btn ghost" data-forget="${esc(x.id)}" title="Remove from Continue watching">${icon("i-close")}<span>Remove from Continue watching</span></button>`;
const listBtn = id => `<button class="btn ghost list-btn" data-like="${esc(id)}" aria-pressed="${favs.has(id)}">${favs.has(id) ? icon("i-check") + "My List" : "+ My List"}</button>`;
const roundListBtn = id => `<button class="round list-round${favs.has(id) ? " on" : ""}" data-like="${esc(id)}" aria-pressed="${favs.has(id)}" aria-label="${favs.has(id) ? "Remove from My List" : "Add to My List"}">${favs.has(id) ? icon("i-check") : `<b aria-hidden="true">+</b>`}</button>`;
function myList() {
  return (LIB.likes || []).map(id => byId.get(id)).filter(x => x && (x.seasons || x.kind === "movie") && !x.adult);
}
async function toggleFav(key, btn) {
  const on = !favs.has(key);
  if (on) favs.add(key); else favs.delete(key);
  LIB.likes = (LIB.likes || []).filter(k => k !== key); if (on) LIB.likes.unshift(key);
  if (btn) {
    btn.setAttribute("aria-pressed", on);
    if (btn.classList.contains("heart-btn")) btn.textContent = "♥ " + (on ? "In Favorites" : "Favorite");
    if (btn.classList.contains("list-btn")) btn.innerHTML = on ? icon("i-check") + "My List" : "+ My List";
    if (btn.classList.contains("list-round")) { btn.classList.toggle("on", on); btn.innerHTML = on ? icon("i-check") : `<b aria-hidden="true">+</b>`; }
    if (!btn.closest(".pop")) toast(on ? "Added to " + (btn.classList.contains("heart-btn") ? "Favorites" : "My List") + "." : "Removed.");
  }
  try { await api("/api/like/" + encodeURIComponent(key), { on }); } catch (e) { toast(e.message); }
}

/* ---------- hover previews: a short clip of the video, with its sound unless that's turned off ----------
   With a mouse, pointing at a card opens a bigger card over it that plays the clip, with Play and More info.
   With a TV remote (or the keyboard), the focused card plays its clip in place. */
let pvCard = null, pvTimer = 0, pop = null;
const fineHover = matchMedia("(hover: hover) and (pointer: fine)").matches && !TV;
// With previews off on the server, a title that has no clip has none to come: not asked for again (the banner
// used to ask at every turn, and get "not ready" each time). With them on, "not ready" means it's being made.
const noClip = new Set();
const clipless = id => noClip.has(id);
function clipVideo(id, hd) {
  const v = document.createElement("video");
  v.className = "pv"; v.muted = !clipSound(); v.loop = true; v.playsInline = true; v.preload = "auto";
  v.setAttribute("playsinline", ""); v.setAttribute("aria-hidden", "true");
  if (clipless(id)) return v;
  v.addEventListener("playing", () => { v.classList.add("on"); soloSound(v); }, { once: true });
  v.addEventListener("error", () => { if (session && session.previews === false) noClip.add(id); v.remove(); }, { once: true });
  v.src = "/media/" + encodeURIComponent(id) + "/preview.mp4" + (hd ? "?hd=1" + madeBy("&") : madeBy("?"));
  playClip(v);
  return v;
}
function dropClip(v) { if (v) { v.pause(); v.removeAttribute("src"); v.load(); v.remove(); } }
function stopPreview() {
  clearTimeout(pvTimer);
  const had = pvCard || pop;
  if (pvCard) dropClip(pvCard.querySelector("video.pv"));
  pvCard = null;
  closePop();
  const banner = had && $("video.hero-clip.on");
  if (banner && clipSound() && banner.muted) { banner.muted = false; if (banner.paused) { banner.muted = true; banner.play().catch(() => {}); } }
}
function startPreview(card) {
  stopPreview();
  if (!prefs.get("cardPreviews", !SLOW_BOX)) return;
  pvCard = card;
  pvTimer = setTimeout(() => {
    if (pvCard !== card || Player.isOpen() || !document.contains(card)) return;
    if (fineHover && card.dataset.pop) return openPop(card);
    const frame = card.querySelector(".frame") || card;
    if (!clipless(card.dataset.pv)) frame.appendChild(clipVideo(card.dataset.pv));
  }, TV ? 900 : 650);
}
function popInfo(x) {
  if (x.seasons) {                                      // a show
    const nx = upNext(x);
    return { title: x.name, art: x.backdrop || x.poster, play: nx && nx.ep.id, verb: nx && nx.resume ? "Resume" : "Play",
      more: "#/show/" + encodeURIComponent(x.id), sub: nx && !nx.fresh ? epCode(nx.ep) + (nx.ep.title ? " · " + nx.ep.title : "") : "",
      facts: [years(x), plural(x.regularSeasons, "season"), x.adult ? x.category : ""], tags: x.genres || [] };
  }
  if (x.kind === "episode") {
    const sh = x.show || {};
    return { title: sh.name || x.show_name, art: x.thumb || sh.backdrop || sh.poster, play: x.id, verb: inProgress(x.id) ? "Resume" : "Play",
      more: "#/show/" + encodeURIComponent(sh.id || x.show_id), sub: epCode(x) + (x.title ? " · " + x.title : ""),
      facts: [x.runtime ? dur(x.runtime * 60) : x.duration ? dur(x.duration) : "", quality(x.height)], tags: sh.genres || [], id: x.id };
  }
  return { title: x.title, art: x.backdrop || x.poster, play: x.id, verb: inProgress(x.id) ? "Resume" : "Play",   // a movie
    more: "#/movie/" + encodeURIComponent(x.id), sub: x.adult ? (x.performers || []).slice(0, 3).join(", ") : x.tagline || "",
    facts: [x.year, x.runtime ? dur(x.runtime * 60) : x.duration ? dur(x.duration) : "", quality(x.height), x.adult ? x.studio : x.certificate],
    tags: x.genres || [], id: x.id };
}
function closePop() {
  if (!pop) return;
  const p = pop; pop = null;
  dropClip(p.querySelector("video"));
  p.classList.remove("on");
  setTimeout(() => p.remove(), 220);
}
function openPop(card) {
  closePop();
  const x = byId.get(card.dataset.pop), frame = card.querySelector(".frame");
  if (!x || !frame) return;
  const info = popInfo(x), r = frame.getBoundingClientRect();
  const w = Math.min(470, Math.max(320, r.width * 1.5)), mh = w * 9 / 16, h = mh + 150;
  const left = Math.max(14, Math.min(innerWidth - w - 14, r.left + r.width / 2 - w / 2));
  const top = Math.max(76, Math.min(innerHeight - h - 14, r.top + r.height / 2 - mh / 2 - 12));
  const p = pct(info.id || info.play);
  const el = document.createElement("div");
  el.className = "pop";
  el.style.cssText = `left:${left}px;top:${top}px;width:${w}px;transform-origin:${r.left + r.width / 2 - left}px ${r.top + r.height / 2 - top}px`;
  el.innerHTML = `<a class="pop-media" href="${esc(info.more)}" tabindex="-1">${info.art ? `<img decoding="async" src="${esc(artSrc(info.art, 720))}" alt="">` : `<span class="placeholder" style="--h:${hue(info.title)}">${esc(info.title)}</span>`}
      ${p && !isDone(info.id || info.play) ? `<span class="progress"><i style="width:${p}%"></i></span>` : ""}</a>
    <div class="pop-body">
      <div class="pop-actions">${info.play ? `<button class="round primary" data-play="${esc(info.play)}" aria-label="${info.verb}">${icon("i-play")}</button>` : ""}
        <a class="round" href="${esc(info.more)}" aria-label="More info">${icon("i-info")}</a>
        ${x.adult || (x.show && x.show.adult) ? `<button class="round${favs.has(x.id) ? " on" : ""}" data-like="${esc(x.id)}" aria-pressed="${favs.has(x.id)}" aria-label="Favorite">♥</button>`
          : roundListBtn(x.kind === "episode" && x.show ? x.show.id : x.id)}
        ${inRows(x) ? `<button class="round" data-forget="${esc(ownerOf(x).id)}" aria-label="Remove from Continue watching" title="Remove from Continue watching">${icon("i-close")}</button>` : ""}
        <span class="pop-verb">${esc(info.verb)}</span></div>
      <p class="pop-title">${esc(info.title)}</p>
      ${info.sub ? `<p class="pop-sub">${esc(info.sub)}</p>` : ""}
      <p class="pop-facts">${info.facts.filter(Boolean).map(f => `<span>${esc(f)}</span>`).join("")}</p>
      ${info.tags.length ? `<p class="pop-tags">${info.tags.slice(0, 3).map(esc).join('<i aria-hidden="true">•</i>')}</p>` : ""}
    </div>`;
  el.querySelector(".pop-media").appendChild(clipVideo(card.dataset.pv));
  el.addEventListener("mouseleave", () => { if (pop === el) { pvCard = null; closePop(); } });
  el.addEventListener("click", e => { if (e.target.closest("a, button")) setTimeout(closePop, 0); });
  document.body.appendChild(el);
  requestAnimationFrame(() => requestAnimationFrame(() => el.classList.add("on")));
  pop = el;
}
document.addEventListener("mouseover", e => {
  if (!fineHover || (pop && pop.contains(e.target))) return;
  const c = e.target.closest && e.target.closest("[data-pv]");
  if (c === pvCard) return;
  if (c && !Player.isOpen()) startPreview(c); else stopPreview();
});
document.addEventListener("focusin", e => {
  if (fineHover && !e.target.matches(":focus-visible")) return;       // a mouse click, not the keyboard
  if (pop && pop.contains(e.target)) return;
  const c = e.target.closest && e.target.closest("[data-pv]");
  if (c === pvCard) return;
  if (c && !Player.isOpen()) startPreview(c); else stopPreview();
});
document.addEventListener("scroll", () => { if (pop) { pvCard = null; closePop(); } }, true);
window.addEventListener("hashchange", stopPreview);
document.addEventListener("mouseleave", stopPreview);

/* ---------- save a video from a link (admins) ---------- */
/* ---------- download for a trip ----------
   A file this device plays as it is downloads as it is; anything else gets a travel copy first
   (720p MP4 with its subtitles), made on the Sofa computer in the background. */
function downloadDialog(id) {
  const it = byId.get(id); if (!it) return;
  const name = it.kind === "episode" ? (it.show ? it.show.name + " · " : "") + epCode(it) + (it.title ? " · " + it.title : "") : title(it);
  const d = openDialog(`<h2>Download</h2><p class="count">${esc(name)}</p><div class="dl-body"><p class="hint">Checking…</p></div>
    <div class="actions"><button class="btn ghost" data-dismiss="1">Close</button></div>`);
  const url = "/media/" + encodeURIComponent(id);
  let timer = 0;
  async function paint() {
    if (!document.contains(d)) return;
    let r;
    try { r = await api("/api/travel/" + encodeURIComponent(id) + "?" + Player.capsQuery(true)); }
    catch (e) { $(".dl-body", d).innerHTML = `<p class="form-error">${esc(e.message)}</p>`; return; }
    const gb = r.duration ? r.duration / 3600 * 0.9 : 0;
    const est = gb ? (gb < 1 ? Math.max(50, Math.round(gb * 1000)) + " MB" : gb.toFixed(1) + " GB") : "";
    let html;
    if (r.direct) html = `<p>This file plays on this device as it is.</p>
      <p><a class="btn primary" href="${url}/file?download=1" download>${icon("i-download")}Download (${bytes(r.size)})</a></p>`;
    else if (r.state === "ready") html = `<p>The travel copy is ready: 720p MP4 with its subtitles, for any phone, tablet or laptop.</p>
      <p><a class="btn primary" href="${url}/travel.mp4" download>${icon("i-download")}Download (${bytes(r.copy_size)})</a></p>`;
    else if (r.state === "queued" || r.state === "working") {
      html = `<p>${r.state === "queued" ? "Waiting its turn to be made…" : "Making the travel copy… " + Math.round((r.progress || 0) * 100) + "%"}</p>
        <span class="up-bar"><i style="width:${Math.round((r.progress || 0) * 100)}%"></i></span>
        <p class="hint">You can close this; Sofa carries on. Come back here to download it.</p>`;
      timer = setTimeout(paint, 3000);
    } else html = `${r.state === "failed" ? `<p class="form-error">That didn't work: ${esc(r.error || "")}</p>` : ""}
      <p>This ${esc((r.ext || "").toUpperCase())} file won't play on this device by itself. Sofa can make a travel copy: 720p MP4 with its subtitles${est ? ", about " + est : ""}.</p>
      <p><button class="btn primary" data-make-travel="1">Make a travel copy</button></p>
      <p class="hint">Or <a href="${url}/file?download=1" download>download the original</a> (${bytes(r.size)}) for a player like VLC.</p>`;
    $(".dl-body", d).innerHTML = html;
  }
  d.addEventListener("click", async e => {
    if (!e.target.closest("[data-make-travel]")) return;
    try { await api("/api/travel/" + encodeURIComponent(id), {}); } catch (ex) { toast(ex.message); }
    clearTimeout(timer); paint();
  });
  paint();
}

/* ---------- Save this disc (admins): a DVD or CD in the Sofa computer's drive, into the library ----------
   The server reads the disc (sofa/disc.py); this shows what's in the drive, asks where it goes and what it's
   called, and how the save is going. A copy-protected disc is said to be one, and has no Save. */
const DISC_A = { cd: "A music CD", dvd: "A DVD", bluray: "A Blu-ray", data: "A data disc" };
const DISC_KIND = { cd: "Music CD", dvd: "DVD", bluray: "Blu-ray", data: "Data disc" };
const longTime = sec => { const m = Math.round(sec / 60); return m >= 60 ? Math.floor(m / 60) + " h " + (m % 60) + " min" : m >= 1 ? m + " min" : Math.round(sec) + " s"; };
function discLine(x) {
  if (x.kind === "cd") return plural(x.tracks.length, "track") + ", " + longTime(x.tracks.reduce((a, t) => a + t.seconds, 0)) + (x.artist ? ", " + x.artist : "");
  if (x.kind === "dvd") return plural(x.titles.length, "title") + ", the longest " + longTime(Math.max(...x.titles.map(t => t.seconds)));
  if (x.kind === "data") return plural(x.files.length, "file") + " to copy, " + bytes(x.files.reduce((a, f) => a + f.size, 0));
  return "";
}
function discPanel(dd) {
  if (!dd) return "";
  const busy = dd.jobs.some(j => j.state === "working");
  const drives = dd.drives.map(x => {
    const k = x.disc;
    const what = x.state === "empty" ? "No disc in it." : x.state === "unread" ? "There's a disc in it that this computer can't read." : !k ? "Reading the disc…"
      : k.problem || discLine(k);
    return `<li class="disc-row${k && k.problem ? " cant" : ""}"><span><b>${x.state === "disc" && k ? `<a href="#/disc/${encodeURIComponent(x.id)}">${esc(discName(x))}</a>` : esc(x.state === "disc" ? (x.label || DISC_KIND[x.kind] || "Disc") : x.name)}</b>
      <small>${x.state === "disc" && x.kind ? esc(DISC_KIND[x.kind]) + " · " : ""}${esc(what)}</small></span>
      ${k && !k.problem ? `<button class="btn" data-disc-save="${esc(x.id)}"${busy ? " disabled" : ""}>Save</button>` : ""}</li>`;
  }).join("");
  const jobs = dd.jobs.slice().reverse().map(j => {
    const pct = j.total ? Math.min(100, Math.round(j.done / j.total * 100)) : 0;
    const note = j.state === "working" ? `${esc(j.step)}${j.items > 1 ? " (" + j.item + " of " + j.items + ")" : ""} · ${pct}%`
      : j.state === "done" ? `Saved to ${esc(j.to)}${j.items > 1 ? ": " + plural(j.items, "file") : ""}.${j.to === "Inbox" ? " Sofa files it in a minute." : ""}`
      : j.state === "cancelled" ? "Stopped." + (j.files.length ? " " + plural(j.files.length, "file") + " already saved." : "")
      : esc(j.error || "It didn't work.") + (j.files.length ? " " + plural(j.files.length, "file") + " saved before that." : "");
    return `<li class="disc-job ${esc(j.state)}"><b>${esc(j.name)}</b>${j.state === "working" ? `<span class="up-bar"><i style="width:${pct}%"></i></span>` : ""}
      <span class="up-note">${note}${(j.notes || []).map(n => "<br>" + esc(n)).join("")}</span>
      ${j.state === "working" ? `<button class="mini" data-disc-stop="${esc(j.id)}">Stop</button>` : ""}</li>`;
  }).join("");
  return `<div class="panel wide disc-panel"><h2>Disc drive</h2><p class="hint">Put a DVD or CD in this computer's drive to save it to your library. Or save one you have as a folder or a disc image.</p>
    <ul class="list">${drives}</ul>${jobs ? `<ul class="upload-list disc-jobs">${jobs}</ul>` : ""}
    <div class="actions"><button class="btn" data-disc-source="1">Save from a folder or disc image…</button><button class="btn" data-record-open="1">Record from a DVD player…</button></div></div>`;
}
function saveDiscDialog(id) {
  const x = (((adminData && adminData.disc) || discNow || {}).drives || []).find(v => v.id === id), k = x && x.disc;
  if (!k || k.problem) return;
  const tidy = t => String(t || "").replace(/[_.]+/g, " ").replace(/\s+/g, " ").trim().toLowerCase().replace(/(^|\s)\S/g, c => c.toUpperCase());
  let body;
  if (k.kind === "cd") {
    body = `<div class="disc-two"><label class="field"><span>Artist</span><input name="artist" maxlength="120" value="${esc(k.artist)}" placeholder="Who it's by"></label>
      <label class="field"><span>Album</span><input name="album" maxlength="120" value="${esc(k.album)}" placeholder="What it's called"></label>
      <label class="field small"><span>Year</span><input name="year" inputmode="numeric" maxlength="4" placeholder="optional"></label></div>
      ${((adminData && adminData.disc) || discNow || {}).lookup ? `<div class="actions disc-look"><button type="button" class="btn" data-disc-names="1">Look the names up</button><span class="hint">Asks MusicBrainz, sending only where this disc's tracks start.</span></div>` : ""}
      <ul class="disc-pick">${k.tracks.map(t => `<li><label class="check"><input type="checkbox" name="t${t.n}" checked><span class="n">${t.n}</span></label>
        <input class="disc-title" name="title${t.n}" maxlength="150" value="${esc(t.title)}" placeholder="Track ${t.n}" aria-label="Track ${t.n}'s name"><span class="when">${clock(t.seconds)}</span></li>`).join("")}</ul>
      <p class="hint">Each track becomes a FLAC file, with every bit of the disc's sound, in Music.</p>`;
  } else if (k.kind === "dvd") {
    const longest = k.titles.filter(t => !t.cant).sort((a, b) => b.seconds - a.seconds)[0];
    body = `<div class="disc-where" role="radiogroup" aria-label="Where it goes"><label class="check"><input type="radio" name="to" value="movies" checked> Movies</label>
      <label class="check"><input type="radio" name="to" value="shows"> Shows</label></div>
      <div class="disc-two"><label class="field"><span data-disc-name-label="1">Movie's name</span><input name="name" maxlength="120" value="${esc(tidy(k.label))}"></label>
      <label class="field small" data-disc-for="movies"><span>Year</span><input name="year" inputmode="numeric" maxlength="4" placeholder="optional"></label>
      <label class="field small" data-disc-for="shows" hidden><span>Season</span><input name="season" inputmode="numeric" maxlength="2" value="1"></label>
      <label class="field small" data-disc-for="shows" hidden><span>First episode</span><input name="episode" inputmode="numeric" maxlength="3" value="1"></label></div>
      <ul class="disc-pick">${k.titles.map(t => `<li class="${t.cant ? "cant" : ""}"><label class="check"><input type="radio" name="title" value="${t.n}"${longest && t.n === longest.n ? " checked" : ""}${t.cant ? " disabled" : ""}>
        <span><b>Title ${t.n}</b> · ${longTime(t.seconds)}${t.chapters.length > 1 ? " · " + plural(t.chapters.length, "chapter") : ""}
        <small>${t.cant ? esc(t.cant) : esc([t.audio.length ? "Sound: " + t.audio.map(a => a.name || "no name").join(", ") : "", t.subs.length ? "Subtitles: " + t.subs.map(a => a.name || "no name").join(", ") : ""].filter(Boolean).join(" · "))}</small></span></label>
        <span class="when">${bytes(t.size)}</span></li>`).join("")}</ul>
      <p class="hint" data-disc-hint="1">The picture and sound are kept as they are on the disc, with every sound and subtitle track and the chapters.</p>`;
  } else {
    body = `<label class="field"><span>Name</span><input name="name" maxlength="120" value="${esc(tidy(k.label))}"></label>
      <ul class="disc-pick plain">${k.files.slice(0, 12).map(f => `<li><span>${esc(f.path)}</span><span class="when">${bytes(f.size)}</span></li>`).join("")}
      ${k.files.length > 12 ? `<li><span>and ${k.files.length - 12} more</span></li>` : ""}</ul>
      <p class="hint">They're copied to the Inbox, where Sofa names and files them as usual.</p>`;
  }
  const d = openDialog(`<h2>Save this disc</h2><p>${esc(DISC_KIND[k.kind])} · ${esc(x.label)}</p><form class="disc-form share-form">${body}
    <p class="disc-error" role="alert" hidden></p>
    <div class="actions"><button class="btn primary" type="submit">Save</button><button class="btn ghost" type="button" data-dismiss="1">Not now</button></div></form>`, true);
  const form = $("form", d), err = $(".disc-error", d), val = n => ((form.elements[n] || {}).value || "").trim();
  const say = m => { err.textContent = m; err.hidden = !m; };
  form.addEventListener("change", e => {
    if (e.target.name !== "to") return;
    const shows = val("to") === "shows";
    form.querySelectorAll("[data-disc-for]").forEach(el => { el.hidden = (el.dataset.discFor === "shows") !== shows; });
    $("[data-disc-name-label]", form).textContent = shows ? "Show's name" : "Movie's name";
    $("[data-disc-hint]", form).textContent = shows ? "Each title you tick becomes an episode, in the order they're on the disc, from the first episode's number."
      : "The picture and sound are kept as they are on the disc, with every sound and subtitle track and the chapters.";
    form.querySelectorAll("input[name=title]").forEach(el => { const on = el.checked; el.type = shows ? "checkbox" : "radio"; el.checked = on; });
  });
  form.addEventListener("click", async e => {
    const b = e.target.closest("[data-disc-names]");
    if (!b) return;
    b.disabled = true; say("");
    try {
      const r = await api("/api/admin/disc", { action: "names", drive: id });
      if (!r.found) say("MusicBrainz doesn't know this disc. Type the names in.");
      else {
        form.elements.artist.value = r.artist; form.elements.album.value = r.album; if (r.year) form.elements.year.value = r.year;
        Object.keys(r.titles).forEach(n => { if (form.elements["title" + n]) form.elements["title" + n].value = r.titles[n]; });
      }
    } catch (ex) { say(ex.message); }
    b.disabled = false;
  });
  form.addEventListener("submit", async e => {
    e.preventDefault(); say("");
    const ask = { action: "save", drive: id };
    if (k.kind === "cd") {
      Object.assign(ask, { artist: val("artist"), album: val("album"), year: val("year"), tracks: {} });
      k.tracks.forEach(t => { if (form.elements["t" + t.n].checked) ask.tracks[t.n] = val("title" + t.n); });
      if (!Object.keys(ask.tracks).length) return say("Pick at least one track.");
    } else if (k.kind === "dvd") {
      Object.assign(ask, { to: val("to"), name: val("name"), year: val("year"), season: val("season"), episode: val("episode"),
                           titles: [...form.querySelectorAll("input[name=title]:checked")].map(el => +el.value) });
    } else ask.name = val("name");
    const go = $("button[type=submit]", form); go.disabled = true;
    try { await api("/api/admin/disc", ask); closeDialog(); toast("Saving the disc. You can leave this page: it carries on.");
      loadDiscNow(); if (location.hash.startsWith("#/server")) { adminData = null; loadAdmin(); } }
    catch (ex) { say(ex.message); go.disabled = false; }
  });
}
document.addEventListener("click", async e => {
  const save = e.target.closest && e.target.closest("[data-disc-save]"), stop = e.target.closest && e.target.closest("[data-disc-stop]");
  if (save && (adminData || discNow)) return saveDiscDialog(save.dataset.discSave);
  if (stop && confirm("Stop saving this disc? What's already saved is kept.")) {
    try { await api("/api/admin/disc", { action: "stop", job: stop.dataset.discStop }); } catch (ex) { toast(ex.message); }
    loadAdmin();
  }
});

/* ---------- the disc in the drive, as a page of its own (admins) ----------
   Put a disc in and Home shows it, and its page looks like a movie's: what it is (looked up as a library movie is),
   how long, its sound and subtitles, with Play (in Sofa's player, converted as it plays) and Save to Movies in one
   press. While it plays, the player has Save this disc too. A copy-protected disc is said to be one: Sofa neither
   plays nor saves it. */
let discNow = null, discNowKey = "", discTimer = 0, discStarted = false;
async function loadDiscNow() {
  clearTimeout(discTimer);
  if (!session || !session.user || !session.user.admin) return;
  if (!document.hidden) {
    try { discNow = await api("/api/admin/disc"); } catch (e) { discNow = null; }
    const key = JSON.stringify(((discNow || {}).drives || []).map(x => [x.id, x.state, x.label, !!x.disc, x.disc && x.disc.problem]).concat(
      ((discNow || {}).jobs || []).map(j => [j.id, j.state, j.state === "working" ? Math.round(j.done / (j.total || 1) * 20) : 0])).concat(
      [(((discNow || {}).capture || {}).job || {}).state, (((discNow || {}).capture || {}).job || {}).picture, Math.floor(((((discNow || {}).capture || {}).job || {}).seconds_done || 0) / 5),
       (((discNow || {}).capture || {}).devices || []).length, ((discNow || {}).free_job || {}).state, Math.floor((((discNow || {}).free_job || {}).done || 0) / 5e6)]));
    if (key !== discNowKey) {
      discNowKey = key;
      const h = location.hash;
      const typing = document.activeElement && document.activeElement.closest && document.activeElement.closest(".cap-form");
      if ((h === "" || h === "#/" || h.startsWith("#/disc") || h.startsWith("#/capture")) && !Player.isOpen() && !document.querySelector(".dialog-scrim") && !typing) rerender();
    }
  }
  const busy = ((discNow || {}).drives || []).some(x => x.reading) || ((discNow || {}).jobs || []).some(j => j.state === "working") ||
    (((discNow || {}).capture || {}).job || {}).state === "working" || ((discNow || {}).free_job || {}).state === "working";
  discTimer = setTimeout(loadDiscNow, busy || location.hash.startsWith("#/capture") ? 2500 : 10000);
}
const discName = x => (x.disc && x.disc.guess && x.disc.guess.name) || (x.disc && x.disc.album) || x.label || DISC_KIND[x.kind] || "Disc";
const discPoster = x => x.disc && x.disc.guess && x.disc.guess.poster ? "/api/admin/disc/poster?drive=" + encodeURIComponent(x.id) + "&v=" + encodeURIComponent(x.label || "") : "";
const discJob = () => ((discNow || {}).jobs || []).filter(j => j.state === "working")[0] || null;
function discHome() {
  const x = ((discNow || {}).drives || []).find(v => v.state === "disc" && v.disc);
  if (!x || TV && !session.user.admin) return "";
  const job = discJob(), pic = discPoster(x), k = x.disc;
  return `<section class="disc-home"><a class="disc-home-card" href="#/disc/${encodeURIComponent(x.id)}">
    <span class="dh-pic">${pic ? `<img decoding="async" src="${esc(pic)}" alt="">` : icon("i-disc")}</span>
    <span class="dh-text"><small>In the disc drive</small><b>${esc(discName(x))}</b>
      <span>${job ? esc(job.step) + " · " + Math.round(job.done / (job.total || 1) * 100) + "%" : k.problem ? (k.protected ? "Copy-protected: Sofa can't play or save it" : esc(k.problem)) : esc(DISC_KIND[x.kind] + " · " + discLine(k))}</span></span>
    <span class="btn">Open</span></a></section>`;
}
function viewDisc(id) {
  setGlow("");
  if (!discNow) { loadDiscNow(); return `<section class="page"><p class="count">Looking at the disc drive…</p></section>`; }
  const drives = discNow.drives || [], x = drives.find(v => v.id === id) || drives.find(v => v.state === "disc");
  if (!x || x.state !== "disc") return `<section class="page"><h1>Disc drive</h1><p class="count">${drives.length ? "There's no disc in the drive now. Put a DVD or CD in and it shows up here." : "This computer has no disc drive that Sofa can see."}</p></section>`;
  const k = x.disc;
  if (!k) return `<section class="page"><h1>${esc(x.label || "Disc")}</h1><p class="count">Reading the disc…</p></section>`;
  const g = k.guess || {}, pic = discPoster(x), job = discJob(), dvd = k.kind === "dvd";
  const main = dvd ? (k.titles || []).filter(t => !t.cant).sort((a, b) => b.seconds - a.seconds)[0] : null;
  const len = dvd ? (main || k.titles[0] || {}).seconds : k.kind === "cd" ? k.tracks.reduce((n, t) => n + t.seconds, 0) : 0;
  const facts = [g.year ? `<span><b>${esc(g.year)}</b></span>` : "", `<span class="cert">${esc(DISC_KIND[k.kind])}</span>`,
    len ? `<span>${esc(longTime(len))}</span>` : "", main && main.chapters.length > 1 ? `<span>${plural(main.chapters.length, "chapter")}</span>` : "",
    k.kind === "cd" ? `<span>${plural(k.tracks.length, "track")}</span>` : "", k.kind === "cd" && k.artist ? `<span>${esc(k.artist)}</span>` : "",
    k.kind === "data" ? `<span>${plural(k.files.length, "file")}, ${esc(bytes(k.files.reduce((n, f) => n + f.size, 0)))}</span>` : ""].join("");
  const named = list => list.map(a => a.name || "unlabelled").join(", ");
  const tracks = main ? `<p class="facts disc-tracks">${main.audio.length ? `<span>Sound: ${esc(named(main.audio))}</span>` : ""}
    ${main.subs.length ? `<span>Subtitles: ${esc(named(main.subs))}</span>` : ""}</p>` : "";
  const to = { dvd: "Movies", cd: "Music", data: "the Inbox" }[k.kind];
  const actions = k.problem ? `<div class="disc-cant"><b>${k.protected ? "This disc is copy-protected" : "This disc can't be saved"}</b><span>${esc(k.problem)}</span>
      ${k.protected ? `<div class="actions">${discNow.here && !NATIVE && (dvd || k.kind === "bluray") ? `<button class="btn primary" data-disc-vlc="${esc(x.id)}">${icon("i-play")}Play in VLC</button>` : ""}<button class="btn" data-disc-source="1">Save from a folder or disc image…</button></div>` : ""}</div>`
    : `<div class="actions">
      ${dvd && main ? (NATIVE ? "" : `<button class="btn primary" data-disc-play="${esc(x.id)}">${icon("i-play")}Play</button>`) : ""}
      ${job ? "" : `<button class="btn${dvd && main && !NATIVE ? "" : " primary"}" data-disc-quick="${esc(x.id)}">${icon("i-download")}Save to ${esc(to)}</button>
      <button class="btn ghost" data-disc-save="${esc(x.id)}">${k.kind === "cd" ? "Names and tracks…" : dvd ? "Save as episodes, or another title…" : "Choose a name…"}</button>`}</div>
      ${dvd && NATIVE ? `<p class="fileline">To watch it on this box, play it from Home's disc tile.</p>` : ""}`;
  const saving = job ? `<div class="disc-saving"><b>${esc(job.name)}</b><span class="up-bar"><i style="width:${Math.round(job.done / (job.total || 1) * 100)}%"></i></span>
    <span>${esc(job.step)}${job.items > 1 ? " (" + job.item + " of " + job.items + ")" : ""} · ${Math.round(job.done / (job.total || 1) * 100)}% · to ${esc(job.to)}</span>
    <button class="mini" data-disc-stop="${esc(job.id)}">Stop</button></div>` : "";
  const last = ((discNow.jobs || []).slice(-1)[0]) || null;
  const done = last && !job && last.drive === x.id && last.state !== "working" ? `<p class="disc-last ${esc(last.state)}">${last.state === "done" ? "Saved " + esc(last.name) + " to " + esc(last.to) + "." + (last.to === "Inbox" ? " Sofa files it in a minute." : "")
    : last.state === "cancelled" ? "Stopped." : esc(last.error || "It didn't work.")}</p>` : "";
  const shown = dvd ? k.titles.filter(t => t.seconds >= 5) : [];         // (a second or two: a disc's menus and logos)
  const others = shown.length > 1 ? `<h2 class="row-title">On the disc</h2><ul class="list disc-titles">${shown.map(t => `<li><span><b>Title ${t.n}</b> · ${esc(longTime(t.seconds))}${t.chapters.length > 1 ? " · " + plural(t.chapters.length, "chapter") : ""}${t.cant ? " · " + esc(t.cant) : ""}</span>
      ${!k.problem && !t.cant && !NATIVE ? `<button class="mini" data-disc-play="${esc(x.id)}" data-title="${t.n}">${icon("i-play")}Play</button>` : ""}</li>`).join("")}</ul>` : "";
  const list = k.kind === "cd" ? `<h2 class="row-title">Tracks</h2><ul class="list disc-titles">${k.tracks.map(t => `<li><span><b>${t.n}.</b> ${esc(t.title || "Track " + t.n)}</span><span class="when">${clock(t.seconds)}</span></li>`).join("")}</ul>` : "";
  return `<section class="hero movie-hero disc-hero">${pic ? `<img decoding="async" class="hero-bg blur" src="${esc(pic)}" alt="">` : ""}
    <div class="hero-body movie-body">
      <span class="frame poster-frame${pic ? "" : " noimg"}">${pic ? `<img decoding="async" src="${esc(pic)}" alt="${esc(discName(x))}">` : `<span class="disc-art">${icon("i-disc")}</span>`}</span>
      <div><h1>${esc(discName(x))}</h1>
        <p class="facts">${facts}</p>${tracks}
        ${g.summary ? `<p class="summary">${esc(g.summary)}</p>` : ""}
        ${actions}${discFree(x)}${dvd && k.protected ? discRecord(x, main || k.titles[0]) : ""}${saving}${done}
        <p class="fileline">${esc(x.name)}${x.label ? " · " + esc(x.label) : ""}${g.found ? " · details from " + esc(g.found) : ""}${x.copy ? ` · <button class="linkish" data-disc-unsource="${esc(x.id)}">Take it away</button>` : ""}</p>
      </div></div></section>
    <section class="page disc-more">${others}${list}</section>`;
}
/* A free copy (the Internet Archive has the film, free to keep), and recording what a DVD player plays (sofa/capture.py). */
function discFree(x) {
  const f = x.disc && x.disc.free, j = (discNow || {}).free_job;
  if (j && j.state === "working") return `<div class="disc-saving"><b>${esc(j.name)} from the Internet Archive</b><span class="up-bar"><i style="width:${j.total ? Math.round(j.done / j.total * 100) : 5}%"></i></span>
    <span>${esc(bytes(j.done))}${j.total ? " of " + esc(bytes(j.total)) : ""} · ${esc(j.why)}</span></div>`;
  if (j && j.state === "done") return `<p class="disc-last">Saved ${esc(j.name)} from the Internet Archive (${esc(j.why)}).</p>`;
  if (!f) return "";
  return `<div class="disc-free"><b>Free to keep: ${esc(f.why)}</b><span>The Internet Archive has ${esc(f.title)}${f.year ? " (" + f.year + ")" : ""}${f.size ? ", " + esc(bytes(f.size)) : ""}. Sofa can download it into Movies.</span>
    <div class="actions">${j && j.state === "failed" ? `<span class="disc-error">${esc(j.error)}</span>` : ""}<button class="btn primary" data-disc-free="${esc(x.id)}">${icon("i-download")}Get it free</button></div></div>`;
}
function discRecord(x, title) {
  const c = (discNow || {}).capture || { devices: [] }, j = c.job;
  if (j && j.state === "working") return `<div class="disc-saving"><b>Recording ${esc(j.name)}</b><span>${esc(clock(j.seconds_done))} so far · from ${esc(j.device)}</span>
    <a class="btn" href="#/capture/${encodeURIComponent(x.id)}">See it</a></div>`;
  const ready = c.devices.length;
  return `<div class="disc-record"><b>Record it from a DVD player</b>
    <span>Any DVD player plays it, and a small USB capture stick (about $15 to $30) brings its picture and sound into this computer. Sofa records the film into Movies by itself: it starts when the film does, and stops and tidies up when it ends.</span>
    <div class="actions"><a class="btn primary" href="#/capture/${encodeURIComponent(x.id)}">${icon("i-rec")}${ready ? "Record it" : "Show me how"}</a>
      <span class="hint">${ready ? "Capture stick found: " + esc(c.devices[0].name) : "What to buy, how to plug it in, and Sofa checks each step."}</span></div></div>`;
}
/* Record from a DVD player: a page that walks through it (what to buy, plugging in, a look through the stick, the
   name), then records, starting and stopping by itself (sofa/capture.py). Open from a disc's page (its name and length
   come with it) or from the Server page. */
let capLook = null, capLooking = false, capAsk = null, capFor = "";
function viewCapture(driveId) {
  setGlow("");
  if (!discNow) { loadDiscNow(); return `<section class="page"><p class="count">Looking for the capture stick…</p></section>`; }
  const c = discNow.capture || { devices: [], hardware: {} }, hw = c.hardware || {}, j = c.job;
  const x = ((discNow.drives || []).find(v => v.id === driveId)) || null, g = (x && x.disc && x.disc.guess) || {};
  if (capFor !== driveId || !capAsk || (!capAsk.typed && x && x.disc && !capAsk.read)) {      // (filled in from the disc, once it's been read)
    const main = x && x.disc && (x.disc.titles || []).filter(t => !t.cant).sort((p, q) => q.seconds - p.seconds)[0];
    if (capFor !== driveId) capLook = null;
    capFor = driveId;
    capAsk = { name: g.name || (x ? discName(x) : ""), year: g.year || "", minutes: main ? Math.ceil(main.seconds / 60) + 3 : "", read: !!(x && x.disc) };
  }
  const dev = c.devices[0], mac = /Mac/.test(navigator.platform);
  const step = (n, done, title, body) => `<li class="cap-step${done ? " done" : ""}"><span class="cap-n">${done ? "✓" : n}</span><div><h3>${title}</h3>${body}</div></li>`;
  if (j && j.state === "working") {
    const of = j.minutes ? j.minutes * 60 : 0;
    return `<section class="page cap-page"><h1>Recording ${esc(j.name)}</h1>
      <div class="cap-now"><span class="up-bar"><i style="width:${of ? Math.min(100, Math.round(j.seconds_done / of * 100)) : 100}%"></i></span>
      <p><b>${esc(clock(j.seconds_done))}</b>${of ? " of about " + esc(clock(of)) : ""} · ${j.picture === "still" ? "the picture is standing still (the film hasn't started, or it has ended)" : "the film is playing"} · ${esc(bytes(j.size || 0))}</p>
      <p class="hint">Sofa stops by itself when the film ends (a still picture and quiet for a minute and a half), and trims the player's own screens off both ends. You can leave this page.</p>
      <div class="actions"><button class="btn" data-record-stop="1">Stop now</button></div></div></section>`;
  }
  const last = j && j.state !== "working" ? `<div class="disc-last ${esc(j.state)}">${j.state === "done" ? `Recorded <a href="#/movies">${esc(j.name)}</a> into Movies${j.trimmed ? " (the player's own screens trimmed off)" : ""}.` + (j.error ? " " + esc(j.error) : "") : esc(j.error || "It didn't record.")}</div>` : "";
  const look = capLook;
  const lookBody = !dev ? `<p class="hint">Plug the stick in first.</p>`
    : `<div class="cap-look">${look && look.picture ? `<img src="${esc(look.picture)}" alt="What the capture stick sees">` : `<div class="cap-blank">${capLooking ? "Looking…" : "No picture yet"}</div>`}
      <ul class="cap-checks"><li class="${look && look.moving ? "ok" : ""}">${look ? (look.moving ? "Picture: yes" : "Picture: none yet. Is the player on? Its menu or the film should show here.") : "Picture: not checked"}</li>
      <li class="${look && look.sound != null && look.sound > -40 ? "ok" : ""}">${look ? (look.sound != null && look.sound > -40 ? "Sound: yes" : "Sound: quiet. Press Play on the player, and check the red and white plugs.") : "Sound: not checked"}</li></ul>
      <button class="btn" data-cap-look="${esc(dev.id)}"${capLooking ? " disabled" : ""}>${look ? "Look again" : "Look through it"}</button></div>
      ${mac ? `<p class="hint">The first time, the Mac asks whether Sofa may use a camera: say OK. A capture stick counts as one.</p>` : ""}`;
  return `<section class="page cap-page"><h1>Record from a DVD player</h1>
    <p class="lede">For a disc Sofa can't read itself. A DVD player plays it, as it would to a TV, and Sofa records the film into Movies. Standard definition, one sound track, no subtitles.</p>
    ${last}<ol class="cap-steps">
    ${step(1, !!dev, "What you need", `<ul class="cap-need"><li><b>A USB video capture stick.</b> ${esc(hw.stick || "")}</li><li>${esc(hw.inputs || "")}</li><li><b>A cable:</b> ${esc(hw.cable || "")}</li><li><b>A DVD player:</b> ${esc(hw.player || "")}</li></ul>
      <p class="cap-warn">${esc(hw.not || "")}</p>`)}
    ${step(2, !!dev, "Plug the stick into this computer", dev ? `<p class="ok-line">Found it: <b>${esc(dev.name)}</b>${dev.audio ? "" : " (its sound input wasn't found: the recording may be silent)"}</p>`
      : `<p>Plug it into a USB port of ${esc((adminData && adminData.server && adminData.server.host) || "the Sofa computer")}. This page notices it by itself.</p><p class="cap-wait"><i class="spin"></i>Waiting for the capture stick…</p>`)}
    ${step(3, !!(look && look.moving), "Connect the DVD player to the stick", `<div class="cap-plugs"><svg viewBox="0 0 420 120" aria-hidden="true"><rect x="10" y="20" width="150" height="80" rx="12" fill="none" stroke="currentColor" stroke-width="3"/><text x="85" y="66" text-anchor="middle" fill="currentColor" font-size="18">DVD player</text>
        <rect x="290" y="35" width="120" height="50" rx="10" fill="none" stroke="currentColor" stroke-width="3"/><text x="350" y="66" text-anchor="middle" fill="currentColor" font-size="16">Stick</text>
        <path d="M160 45 C220 45 230 50 290 50" stroke="#F5C518" stroke-width="6" fill="none"/><path d="M160 60 C220 60 230 60 290 60" stroke="#EDEDED" stroke-width="6" fill="none"/><path d="M160 75 C220 75 230 70 290 70" stroke="#E5484D" stroke-width="6" fill="none"/></svg>
      <p>Yellow to yellow (the picture), white and red to white and red (the sound). With an S-video cable, use it in place of the yellow one: the picture is sharper. Not HDMI: it won't show anything.</p></div>
      <p>Turn the player on. Its own screen or menu should show here:</p>${lookBody}`)}
    ${step(4, false, "Name it and record", `<form class="disc-form share-form cap-form"><div class="disc-two"><label class="field"><span>Name</span><input name="name" maxlength="120" value="${esc(capAsk.name)}" placeholder="The film's name"></label>
      <label class="field small"><span>Year</span><input name="year" inputmode="numeric" maxlength="4" value="${esc(capAsk.year)}" placeholder="optional"></label>
      <label class="field small"><span>Minutes at most</span><input name="minutes" inputmode="numeric" maxlength="3" value="${esc(capAsk.minutes)}" placeholder="until it ends"></label></div>
      <p class="hint">Press Record here, then Play on the player (or start the film from its menu). Sofa starts with the film, stops by itself when it ends, and trims the player's own screens off both ends. Then it's in Movies, with its poster.</p>
      <p class="disc-error" role="alert" hidden></p>
      <div class="actions"><button class="btn primary" type="submit"${dev ? "" : " disabled"}>${icon("i-rec")}Record</button></div></form>`)}
    </ol></section>`;
}
async function capLookNow(device) {
  capLooking = true; rerender();
  try { capLook = await api("/api/admin/capture/look?device=" + encodeURIComponent(device)); } catch (e) { capLook = { picture: null, moving: false, sound: null }; toast(e.message); }
  capLooking = false; if (location.hash.startsWith("#/capture")) rerender();
}
document.addEventListener("input", e => {
  const f = e.target.closest && e.target.closest(".cap-form");
  if (f && capAsk) { capAsk[e.target.name] = e.target.value; capAsk.typed = true; }
});
document.addEventListener("submit", async e => {
  const f = e.target.closest && e.target.closest(".cap-form");
  if (!f) return;
  e.preventDefault();
  const c = (discNow || {}).capture || { devices: [] }, err = $(".disc-error", f); err.hidden = true;
  try { await api("/api/admin/disc", { action: "record", device: c.devices[0].id, name: f.elements.name.value, year: f.elements.year.value, minutes: f.elements.minutes.value });
    toast("Recording. Now press Play on the DVD player."); discNowKey = ""; loadDiscNow(); }
  catch (ex) { err.textContent = ex.message; err.hidden = false; }
});
document.addEventListener("click", async e => {
  const t = e.target.closest && e.target.closest("[data-disc-free], [data-record-stop], [data-record-open], [data-cap-look]");
  if (!t) return;
  try {
    if (t.dataset.discFree) { const x = ((discNow || {}).drives || []).find(v => v.id === t.dataset.discFree), f = x && x.disc && x.disc.free;
      t.disabled = true; await api("/api/admin/disc", { action: "free", name: f.title, year: f.year || null }); toast("Downloading " + f.title + " from the Internet Archive."); }
    else if (t.dataset.recordStop) { if (!confirm("Stop recording now? What's recorded so far is kept.")) return; await api("/api/admin/disc", { action: "record_stop" }); }
    else if (t.dataset.recordOpen) { location.hash = "#/capture"; return; }
    else if (t.dataset.capLook) return capLookNow(t.dataset.capLook);
  } catch (ex) { toast(ex.message); t.disabled = false; }
  discNowKey = ""; loadDiscNow();
});
/* Save from a folder or disc image: no typing. The DVD copies found on this computer and its drives by themselves,
   and a folder browser for the rest (a DVD's folder or an .iso shows as one, with Open). */
let pickAt = null, pickFound = null;
function discSourceDialog() {
  const d = openDialog(`<h2>Save from a folder or disc image</h2>
    <p>A DVD copied to this computer (a folder with VIDEO_TS in it, or an .iso), or a music CD's .cue. Sofa opens it like a disc in the drive and saves it the same way: every sound and subtitle track, the chapters, nothing converted.</p>
    <h3 class="dlg-sub">Found on this computer</h3><div class="pick-found"><p class="hint">Looking…</p></div>
    <h3 class="dlg-sub">Or look in a folder</h3><div class="pick-browse"><p class="hint">Loading…</p></div>
    <p class="hint">Tip: drop a copy in the Inbox and Sofa saves it by itself.</p>
    <div class="actions"><button class="btn ghost" data-dismiss="1">Close</button></div>`, true);
  const found = $(".pick-found", d), box = $(".pick-browse", d);
  const row = it => `<li class="${it.copy ? "is-copy" : ""}">${icon(it.copy ? "i-disc" : "i-folder")}<span><b>${esc(it.name)}</b>${it.where ? `<small>${esc(it.where)}${it.shown ? " › " + esc(it.shown) : ""}</small>` : it.size ? `<small>${esc(bytes(it.size))}</small>` : ""}</span>
    ${it.copy ? `<button class="btn primary pick-open" data-pick-open="${esc(it.path)}">Open</button>` : it.folder ? `<button class="mini" data-pick-go="${esc(it.path)}">Open folder</button>` : ""}</li>`;
  async function showFound() {
    try { pickFound = (await api("/api/admin/disc/copies")).copies; } catch (e) { pickFound = []; }
    found.innerHTML = pickFound.length ? `<ul class="pick-list">${pickFound.map(row).join("")}</ul>` : `<p class="hint">No DVD copies in the usual folders or on the drives plugged in. Look in a folder below.</p>`;
  }
  async function go(path) {
    box.innerHTML = `<p class="hint">Loading…</p>`;
    try {
      const r = await api("/api/admin/disc/browse" + (path ? "?path=" + encodeURIComponent(path) : ""));
      pickAt = r.path;
      box.innerHTML = `${r.path ? `<div class="pick-crumbs"><button class="mini" data-pick-go="">Places</button>${r.up ? `<button class="mini" data-pick-go="${esc(r.up)}">Up</button>` : ""}<code>${esc(r.shown || r.path)}</code></div>` : ""}
        <ul class="pick-list">${r.items.length ? r.items.map(row).join("") : `<li class="empty-row">Nothing here: no folders, and no DVD copies.</li>`}</ul>`;
    } catch (e) { box.innerHTML = `<p class="disc-error">${esc(e.message)}</p>`; }
  }
  d.addEventListener("click", async e => {
    const g = e.target.closest("[data-pick-go]"), o = e.target.closest("[data-pick-open]");
    if (g) return go(g.dataset.pickGo || null);
    if (o) {
      o.disabled = true;
      try { const r = await api("/api/admin/disc", { action: "add_source", path: o.dataset.pickOpen }); closeDialog();
        discNowKey = ""; setTimeout(() => { location.hash = "#/disc/" + encodeURIComponent(r.drive); loadDiscNow(); }, 120); }   // (after the dialog's own step back)
      catch (ex) { toast(ex.message); o.disabled = false; }
    }
  });
  showFound(); go(pickAt);
}
document.addEventListener("click", async e => {
  const t = e.target.closest && e.target.closest("[data-disc-source], [data-disc-unsource]");
  if (!t) return;
  if (t.dataset.discSource) return discSourceDialog();
  if (t.dataset.discUnsource) { await api("/api/admin/disc", { action: "remove_source", drive: t.dataset.discUnsource }).catch(ex => toast(ex.message)); location.hash = "#/"; discNowKey = ""; loadDiscNow(); }
});
async function discVlc(id, btn) {
  if (btn) btn.disabled = true;
  try {
    const r = await api("/api/admin/disc", { action: "play_external", drive: id });
    if (r.installed) toast("Opening the disc in VLC…");
    else openDialog(`<h2>Play in VLC</h2><p>VLC isn't on this computer yet. It's a free video player, from the people who make it at videolan.org. Install it, then press Play in VLC again.</p>
      <div class="actions"><a class="btn primary" href="${esc(r.site)}" target="_blank" rel="noopener">Get VLC from videolan.org</a><button class="btn ghost" data-dismiss="1">Not now</button></div>`);
  } catch (e) { toast(e.message); }
  if (btn) btn.disabled = false;
}
document.addEventListener("click", e => { const t = e.target.closest && e.target.closest("[data-disc-vlc]"); if (t) discVlc(t.dataset.discVlc, t); });
async function discQuick(id, btn) {
  if (btn) btn.disabled = true;
  let ok = false;
  try { const r = await api("/api/admin/disc", { action: "save", drive: id, quick: true }); ok = true; toast("Saving " + r.job.name + " to " + r.job.to + ". It carries on while you watch or browse."); }
  catch (e) { toast(e.message, 6000); }
  if (btn) btn.disabled = false;
  discNowKey = ""; loadDiscNow();
  return ok;
}
async function discPlay(id, title, btn) {
  if (btn) btn.disabled = true;
  try { const p = await api("/api/admin/disc", { action: "play", drive: id, title: title || null }); Player.openDisc(p); }
  catch (e) { toast(e.message); }
  if (btn) btn.disabled = false;
}
document.addEventListener("click", e => {
  const t = e.target.closest && e.target.closest("[data-disc-play], [data-disc-quick]");
  if (!t) return;
  if (t.dataset.discPlay) return discPlay(t.dataset.discPlay, t.dataset.title ? +t.dataset.title : null, t);
  if (t.dataset.discQuick) return discQuick(t.dataset.discQuick, t);
});

/* ---------- send files from this device to the Inbox (admins) ----------
   A phone's videos, a laptop's downloads: each file goes up in one piece, with its progress, and Sofa
   files it like anything dropped in the Inbox. */
function sendFilesDialog(adult) {
  const d = openDialog(`<h2>Send files to the Inbox</h2>
    <p>Videos, music, subtitles. Sofa names and files them as usual${adult ? ", in the Adult section" : ""}.</p>
    <label class="drop-zone"><input type="file" multiple accept="video/*,audio/*,.mkv,.avi,.wmv,.flv,.srt,.vtt,.ass,.ssa,.sub,.idx,.nfo" hidden>
      <b>Choose files</b><span>or drop them here</span></label>
    ${session.user.adult && !adult ? `<label class="check"><input type="checkbox" name="adult"> Put them in the Adult section</label>` : ""}
    <ul class="upload-list"></ul>
    <div class="actions"><button class="btn ghost" data-dismiss="1">Close</button></div>`);
  const list = $(".upload-list", d), input = $("input[type=file]", d), zone = $(".drop-zone", d);
  let queue = [], busy = false;
  const toAdult = () => adult || !!($("input[name=adult]", d) || {}).checked;
  async function next() {
    if (busy || !queue.length) return;
    busy = true;
    const { file, row } = queue.shift(), bar = $("i", row), note = $(".up-note", row), a = toAdult();
    try {
      const c = await api("/api/admin/upload/check?name=" + encodeURIComponent(file.name) + "&size=" + file.size + "&adult=" + (a ? 1 : 0));
      if (!c.ok) throw new Error(c.problem);
      await new Promise((res, rej) => {
        const x = new XMLHttpRequest();
        x.open("POST", "/api/admin/upload?name=" + encodeURIComponent(file.name) + "&adult=" + (a ? 1 : 0));
        x.setRequestHeader("X-Sofa", "1");
        x.upload.onprogress = e => { if (e.lengthComputable) { bar.style.width = (e.loaded / e.total * 100) + "%"; note.textContent = bytes(e.loaded) + " of " + bytes(e.total); } };
        x.onload = () => { let r = {}; try { r = JSON.parse(x.responseText); } catch (e) {} x.status === 200 ? res() : rej(new Error(r.error || "The upload didn't work (" + x.status + ").")); };
        x.onerror = () => rej(new Error("The connection dropped. Try again."));
        x.send(file);
      });
      row.classList.add("done"); bar.style.width = "100%"; note.textContent = "In the Inbox. Sofa files it in a minute.";
    } catch (e) { row.classList.add("failed"); note.textContent = e.message; }
    busy = false; next();
  }
  function add(files) {
    [...files].forEach(file => {
      const row = document.createElement("li");
      row.innerHTML = `<b>${esc(file.name)}</b><span class="up-bar"><i></i></span><span class="up-note">${esc(bytes(file.size))}, waiting</span>`;
      list.appendChild(row); queue.push({ file, row });
    });
    next();
  }
  input.addEventListener("change", () => { add(input.files); input.value = ""; });
  zone.addEventListener("dragover", e => { e.preventDefault(); zone.classList.add("over"); });
  zone.addEventListener("dragleave", () => zone.classList.remove("over"));
  zone.addEventListener("drop", e => { e.preventDefault(); zone.classList.remove("over"); add(e.dataTransfer.files); });
}
function addLinkDialog(adult, url) {
  const d = openDialog(`<h2>Save a video from a link</h2>
    <p>Paste the address of a video page (YouTube, Vimeo and well over a thousand other sites${session.user.adult ? ", including the free adult video sites" : ""}), or several, one a line. Sofa downloads them one at a time, names them and files them.</p>
    <form class="link-form"><textarea name="url" rows="3" required placeholder="https://…" aria-label="Links, one a line">${esc(url || "")}</textarea>
      ${session.user.adult ? `<label class="check"><input type="checkbox" name="adult"${adult ? " checked" : ""}> Put it in the Adult section</label>` : ""}
      <label class="check"><input type="checkbox" name="playlist"> It's a playlist, a channel or a page of videos: save the first
        <select name="many" aria-label="How many">${[5, 10, 25, 50].map(n => `<option value="${n}"${n === 25 ? " selected" : ""}>${n}</option>`).join("")}</select></label>
      <div class="form-error" role="alert"></div>
      <div class="actions"><button class="btn primary" type="submit">Save it</button><button class="btn ghost" type="button" data-dismiss="1">Cancel</button></div></form>
    <p class="hint">Only save videos you're allowed to keep. Progress is on the Server page, under Downloads${session.user.adult ? ", and for Adult under Adult, Free to keep" : ""}.</p>`);
  const f = $(".link-form", d);
  f.addEventListener("submit", async e => {
    e.preventDefault();
    try {
      const r = await api("/api/admin/downloads", { add: { url: f.url.value, adult: !!(f.adult && f.adult.checked), playlist: f.playlist.checked ? +f.many.value : false } });
      closeDialog(); toast(r.note || "Saving it now. It shows up in a few minutes.");
      if (location.hash.startsWith("#/server")) loadAdmin();
    } catch (ex) { $(".form-error", f).textContent = ex.message; }
  });
}

/* ---------- live TV ---------- */
const PRESETS = [
  ["United States", "https://iptv-org.github.io/iptv/countries/us.m3u"],
  ["Cuba", "https://iptv-org.github.io/iptv/countries/cu.m3u"],
  ["Spanish-language", "https://iptv-org.github.io/iptv/languages/spa.m3u"],
  ["News", "https://iptv-org.github.io/iptv/categories/news.m3u"],
  ["Movies", "https://iptv-org.github.io/iptv/categories/movies.m3u"],
  ["Kids", "https://iptv-org.github.io/iptv/categories/kids.m3u"]
];
let liveData = null, liveGroup = prefs.get("liveGroup", "Favorites"), liveQuery = "";
// The Adult section has its own Live TV page (#/adult/live): the channels of the lists marked Adult, never among the
// others. One page's code for both; which one is on is liveAdult.
let liveAdult = false, liveEraKept = null, adultLiveSoon = 0;
const onLive = () => /^#\/(live|adult\/live)(\/|$)/.test(location.hash);
const LITE = () => document.documentElement.classList.contains("box-lite");
const recentKey = () => (liveAdult ? "liveRecentX:" : "liveRecent:") + location.host;
function liveSeen(id) {                    // the last channels watched here, newest first (Live TV's "Last watched")
  prefs.set(recentKey(), [id].concat((prefs.get(recentKey(), []) || []).filter(x => x !== id)).slice(0, 12));
}
function liveRecent() {
  const live = liveData.channels.filter(c => !c.archive), out = [];
  (prefs.get(recentKey(), []) || []).forEach(id => { const c = live.find(x => x.id === id || (x.alt || []).includes(id)); if (c && !out.includes(c)) out.push(c); });
  return out;
}
// Live now's categories: the starred ones and the last watched first, then the server's (in its order, News first, the
// lists' leftovers last), then everything.
function liveCats() {
  const live = liveData.channels.filter(c => !c.archive), n = {};
  live.forEach(c => { n[c.group] = (n[c.group] || 0) + 1; });
  const order = (liveData.cats || []).filter(g => n[g]);
  Object.keys(n).forEach(g => { if (!order.includes(g)) order.push(g); });
  const out = [], favs = live.filter(c => c.fav).length, seen = liveRecent().length;
  if (favs) out.push(["Favorites", "★ Favorites", favs]);
  if (seen) out.push(["Recent", "Last watched", seen]);
  order.forEach(g => out.push([g, g, n[g]]));
  if (order.length > 1) out.push(["All", "All channels", live.length]);
  return out;
}
// Live TV by era: Live now (today's channel lists), 2009–2012, the 2000s, the 90s and older, Classic Cinema, and the
// channels you starred. (A server without Sofa's own lineup sends no eras: then the lists' groups, as before.)
let liveEra = prefs.get("liveEra", "");
const eraMode = () => !!liveData;
function liveEras() {
  const has = id => id === "now" ? liveData.channels.some(c => !c.archive) : liveData.channels.some(c => c.era === id);
  const out = (liveData.eras && liveData.eras.length ? liveData.eras : [{ id: "now", name: "Live now" }]).filter(e => has(e.id));
  if (liveData.channels.some(c => c.tuner)) out.splice(out[0] && out[0].id === "now" ? 1 : 0, 0, { id: "antenna", name: "Antenna" });
  if (liveData.channels.some(c => c.fav)) out.push({ id: "fav", name: "Favorites" });
  // (Recordings: with a tuner at home, or once something's been recorded; REC works on any channel at home)
  if (dvrSees() && (liveData.channels.some(c => c.tuner) || (dvrData && (dvrData.recordings.length || dvrData.rules.length)))) out.push({ id: "rec", name: "Recordings" });
  return out;
}
const LIVE_PAGE = 60;                       // channels drawn at first; more as the end comes near
let liveMore = null, liveAt = 0;
function liveMoreNow() {                    // the next rows of the dial (the end is near, or the remote reached it)
  const box = $("#dRows"), end = $("#chanMore");
  if (!box || !end) return false;
  const list = liveList(), have = box.querySelectorAll(".g-row").length;
  end.insertAdjacentHTML("beforebegin", list.slice(have, have + LIVE_PAGE).map(dialRow).join(""));
  watchLogos();
  if (have + LIVE_PAGE >= list.length) { if (liveMore) liveMore.disconnect(); end.remove(); }
  return have < list.length;
}
function watchLiveMore() {
  if (liveMore) liveMore.disconnect();
  const end = $("#chanMore"), box = $("#dRows");
  if (!end || !box || !("IntersectionObserver" in window)) return;
  liveMore = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) liveMoreNow(); }, { root: box, rootMargin: "600px 0px" });
  liveMore.observe(end);
}
const noDirectKey = () => "liveNoDirect:" + location.host;
function noDirect(id) {
  const ids = prefs.get(noDirectKey(), []) || [];
  if (!ids.includes(id)) prefs.set(noDirectKey(), ids.concat(id).slice(-400));
  if (liveData && liveData.channels) liveData.channels = liveData.channels.filter(c => c.id !== id);
}
// A list just added: Sofa answers at once and fetches it behind the answer. Still fetching: say so, and look again.
function liveAdded(r) {
  if (!r || !r.reading) return;
  toast("Added. Sofa is reading it now: its channels show up in a moment.");
  setTimeout(() => { liveData = null; if (location.hash.startsWith("#/server")) loadAdmin(); else if (onLive() && !Player.isOpen()) rerender(); }, 6000);
}
async function loadLive() {
  // (an admin who asked to see the channels that don't answer gets them too, marked)
  const xxx = liveAdult, q = [xxx ? "adult=1" : "", session.user.admin && prefs.get("liveShowDown", false) ? "down=1" : ""].filter(Boolean).join("&");
  try { liveData = await api("/api/live" + (q ? "?" + q : ""), undefined, 30000); }
  catch (e) { liveData = { error: e.message, channels: [], playlists: [] }; }
  liveData.adult = xxx;
  liveAt = Date.now(); dialShown = null;
  clearTimeout(adultLiveSoon);
  const st = xxx && liveData.checking;
  if (st && st.on && !st.cut_off && st.checked < st.total)        // (channels being looked at: what played shows up as it does)
    adultLiveSoon = setTimeout(() => { if (liveAdult && onLive() && !Player.isOpen() && !document.hidden && !liveQuery) { liveData = null; rerender(); } }, 20000);
  if (session.offline && liveData.channels) liveData.channels = liveData.channels.filter(c => c.recordable);   // (only home's, offline)
  if (dvrSees() && !liveData.error) loadDvr().then(d => {
    if (d && (d.recordings.length || d.rules.length) && !liveData.channels.some(c => c.tuner) && onLive() && !Player.isOpen()) rerender();
  });
  if (liveData.away) {                     // (away from home: what didn't play straight from the channel here, before)
    const gone = new Set(prefs.get(noDirectKey(), []) || []);
    liveData.channels = liveData.channels.filter(c => c.archive || !gone.has(c.id));
  }
  if (onLive()) rerender();
}
function liveList() {
  const q = liveQuery.trim().toLowerCase();
  if (liveAdult) return q ? liveData.channels.filter(c => c.name.toLowerCase().includes(q) || String(c.number || "") === q)
    : liveData.channels.filter(c => liveGroup === "All" || (liveGroup === "Favorites" ? c.fav : liveGroup === "Recent" ? liveRecent().includes(c) : c.group === liveGroup));
  if (eraMode() && !q) {
    if (liveEra === "fav") return liveData.channels.filter(c => c.fav);
    if (liveEra === "antenna") return liveData.channels.filter(c => c.tuner).sort(byTunerNumber);
    if (liveEra === "rec") return [];
    if (liveEra === "now" && liveGroup === "Recent") return liveRecent();
    if (liveEra === "now") return liveData.channels.filter(c => !c.archive && (liveGroup === "All" || (liveGroup === "Favorites" ? c.fav : c.group === liveGroup)));
    return liveData.channels.filter(c => c.era === liveEra);
  }
  return liveData.channels.filter(c =>
    (q ? c.name.toLowerCase().includes(q) || String(c.number || "") === q : liveGroup === "All" ? true : liveGroup === "Favorites" ? c.fav : c.group === liveGroup));
}
/* The dial: today's channels (Live now), the starred ones and what a search finds. Three parts side by side: the
   categories, the channels of the one chosen (a row a channel: its logo, its number, its name), and the channel in
   view, which plays there without sound on a computer or a phone (a TV and a Sofa Box show its logo: the box's video
   chip plays one picture, full screen). Light on purpose: rows and logos are drawn as they come near. */
const DIAL_COLOURS = ["#FF2E88", "#3DF07A", "#4CC2FF", "#B18CFF", "#FF6B4A", "#2ED3C6", "#E8FF3A", "#EDE6D6"];
const dialColour = g => { let h = 0; for (const ch of String(g || "")) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return DIAL_COLOURS[h % DIAL_COLOURS.length]; };
// a picture of what's on a channel now (sofa/live.py still): Sofa's own channels have no logo. Never a tuner's (it would
// take a tuner), an adult one's, away from home (it plays straight from where it's streamed there) or on a slow box.
const stillOf = c => c.logo || c.archive || c.tuner || c.adult || c.down || c.src || LITE() || (liveData && liveData.away) ? null : "/live/" + c.id + "/still.jpg";
const dialMark = name => (String(name).match(/[A-Za-z0-9À-ÿ]+/g) || ["?"]).slice(0, 2).map(w => w[0]).join("").toUpperCase();
let dialShown = null, dialPicTimer = 0, dialHover = null, dialPeek = null, dialPeekTimer = 0, dialLogos = null;
function dialRow(c) {
  const what = c.down ? "Not answering right now" : c.archive ? (c.now ? "Now: " + esc(c.now) : "On now") : c.about ? esc(c.about) : c.tuner ? "On air" : "";
  return `<div class="g-row${c.down ? " down" : ""}" style="--ch:${esc(c.color || dialColour(c.name))}"><div class="g-ch"><i class="lv-logo"${c.logo && !LITE() ? ` data-logo="${esc(c.logo)}"` : ""}>${esc(dialMark(c.name))}</i><b>${c.number || ""}</b></div>
    <div class="g-line"><button class="g-prog on" data-live="${esc(c.id)}"><span><strong class="d-name">${esc(c.name)}</strong>${what ? `<small class="d-what">${what}</small>` : ""}<em>${esc(c.group)}</em></span></button>
      <button class="star" data-fav="${esc(c.id)}" aria-pressed="${!!c.fav}" aria-label="${c.fav ? "Remove from favorites" : "Add to favorites"}">★</button></div></div>`;
}
/* Live now's three looks, switched under the eras (liveLook): the guide (the channel in view on top, the categories
   across, a row a channel with what's on it, by the clock), rows (the channel watched last, big, then a row of
   channels for each category) and TV (Live TV opens on a channel, full screen, as a TV does; the guide is under it).
   One set of rows underneath (#dRows): the remote, the preview, favourites and the numbers work the same in all three. */
const LIVE_LOOKS = [["guide", "Guide"], ["rows", "Rows"], ["tv", "TV"]];
const liveLook = () => { const l = prefs.get("liveLook", "guide"); return LIVE_LOOKS.some(x => x[0] === l) ? l : "guide"; };
let liveOpened = false;                                  // (the TV look: tuned in once on the way into Live TV, not on every redraw)
window.addEventListener("hashchange", () => { if (!onLive()) liveOpened = false; });
function lookSwitch() {
  return `<div class="lv-looks" role="group" aria-label="How Live TV looks">${LIVE_LOOKS.map(([id, label]) =>
    `<button data-live-look="${id}" aria-pressed="${id === liveLook()}">${label}</button>`).join("")}</div>`;
}
function liveTuneIn() {                                 // the TV look: the channel watched last (or the first), full screen
  const all = liveData.channels.filter(c => !c.archive && !c.down);
  const c = liveRecent().find(x => !x.down) || all.find(x => x.start) || all[0];
  if (c && !Player.isOpen()) Player.openLive(c, all);
}
function liveRows() {                                   // the rows look: a row of channels for each category
  const live = liveData.channels.filter(c => !c.archive), seen = liveRecent(), shelves = [];
  if (seen.length) shelves.push(["Keep watching", seen.slice(0, 8)]);
  if (live.some(c => c.fav)) shelves.push(["★ Favorites", live.filter(c => c.fav)]);
  const groups = (liveData.cats || []).concat([...new Set(live.map(c => c.group))].filter(g => !(liveData.cats || []).includes(g)));
  groups.forEach(g => { const l = live.filter(c => c.group === g); if (l.length) shelves.push([g, l]); });
  const tile = c => `<div class="g-row lv-tile-row${c.down ? " down" : ""}" style="--ch:${esc(c.color || dialColour(c.name))}"><button class="lv-tile" data-live="${esc(c.id)}">
      <i class="lv-logo"${c.logo && !LITE() ? ` data-logo="${esc(c.logo)}"` : stillOf(c) ? ` data-logo="${esc(stillOf(c))}" data-still` : ""}>${esc(dialMark(c.name))}</i>
      <span><b>${esc(c.name)}</b><small>${c.number ? c.number + " · " : ""}${esc(c.down ? "Not answering right now" : c.about || c.group)}</small></span></button></div>`;
  return `<div class="tv-guide live-dial lv-b" id="dial"><div class="g-now lv-watch" id="dNow"></div>
    <div class="g-rows lv-shelves" id="dRows">${shelves.map(([name, l]) => `<section class="lv-shelf"><h2>${esc(name)}</h2><div class="lv-tiles">${l.map(tile).join("")}</div></section>`).join("")}</div></div>`;
}
function liveDial(list, cats) {
  const mixed = !cats || liveQuery || /^(All|Favorites|Recent)$/.test(liveGroup);   // (channels of several categories: each row says which)
  const look = !liveAdult && liveEra === "now" && !liveQuery ? liveLook() : "list";
  if (look === "rows") return liveRows();
  const t0 = Math.floor(Date.now() / 1800000) * 1800;
  return `<div class="tv-guide live-dial${look === "list" ? "" : " lv-a"}${cats ? "" : " no-cats"}${mixed ? " mixed" : ""}" id="dial">
    ${look === "list" ? "" : `<div class="g-now lv-watch" id="dNow"></div>`}
    ${cats ? `<div class="chips lv-cats" role="group" aria-label="Categories">${cats.map(([id, label, n]) => `<button data-group="${esc(id)}" aria-pressed="${id === liveGroup}"><span>${esc(label)}</span><small>${n.toLocaleString()}</small></button>`).join("")}</div>` : ""}
    <div class="lv-mid">${look !== "list" && list.length ? `<div class="lv-times" aria-hidden="true">${[0, 1, 2, 3].map(k => `<span>${hhmm(t0 + k * 1800)}</span>`).join("")}</div>` : ""}${list.length ? `<div class="g-rows" id="dRows">${list.slice(0, LIVE_PAGE).map(dialRow).join("")}${list.length > LIVE_PAGE ? `<div class="chan-more" id="chanMore" aria-hidden="true"></div>` : ""}</div>`
      : `<p class="count">${liveQuery ? "No channel by that name." : "No channels here yet."}</p>`}</div>
    ${look === "list" ? `<div class="g-now lv-watch" id="dNow"></div>` : ""}</div>`;
}
function watchLogos() {                                 // a row's logo, when the row comes near
  if (dialLogos) dialLogos.disconnect();
  const box = $("#dRows"), todo = box ? box.querySelectorAll(".lv-logo[data-logo]") : [];
  if (!todo.length || !("IntersectionObserver" in window)) return;
  dialLogos = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return;
    const el = e.target, img = new Image();
    dialLogos.unobserve(el);
    img.alt = ""; img.decoding = "async"; img.referrerPolicy = "no-referrer";
    img.onload = () => { if (el.isConnected) { el.textContent = ""; el.classList.add("has"); if (el.dataset.still !== undefined) el.classList.add("still"); el.append(img); } };
    img.src = el.dataset.logo; el.removeAttribute("data-logo");
  }), { root: box, rootMargin: "300px 0px" });
  todo.forEach(el => dialLogos.observe(el));
}
function stopDialPeek() {                               // (the picture in the pane lets go of its video and its connection)
  clearTimeout(dialPeekTimer);
  if (!dialPeek) return;
  const { v, h } = dialPeek; dialPeek = null;
  if (h) h.destroy();
  v.pause(); v.removeAttribute("src"); v.load(); v.remove();
  const pic = $("#dPic"); if (pic) pic.classList.remove("playing");
}
// (never away from home: there a channel plays straight from where it's streamed, maybe on a phone's own data)
const peekOn = () => !TV && !LITE() && !(liveData && liveData.away) && prefs.get("livePreview", true);
function startDialPeek(c) {
  stopDialPeek();
  if (!peekOn() || c.down || c.archive || Player.isOpen() || document.hidden) return;
  dialPeekTimer = setTimeout(async () => {              // (not for every channel passed on the way)
    const pic = $("#dPic"), still = () => dialShown === c && pic && pic.isConnected && !Player.isOpen() && !dialPeek;
    if (!still()) return;
    const v = document.createElement("video"), src = c.src || "/live/" + c.id + "/index.m3u8";
    v.muted = true; v.playsInline = true; v.preload = "auto";
    v.addEventListener("playing", () => { v.classList.add("in"); pic.classList.add("playing"); }, { once: true });
    let h = null;
    if (Player.nativeHls) v.src = src;
    else {
      try { await Player.hlsLib(); } catch (e) { return; }
      if (!still()) return;
      if (!window.Hls.isSupported()) v.src = src;
      else {
        h = new window.Hls({ liveDurationInfinity: true, maxBufferLength: 10, backBufferLength: 10, capLevelToPlayerSize: true });
        h.on(window.Hls.Events.ERROR, (_, d) => { if (d.fatal && dialPeek && dialPeek.v === v) stopDialPeek(); });
        h.loadSource(src); h.attachMedia(v);
      }
    }
    dialPeek = { v, h };
    pic.append(v);
    v.play().catch(() => {});
    // (left alone on the page, it doesn't play on for hours: two minutes, then the logo again until the next look)
    dialPeekTimer = setTimeout(() => { if (dialPeek && dialPeek.v === v) stopDialPeek(); }, 120000);
  }, 650);
}
function showDial(b) {                                  // the channel in view, in the pane
  const panel = $("#dNow");
  if (!panel || !liveData || !b) return;
  const c = liveData.channels.find(x => x.id === (b.dataset.live || b.dataset.fav));
  if (!c || (dialShown === c && panel.firstChild)) return;
  stopDialPeek();
  dialShown = c;
  document.querySelectorAll("#dRows .g-row.in-view").forEach(r => r.classList.remove("in-view"));
  const row = $(`#dRows [data-live="${CSS.escape(c.id)}"]`); if (row) row.closest(".g-row").classList.add("in-view");
  panel.style.setProperty("--ch", c.color || dialColour(c.name));
  panel.innerHTML = `<div class="g-pic d-pic" id="dPic">${c.logo ? "" : `<span class="d-mark">${esc(dialMark(c.name))}</span>`}${c.down ? "" : `<span class="lv-badge"><i class="live-dot"></i>LIVE</span>`}</div>
    <div class="g-info"><div class="g-chline"><b>${c.number || ""}</b>${liveAdult ? "" : `<span>${esc(c.group)}</span>`}${c.down ? `<i class="g-aired">Off air</i>` : `<i class="g-aired d-on"><i class="live-dot"></i>On air</i>`}</div>
      <h2>${esc(c.name)}</h2>
      ${c.down ? `<p class="g-when">It didn't answer the last time Sofa looked. It's back in the list by itself when it answers again.</p>`
        : c.archive ? `<p class="g-when">${c.now ? "Now: " + esc(c.now) : "On now."}</p>` : c.about ? `<p class="g-when">${esc(c.about)}</p>` : ""}
      ${c.archive && c.next ? `<p class="g-next">Next: ${esc(c.next)}</p>` : ""}
      ${c.archive && c.about ? `<p class="g-about">${esc(c.about)}</p>` : ""}
      ${TV ? $("#dial.lv-b") ? `<p class="g-keys"><b>OK</b> watch <b>◀ ▶</b> channels <b>▲ ▼</b> rows <b>0–9</b> a channel's number</p>`
        : `<p class="g-keys"><b>OK</b> watch${c.recordable && dvrMay() ? ` <b>REC</b> record` : ""} <b>▶</b> then OK: a favorite <b>◀</b> categories <b>0–9</b> a channel's number</p>`
        : `<div class="actions lv-acts"><button class="btn primary" data-live="${esc(c.id)}">Watch</button>${c.recordable && !c.down && dvrMay() ? `<button class="btn" data-rec-now="${esc(c.id)}"><i class="rec-dot"></i> Record</button>` : ""}<button class="btn" data-dflip title="Tunes to a channel at random">Flip</button>
            ${LITE() || c.archive || liveData.away ? "" : `<button class="link-btn" data-live-peek="${peekOn() ? 0 : 1}">${peekOn() ? "Hide the picture" : "Show the picture here"}</button>`}</div>`}</div>`;
  clearTimeout(dialPicTimer);
  const picture = c.logo || stillOf(c);
  if (picture) dialPicTimer = setTimeout(() => {        // (not for every channel the remote passes on its way)
    const pic = $("#dPic");
    if (!pic || dialShown !== c) return;
    const img = new Image();
    img.alt = ""; img.decoding = "async"; img.referrerPolicy = "no-referrer";
    if (!c.logo) img.className = "still";
    img.onload = () => { if (pic.isConnected && dialShown === c) { const m = $(".d-mark", pic); if (m && !c.logo) m.remove(); pic.prepend(img); requestAnimationFrame(() => img.classList.add("in")); } };
    img.onerror = () => { if (pic.isConnected && dialShown === c && c.logo) pic.insertAdjacentHTML("afterbegin", `<span class="d-mark">${esc(dialMark(c.name))}</span>`); };
    img.src = picture;
  }, TV ? 300 : 120);
  startDialPeek(c);
  fitDial();
}
function fitDial() {                                    // the rows fill what's left of the screen: the page itself stays put,
  const box = $("#dRows");                              // the channel in view stays in view
  if (!box) return;
  const h = innerWidth <= 900 ? "" : Math.max(TV ? 162 : 232, innerHeight - (box.getBoundingClientRect().top + scrollY) - (TV ? 18 : 28)) + "px";
  box.style.maxHeight = h;
  const cats = $("#dial .lv-cats"); if (cats) cats.style.maxHeight = h;
}
window.addEventListener("resize", fitDial);
function watchDial() {
  const first = $("#dRows [data-live]");
  if (!first) { dialShown = null; stopDialPeek(); return; }
  watchLogos();
  const a = document.activeElement, mine = a && a.closest && a.closest("#dRows");
  if (!mine && TV && (!a || a === document.body)) first.focus({ preventScroll: true });   // (the remote starts on the dial)
  const was = dialShown && $(`#dRows [data-live="${CSS.escape(dialShown.id)}"]`);      // (the page drawn again: the same channel stays in view)
  dialShown = null;
  showDial(mine ? a : was || first);
}
document.addEventListener("visibilitychange", () => { if (document.hidden) stopDialPeek(); });
function dialFlip() {
  const pool = liveList().filter(c => !c.down);
  if (!pool.length) return;
  const c = pool[Math.floor(Math.random() * pool.length)], b = $(`#dRows [data-live="${CSS.escape(c.id)}"]`);
  if (b) { b.focus({ preventScroll: true }); b.scrollIntoView({ block: "nearest" }); }
  Player.openLive(c, liveList());
}
function liveCount() {                                  // (the live channels, and the decades' and the films' on the clock)
  const live = liveData.channels.filter(c => !c.archive).length, clock = liveData.channels.length - live;
  return [live ? plural(live, "live channel") : "", clock ? plural(clock, "channel") + " from the decades" : ""].filter(Boolean).join(" · ") || "No channels yet";
}
function viewLive(xxx) {
  setGlow("");
  xxx = !!xxx && !!session.user.adult;
  if (xxx !== liveAdult) {                              // (between Live TV and the Adult section's: each its own place)
    liveAdult = xxx; liveQuery = ""; dialShown = null; stopDialPeek();
    if (xxx) { liveEraKept = liveEra; liveEra = "now"; } else if (liveEraKept !== null) { liveEra = liveEraKept; liveEraKept = null; }
    liveGroup = prefs.get(xxx ? "liveGroupX" : "liveGroup", "Favorites");
  }
  if (liveData && !!liveData.adult !== liveAdult) liveData = null;
  const name = liveAdult ? "Adult Live TV" : "Live TV", back = liveAdult ? `<a class="btn ghost small" href="#/adult">Back to Adult</a>` : "";
  // (offline is about the internet: a tuner at home, and channel lists on the home network, still play)
  if (session.offline && liveData && !liveData.channels.some(c => c.recordable)) return `<section class="page"><div class="page-head"><h1>${name}</h1>${back}</div>
    <p class="count" style="max-width:60ch">Live TV channels come from the internet, and Sofa is set to work offline. Everything in your library plays as usual.
    ${session.user.admin ? `An admin can switch Work offline off under Server, Settings, Privacy. A tuner at home works offline: add one under Server, Live TV.` : ""}</p></section>`;
  if (!liveData) { loadLive(); return `<section class="page"><div class="page-head"><h1>${name}</h1>${back}</div><p class="count">Loading channels…</p></section>`; }
  // One look for all of Live TV: the bar of eras (Live now is one of them, with the decades and Classic Cinema when
  // they're on, and the starred channels), then an era's guide or the dial.
  const eras = liveAdult ? [] : liveEras();
  if (liveAdult) liveEra = "now";
  else if (eras.length && !eras.some(e => e.id === liveEra)) liveEra = (eras.find(e => e.id === "now") || eras[0]).id;   // (Live now first: channels that play at once)
  const tabs = liveAdult ? "" : `<div class="eras" role="tablist" aria-label="Eras">${eras.map(e => `<button role="tab" data-era="${esc(e.id)}"
      aria-selected="${!liveQuery && e.id === liveEra}">${e.id === "now" ? `<i class="live-dot"></i>` : e.id === "fav" ? "★ " : e.id === "rec" ? `<i class="rec-dot${dvrBusy() ? " on" : ""}"></i>` : ""}${esc(e.name)}</button>`).join("")}</div>`;
  const st = liveAdult ? liveData.checking || {} : null;
  const head = `<div class="page-head live-head"><h1>${name}</h1>${TV && !liveAdult ? tabs : `<span class="count">${liveAdult ? plural(liveData.channels.length, "channel") + " playing" : liveCount()}</span>`}${back}</div>${TV ? "" : tabs}`;
  const plainLists = liveAdult ? (liveData.playlists || []).filter(p => p.ordinary && !p.off) : [];
  const plainNote = plainLists.map(p => `<p class="count lv-plain">${esc(p.name)} isn't shown here: its channels are ${esc(p.ordinary.join(", "))}, not adult.${session.user.admin ? ` Server, Live TV: press <b>Adult</b> on it to put them in Live TV.` : ""}</p>`).join("");
  const still = (st && st.on && st.checked < st.total ? `<p class="count lv-checking">Sofa is still checking ${plural(st.total - st.checked, "channel")}, a few at a time. The ones that play show up here.</p>` : "") + plainNote;
  const gone = session.user.admin && liveData.down ? (prefs.get("liveShowDown", false)
    ? `<p class="count live-gone">Showing ${plural(liveData.down, "channel")} that didn't answer the last time Sofa looked. <button class="link-btn" data-live-down="0">Leave them out</button></p>`
    : `<p class="count live-gone">${plural(liveData.down, "channel")} that ${liveData.down === 1 ? "doesn't answer is" : "don't answer are"} left out. <button class="link-btn" data-live-down="1">Show them anyway</button></p>`) : "";
  if (!liveData.channels.length && liveAdult) {
    const admin = session.user.admin, lists = (liveData.playlists || []).filter(p => !p.off);
    const why = liveData.error ? esc(liveData.error)
      : liveData.away ? "Adult channels play at home only: they're never sent out through this Sofa."
      : !st.total && !lists.length ? "No adult channels yet. " + (admin ? "Tick Adult when you add a channel list (Server, Live TV), or press Adult on a list that's already there. Its channels are then here and nowhere else: never in Live TV, never for visitors, Kids profiles or guests."
        : "Whoever manages this server can mark a channel list Adult; its channels are then here.")
      : !st.total ? "The adult channel lists here have no channels Sofa could read." + (admin ? " Server, Live TV says what's wrong with each." : "")
      : !st.on ? `This page shows only channels Sofa has seen play, and Sofa isn't checking channels just now${admin ? " (Server, Live TV: Leave out channels that don't answer, or Work offline)" : ""}.`
      : st.cut_off ? "The internet didn't answer Sofa's last looks, so no channel could be checked. Sofa tries again in a few minutes."
      : st.checked < st.total ? `None of these channels has played yet. Sofa is checking them, a few at a time: ${st.checked} of ${st.total} so far. Any that plays shows up here by itself.`
      : `None of the ${plural(st.total, "adult channel")} played when Sofa last looked. Free adult channels come and go; Sofa looks again every few hours, and any that comes back shows up here by itself.`;
    return `<section class="page"><div class="page-head"><h1>${name}</h1>${back}</div><p class="count lv-none" style="max-width:64ch">${why}</p>${plainNote}</section>`;
  }
  if (!liveData.channels.length && visitorMode()) {
    return `<section class="page">${head}<p class="count" style="max-width:62ch">Nothing's on Live TV here yet. Come back later.</p></section>`;
  }
  if (!liveData.channels.length) {
    return `<section class="page"><div class="page-head"><h1>Live TV</h1></div>${gone}<p class="count" style="max-width:62ch">Free channels come from channel lists (M3U playlists), like the ones collected at github.com/iptv-org/iptv.
      ${session.user.admin ? "Add a list below, or any M3U link on the Server page." : "Ask whoever manages this server to add a channel list."}</p>
      ${session.user.admin ? `<div class="presets">${PRESETS.map(p => `<button class="btn" data-preset="${esc(p[1])}" data-name="${esc(p[0])}">Add ${esc(p[0])}</button>`).join("")}</div>` : ""}</section>`;
  }
  // an era: its guide. Live now, the starred ones and a search: the dial (thousands of channels: by category, and a search)
  const now = liveEra === "now", cats = now && !liveQuery ? liveCats() : null;
  if (cats && cats.length && !cats.some(c => c[0] === liveGroup)) liveGroup = cats[0][0];
  const list = liveList(), searching = liveEra !== "rec" && (!TV || now || liveEra === "fav") || liveQuery;
  if (liveEra === "rec" && !liveQuery) return `<section class="page live-page">${head}${viewRecordings()}</section>`;
  const looks = now && !liveAdult && !visitorMode() && liveData.channels.some(c => !c.archive);
  if (looks && liveLook() === "tv" && !liveQuery && !liveOpened) { liveOpened = true; setTimeout(() => { if (onLive() && liveEra === "now") liveTuneIn(); }, 0); }
  return `<section class="page live-page">${head}
    ${searching ? `<div class="live-tools"><input id="liveSearch" type="search" placeholder="${now ? "Find a channel" : "Find any channel"}" aria-label="Find a channel" value="${esc(liveQuery)}">${looks ? lookSwitch() : ""}${liveAdult ? "" : now || liveQuery ? gone : ""}</div>` : looks ? `<div class="live-tools">${lookSwitch()}</div>` : ""}${still}
    ${isGuide() ? `<div class="tv-guide" id="guide"><p class="count">Loading the guide…</p></div>`
      : list.length || cats ? liveDial(list, cats && cats.length > 1 ? cats : null)
      : `<p class="count">${liveQuery ? "No channel by that name." : "No channels here yet."}</p>`}</section>`;
}

/* ---------- Live TV's guide: the archive channels (Retro TV, the film channels) by the clock, as on a TV. Light on
   purpose (a Raspberry Pi 3 draws it): two hours of one group's channels, a still of what's on (a muted preview on a
   computer), redrawn only when a programme ends or the half hour turns. Up and down go through the channels at the
   same time of day, left and right through a channel's programmes; OK watches; digits go straight to a channel. ---- */
let guideData = null, guideAt = 0, guideTimer = 0, guideT0 = 0, guidePicTimer = 0, guidePeekTimer = 0, guidePeek = null;
let guideSoon = 0, guideTries = 0, guideOffset = 0;
let guideShown = null, guideHover = null, dialBuf = "", dialTimer = 0;
const GUIDE_SPAN = 2 * 3600;
const isGuide = () => !liveQuery && (eraMode() ? !!liveEra && liveEra !== "now" && liveEra !== "fav" && liveEra !== "rec"
  : liveGroup === "Retro TV" || liveGroup === "Classic Cinema");
const hhmm = t => new Date(t * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
const mins = s => { const m = Math.max(1, Math.round(s / 60)); return m >= 60 ? Math.floor(m / 60) + " h" + (m % 60 ? " " + (m % 60) + " min" : "") : m + " min"; };
async function loadGuide() {
  if (liveEra === "antenna" && eraMode()) return loadAntenna();
  // (the era in view: its channels not ready yet are fetched first, and asked for again soon until they are)
  const q = eraMode() ? (liveEra && liveEra !== "now" && liveEra !== "fav" ? "?era=" + encodeURIComponent(liveEra) : "")
    : (liveGroup ? "?group=" + encodeURIComponent(liveGroup) : "");
  try { guideData = Object.assign(await api("/api/live/guide" + q), { kind: "archive" }); }
  catch (e) { guideData = guideData && guideData.kind === "archive" ? guideData : { kind: "archive", error: e.message, channels: [] }; }
  guideAt = Date.now();
  drawGuide();
  clearTimeout(guideSoon);
  if (!guideData.error && guideWaiting()) {
    guideTries++;
    guideSoon = setTimeout(() => { if ($("#guide") && !Player.isOpen() && !document.hidden) loadGuide(); },
      guideTries < 12 ? 6000 : 60000);
  } else guideTries = 0;
}
function watchGuide() {
  if (!$("#guide")) { clearInterval(guideTimer); stopPeek(); return; }
  const mine = guideData && guideData.kind === guideKind(), age = Date.now() - guideAt, waiting = mine && guideWaiting();
  if (mine) drawGuide();
  if (!mine || age > 10 * 60000 || (waiting && age > 2000)) loadGuide();   // (an era not ready yet: asked for first)
}
const guideKind = () => liveEra === "antenna" && eraMode() ? "antenna" : "archive";
const guideChannels = () => !guideData ? [] : guideData.kind === "antenna" ? guideData.channels
  : guideData.channels.filter(c => eraMode() ? c.era === liveEra : c.group === liveGroup);
const guideWaiting = () => !!guideData && guideData.kind !== "antenna" && guideChannels().some(c => !(c.programs || []).length);
const guideStart = now => Math.floor(now / 1800) * 1800 + (guideData && guideData.kind === "antenna" ? guideOffset : 0);
function guideProg(b) {
  const c = b && guideData && guideData.channels.find(x => x.id === b.dataset.gch);
  return c ? (c.programs || [])[+b.dataset.gi] : null;
}
function guideFind(id, t) {
  const row = [...document.querySelectorAll("#gRows .g-prog")].filter(b => b.dataset.gch === id);
  return row.find(b => { const p = guideProg(b); return p && p.start <= t && t < p.end; }) || row[0] || null;
}
function guideRows(now) {
  const t0 = guideT0 = guideStart(now), t1 = t0 + GUIDE_SPAN, at = t => (Math.min(t1, Math.max(t0, t)) - t0) / GUIDE_SPAN * 100;
  const antenna = guideData.kind === "antenna";
  return guideChannels().map(c => {
    const cells = (c.programs || []).map((p, i) => [p, i]).filter(([p]) => p.end > t0 && p.start < t1).map(([p, i]) => {
      const on = p.start <= now && now < p.end, l = at(p.start), w = at(p.end) - l;
      const mark = antenna ? recMark(c.id, p) : "";
      return `<button class="g-prog${on ? " on" : ""}${mark}" data-gch="${esc(c.id)}" data-gi="${i}" style="left:${l.toFixed(2)}%;width:${w.toFixed(2)}%${on ? ";--p:" + ((now - p.start) / (p.end - p.start) * 100).toFixed(1) + "%" : ""}"><span>${esc(p.title)}</span></button>`;
    }).join("") || (antenna ? `<button class="g-prog on air${recMark(c.id, { start: now, end: now + 1 })}" data-gch="${esc(c.id)}" data-gi="-1" style="left:0;width:100%"><span>${esc(c.name)}: on air</span></button>`
      : `<button class="g-prog on wait" data-gch="${esc(c.id)}" data-gi="-1" style="left:0;width:100%"><span>Getting this channel ready…</span></button>`);
    return `<div class="g-row" style="--ch:${esc(c.color || "")}"><div class="g-ch"><b>${c.number}</b><span>${esc(c.name)}</span></div><div class="g-line">${cells}</div></div>`;
  }).join("");
}
function drawGuide() {
  const box = $("#guide");
  if (!box || !guideData) return;
  if (!guideChannels().length) { box.innerHTML = `<p class="count">${guideData.error ? "The guide didn't load: " + esc(guideData.error) : "No channels here yet."}</p>`; return; }
  const now = Date.now() / 1000, a = document.activeElement;
  const had = a && box.contains(a) && a.dataset.gch ? { id: a.dataset.gch, t: Math.max(now, (guideProg(a) || {}).start || now) } : null;
  const t0 = guideStart(now), antenna = guideData.kind === "antenna";
  box.classList.toggle("antenna", antenna);
  box.innerHTML = `<div class="g-now" id="gNow"></div>
    <div class="g-times"><div class="g-ch">${antenna ? `<button class="btn g-flip g-shift" data-gshift="-1" aria-label="Earlier"${guideOffset ? "" : " disabled"}>◀</button><span class="g-day">${esc(dayWord(t0) || "Today")}</span><button class="btn g-flip g-shift" data-gshift="1" aria-label="Later">▶</button>`
      : `<button class="btn g-flip" data-gflip title="Tunes to a channel at random">Flip</button>`}</div>
      <div class="g-line">${[0, 1, 2, 3].map(k => `<span style="left:${k * 25}%">${hhmm(t0 + k * 1800)}</span>`).join("")}${now >= t0 && now < t0 + GUIDE_SPAN ? `<i class="g-mark" style="left:${((now - t0) / GUIDE_SPAN * 100).toFixed(2)}%"></i>` : ""}</div></div>
    <div class="g-rows" id="gRows">${guideRows(now)}</div>`;
  let target = had ? guideFind(had.id, had.t) : null;
  if (!target && TV && (!a || a === document.body)) target = $("#gRows .g-prog.on");     // (the remote starts in the guide)
  if (target) { target.focus({ preventScroll: true }); target.scrollIntoView({ block: "nearest" }); }
  showNow(target || $("#gRows .g-prog.on"));
  clearInterval(guideTimer); guideTimer = setInterval(guideTick, 20000);
}
function showNow(b) {
  const panel = $("#gNow");
  if (!panel || !guideData || !b) return;
  const c = guideData.channels.find(x => x.id === b.dataset.gch);
  if (!c) return;
  const now = Date.now() / 1000, progs = c.programs || [], p = progs[+b.dataset.gi] || null;
  if (guideShown && guideShown.c === c && guideShown.p === p) return;
  guideShown = { c, p };
  if (guideData.kind === "antenna") return showAntenna(panel, c, p);
  const on = p && p.start <= now && now < p.end, after = p ? progs[progs.indexOf(p) + 1] : null;
  panel.style.setProperty("--ch", c.color || "");
  panel.innerHTML = `<div class="g-pic" id="gPic"><span class="g-num">${c.number}</span></div>
    <div class="g-info"><div class="g-chline"><b>${c.number}</b><span>${esc(c.name)}</span>${p && p.aired ? `<i class="g-aired">Aired ${esc(p.aired)}</i>`
        : c.aired ? `<i class="g-aired">As it aired</i>` : ""}</div>
      <h2>${p ? esc(p.title) + (p.year && !p.aired ? ` <small>${p.year}</small>` : "") : "Getting this channel ready…"}</h2>
      ${!p ? `<p class="g-when">Sofa is fetching its programmes: a minute or two.</p>` : on
        ? `<div class="g-bar"><i style="width:${((now - p.start) / (p.end - p.start) * 100).toFixed(1)}%"></i></div><p class="g-when">${mins(p.end - now)} left, until ${hhmm(p.end)}</p>`
        : `<p class="g-when">${hhmm(p.start)} to ${hhmm(p.end)} (${mins(p.end - p.start)}). OK tunes in now.</p>`}
      ${on && after ? `<p class="g-next">Next, at ${hhmm(after.start)}: ${esc(after.title)}</p>` : ""}
      <p class="g-about">${esc(c.about || "")}</p>
      ${TV ? `<p class="g-keys"><b>OK</b> watch <b>◀ ▶</b> what's on later <b>0–9</b> a channel's number</p>`
        : c.tapes ? `<p class="g-credit">${plural(c.tapes, c.aired ? "tape" : "programme")}, ${plural(c.hours, "hour")} on rotation</p>` : ""}</div>`;
  clearTimeout(guidePicTimer); stopPeek();
  if (!p) return;
  guidePicTimer = setTimeout(() => {                    // (not for every channel the remote passes on its way)
    const pic = $("#gPic");
    if (!pic) return;
    const img = new Image();
    img.alt = ""; img.decoding = "async"; img.referrerPolicy = "no-referrer";
    img.onload = () => { if (pic.isConnected && !pic.querySelector("video")) { pic.prepend(img); requestAnimationFrame(() => img.classList.add("in")); } };
    img.src = "https://archive.org/services/img/" + encodeURIComponent(p.id);
    if (!TV && on) guidePeekTimer = setTimeout(() => peek(c, pic), 900);
  }, TV ? 300 : 120);
}
async function peek(c, pic) {
  let at;
  try { at = await api("/api/live/archive/" + c.id + "/now"); } catch (e) { return; }
  if (!pic.isConnected || !guideShown || guideShown.c !== c) return;
  stopPeek();
  const asked = Date.now(), v = document.createElement("video");
  v.muted = true; v.playsInline = true; v.preload = "auto";
  v.addEventListener("playing", () => v.classList.add("in"), { once: true });       // (the still stays until it moves)
  v.addEventListener("loadedmetadata", () => { try { v.currentTime = at.offset + (Date.now() - asked) / 1000; } catch (e) {} }, { once: true });
  v.addEventListener("error", stopPeek, { once: true });
  v.src = at.film.url;
  pic.prepend(v);
  v.play().catch(() => {});
  guidePeek = v;
}
function stopPeek() {                                   // (a preview lets go of its video and its connection)
  clearTimeout(guidePeekTimer);
  if (!guidePeek) return;
  guidePeek.pause(); guidePeek.removeAttribute("src"); guidePeek.load(); guidePeek.remove(); guidePeek = null;
}
function guideTick() {
  const box = $("#guide");
  if (!box) { clearInterval(guideTimer); stopPeek(); return; }
  if (Player.isOpen() || document.hidden) return;
  const now = Date.now() / 1000;
  const waiting = guideWaiting();
  if (Date.now() - guideAt > (waiting ? 60000 : 10 * 60000)) return loadGuide();
  if (guideStart(now) !== guideT0 || [...box.querySelectorAll("#gRows .g-prog.on")].some(b => { const p = guideProg(b); return p && p.end <= now; })) {
    guideShown = null; return drawGuide();
  }
  box.querySelectorAll("#gRows .g-prog.on").forEach(b => { const p = guideProg(b); if (p) b.style.setProperty("--p", ((now - p.start) / (p.end - p.start) * 100).toFixed(1) + "%"); });
  const mark = $(".g-mark", box);
  if (mark) mark.style.left = ((now - guideT0) / GUIDE_SPAN * 100).toFixed(2) + "%";
  const s = guideShown, bar = $("#gNow .g-bar i"), when = $("#gNow .g-when");
  if (s && s.p && bar && s.p.start <= now && now < s.p.end) {
    bar.style.width = ((now - s.p.start) / (s.p.end - s.p.start) * 100).toFixed(1) + "%";
    when.textContent = mins(s.p.end - now) + " left, until " + hhmm(s.p.end);
  }
}
function tuneArchive(id) {
  const list = (liveData ? liveData.channels : []).filter(c => c.archive), ch = list.find(c => c.id === id);
  if (!ch) return;
  stopPeek();
  Player.openLive(ch, list);
}
function flip() {
  const a = document.activeElement, cur = a && a.dataset ? a.dataset.gch : null;
  const pool = guideChannels().filter(c => c.id !== cur && (c.programs || []).length);
  if (!pool.length) return;
  const c = pool[Math.floor(Math.random() * pool.length)], b = guideFind(c.id, Date.now() / 1000);
  if (b) { b.focus({ preventScroll: true }); b.scrollIntoView({ block: "nearest" }); }
  tuneArchive(c.id);
}
/* ---------- Antenna: the household's own tuners (sofa/tuners.py) on the clock, from the guide it was given (XMLTV,
   sofa/guide.py), in the archive guide's own shape and as light. OK on a programme that's on watches it; OK on a later
   one records it (sofa/dvr.py): that one, or the series. ◀ ▶ past a row's ends go two hours back and on, a week
   ahead at most. Recordings: what's recording, what clashes, what's coming, the series, what's recorded. Recording
   is the household's: never a Visitor's, a Kids profile's or a guest's, and only from home. ---------------------- */
let dvrData = null, dvrAt = 0, dvrLoading = null;
const dvrSees = () => !!(session && session.user && !session.user.guest && !session.user.kids && !visitorMode());
const dvrMay = () => dvrSees() && !(liveData && liveData.away);
const DVR_ON = new Set(["scheduled", "conflict", "recording"]);
const dvrBusy = () => !!(dvrData && dvrData.recordings.some(r => r.state === "recording"));
function loadDvr() {
  if (!dvrSees()) return Promise.resolve(null);
  if (dvrLoading) return dvrLoading;
  return dvrLoading = api("/api/dvr").then(d => { dvrData = d; dvrAt = Date.now(); return d; })
    .catch(e => { dvrData = dvrData || { recordings: [], rules: [], pad: {}, error: e.message }; return dvrData; })
    .finally(() => { dvrLoading = null; });
}
// a programme's recording (one asked for on that channel that covers it), and the series it's in
const recOf = (cid, p) => dvrData && dvrData.recordings.find(r => r.channel === cid && DVR_ON.has(r.state) && r.start < p.end && r.stop > p.start);
const ruleOf = (cid, title) => dvrData && title && dvrData.rules.find(r => r.title.toLowerCase() === title.toLowerCase() && (!r.channel || r.channel === cid));
function recMark(cid, p) {
  const r = recOf(cid, p);
  return r ? (r.state === "recording" ? " rec now" : r.state === "conflict" ? " rec clash" : " rec") : ruleOf(cid, p.title) ? " series" : "";
}
const tunerNumber = c => String(c.guide_number || "").split(/[.-]/).map(x => x.padStart(5, "0")).join(".");
const byTunerNumber = (a, b) => tunerNumber(a).localeCompare(tunerNumber(b));   // (2.1, 5.1, 11.3: as the tuner numbers them)
const dayWord = t => {                                 // "" today, "Tomorrow", then "Sat 21"
  const d = new Date(t * 1000), today = new Date(), days = Math.round((new Date(d).setHours(0, 0, 0, 0) - new Date(today).setHours(0, 0, 0, 0)) / 864e5);
  return days === 0 ? "" : days === 1 ? "Tomorrow" : days === -1 ? "Yesterday" : d.toLocaleDateString([], { weekday: "short", day: "numeric" });
};
const whenText = (a, b) => (dayWord(a) ? dayWord(a) + " " : "") + hhmm(a) + " to " + hhmm(b);
const epText = p => [p.episode ? (p.season ? "S" + p.season + " " : "") + "E" + p.episode : "", p.sub || ""].filter(Boolean).join(" · ");
async function loadAntenna() {
  const chans = liveData ? liveData.channels.filter(c => c.tuner).sort(byTunerNumber) : [], ids = chans.map(c => c.id), got = {};
  const from = guideStart(Date.now() / 1000), asks = [];
  for (let i = 0; i < ids.length; i += 60) {
    asks.push(api("/api/live/tuner-guide?channel=" + ids.slice(i, i + 60).join(",") + "&from=" + from).then(r => Object.assign(got, r.guide)));
  }
  let error = "";
  try { await Promise.all(asks.concat([loadDvr()])); } catch (e) { error = e.message; }
  guideData = { kind: "antenna", error, channels: chans.map(c => ({ id: c.id, name: c.name, number: c.guide_number || c.number || "",
    color: dialColour(c.group), programs: (got[c.id] || []).map(p => ({ start: p.start, end: p.stop, title: p.title, sub: p.sub, about: p.about,
      season: p.season, episode: p.episode, year: p.year, movie: !!p.movie, fresh: !!p.fresh })) })) };
  guideAt = Date.now(); guideShown = null;
  drawGuide();
}
function shiftGuide(step) {
  const was = guideOffset;
  guideOffset = Math.max(0, Math.min(7 * 86400, guideOffset + step * GUIDE_SPAN));
  if (guideOffset !== was) loadAntenna();
}
function showAntenna(panel, c, p) {
  const now = Date.now() / 1000, progs = c.programs || [], on = !p || (p.start <= now && now < p.end);
  const after = p ? progs[progs.indexOf(p) + 1] : null, r = p ? recOf(c.id, p) : recOf(c.id, { start: now, end: now + 1 });
  const rule = p && ruleOf(c.id, p.title);
  const tags = p ? [p.fresh ? "New" : "", p.movie ? "Film" : ""].filter(Boolean) : [];
  const recTag = r ? (r.state === "recording" ? `<i class="g-aired g-rec on"><i class="rec-dot on"></i>Recording</i>`
    : r.state === "conflict" ? `<i class="g-aired g-rec clash">Clash</i>` : `<i class="g-aired g-rec"><i class="rec-dot"></i>Set to record</i>`)
    : rule ? `<i class="g-aired g-rec">Series</i>` : "";
  panel.style.setProperty("--ch", c.color || "");
  panel.innerHTML = `<div class="g-pic d-pic"><span class="d-mark">${esc(dialMark(c.name))}</span><span class="g-num">${esc(c.number)}</span></div>
    <div class="g-info"><div class="g-chline"><b>${esc(c.number)}</b><span>${esc(c.name)}</span>${tags.map(x => `<i class="g-aired">${x}</i>`).join("")}${recTag}</div>
      <h2>${p ? esc(p.title) + (p.movie && p.year ? ` <small>${p.year}</small>` : "") : esc(c.name)}</h2>
      ${p && epText(p) ? `<p class="g-sub">${esc(epText(p))}</p>` : ""}
      ${!p ? `<p class="g-when">On air now.${progs.length ? "" : " The guide has nothing for this channel" + (session.user.admin ? ": add a guide under Server, Live TV." : ".")}</p>`
        : on ? `<div class="g-bar"><i style="width:${((now - p.start) / (p.end - p.start) * 100).toFixed(1)}%"></i></div><p class="g-when">${mins(p.end - now)} left, until ${hhmm(p.end)}</p>`
        : `<p class="g-when">${esc(whenText(p.start, p.end))} (${mins(p.end - p.start)})</p>`}
      ${on && after ? `<p class="g-next">Next, at ${hhmm(after.start)}: ${esc(after.title)}</p>` : ""}
      ${p && p.about ? `<p class="g-about">${esc(p.about)}</p>` : ""}
      ${TV ? `<p class="g-keys"><b>OK</b> ${on ? "watch" : dvrMay() ? "record" : "details"}${on && dvrMay() ? ` <b>REC</b> record` : ""} <b>◀ ▶</b> earlier, later <b>0–9</b> a channel's number</p>`
        : `<div class="g-acts">${on ? `<button class="btn primary small" data-gwatch="${esc(c.id)}">${icon("i-play")}Watch</button>` : ""}${p && dvrMay()
          ? `<button class="btn small" data-grec="${esc(c.id)}" data-gi="${progs.indexOf(p)}"><i class="rec-dot${r && r.state === "recording" ? " on" : ""}"></i>${r || rule ? "Recording" : on ? "Record the rest" : "Record"}…</button>` : ""}</div>`}</div>`;
}
function antennaPick(b) {                              // OK or a click: on now, watch; later, record
  const c = guideData.channels.find(x => x.id === b.dataset.gch), p = c && (c.programs || [])[+b.dataset.gi];
  if (!c) return;
  const now = Date.now() / 1000;
  if (!p || (p.start <= now && now < p.end) || !dvrMay()) {
    if (p && p.start > now) return toast(p.title + " is on " + whenText(p.start, p.end) + ".");
    return watchTuner(c.id);
  }
  recordDialog(c, p);
}
function watchTuner(id) {             // (up and down then go through them in the tuners' own order: 2.1, 5.1, 11.3)
  const list = (liveData ? liveData.channels : []).filter(c => c.tuner).sort(byTunerNumber), ch = list.find(c => c.id === id);
  if (ch) Player.openLive(ch, list);
}
function recordDialog(c, p) {
  const now = Date.now() / 1000, on = p.start <= now && now < p.end, r = recOf(c.id, p), rule = ruleOf(c.id, p.title);
  const state = !r ? "" : r.state === "recording" ? "Recording now. What's recorded is filed when it ends."
    : r.state === "conflict" ? r.why || "Every tuner is taken then." : "Set to record. It goes to the Inbox and is filed by itself.";
  openDialog(`<div class="rec-dialog"><p class="rec-kicker"><b>${esc(c.number)}</b>${esc(c.name)}<span>${esc(whenText(p.start, p.end))}</span></p>
    <h2>${esc(p.title)}${p.movie && p.year ? ` <small>${p.year}</small>` : ""}</h2>
    ${epText(p) ? `<p class="rec-sub">${esc(epText(p))}${p.fresh ? ` <i class="g-aired">New</i>` : ""}</p>` : ""}
    ${state ? `<p class="rec-state${r.state === "conflict" ? " clash" : ""}">${r.state !== "conflict" ? `<i class="rec-dot${r.state === "recording" ? " on" : ""}"></i>` : ""}${esc(state)}</p>` : ""}
    ${rule ? `<p class="rec-state">Every ${rule.new_only ? "new " : ""}showing of ${esc(rule.title)} is recorded${rule.channel ? "" : ", on any channel"}${rule.keep ? `, the last ${rule.keep} kept` : ""}.</p>` : ""}
    <div class="actions rec-actions">
      ${r ? `<button class="btn" data-rec-cancel="${r.id}">${r.state === "recording" ? "Stop recording" : "Don't record it"}</button>`
        : `<button class="btn primary" data-rec-one="${esc(c.id)}" data-start="${p.start}"><i class="rec-dot"></i>${on ? "Record the rest of it" : "Record it"}</button>`}
      ${rule ? `<button class="btn" data-rec-stop-series="${rule.id}">Stop recording the series</button>`
        : p.movie ? "" : `<button class="btn${r ? " primary" : ""}" data-rec-series="${esc(c.id)}" data-title="${esc(p.title)}">Record the series</button>`}
      ${on ? `<button class="btn" data-gwatch="${esc(c.id)}">Watch it</button>` : ""}
      ${TV ? "" : `<button class="btn ghost" data-dismiss="1">Close</button>`}</div>
    ${rule || p.movie ? "" : TV ? `<div class="rec-opts tv-opts"><button class="btn small" id="recNew" role="switch" aria-checked="${!!p.fresh}" data-rec-toggle="new">The series: ${p.fresh ? "new episodes only" : "every showing"}</button>
      <button class="btn small" id="recKeep" data-value="0" data-rec-toggle="keep">Keep ${KEEPS[0][1]}</button></div>`
      : `<div class="rec-opts"><label class="check"><input type="checkbox" id="recNew"${p.fresh ? " checked" : ""}> The series: new episodes only</label>
      <label class="rec-keep"><span>Keep</span><select id="recKeep" class="mini-select">${KEEPS.map(o => `<option value="${o[0]}">${o[1]}</option>`).join("")}</select></label></div>`}
    ${TV ? `<div class="actions rec-actions"><button class="btn ghost" data-dismiss="1">Close</button></div>` : ""}
  </div>`);
}
const KEEPS = [[0, "every one"], [2, "the last 2"], [5, "the last 5"], [10, "the last 10"]];
// (on a TV: OK changes them, as a remote can)
const recNewOn = el => !!el && (el.type === "checkbox" ? el.checked : el.getAttribute("aria-checked") === "true");
const recKeepOf = el => !el ? 0 : +(el.tagName === "SELECT" ? el.value : el.dataset.value) || 0;
function recToggle(b) {
  if (b.dataset.recToggle === "new") {
    const on = !recNewOn(b);
    b.setAttribute("aria-checked", on);
    b.textContent = "The series: " + (on ? "new episodes only" : "every showing");
  } else {
    const i = (KEEPS.findIndex(k => k[0] === recKeepOf(b)) + 1) % KEEPS.length;
    b.dataset.value = KEEPS[i][0];
    b.textContent = "Keep " + KEEPS[i][1];
  }
}
async function dvrDo(body, said) {
  try { const r = await api("/api/dvr", body); if (said) toast(said(r)); }
  catch (e) { closeDialog(); return alertBox(e.message); }
  closeDialog();
  await loadDvr();
  if (!onLive()) return;
  if (liveEra === "antenna" && $("#guide")) { guideShown = null; drawGuide(); } else rerender();
}
document.addEventListener("click", e => {
  const t = e.target.closest && e.target.closest("[data-gwatch], [data-grec], [data-rec-one], [data-rec-series], [data-rec-cancel], [data-rec-stop-series], [data-rec-toggle], [data-rec-play], [data-rec-more], [data-rec-rule]");
  if (!t) return;
  e.preventDefault();
  if (t.dataset.recToggle) return recToggle(t);
  if (t.dataset.recRule) {
    const u = dvrData && dvrData.rules.find(x => x.id === +t.dataset.recRule);
    return u && openDialog(`<div class="rec-dialog"><p class="rec-kicker">Series</p><h2>${esc(u.title)}</h2>
      <p class="rec-state">Every ${u.new_only ? "new " : ""}showing is recorded${u.channel ? "" : ", on any channel"}${u.keep ? `, the last ${u.keep} kept` : ""}.</p>
      <div class="actions rec-actions"><button class="btn primary" data-rec-stop-series="${u.id}">Stop recording the series</button>
      <button class="btn ghost" data-dismiss="1">Close</button></div></div>`);
  }
  if (t.dataset.recPlay) return recPlay(t.dataset.recPlay);
  if (t.dataset.recMore) { const r = dvrData && dvrData.recordings.find(x => x.id === +t.dataset.recMore); return r && recMore(r); }
  if (t.dataset.gwatch) { closeDialog(); return watchTuner(t.dataset.gwatch); }
  if (t.dataset.grec) {
    const c = guideData && guideData.channels.find(x => x.id === t.dataset.grec), p = c && c.programs[+t.dataset.gi];
    return p && recordDialog(c, p);
  }
  if (t.dataset.recOne) return dvrDo({ programme: { channel: t.dataset.recOne, start: +t.dataset.start } },
    r => (r.recording.state === "conflict" ? "It clashes: " + r.recording.why : "Set to record: " + r.recording.title + ", " + whenText(r.recording.start, r.recording.stop) + "."));
  if (t.dataset.recSeries) {
    const fresh = $("#recNew"), keep = $("#recKeep");
    return dvrDo({ series: { title: t.dataset.title, channel: t.dataset.recSeries, new_only: recNewOn(fresh), keep: recKeepOf(keep) } },
      r => "Recording " + (r.rule.new_only ? "new showings" : "every showing") + " of " + r.rule.title + ".");
  }
  if (t.dataset.recCancel) {
    const r = dvrData && dvrData.recordings.find(x => x.id === +t.dataset.recCancel);
    return dvrDo({ cancel: +t.dataset.recCancel }, () => r && r.state === "recording" ? "Stopped. What's recorded is filed." : "It won't be recorded.");
  }
  if (t.dataset.recStopSeries) return dvrDo({ stop_series: +t.dataset.recStopSeries }, () => "The series isn't recorded any more. What's set already stays; cancel it under Recordings.");
});
/* Live TV → Recordings */
const REC_STATE = { recording: "Recording", conflict: "Clash", scheduled: "Set", done: "Filing", filed: "In your library", failed: "Didn't record" };
// A recording in the library plays from here (in a Sofa Box's own player, from where you left off, with Skip intro when
// Sofa found one). By the remote each row is one stop: OK plays a recorded one, or offers what can be done with it.
const recItem = r => r.state === "filed" && r.item ? byId.get(r.item) || { id: r.item, pending: true } : null;
function recRow(r) {
  const now = Date.now() / 1000, live = r.state === "recording", act = DVR_ON.has(r.state) && dvrMay();
  const what = [epText(r), r.channel_name].filter(Boolean).join(" · ");
  const it = recItem(r), pr = it && prog(it.id), part = pr && !pr.done && pr.t > 30 && pr.d ? pr.t / pr.d : 0;
  const why = r.state === "conflict" || r.state === "failed" ? r.why : r.state === "done" ? r.waiting ? "Kept until the library's drive is connected again." : r.held ? `It can't be moved to the Inbox (${r.held}). It's kept, and Sofa tries again.` : r.moving ? "Being moved to the Inbox." : "In the Inbox: it's filed in a minute."
    : r.state === "filed" && pr && pr.done ? "Watched" : r.state === "filed" && part ? mins(pr.d - pr.t) + " left" : r.state === "filed" && r.size ? bytes(r.size) : "";
  return `<li class="rec-row s-${esc(r.state)}"${act || it ? "" : ` tabindex="0"`}${TV && (act || it) ? ` tabindex="0" data-rec-more="${r.id}"` : ""}><div class="rec-when"><b>${hhmm(r.start)}</b><span>${esc(dayWord(r.start) || "Today")}</span></div>
    <div class="rec-what"><b>${esc(r.title)}</b>${what ? `<span>${esc(what)}</span>` : ""}${why ? `<span class="rec-why">${esc(why)}</span>` : ""}
      ${live || part ? `<div class="g-bar"><i style="width:${(live ? Math.max(2, Math.min(100, (now - r.start) / Math.max(1, r.stop - r.start) * 100)) : part * 100).toFixed(1)}%"></i></div>` : ""}</div>
    <span class="rec-tag">${live ? `<i class="rec-dot on"></i>` : ""}${REC_STATE[r.state] || esc(r.state)}</span>
    ${act ? `<button class="btn small"${TV ? ` tabindex="-1"` : ""} data-rec-cancel="${r.id}">${live ? "Stop" : "Don't record"}</button>`
      : it ? `<button class="btn small primary"${TV ? ` tabindex="-1"` : ""} data-rec-play="${esc(it.id)}">${icon("i-play")}${part ? "Resume" : "Play"}</button>` : ""}</li>`;
}
async function recPlay(id) {
  let it = byId.get(id);
  if (!it) {                                            // (filed since the library was last read here)
    try { await reloadLibrary(); } catch (e) {}
    it = byId.get(id);
  }
  if (!it) return toast("It's being filed. Try again in a moment.");
  Player.open(it);
}
// OK on a row, by the remote: a recorded one plays; the rest say what can be done with them
function recMore(r) {
  const it = recItem(r);
  if (it) return recPlay(it.id);
  if (!DVR_ON.has(r.state) || !dvrMay()) return;
  const live = r.state === "recording", chan = liveData && liveData.channels.find(c => c.id === r.channel);
  const rule = r.rule && dvrData.rules.find(u => u.id === r.rule);
  openDialog(`<div class="rec-dialog"><p class="rec-kicker">${chan && chan.guide_number ? `<b>${esc(chan.guide_number)}</b>` : ""}${esc(r.channel_name || "")}<span>${esc(whenText(r.start, r.stop))}</span></p>
    <h2>${esc(r.title)}</h2>${epText(r) ? `<p class="rec-sub">${esc(epText(r))}</p>` : ""}
    <p class="rec-state${r.state === "conflict" ? " clash" : ""}">${r.state !== "conflict" ? `<i class="rec-dot${live ? " on" : ""}"></i>` : ""}${esc(
      live ? "Recording now. What's recorded is filed when it ends." : r.state === "conflict" ? r.why || "Every tuner is taken then." : "Set to record. It goes to the Inbox and is filed by itself.")}</p>
    <div class="actions rec-actions"><button class="btn primary" data-rec-cancel="${r.id}">${live ? "Stop recording" : "Don't record it"}</button>
      ${live && chan ? `<button class="btn" data-gwatch="${esc(chan.id)}">Watch the channel</button>` : ""}
      ${rule ? `<button class="btn" data-rec-stop-series="${rule.id}">Stop recording the series</button>` : ""}
      <button class="btn ghost" data-dismiss="1">Close</button></div></div>`);
}
function viewRecordings() {
  if (!dvrData || Date.now() - dvrAt > 20000) loadDvr().then(() => { if (onLive() && liveEra === "rec" && !Player.isOpen() && !document.querySelector(".dialog-scrim")) rerender(); });
  if (!dvrData) return `<p class="count">Loading recordings…</p>`;
  if (dvrData.error) return `<p class="count">The recordings didn't load: ${esc(dvrData.error)}</p>`;
  const rs = dvrData.recordings, pad = dvrData.pad || {};
  const groups = [["Recording now", rs.filter(r => r.state === "recording")], ["Clashes", rs.filter(r => r.state === "conflict")],
    ["Coming up", rs.filter(r => r.state === "scheduled").sort((a, b) => a.start - b.start)],
    ["Recorded", rs.filter(r => r.state === "done" || r.state === "filed" || r.state === "failed")]].filter(g => g[1].length);
  const rules = dvrData.rules.map(u => `<li class="rec-row s-series"${TV && dvrMay() ? ` tabindex="0" data-rec-rule="${u.id}"` : ""}><div class="rec-when"><b>All</b><span>${u.new_only ? "New only" : "Every one"}</span></div>
    <div class="rec-what"><b>${esc(u.title)}</b><span>${esc([u.channel ? ((liveData.channels.find(c => c.id === u.channel) || {}).name || "One channel") : "Any channel",
      u.keep ? "keeps the last " + u.keep : "keeps every one"].join(" · "))}</span></div><span class="rec-tag">Series</span>
    ${dvrMay() ? `<button class="btn small"${TV ? ` tabindex="-1"` : ""} data-rec-stop-series="${u.id}">Stop the series</button>` : ""}</li>`).join("");
  const none = !groups.length && !rules;
  return `<div class="recs">
    ${none ? `<div class="rec-empty"><i class="rec-dot"></i><div><b>Nothing recorded yet.</b><p>${liveData.channels.some(c => c.tuner)
      ? "Pick a later programme in Antenna's guide, or press REC while you watch a channel at home." : "Press REC while you watch a channel at home."}
      Recordings go to the Inbox and are filed with the rest of your library: shows under Shows, films under Movies.</p></div></div>` : ""}
    ${groups.map(g => `<section class="rec-group"><h2>${g[0]}<span>${g[1].length}</span></h2><ul class="rec-list">${g[1].map(recRow).join("")}</ul></section>`).join("")}
    ${rules ? `<section class="rec-group"><h2>Series<span>${dvrData.rules.length}</span></h2><ul class="rec-list">${rules}</ul></section>` : ""}
    ${none ? "" : `<p class="count rec-pad">Each recording starts ${plural(Math.round((pad.before || 0) / 60), "minute")} early and runs ${plural(Math.round((pad.after || 0) / 60), "minute")} over; the extra minutes give way, so they never make two clash. Recordings are the household's: never a visitor's.</p>`}</div>`;
}
function dial(d) {                                      // a channel's number, typed: straight to it
  dialBuf = (dialBuf + d).slice(-3);
  let box = $("#gDial");
  if (!box) { box = document.createElement("div"); box.id = "gDial"; box.className = "g-dial"; box.setAttribute("aria-live", "polite"); document.body.appendChild(box); }
  box.textContent = dialBuf; box.hidden = false;
  if (!guideData && !liveData) loadGuide();
  clearTimeout(dialTimer);
  dialTimer = setTimeout(() => {
    const n = +dialBuf, ant = liveEra === "antenna" && liveData && liveData.channels.filter(x => x.tuner)
      .find(x => String(x.guide_number) === String(n) || String(x.guide_number).split(/[.-]/)[0] === String(n));
    const c = ant || (liveData && liveData.channels.find(x => x.number === n)) || (guideData && guideData.kind !== "antenna" && guideData.channels.find(x => x.number === n));
    dialBuf = ""; box.hidden = true;
    if (!c) return toast("There's no channel " + n + ".");
    const b = guideFind(c.id, Date.now() / 1000) || $(`#dRows [data-live="${CSS.escape(c.id)}"]`);
    if (b) { b.focus({ preventScroll: true }); b.scrollIntoView({ block: "nearest" }); }
    if (c.archive || !liveData) return tuneArchive(c.id);
    const list = liveList();
    Player.openLive(c, list.includes(c) ? list : liveData.channels.filter(x => !x.archive));
  }, 1100);
}
document.addEventListener("keydown", e => {
  if (Player.isOpen() || e.metaKey || e.ctrlKey || e.altKey) return;
  const a = document.activeElement;
  if (/^[0-9]$/.test(e.key) && onLive() && !(a && (a.tagName === "INPUT" || a.tagName === "TEXTAREA"))) {
    e.preventDefault(); dial(e.key); return;
  }
  // a remote's REC (or R) on a programme in Antenna: what to record of it (what's on too: the rest of it)
  if ((e.key === "MediaRecord" || e.key === "r" || e.key === "R") && a && a.matches && a.matches("#gRows .g-prog") && guideData &&
      guideData.kind === "antenna" && dvrMay() && !document.querySelector(".dialog-scrim")) {
    const c = guideData.channels.find(x => x.id === a.dataset.gch), p = c && (c.programs || [])[+a.dataset.gi];
    e.preventDefault();
    if (p) return recordDialog(c, p);
    if (c) return dvrDo({ now: c.id }, r => r.recording.state === "conflict" ? "It can't record now: " + r.recording.why
      : "Recording " + r.recording.title + " until " + hhmm(r.recording.stop) + ".");
  }
  // The dial's categories: right goes to the channel in view (not to whichever row is level with the category)
  // (the guide look: the categories are across the top, and down goes back to the channel in view)
  if (a && a.closest && a.closest("#dial.lv-a .lv-cats") && e.key === "ArrowDown") {
    const row = $("#dRows .g-row.in-view [data-live]") || $("#dRows [data-live]");
    if (row) { e.preventDefault(); e.stopPropagation(); document.body.classList.add("tv-nav"); row.focus({ preventScroll: true }); row.scrollIntoView({ block: "nearest" }); }
    return;
  }
  if (a && a.closest && a.closest("#dial:not(.lv-a) .lv-cats") && e.key === "ArrowRight" && innerWidth > 900) {
    const row = $("#dRows .g-row.in-view [data-live]") || $("#dRows [data-live]");
    if (row) { e.preventDefault(); e.stopPropagation(); document.body.classList.add("tv-nav"); row.focus({ preventScroll: true }); row.scrollIntoView({ block: "nearest" }); }
    return;
  }
  if (!a || !a.classList || !(a.classList.contains("g-prog") || (a.classList.contains("star") && a.closest("#dRows")))) return;
  const row = a.closest(".g-row"), progs = [...row.querySelectorAll(".g-prog, .star")], i = progs.indexOf(a);
  let to = null;
  if (e.key === "ArrowLeft") to = progs[i - 1];
  else if (e.key === "ArrowRight") to = progs[i + 1];
  else if (e.key === "ArrowUp" || e.key === "ArrowDown") {
    let other = e.key === "ArrowUp" ? row.previousElementSibling : row.nextElementSibling;
    if (other && other.id === "chanMore") other = liveMoreNow() ? row.nextElementSibling : null;   // (the dial's next rows)
    if (other && other.id === "chanMore") other = null;
    if (other) {
      const p = guideProg(a), t = Math.max(Date.now() / 1000, p ? p.start : 0);
      const there = [...other.querySelectorAll(".g-prog")];
      to = there.find(b => { const q = guideProg(b); return q && q.start <= t && t < q.end; }) || there[0];
    }
  } else return;
  if (!to && guideData && guideData.kind === "antenna" && a.closest("#gRows") && (e.key === "ArrowRight" || guideOffset)) {
    e.preventDefault(); e.stopPropagation(); shiftGuide(e.key === "ArrowRight" ? 1 : -1); return;     // Antenna: two hours on (or back)
  }
  if (!to && e.key === "ArrowRight") { e.preventDefault(); e.stopPropagation(); return; }   // the row's end: stay (not up to the eras)
  if (!to && e.key === "ArrowLeft" && innerWidth > 900) to = $('#dial .lv-cats [aria-pressed="true"]');   // (the dial: to its category)
  if (!to) return;                                      // (at an edge: the remote's usual move, to the chips or the rail)
  e.preventDefault(); e.stopPropagation();
  document.body.classList.add("tv-nav");
  to.focus({ preventScroll: true });
  to.scrollIntoView({ block: "nearest", inline: "nearest", behavior: TV ? "auto" : "smooth" });
}, true);
document.addEventListener("focusin", e => {
  const b = e.target.closest && e.target.closest("#gRows .g-prog");
  if (b) return showNow(b);
  const d = e.target.closest && e.target.closest("#dRows [data-live], #dRows .star");
  if (d) showDial(d);
});
document.addEventListener("pointerover", e => {
  if (TV) return;
  const b = e.target.closest && e.target.closest("#gRows .g-prog");
  if (b && b !== guideHover) { guideHover = b; showNow(b); }
  const d = e.target.closest && e.target.closest("#dRows .g-row");
  if (d && d !== dialHover) { dialHover = d; showDial(d.querySelector("[data-live]")); }
});
document.addEventListener("click", e => {
  const t = e.target.closest && e.target.closest("#guide [data-gch], #guide [data-gflip], #dial [data-dflip]");
  if (!t && e.target.closest && e.target.closest("#guide [data-gshift]")) { shiftGuide(+e.target.closest("[data-gshift]").dataset.gshift); return; }
  if (!t) return;
  e.preventDefault();
  if (t.dataset.dflip !== undefined) dialFlip(); else if (t.dataset.gflip !== undefined) flip();
  else if (guideData && guideData.kind === "antenna") antennaPick(t); else tuneArchive(t.dataset.gch);
});
document.addEventListener("input", e => {
  if (e.target.id === "pageFilter") {
    pageFilter = e.target.value; const pos = e.target.selectionStart; rerender();
    const box = $("#pageFilter"); if (box) { box.focus(); box.setSelectionRange(pos, pos); }
    return;
  }
  if (e.target.id === "pageSearch") {
    clearTimeout(pageSearchTimer);
    pageSearchTimer = setTimeout(() => {
      const q = e.target.value, box = $("#searchResults"); if (!box) return;
      history.replaceState(null, "", "#/search/" + encodeURIComponent(q));
      gridRest.clear(); box.innerHTML = searchResults(q); watchGrids();
    }, 350);
    return;
  }
  if (e.target.id === "adultSearch") {
    adultQuery = e.target.value; const pos = e.target.selectionStart; rerender();
    const box = $("#adultSearch"); if (box) { box.focus(); box.setSelectionRange(pos, pos); }
    return;
  }
  if (e.target.id !== "liveSearch") return;
  liveQuery = e.target.value;
  const pos = e.target.selectionStart;
  rerender();
  const box = $("#liveSearch"); if (box) { box.focus(); box.setSelectionRange(pos, pos); }
});

/* ---------- sign in and first-run setup ---------- */
function authView(kind) {
  $("#nav").hidden = $("#searchBox").hidden = $("#searchBtn").hidden = $("#who").hidden = $("#castBtn").hidden = true;
  setGlow("");
  if (kind === "signup") return signupView();
  const setup = kind === "setup";
  view.innerHTML = `<section class="auth"><form class="auth-card" id="authForm" autocomplete="on">
    <h1>${setup ? "Welcome to Sofa" : "Sign in"}</h1>
    <p>${setup ? "Create the admin account. You'll use it to sign in and to add everyone else in the house."
               : "Sign in to " + esc(session.name) + "."}</p>
    <label class="field"><span>Name</span><input name="name" autocomplete="username" required maxlength="40"></label>
    <label class="field"><span>Password</span><input name="password" type="password" autocomplete="${setup ? "new-password" : "current-password"}" required minlength="${setup ? 8 : 1}"></label>
    ${setup ? `<label class="field"><span>Password again</span><input name="again" type="password" autocomplete="new-password" required></label>` : ""}
    <div class="form-error" role="alert"></div>
    <button class="btn primary" type="submit">${setup ? "Create account" : "Sign in"}</button>
    ${!setup && session.guest_available ? `<button class="btn ghost" type="button" id="asGuest">Watch as a guest</button>` : ""}
    ${setup ? "" : `<button class="btn ghost" type="button" id="withPhone">Sign in with your phone</button>`}
    ${!setup && session.signup ? `<p class="auth-alt">New here? <button class="link" type="button" id="toSignup">Create an account</button></p>` : ""}
    <p class="credit">Project by <a href="https://edgeventure.uk" target="_blank" rel="noopener">EdgeVenture.uk</a></p>
  </form></section>`;
  const form = $("#authForm");
  const su = $("#toSignup");
  if (su) su.addEventListener("click", () => authView("signup"));
  const wp = $("#withPhone");
  if (wp) wp.addEventListener("click", () => phoneSignIn());
  if (!setup && TV && kind !== "password") {      // a TV: no typing with the remote
    // a Sofa Box at home: straight to something to watch (as Guest); signing in is offered on Home, not asked first
    // (not again for a while after someone chose to sign in, or left)
    if (window.SofaBox && session.guest_available && Date.now() - prefs.get("boxSignIn", 0) > 15 * 60000)
      return api("/api/guest", {}).then(() => boot()).catch(() => phoneSignIn());
    return phoneSignIn();
  }
  form.name.focus();
  const g = $("#asGuest");
  if (g) g.addEventListener("click", async () => { try { await api("/api/guest", {}); boot(); } catch (ex) { $(".form-error", form).textContent = ex.message; } });
  form.addEventListener("submit", async e => {
    e.preventDefault();
    const err = $(".form-error", form);
    if (setup && form.password.value !== form.again.value) { err.textContent = "The passwords don't match."; return; }
    err.textContent = "";
    try {
      await api(setup ? "/api/setup" : "/api/login", { name: form.name.value, password: form.password.value });
      boot();
    } catch (ex) { err.textContent = ex.message; }
  });
}

/* ---------- asking for an account ----------
   When whoever runs Sofa allows it (Server → People), the sign-in page offers "Create an account": a name,
   a password and a word about who you are. The account waits until an admin lets it in. */
function signupView() {
  const long = session.remote === "public" ? 12 : 8;
  view.innerHTML = `<section class="auth"><form class="auth-card" id="signupForm" autocomplete="on">
    <h1>Create an account</h1>
    <p>For ${esc(session.name)}. Whoever runs it lets you in, then you sign in with this name and password.</p>
    <label class="field"><span>Your name</span><input name="name" autocomplete="username" required maxlength="40"></label>
    <label class="field"><span>Password</span><input name="password" type="password" autocomplete="new-password" required minlength="${long}">
      <small class="hint">At least ${long} characters.</small></label>
    <label class="field"><span>Password again</span><input name="again" type="password" autocomplete="new-password" required></label>
    <label class="field"><span>Who are you? <small>(so they know it's you)</small></span><input name="note" maxlength="200" placeholder="Sam, Leo's cousin"></label>
    <div class="form-error" role="alert"></div>
    <button class="btn primary" type="submit">Ask for an account</button>
    <button class="btn ghost" type="button" id="backToSignIn">I have an account</button>
  </form></section>`;
  const form = $("#signupForm");
  $("#backToSignIn").addEventListener("click", () => authView("login"));
  form.name.focus();
  form.addEventListener("submit", async e => {
    e.preventDefault();
    const err = $(".form-error", form);
    if (form.password.value !== form.again.value) { err.textContent = "The passwords don't match."; return; }
    err.textContent = "";
    try { await api("/api/signup", { name: form.name.value, password: form.password.value, note: form.note.value }); }
    catch (ex) { err.textContent = ex.message; return; }
    view.innerHTML = `<section class="auth"><div class="auth-card asked">
      <div class="asked-mark" aria-hidden="true">${icon("i-sofa")}</div>
      <h1>Asked</h1>
      <p>Once whoever runs ${esc(session.name)} lets you in, sign in as <b>${esc(form.name.value.trim())}</b> with your password. You could tell them it's waiting.</p>
      <button class="btn primary" type="button" id="backToSignIn">Back to sign in</button></div></section>`;
    $("#backToSignIn").addEventListener("click", () => authView("login"));
  });
}

/* ---------- sign in with your phone ----------
   The TV shows a code and a QR code; on a phone signed in to Sofa, the code (or the QR) opens a page to
   approve it and pick the profile; the TV notices within a couple of seconds and is signed in. */
let pairTimer = 0;
async function phoneSignIn() {
  clearTimeout(pairTimer);
  let r;
  try { r = await api("/api/pair/start", { name: Screens.name() }); }
  catch (e) { const err = $(".form-error"); if (err) err.textContent = e.message; return; }
  let short = location.host;                     // Sofa's address as the phone reaches it (on a Sofa box, not the box's own)
  try { short = new URL(r.url).host; } catch (e) {}
  view.innerHTML = `<section class="auth"><div class="auth-card pair-card">
    <h1>Sign in with your phone</h1>
    <p>On your phone, open Sofa (<b>${esc(short)}</b>), signed in, and scan this, or go to <b>Pair a TV</b> and type the code.</p>
    <div class="pair-row"><div class="pair-qr" id="pairQr" data-url="${esc(r.url)}"></div>
      <div class="pair-code" aria-label="Code">${esc(r.code.slice(0, 3))}<span></span>${esc(r.code.slice(3))}</div></div>
    <p class="hint">The code works for 10 minutes. Waiting for your phone…</p>
    <button class="btn ghost" type="button" id="withPassword">Use a name and password instead</button>
    ${session.guest_available ? `<button class="btn ghost" type="button" id="pairGuest">Watch as a guest</button>` : ""}</div></section>`;
  const box = $("#pairQr"), draw = () => { const q = window.qrcode(0, "M"); q.addData(box.dataset.url); q.make(); box.innerHTML = q.createSvgTag({ cellSize: 5, margin: 2, scalable: true }); };
  if (window.qrcode) draw(); else { const sc = document.createElement("script"); sc.src = "/client/vendor/qrcode.js"; sc.onload = draw; document.head.appendChild(sc); }
  $("#withPassword").addEventListener("click", () => { clearTimeout(pairTimer); authView("password"); $("#authForm").name.focus(); });
  const asGuest = $("#pairGuest");
  if (asGuest) asGuest.addEventListener("click", async () => { clearTimeout(pairTimer); try { await api("/api/guest", {}); boot(); } catch (e) { toast(e.message); } });
  $("#withPassword").focus();
  const started = Date.now();
  const check = async () => {
    if (!$(".pair-card")) return;
    try {
      const p = await api("/api/pair/poll?poll=" + encodeURIComponent(r.poll));
      if (p.state === "approved") { toast("Signed in as " + p.user.name + "."); boot(); return; }
      if (p.state === "expired" || Date.now() - started > r.expires * 1000) return phoneSignIn();
    } catch (e) {}
    pairTimer = setTimeout(check, 2000);
  };
  pairTimer = setTimeout(check, 2000);
}
/* The phone's side: approve a TV's code and pick who it's for. */
function viewPair(code) {
  setGlow("");
  if (!code) return `<section class="page pair-page"><div class="page-head"><h1>Pair a TV</h1></div>
    <p class="count">Type the code the TV shows.</p>
    <form class="pair-form" id="pairForm"><input name="code" inputmode="numeric" pattern="[0-9 ]*" maxlength="7" autocomplete="off" aria-label="Code" placeholder="123 456">
      <button class="btn primary">Next</button></form><div class="form-error" role="alert"></div></section>`;
  setTimeout(async () => {
    const box = $("#pairBody"); if (!box) return;
    try {
      const r = await api("/api/pair/" + encodeURIComponent(code));
      box.innerHTML = `<p>Sign in <b>${esc(r.device)}</b> as:</p>
        <div class="profiles">${r.profiles.map(p => `<button class="profile" data-pair-profile="${p.id}" data-pair-code="${esc(code)}">
          <span class="tile">${avatar(p)}</span><span class="pname">${esc(p.name)}</span>${p.kids ? `<span class="kids-tag">Kids</span>` : ""}${p.id === r.me ? `<span class="me">You</span>` : ""}</button>`).join("")}</div>`;
      const mine = $(`[data-pair-profile="${r.me}"]`, box); if (mine) mine.focus();
    } catch (e) { box.innerHTML = `<p class="form-error">${esc(e.message)}</p><p><a class="btn" href="#/pair">Type a code</a></p>`; }
  }, 0);
  return `<section class="page pair-page"><div class="page-head"><h1>Pair a TV</h1><span class="count">Code ${esc(code.slice(0, 3) + " " + code.slice(3))}</span></div>
    <div id="pairBody"><p class="count">Looking…</p></div></section>`;
}
document.addEventListener("submit", e => {
  if (e.target.id !== "pairForm") return;
  e.preventDefault();
  const code = e.target.code.value.replace(/\D/g, "");
  if (code.length !== 6) { $(".pair-page .form-error").textContent = "The code has 6 digits."; return; }
  location.hash = "#/pair/" + code;
});

/* ---------- server (admin) page ---------- */
let adminData = null, adminTimer = 0, adminTab = "overview", activityKind = "all", adminBusy = null, adminAgain = false, adminSlow = "", adminAsked = "", adminChanged = false, adminSent = "";
const SRV_TABS = [["overview", "Overview"], ["library", "Library"], ["storage", "Storage"], ["convert", "Converting"], ["downloads", "Downloads"], ["live", "Live TV"],
  ["people", "People"], ["sharing", "Sharing"], ["settings", "Settings"], ["internet", "Internet"], ["update", "Updates"], ["activity", "Activity"]];
/* The Server page asks for one status at a time (a second ask while one is out waits for it), gives up on
   one that takes too long and keeps showing what it had, and asks for a tab's own lists only for that tab. */
const ADMIN_EXTRA = {
  library: [["missing", "/api/admin/missing", r => r.items], ["intros", "/api/admin/intros"], ["duplicates", "/api/admin/duplicates", r => r.groups]],
  convert: [["convert", "/api/admin/convert"]], downloads: [["downloads", "/api/admin/downloads"]], storage: [["storage", "/api/admin/storage"]],
  people: [["sessions", "/api/admin/sessions", r => r.sessions]], internet: [["internet", "/api/admin/internet"]], sharing: [["sharing", "/api/admin/sharing"]],
  live: [["tuners", "/api/admin/tuners"]]
};
function loadAdmin(changed) {           // changed: after a change made here, drawn again even while typing
  if (changed) adminChanged = true;
  if (adminBusy) { adminAgain = true; return adminBusy; }
  const tab = adminAsked = adminTab;
  adminBusy = (async () => {
    try {
      const [d, live, ...extra] = await Promise.all([api("/api/admin/status", undefined, 20000), api("/api/live?for=server", undefined, 20000).catch(() => ({}))]
        .concat((ADMIN_EXTRA[tab] || []).map(x => api(x[1], undefined, 30000).then(r => x[2] ? x[2](r) : r))));
      d.live = live.playlists || (adminData && adminData.live) || [];
      d.liveHealth = live.health || (adminData && adminData.liveHealth) || null;
      d.liveReading = !!live.reading;
      (ADMIN_EXTRA[tab] || []).forEach((x, i) => { d[x[0]] = extra[i]; });
      d.tab = tab;
      adminData = d; adminSlow = d.stale ? "A part of the server's status is taking too long." : "";
    } catch (e) {
      if (adminData && !adminData.error) adminSlow = e.message;      // keep showing the last status, and say so
      else adminData = { error: e.message };
    }
  })();
  return adminBusy.then(() => {
    adminBusy = null;
    if (adminAgain) { adminAgain = false; return loadAdmin(); }
    if (location.hash.startsWith("#/server") && !Player.isOpen() && !document.querySelector(".dialog-scrim") && (adminChanged || !adminTyping())) {
      const sent = adminChanged ? adminSent : "";      // (the form just sent isn't filled in again: it was saved)
      adminChanged = false; adminSent = "";
      const active = document.activeElement, keep = active && active.id, typed = adminForms().filter(t => t[0] !== sent), field = adminField(active);
      const y = scrollY, sideways = () => [...view.querySelectorAll(".srv-tabs, .chips")], at = sideways().map(e => e.scrollLeft);
      view.innerHTML = viewServer(adminTab); scrollTo(0, y); drawGuestQr();
      sideways().forEach((e, i) => { if (at[i]) e.scrollLeft = at[i]; });      // (the tabs, Activity's kinds: where a finger left them)
      adminFormsBack(typed);
      const back = keep && $("#" + keep) ? $("#" + keep) : field && adminField.find(field);
      if (back) back.focus({ preventScroll: true });
    }
  });
}
/* The Server page is drawn again every few seconds. What someone is typing in one of its forms (a list's link, a new
   person, a key, the quiet hours, a tuner's address), a box ticked and a form's error stay as they were; and while a
   text box has the focus it isn't drawn again at all (a TV's on-screen keyboard would close). */
const formKey = f => f.id || Object.entries(f.dataset).map(([k, v]) => k + "=" + v).join("&");
const textBox = el => !!el && (el.tagName === "TEXTAREA" || (el.tagName === "INPUT" && !/^(checkbox|radio|button|submit|range|file)$/.test(el.type)));
document.addEventListener("submit", e => { if (e.target.closest && e.target.closest(".admin")) adminSent = formKey(e.target); }, true);
function adminTyping() {
  const a = document.activeElement;
  return textBox(a) && !!a.closest(".admin");
}
function adminForms() {
  const out = [];
  document.querySelectorAll(".admin form").forEach(f => {
    const key = formKey(f);
    if (!key) return;
    const vals = [...f.elements].filter(i => i.name && (i.type === "checkbox" || i.type === "radio" ? i.checked !== i.defaultChecked
      : textBox(i) && i.value !== i.defaultValue)).map(i => [i.name, i.type, i.value, i.checked]);
    const err = ((f.querySelector(".form-error") || {}).textContent || "").trim();
    if (vals.length || err) out.push([key, vals, err]);
  });
  return out;
}
function adminFormsBack(saved) {
  const forms = [...document.querySelectorAll(".admin form")];
  saved.forEach(([key, vals, err]) => {
    const f = forms.find(x => formKey(x) === key);
    if (!f) return;
    vals.forEach(([name, type, value, checked]) => [...f.elements].filter(i => i.name === name).forEach(i => {
      if (type === "radio") { if (i.value === value) i.checked = checked; }
      else if (type === "checkbox") i.checked = checked;
      else i.value = value;
    }));
    const e = f.querySelector(".form-error");
    if (e && err && !e.textContent.trim()) e.textContent = err;
  });
}
function adminField(el) {        // where the focus is, to put it back after the page is drawn again (a remote has
  if (!el || !el.closest || !el.closest(".admin")) return null;   // nothing to go on from when it's lost)
  if (el.form && formKey(el.form)) return ["form", formKey(el.form), [...el.form.elements].indexOf(el)];
  const sel = Object.entries(el.dataset).map(([k, v]) => `[data-${k.replace(/[A-Z]/g, c => "-" + c.toLowerCase())}="${CSS.escape(v)}"]`).join("");
  return sel ? ["sel", el.tagName.toLowerCase() + sel] : null;
}
adminField.find = ([how, key, n]) => {
  if (how === "sel") return document.querySelector(".admin " + key);
  const f = [...document.querySelectorAll(".admin form")].find(x => formKey(x) === key);
  return f && f.elements[n];
};
document.addEventListener("click", async e => {
  const b = e.target.closest && e.target.closest("[data-restart-server]");
  if (!b) return;
  if (!confirm("Restart Sofa now? Anyone watching stops for a few seconds.")) return;
  b.disabled = true; b.textContent = "Restarting…";
  let before = 0;
  try { before = (await api("/api/admin/restart", {})).started || 0; } catch (err) { toast(err.message); b.disabled = false; return; }
  toast("Sofa is restarting…");
  const until = Date.now() + 90000;
  (async function wait() {
    await new Promise(r => setTimeout(r, 1500));
    try {
      const h = await (await fetch("/healthz", { cache: "no-store" })).json();
      if (h.ok && Date.now() / 1000 - h.uptime > before + 1) { toast("Sofa is back."); adminData = null; return rerender(); }
    } catch (err) {}
    if (Date.now() < until) return wait();
    toast("Sofa hasn't come back yet. Check the Sofa computer.");
  })();
});
function viewServer(tab) {
  setGlow("");
  if (tab && SRV_TABS.some(t => t[0] === tab) && tab !== adminTab) adminTab = tab;
  // this tab's lists, once: when that ask fails, the timer below asks again (asked again here, it looped hundreds of
  // times a second while the server was restarting or out of reach)
  if (adminData && !adminData.error && adminData.tab !== adminTab && adminAsked !== adminTab && ADMIN_EXTRA[adminTab] && !adminBusy) loadAdmin();
  clearTimeout(adminTimer);
  const busy = adminData && adminData.convert && adminData.convert.counts && adminData.convert.counts.working;
  const upd = (adminData && adminData.update && adminData.update.running) ||
    (adminData && adminData.storage && adminData.storage.transfers.some(t => t.state === "copying" || t.state === "checking")) ||
    (adminData && adminData.downloads && (adminData.downloads.rows.some(r => r.state === "working") ||
      (adminData.downloads.installing || {}).running)) || (adminData && adminData.internet && adminData.internet.https.busy) ||
    (adminData && adminData.disc && (adminData.disc.jobs.some(j => j.state === "working") || adminData.disc.drives.some(x => x.reading)));
  const again = () => { if (!location.hash.startsWith("#/server")) return; if (document.hidden) { adminTimer = setTimeout(again, 4000); return; } loadAdmin(); };
  adminTimer = setTimeout(again, busy || upd ? 3000 : 10000);
  const tabs = `<nav class="srv-tabs" aria-label="Server sections">${SRV_TABS.map(t => `<button data-srv-tab="${t[0]}" aria-current="${t[0] === adminTab ? "page" : "false"}">${t[1]}${
    t[0] === "update" && adminData && adminData.update && adminData.update.available ? ` <i class="dot" aria-label="update available"></i>` : ""}${
    t[0] === "library" && adminData && adminData.library && adminData.library.missing ? ` <i class="num">${adminData.library.missing}</i>` : ""}${
    t[0] === "people" && adminData && adminData.users && adminData.users.some(u => u.pending) ? ` <i class="num" title="asking for an account">${adminData.users.filter(u => u.pending).length}</i>` : ""}</button>`).join("")}</nav>`;
  const head = d => `<div class="admin-head"><h1>Server</h1>${d && d.server ? `<span class="pill">Running</span>${d.server.ffmpeg ? "" : `<span class="pill warn">Can't convert video yet</span>`}` : ""}
    ${adminSlow ? `<span class="pill warn" title="${esc(adminSlow)}">Slow to answer: showing the last status</span>` : ""}
    <button class="btn ghost small restart-btn" data-restart-server="1">${icon("i-repeat")}Restart Sofa</button></div>`;
  if (!adminData) { loadAdmin(); return `<section class="admin">${head()}${tabs}<p class="admin-lede">Loading…</p></section>`; }
  if (adminData.error) return `<section class="admin">${head()}${tabs}<p class="admin-lede">${esc(adminData.error)}</p></section>`;
  const d = adminData;
  const body = { overview: srvOverview, library: srvLibrary, storage: srvStorage, convert: srvConvert, downloads: srvDownloads, live: srvLive, people: srvPeople,
                 sharing: srvSharing, settings: srvSettings, internet: srvInternet, update: srvUpdate, activity: srvActivity }[adminTab](d);
  return `<section class="admin">${head(d)}<p class="admin-lede">${esc(d.server.name)} on ${esc(d.server.host)} · Sofa ${esc(d.server.version)} · up since ${esc(new Date(d.server.started * 1000).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }))}</p>
    ${tabs}${body}</section>`;
}
const actRow = a => `<li class="${a.kind === "review" || a.kind === "playback" ? "review" : ""}"><span>${esc(a.message)}</span><span class="when">${esc(ago(a.at))}</span></li>`;
const srvSwitch = (key, on, label, hint) => `<div class="toggle"><div><b>${label}</b><span>${hint}</span></div>
  <button class="switch" role="switch" aria-checked="${!!on}" aria-label="${esc(label)}" data-setting="${key}"></button></div>`;
const STREAM_MODE = { direct: "Original file", remux: "Repackaged live", transcode: "Converted live" };

function srvOverview(d) {
  const s = d.server, L = d.library, port = s.port;
  const addr = [];
  s.lan.forEach(ip => addr.push(`<div><b>At home</b><code>http://${esc(ip)}:${port}</code><span>Any phone, laptop or TV browser on your Wi-Fi.</span></div>`));
  s.tailscale.forEach(ip => addr.push(`<div><b>Away from home</b><code>http://${esc(ip)}:${port}</code><span>From any device signed in to your Tailscale.</span></div>`));
  addr.push(`<div><b>TVs</b><span>${s.dlna ? `Roku Media Player, VLC and most smart TVs list "${esc(s.name)}" by themselves.` : "TV sharing is off (see Settings)."}</span></div>`);
  const streams = d.streams.length ? d.streams.map(x => `<li><span><b>${esc(x.who)}</b> is watching ${esc(x.title || x.item)}</span><span class="when" title="${x.speed ? "Converting " + x.speed + "× as fast as it plays" + (x.speed < 1.1 ? ": too slow, it will stop now and then" : "") : ""}">${esc([STREAM_MODE[x.mode] || x.mode, x.height ? x.height + "p" : "", x.speed ? x.speed + "× speed" : ""].filter(Boolean).join(" · "))}</span></li>`).join("")
    : `<li class="empty-row">Nobody is watching right now.</li>`;
  const inbox = d.inbox.length ? d.inbox.map(x => `<li><span>${esc(x.name)}</span><span class="when">${x.state === "copying" ? "Still copying" : "Sorting soon"}</span></li>`).join("")
    : `<li class="empty-row">${L.away ? "Waiting for the library: what you drop here is filed when all of it is there." : "Empty. Drop shows and movies here and they're filed within a minute."}</li>`;
  const c = d.convert || { counts: {} };
  const alerts = [];
  if (L.away) alerts.push(`<div class="alert"><b>${L.away.why ? "Sofa can't find or make the library's folder" : "The library's drive isn't connected"}.</b><span>Sofa looks for it at <code>${esc(L.away.folder)}</code>${L.away.why ? ` (${esc(L.away.why)})` : ""}. Everything else goes on, and its titles come back by themselves when the drive does. Nothing is forgotten; the Inbox, downloads and recordings wait for it.</span><button class="btn" data-srv-tab="storage">Storage</button></div>`);
  if (d.update && d.update.available) alerts.push(`<div class="alert"><b>A new version of Sofa is ready${d.update.latest ? " (" + esc(d.update.latest) + ")" : ""}.</b><span>Your media and settings stay as they are.</span><button class="btn primary" data-srv-tab="update">See the update</button></div>`);
  if (L.adult && !session.user.adult) alerts.push(`<div class="alert"><b>There ${L.adult === 1 ? "is 1 title" : "are " + L.adult + " titles"} in the Adult section.</b><span>Nobody sees it until it's switched on for them, admins included. Switch it on for yourself here, and for others under People.</span><button class="btn primary" data-enable-adult="1">Show me the Adult section</button></div>`);
  if (L.missing) alerts.push(`<div class="alert soft"><b>${plural(L.missing, "title")} without details or artwork.</b><span>Pick the right match in a couple of clicks.</span><button class="btn" data-srv-tab="library">Fix them</button></div>`);
  if (d.internet_problem) alerts.push(`<div class="alert"><b>Sofa can't reach secure websites.</b><span>${esc(d.internet_problem)} Then press "Look up missing details again" under Library.</span></div>`);
  if (!s.ffmpeg) alerts.push(`<div class="alert"><b>ffmpeg isn't installed.</b><span>Only files a device already supports will play. On a Mac: <code>brew install ffmpeg</code>, then restart Sofa.</span></div>`);
  ((d.disc || {}).drives || []).forEach(x => { if (x.disc && !x.disc.problem && !d.disc.jobs.some(j => j.state === "working")) alerts.push(`<div class="alert soft"><b>${esc(DISC_A[x.kind])} is in the drive: ${esc(x.label)}.</b><span>${esc(discLine(x.disc))}</span><button class="btn primary" data-disc-save="${esc(x.id)}">Save this disc</button></div>`); });
  if (d.review.length) alerts.push(`<div class="alert soft"><b>${plural(d.review.length, "file")} in Needs Review.</b><span>Sofa couldn't tell what they are.</span><button class="btn" data-srv-tab="library">Have a look</button></div>`);
  return `${alerts.join("")}
    <div class="stats big">
      <a class="stat" href="#/shows"><b>${L.shows}</b><span>shows · ${L.episodes} episodes</span></a>
      <a class="stat" href="#/movies"><b>${L.movies}</b><span>movies</span></a>
      ${L.adult ? `<div class="stat"><b>${L.adult}</b><span>in Adult</span></div>` : ""}
      <a class="stat" href="#/music"><b>${L.tracks}</b><span>songs</span></a>
      ${L.disk ? `<div class="stat"><b>${bytes(L.disk.free)}</b><span>free of ${bytes(L.disk.total)}</span></div>` : ""}
      <button class="stat" data-srv-tab="convert"><b>${(c.counts.queued || 0) + (c.counts.working || 0)}</b><span>${c.counts.working ? "converting now" : "waiting to convert"}</span></button>
    </div>
    <div class="panels">
      ${discPanel(d.disc)}
      <div class="panel"><h2>How to watch</h2><p class="hint">Open one of these addresses and sign in.</p><div class="addr">${addr.join("")}</div></div>
      ${s.lan.length ? appsPanel(`http://${s.lan[0]}:${port}`, d.apps) : ""}
      <div class="panel"><h2>Watching now</h2><p class="hint">"Repackaged" and "converted" mean Sofa is adapting the file for that device as it plays.</p><ul class="list">${streams}</ul></div>
      <div class="panel"><h2>Inbox</h2><p class="hint">Sofa waits until a copy finishes, then names and files it. Put adult content in <code>Inbox/XXX</code>.</p>
        <div class="actions"><button class="btn" data-send-files="normal">Send files from this device</button></div><ul class="list">${inbox}</ul>
        <div class="actions" style="margin-top:14px"><button class="btn" data-admin="inbox">Sort the Inbox now</button><button class="btn" data-admin="scan">Check for new files</button></div></div>
      <div class="panel"><h2>Latest</h2><ul class="list">${d.activity.slice(0, 8).map(actRow).join("") || `<li class="empty-row">Nothing yet.</li>`}</ul>
        <div class="actions" style="margin-top:14px"><button class="btn" data-srv-tab="activity">All activity</button></div></div>
      ${machinePanel(d.machine)}
    </div>`;
}
/* Sofa's own TV apps: they play MKV, HEVC and Dolby sound as they are, so this computer converts less. */
function appsPanel(base, a) {
  const ft = a && a.firetv;
  const kept = ft ? `On this computer: version ${esc(ft.version || "?")} (${bytes(ft.size)}), ready for your Fire TVs.`
    : a && a.offline ? "Not on this computer: Sofa is offline. Put sofa-firetv.apk in Sofa's data/apps folder yourself."
    : "Not on this computer yet: Sofa gets it from GitHub by itself a minute after starting.";
  return `<div class="panel"><h2>Apps</h2><p class="hint">Sofa's own apps for TVs. They play most files as they are, so this computer hardly converts anything. Sign in by approving a code on your phone.</p>
    <div class="addr apps">
      <div><b>Fire TV</b><span>Easiest: open Sofa in Silk on the Fire TV and press <b>Install the Sofa app</b> on Home. Or with the Downloader app (allowed under Settings → My Fire TV → Developer options → Install unknown apps), type:</span>
        <code>${esc(base)}/firetv</code><span>${kept}${a && !a.offline ? ` <button class="mini" data-apps-fetch="1">Get the newest now</button>` : ""}${a && a.error ? ` <span class="bad">Last try: ${esc(a.error)}</span>` : ""}</span></div>
      <div><b>Roku</b><code>${esc(base)}/roku.zip</code><span>Put the Roku in developer mode (on its remote: Home ×3, Up ×2, Right, Left, Right, Left, Right), download this file on a computer, and upload it on the page at the address the Roku shows.</span></div>
      <div><b>Raspberry Pi</b><code>curl -fsSL https://raw.githubusercontent.com/krintoxi/sofa/main/deploy/sofa-box/install.sh | sudo sh -s ${esc(base)}</code><span>Makes a Pi on the TV a Sofa Box: a home screen with Sofa, Live TV and your streaming apps, and its own player. Run this on the Pi (it comes from GitHub; the address at the end makes this Sofa its first), or write the ready-made card, <a href="https://github.com/krintoxi/sofa/releases/tag/sofa-box" target="_blank" rel="noopener">Sofa Box OS</a> (Raspberry Pi Imager, Use custom). The TV's remote, a keyboard, your phone or a game controller work it.</span></div>
    </div></div>`;
}
const ENC_NAMES = { h264_videotoolbox: "Apple VideoToolbox", h264_nvenc: "NVIDIA NVENC", h264_qsv: "Intel Quick Sync", h264_vaapi: "VA-API", h264_amf: "AMD AMF", libx264: "x264" };
/* This computer: its processor and graphics, every encoder Sofa tried with what came of it, the one in use, and
   the switch for the graphics chip (shown once a chip's encoder works here, or after it was switched off). */
function machinePanel(m) {
  if (!m) return "";
  const bad = m.damaged || [], names = Object.assign({}, ENC_NAMES, m.names || {}), why = m.why || {}, rest = m.resting || {};
  const chips = (m.hardware || []).filter(k => (m.speeds || {})[k] && !bad.includes(k));
  const speeds = Object.entries(m.speeds || {}).map(([k, v]) => {
    const said = bad.includes(k) ? ": makes damaged pictures on this computer (lines across), not used"
      : !v ? ": doesn't work here"
      : rest[k] ? " frames/s · stopped on a video, " + (rest[k].until_test ? "not used until the next test" : "resting for ten minutes")
      : " frames/s";
    return `<div class="stat"${why[k] ? ` title="${esc(why[k])}"` : ""}><b>${v && !bad.includes(k) ? Math.round(v) : "—"}</b><span>${esc(names[k] || k)}${said}${m.using === k ? " · in use" : ""}</span></div>`;
  }).join("");
  const chipSwitch = chips.length || m.hardware_encoding === false
    ? srvSwitch("hardware_encoding", m.hardware_encoding !== false, "Convert with the graphics chip",
        (chips.length ? esc(chips.map(k => names[k] || k).join(", ")) + " passed Sofa's test on this computer" : "No graphics chip's encoder has passed Sofa's test here")
        + ". It converts video without tying up the processor, and Sofa goes back to the processor by itself if it ever stops. Off: the processor only."
        + (m.decode ? " HEVC is decoded there too: it measured faster here." : ""))
    : "";
  const closed = (m.closed || []).length ? `<div class="warn-box"><b>This computer's graphics aren't open to Sofa</b>
      <p>${esc(m.closed.join(", "))} is there, but Sofa's user may not use it, so video is converted by the processor. Add that user to the group that owns it (usually <code>render</code>); in Docker, pass the device and the group (docs/install.md, "The graphics chip in Docker"). Then press <b>Test the speed again</b>.</p></div>` : "";
  const gs = m.gentle_setting === true ? "on" : m.gentle_setting === false ? "off" : "auto";
  return `<div class="panel wide"><h2>This computer</h2>
    <p class="hint">${m.board ? esc(m.board) + " · " : ""}${esc(m.cpu)} · ${m.cores} cores${m.cpu_count && m.cpu_count !== m.cores ? " (of " + m.cpu_count + ")" : ""}${m.memory ? " · " + bytes(m.memory) + " memory" : ""} · ${esc(m.system)}${m.modern_cpu === false ? " · an older processor" : ""}${m.video && m.video.length ? " · video: " + esc(m.video.join(", ")) : ""}</p>
    ${speeds ? `<p class="hint">Converting 1080p video (tested ${esc(ago(m.measured))}). Sofa uses a graphics chip's encoder when it passes its test and converts well faster than video plays, and the fastest way otherwise:</p><div class="stats">${speeds}</div>`
      : `<p class="hint">Sofa tests how fast this computer converts video a minute after starting.</p>`}
    ${bad.includes("h264_videotoolbox") ? `<div class="warn-box"><b>Apple's video converter draws lines across the picture on this Mac</b>
      <p>That happens on older Macs running a newer macOS. Sofa doesn't use it any more: previews are made again, and video converted while you watch is fine.
      Videos Sofa converted to MP4 before may have those lines too. Sofa kept their originals, so it can convert them again properly (in the background; they show under Converting).</p>
      <button class="btn" data-redo-damaged="1">Convert them again</button></div>` : ""}
    ${closed}${chipSwitch}
    <div class="toggle"><div><b>Gentle mode ${m.gentle ? "is on" : "is off"}</b><span>For older computers: video converted while you watch is 720p at most, and converting files, making previews ahead of time and finding intros wait for the quiet hours (${esc(m.quiet_hours)}). What someone is watching is still done straight away.</span></div>
      <select data-setting-select="gentle" aria-label="Gentle mode">${[["auto", "Automatic" + (gs === "auto" ? (m.gentle ? " (on)" : " (off)") : "")], ["on", "On"], ["off", "Off"]].map(o =>
        `<option value="${o[0]}"${gs === o[0] ? " selected" : ""}>${o[1]}</option>`).join("")}</select></div>
    <form class="inline-form" data-quiet-form="1"><label class="field"><span>Quiet hours</span><input name="v" value="${esc(m.quiet_hours)}" pattern="\\d\\d:\\d\\d-\\d\\d:\\d\\d" aria-label="Quiet hours"></label>
      <button class="btn">Save</button><button class="btn ghost" type="button" data-machine-test="1">Test the speed again</button></form></div>`;
}
/* The same episode or movie more than once: the best copy is kept (sharpest, then MP4, then biggest),
   the others go to Deleted (emptied when you're sure). */
function dupesPanel(groups) {
  if (!groups) return `<div class="panel wide"><h2>Duplicates</h2><p class="hint">Looking…</p></div>`;
  if (!groups.length) return `<div class="panel wide"><h2>Duplicates</h2><p class="hint">Nothing is here twice.</p></div>`;
  const spare = groups.reduce((n, g) => n + g.spare, 0);
  const copy = (c, i) => `${i ? "" : `<b class="tag ok">keep</b> `}${esc(c.file)} · ${esc([quality(c.height), (c.ext || "").toUpperCase(), c.size ? bytes(c.size) : "", c.where].filter(Boolean).join(" · "))}`;
  return `<div class="panel wide"><h2>Duplicates</h2>
    <p class="hint">${plural(groups.length, "title")} ${groups.length === 1 ? "is" : "are"} here more than once; the spare copies use ${bytes(spare)}. Sofa keeps the best copy of each (the sharpest picture, then MP4, then the bigger file) and puts the others in Deleted, which you empty when you're sure.</p>
    <div class="actions"><button class="btn" data-dupes="*">Keep the best of each (frees ${bytes(spare)})</button></div>
    <ul class="list">${groups.slice(0, 60).map(g => `<li><span><b>${esc(g.title)}</b><br><span class="when">${g.copies.map(copy).join("<br>")}</span></span>
      <button class="mini" data-dupes="${esc(g.key)}">Keep the best</button></li>`).join("")}</ul></div>`;
}
function srvLibrary(d) {
  const L = d.library, f = L.folders;
  const folders = [["Inbox (drop things here)", f.inbox], ["Shows", f.shows], ["Movies", f.movies], ["Adult", f.adult], ["Music", f.music],
    ["Music videos", f.musicvideos], ["Needs Review", f.review], ["Converted originals", f.originals], ["Deleted", L.deleted_folder]];
  const missing = d.missing ? (d.missing.length ? d.missing.map(m => `<li><span><b>${esc(m.title)}</b>${m.year ? " (" + esc(m.year) + ")" : ""}<br><span class="when">${m.kind === "show" ? "Show" : "Movie"}${m.adult ? " · Adult" : ""}</span></span>
      <button class="mini" data-fix="${esc(m.id)}">Find details</button></li>`).join("") : `<li class="empty-row">Everything has details. Nice.</li>`) : `<li class="empty-row">Loading…</li>`;
  return `<div class="panels">
    <div class="panel"><h2>Library</h2><p class="hint">Updated ${esc(ago(L.generated))}${L.scanning ? ", checking now" : ""}. Sofa notices new files by itself within a minute.</p>
      <div class="stats"><div class="stat"><b>${L.shows}</b><span>shows</span></div><div class="stat"><b>${L.episodes}</b><span>episodes</span></div>
      <div class="stat"><b>${L.movies}</b><span>movies</span></div><div class="stat"><b>${L.albums}</b><span>albums</span></div></div>
      <div class="actions"><button class="btn" data-admin="scan">Check for new files now</button><button class="btn" data-admin="inbox">Sort the Inbox now</button></div></div>
    <div class="panel"><h2>Folders</h2><p class="hint">Where everything lives on this computer. You can also put things there by hand (see docs/folder-structure.md).</p>
      <dl class="kv">${folders.map(x => `<dt>${esc(x[0])}</dt><dd><code>${esc(x[1])}</code></dd>`).join("")}</dl></div>
    <div class="panel wide"><h2>Missing details</h2><p class="hint">Sofa found nothing about these. Click <b>Find details</b>, search, and pick the right one; the artwork and description follow. You can also do it from any show or movie page.</p>
      <ul class="list two-col">${missing}</ul></div>
    ${dupesPanel(d.duplicates)}
    <div class="panel wide"><h2>Needs your help</h2><p class="hint">Files Sofa couldn't identify are in the Needs Review folder. Rename them like <code>Show Name S01E02.mkv</code> or <code>Movie Title (1999).mkv</code> and drop them in the Inbox again.</p>
      <ul class="list">${d.review.length ? d.review.map(actRow).join("") : `<li class="empty-row">Nothing needs your attention.</li>`}</ul></div>
    <div class="panel wide"><h2>Skip Intro</h2>
      ${d.intros ? `<p class="hint">Sofa listens to neighbouring episodes of each season for the intro and credits they share (using ${esc(d.intros.method)} fingerprints). Whatever someone starts watching is done first.</p>
      <div class="stats"><div class="stat"><b>${d.intros.checked} / ${d.intros.seasons}</b><span>seasons checked</span></div>
        <div class="stat"><b>${d.intros.intros}</b><span>episodes with Skip Intro</span></div><div class="stat"><b>${d.intros.credits}</b><span>with credits found</span></div></div>
      <p class="hint">${d.intros.working ? "Listening to " + esc(d.intros.working) + " now." : d.intros.checked < d.intros.seasons ? "Waiting for a quiet moment to carry on." : "All done."}
        Wrong or missing? In the player, Options (gear) has "Wrong intro" and "Mark the intro by hand", for one episode or the whole season.</p>
      <div class="actions"><button class="btn ghost" data-intros-recheck="1">Listen to every season again</button></div>` : `<p class="hint">Loading…</p>`}</div>
    <div class="panel"><h2>Pictures and previews</h2>
      <p class="hint">Pictures Sofa took from the videos themselves can be taken again (covers from TVmaze, TMDB, ThePornDB and ones you added stay). One title at a time: <b>Manage</b> on its page.</p>
      ${L.previews ? `<div class="stats"><div class="stat"><b>${L.previews.made} / ${L.previews.wanted}</b><span>hover previews ready</span></div>
        ${L.cache ? `<div class="stat"><b>${bytes(L.cache.bytes)}</b><span>Sofa's own pictures and previews</span></div>` : ""}</div>` : ""}
      <div class="actions"><button class="btn" data-new-pictures="1">Take new pictures for everything</button>
        <button class="btn ghost" data-free-space="1">Free up space</button><button class="btn ghost" data-retry-details="1">Look up missing details again</button></div></div>
    <div class="panel"><h2>Deleted folder</h2>
      <p class="hint">What you delete from Sofa waits here first: <code>${esc(L.deleted_folder || "")}</code>. Put something back by moving it into the Inbox.</p>
      ${L.deleted ? `<div class="stats"><div class="stat"><b>${L.deleted.files}</b><span>files</span></div><div class="stat"><b>${bytes(L.deleted.bytes)}</b><span>used</span></div></div>
      ${L.deleted.files ? `<div class="actions"><button class="btn danger" data-empty-deleted="1">Empty it for good</button></div>` : ""}` : ""}</div>
    <div class="panel wide">${srvSwitch("tidy_library", d.settings.tidy_library, "Tidy folders automatically", "Renames download-style folders (\"Heat.1995.1080p.BluRay\" becomes \"Heat (1995)\"), gives each movie in a collection its own folder, and moves stray XXX folders into Adult. Nothing is deleted.")}</div>
  </div>`;
}
/* ---------- Server → Storage: the library on more than one drive ---------- */
function spaceBar(p) {
  if (!p.total) return "";
  const used = Math.round((1 - p.free / p.total) * 100);
  return `<div class="space"><span class="space-bar"><i style="width:${used}%" class="${used > 90 ? "full" : ""}"></i></span>
    <span class="when">${bytes(p.free)} free of ${bytes(p.total)}</span></div>`;
}
function srvStorage(d) {
  const st = d.storage;
  if (!st) return `<div class="panel wide"><p class="hint">Loading…</p></div>`;
  const placeCard = p => {
    const c = p.counts || {};
    const what = [c.shows ? plural(c.shows, "show") : "", c.movies ? plural(c.movies, "movie") : "", c.adult && session.user.adult ? c.adult + " adult" : "",
      c.bytes ? bytes(c.bytes) : ""].filter(Boolean).join(" · ") || "Nothing yet";
    return `<li class="place${p.connected ? "" : " gone"}"><div class="place-main">
        <span class="place-name"><b>${esc(p.name)}</b>${p.main ? `<span class="tag">Main</span>` : ""}${p.usb ? `<span class="tag" title="Sorted here with links: nothing on the drive is moved, renamed or deleted">USB drive</span>` : ""}${p.connected ? "" : `<span class="tag bad">${p.why ? "Not available" : "Not plugged in"}</span>`}</span>
        <span class="when"><code>${esc(p.path)}</code></span>
        ${p.connected ? `<span class="when">${esc(what)}</span>` : ""}${p.connected ? spaceBar(p) : `<span class="when">${p.why ? `Sofa can't find or make this folder (${esc(p.why)}).` : "Its shows and movies come back when it's plugged in again."}</span>`}${(p.gone || []).map(g => `<span class="when">On a drive that isn't connected: ${g.folders.map(f => `<code>${esc(f)}</code>`).join(", ")} <button class="mini danger" data-start-here="${esc(g.key)}">Go on without that drive</button></span>`).join("")}</div>
      <div class="place-actions">${p.usb ? "" : `<label class="check"><input type="radio" name="newTo" data-new-to="${esc(p.id)}"${st.new_to === p.id ? " checked" : ""}${p.connected ? "" : " disabled"}> New things go here</label>`}
        ${p.main ? !p.connected && !p.why ? `<button class="mini danger" data-start-here="shows">Go on without that drive</button>` : "" : `<button class="mini danger" data-place-remove="${esc(p.id)}">Stop using</button>`}</div></li>`;
  };
  const warn = dr => dr.problem === "no-permission" ? `<span class="form-error">macOS isn't letting Sofa open it yet. Press "Use this drive" for the steps.</span>`
    : dr.problem === "read-only" ? `<span class="form-error">Read-only${dr.fs === "ntfs" ? " (NTFS: a Mac can't write to it; reformat as exFAT or APFS)" : ""}. Sofa can play from it but can't put new things on it.</span>`
    : dr.problem ? `<span class="form-error">${esc(dr.problem)}</span>`
    : dr.fat32 ? `<span class="hint">FAT32 can't hold files bigger than 4 GB (most movies are). exFAT or APFS is better.</span>` : "";
  const driveRow = dr => `<li class="place"><div class="place-main"><span class="place-name"><b>${esc(dr.name)}</b>${dr.fs ? `<span class="tag">${esc(dr.fs)}</span>` : ""}</span>
      <span class="when"><code>${esc(dr.path)}</code></span>${spaceBar(dr)}${warn(dr)}</div>
      <div class="place-actions"><button class="btn${dr.problem === "read-only" ? "" : " primary"}" data-drive-use="${esc(dr.path)}" data-drive-name="${esc(dr.name)}" data-drive-existing="${esc(dr.existing || "")}">${dr.existing ? "Connect its Sofa library" : "Use this drive"}</button></div></li>`;
  const tr = (st.transfers || []).map(t => `<li class="conv ${t.state === "done" ? "done" : t.state === "failed" ? "failed" : "working"}"><div class="conv-main"><b>${esc(t.title)}</b>
      <span class="when">${esc(t.from)} → ${esc(t.to)} · ${t.state === "copying" ? "Copying" : t.state === "checking" ? "Checking the copy" : t.state === "done" ? "Moved" : "Didn't work: " + esc(t.error || "")}${t.total ? " · " + bytes(t.total) : ""}</span>
      ${t.state === "copying" ? `<span class="bar-line"><i style="width:${Math.round(100 * t.done / Math.max(1, t.total))}%"></i></span>` : ""}</div>
      ${t.state === "copying" ? `<span class="when">${Math.round(100 * t.done / Math.max(1, t.total))}%</span>` : ""}</li>`).join("");
  return `<div class="panels">
    <div class="panel wide"><h2>Where your library is</h2>
      <p class="hint">Sofa shows everything on all of these as one library. A show with seasons in two places is one show. Pick where new things from the Inbox go; new episodes of a show that's already on a drive go to that drive.</p>
      <ul class="list places">${st.places.map(placeCard).join("")}</ul></div>
    ${tr ? `<div class="panel wide"><h2>Moving between drives</h2><ul class="list">${tr}</ul></div>` : ""}
    <div class="panel wide"><h2>Drives on this computer</h2>
      <p class="hint">Plug in a flash drive or an external SSD and it shows up here within a few seconds. "Use this drive" makes a <b>Sofa Library</b> folder on it (with Shows, Movies, Adult, Music inside); you can put things there by hand too. To make room on this computer, open a show or movie and press <b>Manage → Move it to another drive</b>.</p>
      <ul class="list places">${st.drives.length ? st.drives.map(driveRow).join("") : `<li class="empty-row">No other drives found. Plug one in; it appears here by itself.</li>`}</ul>
      <p class="hint">Best formats: APFS or Mac OS Extended for a drive used only with this Mac, exFAT to share it with Windows too.</p></div>
  </div>`;
}
function useDriveDialog(path, name, existing) {
  const d = openDialog(`<h2>${existing ? "Connect its Sofa library" : "Use " + esc(name) + " for Sofa"}</h2>
    <p>${existing ? "This drive already has a Sofa library on it. Sofa adds everything in it to the library." : "Sofa makes a folder on it with Shows, Movies, Adult, Music and Music Videos inside, and adds what you put there to the library."}</p>
    <form class="drive-form"><label class="field"><span>Name</span><input name="name" maxlength="40" value="${esc(name)}"></label>
      <label class="field"><span>Folder on the drive</span><input name="path" value="${esc(existing || path.replace(/\/$/, "") + "/Sofa Library")}"></label>
      <label class="check"><input type="checkbox" name="newhere"> Put new things from the Inbox here</label>
      <div class="form-error" role="alert"></div>
      <div class="actions"><button class="btn primary">${existing ? "Connect it" : "Use this drive"}</button><button class="btn ghost" type="button" data-dismiss="1">Cancel</button></div></form>`);
  const f = $(".drive-form", d);
  f.addEventListener("submit", async e => {
    e.preventDefault();
    try {
      await api("/api/admin/storage", { add: { path: f.path.value, name: f.name.value, new_here: f.newhere.checked } });
      closeDialog(); toast(f.name.value + " is part of the library now."); loadAdmin(); setTimeout(reloadLibrary, 4000);
    } catch (ex) { $(".form-error", d).textContent = ex.message; }
  });
}
function moveDriveDialog(id) {
  const x = byId.get(id); if (!x) return;
  const here = x.place || "", options = (LIB.places || []).filter(p => p.id !== here && p.connected);
  const d = openDialog(`<h2>Move it to another drive</h2><p><b>${esc(x.name || x.title)}</b> is on ${esc(((LIB.places || []).find(p => p.id === here) || { name: "this computer" }).name)}.
    Sofa copies it over in the background, checks the copy, then removes the original. Watch progress stays.</p>
    <div class="manage-list">${options.length ? options.map(p => `<button data-to="${esc(p.id)}">${icon("i-next-arrow")}<span><b>${esc(p.name)}</b></span></button>`).join("")
      : `<p class="hint">There's no other drive to move it to. Add one under Server → Storage.</p>`}</div>
    <div class="form-error" role="alert"></div><div class="actions"><button class="btn ghost" data-dismiss="1">Cancel</button></div>`);
  d.addEventListener("click", async e => {
    const b = e.target.closest("[data-to]"); if (!b) return;
    try { await api("/api/admin/storage", { move: { id, to: b.dataset.to } }); closeDialog(); toast("Moving it in the background. Server → Storage shows how far along it is."); }
    catch (ex) { $(".form-error", d).textContent = ex.message; }
  });
}
function srvConvert(d) {
  const c = d.convert || {}, counts = c.counts || {};
  const state = { queued: "Waiting", working: "Converting", done: "Done", failed: "Didn't work", gone: "File gone" };
  const rows = (c.rows || []).map(r => `<li class="conv ${r.state}"><div class="conv-main"><b>${esc(r.title || "Untitled")}</b>
      <span class="when">${esc(state[r.state] || r.state)}${r.state === "done" && r.how ? " · " + esc(r.how) : ""}${r.state === "done" && r.before && r.after ? " · " + bytes(r.before) + " → " + bytes(r.after) : ""}${r.error ? " · " + esc(r.error) : ""}</span>
      ${r.state === "working" ? `<span class="bar-line"><i style="width:${Math.round((r.progress || 0) * 100)}%"></i></span>` : ""}</div>
      <span class="row-actions">${r.state === "working" ? `<span class="when">${Math.round((r.progress || 0) * 100)}%</span>` : ""}
      ${r.state === "failed" ? `<button class="mini" data-conv-retry="${r.rid}">Try again</button>` : ""}
      ${r.state === "queued" || r.state === "working" ? `<button class="mini danger" data-conv-cancel="${r.rid}">Stop</button>` : ""}</span></li>`).join("");
  return `<div class="panels">
    <div class="panel wide"><h2>Convert to MP4</h2>
      <p class="hint">MKV, AVI and similar files have to be adapted every time they play, which can stall on some devices. Converting them once makes them play instantly everywhere. Sofa does it here, in the background, one file at a time, and pauses while someone is watching. ${c.hardware ? "This Mac's video hardware does the work, so it's quick." : d.encoder ? "Using " + esc(d.encoder) + "." : ""}</p>
      <div class="stats"><div class="stat"><b>${c.candidates == null ? "…" : c.candidates}</b><span>files could be converted</span></div>
        <div class="stat"><b>${(counts.queued || 0) + (counts.working || 0)}</b><span>waiting or converting</span></div>
        <div class="stat"><b>${counts.done || 0}</b><span>converted</span></div>
        ${c.saved > 0 ? `<div class="stat"><b>${bytes(c.saved)}</b><span>space saved</span></div>` : ""}</div>
      ${c.waiting_for_viewers === "quiet hours" ? `<p class="hint">Gentle mode: the automatic ones wait for the quiet hours (Overview → This computer). Files you ask for are converted straight away.</p>`
        : c.waiting_for_viewers ? `<p class="hint">Paused while someone watches something that's being converted live, or the computer is busy.</p>` : ""}
      <div class="actions">${c.candidates ? `<button class="btn primary" data-conv-all="1">Convert all ${c.candidates} now</button>` : ""}
        ${(c.rows || []).some(r => r.state === "done" || r.state === "failed") ? `<button class="btn" data-conv-clear="1">Clear finished</button>` : ""}</div></div>
    <div class="panel">${srvSwitch("auto_convert", d.settings.auto_convert, "Convert new files automatically", "Anything new that needs it is converted a minute or two after it arrives.")}
      ${srvSwitch("keep_originals", d.settings.keep_originals, "Keep the originals", "Moves each original to <code>" + esc(d.library.folders.originals) + "</code> instead of deleting it. Turn off to save space once you trust the results.")}</div>
    ${srvAhead(d.ahead)}
    <div class="panel"><h2>Live conversion</h2><p class="hint">For files that haven't been converted yet.</p>
      <div class="toggle"><div><b>At the same time</b><span>How many people can watch converted video at once. ${c.hardware ? "A graphics chip's encoder handles 3 or 4 easily." : "Each one uses a processor core."}</span></div>
        <select class="mini-select" data-setting-select="max_transcodes" aria-label="At the same time">${[1, 2, 3, 4, 6].map(n => `<option value="${n}"${+d.settings.max_transcodes === n ? " selected" : ""}>${n}</option>`).join("")}</select></div></div>
    <div class="panel wide"><h2>Queue</h2><ul class="list">${rows || `<li class="empty-row">Nothing queued.</li>`}</ul></div>
  </div>`;
}
// Copies made ahead (sofa/ahead.py): what's ready for a TV that can't play a show as it is, and what's coming
function srvAhead(a) {
  if (!a) return "";
  const pct = Math.round((a.progress || 0) * 100);
  return `<div class="panel"><h2>Copies for the TV</h2>
    <p class="hint">For a TV box that can't play a show's files as they are (HEVC on a Raspberry Pi 3, say): the next episodes are converted ahead, at the lowest priority, and play without waiting. Each goes once it's been watched. A whole show: <b>Manage</b> on its page.</p>
    <div class="stats"><div class="stat"><b>${a.ready || 0}</b><span>ready${a.bytes ? " · " + bytes(a.bytes) : ""}</span></div>
      <div class="stat"><b>${(a.queued || 0) + (a.making ? 1 : 0)}</b><span>coming</span></div></div>
    ${a.making ? `<p class="hint">Making one now: ${pct}%${a.paused ? ". Paused while someone watches something converted live" : ""}.</p>` : ""}
    ${a.waiting_room ? `<p class="hint">${plural(a.waiting_room, "episode")} waiting for room: copies stop at 20 GB, and never leave less than ${a.keep_free_gb ?? 15} GB free on this computer's disk.</p>` : ""}
    ${a.failed ? `<p class="hint">${a.failed === 1 ? "A copy" : a.failed + " copies"} didn't work (the Activity tab says why).</p>` : ""}
    ${a.on_usb ? `<p class="hint">Sofa's data folder is on a removable drive, so no copies are made.</p>` : ""}</div>`;
}
function srvDownloads(d) {
  const x = d.downloads || { rows: [] };
  const state = { queued: "Waiting", working: "Downloading", done: "Saved; being filed", failed: "Didn't work" };
  const rows = x.rows.map(r => `<li class="conv ${r.state}"><div class="conv-main"><b>${esc(r.title || r.url || "Download")}</b>
      <span class="when">${r.adult ? "Adult · " : ""}${esc(state[r.state] || r.state)}${r.error ? " · " + esc(r.error) : ""}${r.url && r.title ? " · " + esc(r.url.replace(/^https?:\/\//, "").slice(0, 60)) : ""}</span>
      ${r.state === "working" ? `<span class="bar-line"><i style="width:${Math.round((r.progress || 0) * 100)}%"></i></span>` : ""}</div>
      <span class="row-actions">${r.state === "working" ? `<span class="when">${Math.round((r.progress || 0) * 100)}%</span>` : ""}
      ${r.state === "failed" ? `<button class="mini" data-dl-retry="${r.id}">Try again</button>` : ""}
      ${r.state === "queued" || r.state === "working" ? `<button class="mini danger" data-dl-cancel="${r.id}">Stop</button>` : ""}</span></li>`).join("");
  const here = location.origin;
  const mark = adult => "javascript:location.href=" + JSON.stringify(here + "/#/add?" + (adult ? "adult=1&" : "") + "url=") + "+encodeURIComponent(location.href)";
  return `<div class="panels">
    <div class="panel wide"><h2>Save from a link</h2>
      <p class="hint">Paste the address of a video page. Sofa downloads it with <a href="https://github.com/yt-dlp/yt-dlp" target="_blank" rel="noopener">yt-dlp</a> (free and open source; it knows YouTube, Vimeo and well over a thousand other sites, including the free adult video sites), names it and files it, in Adult if you tick the box. Only save videos you're allowed to keep.</p>
      ${(x.installing || {}).running ? `<div class="alert"><b><i class="reading-spin small" aria-hidden="true"></i>Installing yt-dlp…</b><span>${esc(x.installing.step || "")}</span></div>`
        : x.tool && x.version ? `<p class="hint">yt-dlp ${esc(x.version)} is ready${x.own ? ", and Sofa keeps it up to date" : ""}.${x.ffmpeg ? "" : " Install ffmpeg too, so picture and sound can be joined."}</p>`
        : `<div class="alert"><b>${x.tool ? "yt-dlp is there but doesn't start." : "One step first: install yt-dlp."}</b><span>Sofa gets the official copy from GitHub and keeps it up to date. If the ready-made Mac version can't run on this computer, it tries the cross-platform one with a newer Python, then Homebrew.</span>
          ${(x.installing || {}).error ? `<span class="form-error">${esc(x.installing.error)}</span>` : ""}
          <button class="btn primary" data-dl-install="1">${(x.installing || {}).error || x.tool ? "Try again" : "Install yt-dlp"}</button></div>`}
      <label class="field inline-select"><span>Use the sign-in from</span><select data-setting-select="ytdlp_cookies" aria-label="Use the sign-in from">
        ${[["", "No browser"], ["safari", "Safari"], ["chrome", "Chrome"], ["firefox", "Firefox"], ["edge", "Edge"], ["brave", "Brave"], ["file", "cookies.txt in data/bin"]].map(o =>
          `<option value="${o[0]}"${(d.settings.ytdlp_cookies || "") === o[0] ? " selected" : ""}>${o[1]}</option>`).join("")}</select></label>
      <p class="hint">For sites that want you signed in or to confirm your age: do that in a browser on the Sofa computer, then pick it here. Safari needs Full Disk Access for the program running Sofa; Firefox works without it.</p>
      <div class="actions"><button class="btn primary" data-add-link="normal">+ Add a link</button>${session.user.adult ? `<button class="btn" data-add-link="adult">+ Add a link to Adult</button>` : ""}
        <button class="btn" data-send-files="normal">Send files from this device</button>
        ${x.rows.some(r => r.state === "done" || r.state === "failed") ? `<button class="btn ghost" data-dl-clear="1">Clear finished</button>` : ""}</div>
      ${x.away ? `<p class="hint">Waiting for the library's drive: it isn't connected.</p>` : x.waiting ? `<p class="hint">Waiting while someone watches a video Sofa is converting.</p>` : ""}
      <ul class="list" style="margin-top:14px">${rows || `<li class="empty-row">Nothing yet.</li>`}</ul></div>
    <div class="panel wide"><h2>Send to Sofa from your browser</h2>
      <p class="hint">Drag a button to your bookmarks bar. On any video page, click it and Sofa's "Save a video" box opens with the link filled in.</p>
      <div class="actions"><a class="btn" href="${esc(mark(false))}" onclick="return false">Send to Sofa</a>${session.user.adult ? `<a class="btn" href="${esc(mark(true))}" onclick="return false">Send to Sofa (Adult)</a>` : ""}</div></div>
  </div>`;
}
/* Tuners at home (sofa/tuners.py), the guide's sources (sofa/guide.py) and recording's extra minutes (sofa/dvr.py) */
const PAD_BEFORE = [0, 1, 2, 5], PAD_AFTER = [0, 1, 3, 5, 10, 15, 30];
function tunersPanel(t, s) {
  if (!t) return `<div class="panel wide tuners-panel"><h2>Tuners at home</h2><p class="hint">Loading…</p></div>`;
  const rows = t.tuners.map(x => `<li class="tuner-row${x.on ? " on" : ""}"><span><b>${esc(x.name)}</b>${x.model ? ` <span class="tag soft">${esc(x.model)}</span>` : ""}<br>
      <span class="when">${esc([plural(x.tuners || 1, "tuner"), String(x.base || "").replace(/^https?:\/\//, ""),
        x.on ? plural(x.channels, "channel") + " in Live TV, " + x.free + " free now" : "off: its channels aren't in Live TV",
        x.seen ? "" : "not seen on the network lately"].filter(Boolean).join(" · "))}</span></span>
    <span class="row-actions"><button class="mini" data-tuner-switch="${esc(x.id)}" aria-pressed="${!!x.on}" title="Its channels in Live TV, and recording from it">${x.on ? "On" : "Off"}</button>
      <button class="mini danger" data-tuner-remove="${esc(x.id)}">Remove</button></span></li>`).join("")
    || `<li class="empty-row">No tuner yet. Sofa looks on your network for one, or give its address.</li>`;
  const g = t.guide || {}, srcs = (g.sources || []).map(x => `<li><span><b class="src">${esc(x.where || "")}</b><br><span class="when">${x.error ? "Problem: " + esc(x.error)
      : x.at ? esc(`${x.channels} of ${plural(x.of, "channel")} matched · ${plural(x.programmes, "programme")} · read ${ago(x.at)}`) : "Being read…"}</span></span>
    <span class="row-actions">${x.auto ? "" : `<button class="mini danger" data-guide-remove="${esc(x.where || "")}">Remove</button>`}</span></li>`).join("")
    || `<li class="empty-row">No guide yet. ${g.tuner_guide ? "Switch an HDHomeRun on above and its guide comes by itself. " : ""}Without one, Antenna shows each channel as on air, and REC records what's on.</li>`;
  const sel = (key, opts, v) => `<select class="mini-select" data-setting-select="${key}" aria-label="${key === "dvr_pad_before" ? "Minutes before" : "Minutes after"}">${opts.map(n => `<option value="${n}"${+v === n ? " selected" : ""}>${n} min</option>`).join("")}</select>`;
  return `<div class="panel wide tuners-panel"><h2>Tuners at home</h2><p class="hint">A network tuner (an HDHomeRun, or one that answers like it) brings the channels from your antenna or cable into Live TV, under Antenna, and Sofa can record them. They stay at home: never a visitor's, never played away from home.</p>
    <ul class="list">${rows}</ul>
    <div class="actions"><button class="btn" data-tuner-find="1">${icon("i-search")}Look on the network</button></div>
    <form class="inline-form tuner-form" id="addTuner"><label class="field"><span>Or its address</span><input name="addr" required placeholder="192.168.1.50" autocomplete="off"></label>
      <button class="btn" type="submit">Add</button><div class="form-error" role="alert" style="grid-column:1/-1"></div></form>
    <h2 class="sub-h">The guide</h2><p class="hint">What's on, for Antenna and for recording a programme or a series. With an HDHomeRun it comes by itself: Sofa asks SiliconDust, who make it, for that tuner's guide, as their own app does. For another tuner, or a guide of your own, add its address or a file on this computer below (in XMLTV, the format TV guides come in). Channels are matched by number and name.</p>
    <ul class="list">${srcs}</ul>
    <div class="toggle"><div><b>The tuner's own guide</b><span>From SiliconDust, for an HDHomeRun switched on above. Off: only the guides added below.</span></div>
      <button class="mini" data-tuner-guide="${g.tuner_guide ? 0 : 1}" aria-pressed="${!!g.tuner_guide}">${g.tuner_guide ? "On" : "Off"}</button></div>
    <form class="inline-form tuner-form" id="addGuide"><label class="field"><span>A guide's address or file (XMLTV)</span><input name="where" required placeholder="https://…/guide.xml or ~/guide.xml" autocomplete="off"></label>
      <button class="btn" type="submit">Add</button><div class="form-error" role="alert" style="grid-column:1/-1"></div></form>
    <div class="toggle"><div><b>A little more before and after</b><span>Programmes rarely start and end on the minute. The extra minutes give way: they never make two recordings clash.</span></div>
      <div class="pad-sel"><label>Before ${sel("dvr_pad_before", PAD_BEFORE, s.dvr_pad_before)}</label><label>After ${sel("dvr_pad_after", PAD_AFTER, s.dvr_pad_after)}</label></div></div></div>`;
}
document.addEventListener("click", e => {
  const b = e.target.closest && e.target.closest("[data-tuner-find], [data-tuner-switch], [data-tuner-remove], [data-guide-remove], [data-tuner-guide]");
  if (!b) return;
  if (b.dataset.tunerGuide !== undefined) return adminAction(async () => { await api("/api/admin/tuners", { tuner_guide: b.dataset.tunerGuide === "1" }); guideData = null; });
  if (b.dataset.tunerFind) {
    b.disabled = true; b.lastChild.textContent = "Looking…";
    return adminAction(async () => {
      const r = await api("/api/admin/tuners", { find: true }), n = r.tuners.length;
      toast(n ? plural(n, "tuner") + " on this Sofa. Switch one on to bring its channels into Live TV." : "No tuner answered. Give its address instead.");
    });
  }
  if (b.dataset.tunerSwitch) {
    const on = b.getAttribute("aria-pressed") !== "true";
    return adminAction(async () => { await api("/api/admin/tuners", { switch: { id: b.dataset.tunerSwitch, on } }); liveData = null; guideData = null;
      toast(on ? "Its channels are in Live TV, under Antenna." : "Its channels are out of Live TV."); });
  }
  if (b.dataset.tunerRemove) {
    if (!confirm("Remove this tuner from Sofa? Recordings already made stay in the library.")) return;
    return adminAction(async () => { await api("/api/admin/tuners", { remove: b.dataset.tunerRemove }); liveData = null; guideData = null; });
  }
  if (b.dataset.guideRemove !== undefined) return adminAction(async () => { await api("/api/admin/tuners", { guide_remove: b.dataset.guideRemove }); guideData = null; });
});
function listWorks(p) {                                // an adult list: how many of its channels play (only those are shown)
  const w = p.works;
  if (p.ordinary) return "";                            // (not on the Adult page at all: the line under it says why)
  if (!w || !p.count) return ", in the Adult section";
  const bits = [`${w.working} play${w.working === 1 ? "s" : ""}`];
  if (w.failing) bits.push(`${w.failing} didn't`);
  if (w.unchecked) bits.push(`${w.unchecked} not checked yet`);
  return `: ${bits.join(", ")}. Only the ones that play are in the Adult section.`;
}
function srvLive(d) {
  const s = d.settings || {}, h = d.liveHealth;
  const looked = !h || !h.on ? "" : h.cut_off ? "The internet didn't answer the last looks, so nothing was marked. Sofa tries again in a few minutes."
    : h.waiting ? "Nobody has opened Live TV for a week, so Sofa isn't looking. It starts again when someone does."
    : !h.total ? "" : `${h.checked} of ${plural(h.total, "channel")} looked at${h.checked < h.total ? " so far" : ""}; ${h.down === 1 ? "1 doesn't answer and is" : h.down + " don't answer and are"} left out.`;
  return `<div class="panels">${tunersPanel(d.tuners, s)}<div class="panel wide"><h2>Live TV channel lists</h2><p class="hint">M3U playlists of free channels. Sofa re-downloads them twice a day. At home they play through Sofa; away from home, and for visitors, straight from where each channel is streamed, or not at all. <b>On / Off</b> takes a list's channels out of Live TV, for everyone, without losing the list; <b>Visitors</b> is only about the public library's visitors and changes nothing at home. <b>Adult</b> moves a list's channels out of Live TV and into the Adult section's own Live TV page: only people allowed to see Adult get them, at home, and never visitors, Kids profiles, guests or TVs on the network.</p>
    <ul class="list">${(d.live || []).map(p => `<li><span><b>${esc(p.name)}</b>${p.adult ? ` <span class="tag">Adult</span>` : ""}${p.off ? ` <span class="tag">Off</span>` : ""}<br><span class="when">${p.error ? "Problem: " + esc(p.error) : !p.updated && d.liveReading ? "Sofa is reading it now…" : plural(p.count || 0, "channel") + (p.builtin ? (p.off ? ", switched off" : "") + ": news, weather and classic TV that their broadcasters stream free on their own websites, checked one by one; Sofa's updates keep the list current." : p.off ? ", none of them in Live TV" : p.adult ? listWorks(p) : "")}</span>${p.adult && p.ordinary ? `<br><span class="when live-nudge">This doesn't look like an adult list: its channels are ${esc(p.ordinary.join(", "))}, and none says adult. They're kept out of Live TV and off the Adult page until you say which it is: press <b>Adult</b> to put them in Live TV.</span>` : ""}${p.adultish ? `<br><span class="when live-nudge">Its name says adult. Press <b>Adult</b> to keep its channels out of Live TV and in the Adult section.</span>` : ""}</span>
      <span class="row-actions"><button class="mini" data-live-switch="${esc(p.url)}" aria-pressed="${!p.off}" title="Off: the list stays here and none of its channels are in Live TV, for anyone">${p.off ? "Off" : "On"}</button>
      ${session.user.adult && !p.builtin ? `<button class="mini" data-live-adult="${esc(p.url)}" aria-pressed="${!!p.adult}" title="Adult: its channels are in the Adult section's Live TV page and nowhere else">${p.adult ? "Adult: yes" : "Adult: no"}</button>` : ""}
      ${p.adult ? "" : `<button class="mini" data-live-public="${esc(p.url)}" aria-pressed="${!!p.public}" title="The public library's visitors get this list's channels too (with Live TV shared, in Sharing)">${p.public ? "Visitors: on" : "Visitors: off"}</button>`}
      ${p.builtin ? "" : `<button class="mini danger" data-live-remove="${esc(p.url)}">Remove</button>`}</span></li>`).join("") || `<li class="empty-row">No channel lists yet.</li>`}</ul>
    <p class="hint" style="margin-top:14px">Community lists from iptv-org: channels that are streamed openly on the internet, collected by volunteers. Sofa doesn't host them or choose what's on them, and being reachable doesn't make a channel yours to pass on, so keep them for watching at home.</p>
    <div class="presets">${PRESETS.filter(p => !(d.live || []).some(x => x.url === p[1])).map(p => `<button class="mini" data-preset="${esc(p[1])}" data-name="${esc(p[0])}">+ ${esc(p[0])}</button>`).join("")}</div>
    <form class="inline-form" id="addList"><label class="field"><span>Name</span><input name="name" maxlength="60" placeholder="My channels"></label>
      <label class="field"><span>M3U link</span><input name="url" type="url" required placeholder="https://…/list.m3u"></label>
      <button class="btn" type="submit">Add</button>
      <label class="check"><input type="checkbox" name="adult"> Adult channels (they go to the Adult section's Live TV page: only people allowed to see Adult, at home; never visitors, Kids profiles or guests)</label>
      <div class="form-error" role="alert" style="grid-column:1/-1"></div></form>
    <p class="hint" style="margin-top:14px">About adult channels: the free iptv-org lists stopped carrying adult channels in January 2024, so there's no free list Sofa can suggest. If you have an M3U link from a service you trust, add it with the Adult box ticked.</p>
    ${srvSwitch("live_check", s.live_check, "Leave out channels that don't answer", "Free channels come and go. Sofa looks at each one now and then, a few at a time, the way a viewer at home opens it, and only while Live TV is being used here. The ones that are gone stay out of everyone's list until they answer again; a favorite stays, with a mark. On Live TV, an admin can show them anyway.")}
    ${looked ? `<p class="hint live-looked">${esc(looked)} <button class="mini" data-live-check="1">Look now</button></p>` : ""}
    ${srvSwitch("live_headers", s.live_headers, "Channels that ask for a made-up browser name", "Some lists give a channel a browser name or a page to pretend to come from, to get past a site that wants its stream watched only on its own pages. Off: those channels are left out.")}</div>
    <div class="panel wide"><h2>Retro TV</h2>
    ${srvSwitch("archive_channels", s.archive_channels, "Classic Cinema", "Old films and classic TV on the clock, like a TV channel: noir, westerns, silent films, cartoons and more. They play straight from a public video library, not through Sofa.")}
    ${srvSwitch("retro_eras", s.retro_eras, "The decades, as they aired", "Recordings people made of TV from the 50s to 2012, commercials and all: Saturday mornings, music TV, kids' channels. They play straight from a public video library where people put them, not through Sofa, which keeps no copy and holds no rights to them. Visitors to a public library never get them.")}</div></div>`;
}
document.addEventListener("click", e => {
  const b = e.target.closest && e.target.closest("[data-live-adult]");
  if (!b) return;
  const on = b.getAttribute("aria-pressed") !== "true";
  adminAction(async () => {
    await api("/api/admin/live", { adult: { url: b.dataset.liveAdult, on } });
    liveData = null; guideData = null;
    toast(on ? "Adult: its channels are out of Live TV and in the Adult section, under Live TV." : "Not adult: its channels are back in Live TV.");
  });
});
// (a list whose name or link says adult: the box ticks itself, and can be unticked)
const ADULTISH = /(^|[^a-z])(xxx|adults?|18\+|erotic\w*|porn\w*|nsfw)(?![a-z])/i;
document.addEventListener("input", e => {
  const f = e.target.closest && e.target.closest("#addList");
  if (!f || e.target.name === "adult" || f.adult.dataset.touched) return;
  let link = f.url.value; try { link = decodeURIComponent(link); } catch (x) {}
  f.adult.checked = ADULTISH.test(f.name.value + " " + link);
});
document.addEventListener("change", e => { if (e.target.name === "adult" && e.target.closest("#addList")) e.target.dataset.touched = "1"; });
document.addEventListener("click", e => {
  const b = e.target.closest && e.target.closest("[data-live-switch]");
  if (!b) return;
  const on = b.getAttribute("aria-pressed") !== "true";
  adminAction(async () => {
    await api("/api/admin/live", { switch: { url: b.dataset.liveSwitch, on } });
    liveData = null; guideData = null;
    toast(on ? "On: its channels are back in Live TV." : "Off: its channels are out of Live TV. The list stays here.");
  });
});
document.addEventListener("click", e => {
  const b = e.target.closest && e.target.closest("[data-live-public]");
  if (!b) return;
  const on = b.getAttribute("aria-pressed") !== "true";
  adminAction(async () => {
    await api("/api/admin/live", { public: { url: b.dataset.livePublic, on } });
    liveData = null;
    toast(on ? "Visitors get this list's channels, with Live TV shared (Sharing)." : "Visitors don't get this list any more.");
  });
});
function devicesPanel(list) {
  if (!list) return "";
  const kind = s => /^Paired: /.test(s.device) ? s.device.slice(8) + " (TV)" : /iPhone|iPad/.test(s.device) ? "iPhone or iPad" : /Android/.test(s.device) ? "Android"
    : /AFT|Silk/.test(s.device) ? "Fire TV" : /Macintosh/.test(s.device) ? "Mac" : /Windows/.test(s.device) ? "Windows" : s.device ? "Browser" : "A device";
  return `<div class="panel wide"><h2>Signed-in devices</h2><p class="hint">Every phone, computer and TV signed in to Sofa. Sign out one you don't recognise, or a TV you gave away. TVs signed in with a phone are named after the TV.</p>
    <ul class="list">${list.slice(0, 80).map(s => `<li><span><b>${esc(kind(s))}</b> · ${esc(s.user)}<br><span class="when">Last used ${esc(ago(s.seen))}</span></span>
      <button class="mini danger" data-session-end="${esc(s.id)}">Sign out</button></li>`).join("") || `<li class="empty-row">Nobody is signed in.</li>`}</ul></div>`;
}
function srvPeople(d) {
  const asking = d.users.filter(u => u.pending).map(u => `<li class="asking"><span><b>${esc(u.name)}</b>${u.note ? ` <span class="note">“${esc(u.note)}”</span>` : ""}<br>
      <span class="when">Asked ${esc(ago(u.created * 1000))}</span></span>
    <span class="row-actions"><button class="mini primary" data-signup-yes="${u.id}" data-user-name="${esc(u.name)}">Let in</button>
      <button class="mini" data-signup-yes="${u.id}" data-kids="1" data-user-name="${esc(u.name)}">Let in as Kids</button>
      <button class="mini danger" data-signup-no="${u.id}" data-user-name="${esc(u.name)}">Turn down</button></span></li>`).join("");
  const users = d.users.filter(u => !u.guest && !u.pending).map(u => `<li><span><b>${esc(u.name)}</b>${u.admin ? ` <span class="tag ok">admin</span>` : ""}<br><span class="when">${u.seen ? "Last seen " + esc(ago(u.seen)) : "Hasn't signed in yet"}${u.adult && !u.kids ? " · " + (u.adult_ok ? "said 18 or older on " + esc(dateOf(u.adult_ok * 1000)) : "Adult: not opened yet (they're asked if they're 18 or older first)") : ""}</span></span>
    <span class="row-actions">${u.admin ? "" : `<label class="adult-toggle" title="Sees only family titles; no Adult, Live TV or Server"><span>Kids</span><button class="switch small" role="switch" aria-checked="${!!u.kids}" data-user-kids="${u.id}" aria-label="${esc(u.name)} is a Kids profile"></button></label>`}
    ${u.kids ? "" : `<label class="adult-toggle" title="Can see the Adult section"><span>Adult</span><button class="switch small" role="switch" aria-checked="${!!u.adult}" data-user-adult="${u.id}" aria-label="${esc(u.name)} can see the Adult section"></button></label>`}
    <button class="mini" data-user-pass="${u.id}" data-user-name="${esc(u.name)}">New password</button>${u.id !== session.user.id ? `<button class="mini danger" data-user-del="${u.id}" data-user-name="${esc(u.name)}">Remove</button>` : ""}</span></li>`).join("");
  return `<div class="panels">
    ${asking ? `<div class="panel wide asking-panel"><h2>Asking for an account</h2><p class="hint">They signed up on the sign-in page. Nobody gets in until you say so.</p><ul class="list">${asking}</ul></div>` : ""}
    ${devicesPanel(d.sessions)}
    <div class="panel wide"><h2>People</h2><p class="hint">Everyone gets their own sign-in and their own "continue watching". The <b>Adult</b> switch decides who sees the Adult section (it's off for everyone until you turn it on, you included). A <b>Kids</b> profile sees only family titles (rated for children, or Kids and Family genres), and no Adult, Live TV or Server page; allow or block any title with <b>For kids</b> on its page.</p><ul class="list">${users}</ul>
      <form class="inline-form" id="addUser"><label class="field"><span>Name</span><input name="name" required maxlength="40"></label>
      <label class="field"><span>Password</span><input name="password" type="password" required minlength="8" autocomplete="new-password"></label>
      <button class="btn" type="submit">Add</button><label class="check"><input type="checkbox" name="admin"> Can manage the server</label>
      <label class="check"><input type="checkbox" name="adult"> Can see the Adult section</label>
      <div class="form-error" role="alert" style="grid-column:1/-1"></div></form>
      ${srvSwitch("signups", d.settings.signups, "Let people ask for an account", "The sign-in page gets “Create an account”: family and friends choose their own name and password, and each one waits here until you let them in. Handy when Sofa is on the internet at your own address.")}</div>
    <div class="panel wide"><h2>Guests</h2><p class="hint">Visitors on your Wi-Fi scan this code to watch as "Guest": their own history and likes, no settings, never the Adult section, and it never works from outside the house. Sessions end after a day.</p>
      <div class="guest-row"><div class="qr" id="guestQr" data-url="${esc(d.guest.links[0] || "")}"></div>
      <div><div class="addr">${d.guest.links.map(l => `<div><b>Guest link</b><code>${esc(l)}</code></div>`).join("")}</div>
      <p class="hint" style="margin-top:10px">Tip: reserve this computer's address in your router so the code keeps working.</p>
      <div class="row-actions"><button class="mini" data-guest-clear="1">Clear guest history</button></div></div></div>
      ${srvSwitch("guest_access", d.guest.enabled, "Allow guests", "Turn off to make the guest code stop working.")}</div>
    ${historyPanel()}</div>`;
}
/* Bringing history from Plex, Jellyfin or Emby (sofa/history.py): read a source, pick whose history goes to which
   profile, see what matched, then import. Nothing is written before Import. */
const HIST_SOURCES = [
  ["plex-db", "Plex: a copy of its database", "Everyone's history: watched, where they stopped, ratings. Plex's com.plexapp.plugins.library.db, on this computer."],
  ["plex", "Plex: its address and a token", "Your own account in full; everyone else's titles watched to the end (Plex keeps their places for their own sign-in)."],
  ["jellyfin", "Jellyfin or Emby: its address and an API key", "Everyone's history: watched, where they stopped, favourites."],
  ["jellyfin-db", "Jellyfin: its database", "Everyone's history, from Jellyfin's data folder on this computer (jellyfin.db, or library.db before 10.11)."]
];
const HIST_KEPT = `What Sofa keeps: nothing about Plex or Jellyfin. A token or key is used for this one read and never written down. A database is read from a private copy that's deleted as soon as it's read. What was read stays in Sofa's memory until you import it, or for an hour. This browser remembers the form (where from, the address, the folders) for next time, never the token or key. Sofa never asks for a Plex.tv password.`;
function historyPanel() {
  return `<div class="panel wide"><h2>Coming from Plex or Jellyfin</h2><p class="hint">Bring everyone's history into their Sofa profile: what they watched, where they stopped, and what they liked. You see what matched before anything is written, an import never goes over a newer place in Sofa, and doing it twice changes nothing. A Kids profile stays a Kids profile and only gets family titles.</p>
    <div class="row-actions"><button class="btn" data-history-open="1">Bring history from Plex or Jellyfin</button></div></div>`;
}
document.addEventListener("click", e => {
  if (e.target.closest && e.target.closest("[data-history-open]")) historyDialog();
});
function historyDialog() {
  const d = openDialog(`<p class="hint">Loading…</p>`, true);
  d.classList.add("hist-dialog");                       // (taller than a laptop's screen: it scrolls)
  let st = null, timer = 0;
  const form = prefs.get("historyForm", { source: "plex-db", path: "", url: "", map: "" });
  const people = () => Object.fromEntries([...d.querySelectorAll("[data-hist-person]")].map(s => [s.dataset.histPerson, s.value ? +s.value : null]));
  const count = (n, w) => `<b>${n}</b> ${w}`;
  const show = async (call, body) => {
    try { st = await api("/api/admin/history", body, 30000); }
    catch (ex) { const err = $(".form-error", d); if (err) err.textContent = ex.message; else toast(ex.message); return; }
    if (!document.contains(d)) return;
    clearTimeout(timer);
    if (st.state === "reading") timer = setTimeout(() => show(), 1000);
    d.innerHTML = st.state === "reading" ? reading() : st.state === "ready" ? report() : st.state === "done" && body && body.import ? done() : ask();
    if (st.state === "done" && body && body.import) reloadLibrary().catch(() => {});   // (your own places and likes, now)
    const f = $(".hist-form", d); if (f) pick(f.source.value);
  };
  const reading = () => `<h2>Reading ${esc(st.source || "")}…</h2><p>A big library takes a minute. Nothing is written.</p>
    <div class="actions"><button class="btn ghost" data-dismiss="1">Close</button></div>`;
  const ask = () => `<h2>Bring history from Plex or Jellyfin</h2>
    <p>What everyone watched, where they stopped, and what they liked, into their Sofa profiles. First you see what matched; nothing is written until you press Import.</p>
    ${st && st.state === "failed" && st.message ? `<div class="alert"><span>${esc(st.message)}</span></div>` : ""}
    <form class="hist-form">
      <div class="hist-sources" role="radiogroup" aria-label="Where from">${HIST_SOURCES.map(s => `<label class="hist-source"><input type="radio" name="source" value="${s[0]}"${s[0] === form.source ? " checked" : ""}><span><b>${s[1]}</b><small>${s[2]}</small></span></label>`).join("")}</div>
      <label class="field" data-for="db"><span>Where it is on this computer</span><input name="path" value="${esc(form.path)}" autocomplete="off" spellcheck="false"></label>
      <label class="field" data-for="api"><span>Its address</span><input name="url" value="${esc(form.url)}" autocomplete="off" spellcheck="false"></label>
      <label class="field" data-for="api"><span data-secret-name>Token</span><input name="secret" type="password" autocomplete="off" spellcheck="false"></label>
      <p class="hint hist-help" data-help></p>
      <label class="field"><span>Folders (optional)</span><textarea name="map" rows="3" spellcheck="false" placeholder="/data/movies => /Volumes/Media/Movies">${esc(form.map)}</textarea>
        <small class="hint">Where that server's folders are on this computer, one per line, if they're named differently here. Without it, files are still found by their folder and file name, then by IMDb, TMDB or TVDB ids, then by title.</small></label>
      <div class="form-error" role="alert"></div>
      <div class="actions"><button class="btn primary" type="submit">Read it (nothing is written)</button><button class="btn ghost" type="button" data-dismiss="1">Cancel</button></div>
    </form>
    <p class="hint">${HIST_KEPT}</p>`;
  const pick = src => {
    const db = src.endsWith("-db");
    d.querySelectorAll("[data-for=db]").forEach(x => { x.hidden = !db; });
    d.querySelectorAll("[data-for=api]").forEach(x => { x.hidden = db; });
    $("[data-secret-name]", d).textContent = src === "plex" ? "Plex token" : "API key";
    const f = $(".hist-form", d);
    f.path.placeholder = src === "plex-db" ? "…/Plex Media Server/Plug-in Support/Databases/com.plexapp.plugins.library.db" : "…/jellyfin/data";
    f.url.placeholder = src === "plex" ? "http://192.168.1.20:32400" : "http://192.168.1.20:8096";
    $("[data-help]", d).innerHTML = {
      "plex-db": "Plex keeps it in <code>Plug-in Support/Databases</code> inside its folder: on a Mac <code>~/Library/Application Support/Plex Media Server</code>, on Linux <code>/var/lib/plexmediaserver/Library/Application Support/Plex Media Server</code>, on Windows <code>%LOCALAPPDATA%\\Plex Media Server</code>. Sofa only reads it, and Plex can keep running.",
      "plex": "In Plex's web app, open any movie's ⋯ menu → Get Info → View XML (Plex's help: “Finding an authentication token”): the token is the <code>X-Plex-Token</code> at the end of that page's address. It's a sign-in to your Plex, so it isn't kept.",
      "jellyfin": "Make a key for Sofa: in Jellyfin, Dashboard → API Keys → +; in Emby, the dashboard (the gear) → Advanced → API Keys → New API Key. Delete it there afterwards if you like.",
      "jellyfin-db": "Jellyfin's data folder: <code>/var/lib/jellyfin/data</code> on Linux, <code>/config/data</code> in its Docker image, <code>%PROGRAMDATA%\\Jellyfin\\Server\\data</code> on Windows. Sofa only reads it, and Jellyfin can keep running."
    }[src];
  };
  const lists = u => {
    const l = u.lists, items = [];
    if (l.unmatched.length) items.push(`<details><summary>Not in Sofa (${u.unmatched})</summary><ul>${l.unmatched.map(t => `<li>${esc(t)}</li>`).join("")}</ul></details>`);
    if (l.conflicts.length) items.push(`<details><summary>Conflicts (${u.conflicts})</summary><ul>${l.conflicts.map(c => `<li>${esc(c.title)} <small>${esc(c.why)}</small></li>`).join("")}</ul></details>`);
    if (l.skipped.length) items.push(`<details><summary>Left out for this profile (${u.skipped})</summary><ul>${l.skipped.map(c => `<li>${esc(c.title)} <small>${esc(c.why)}</small></li>`).join("")}</ul>${l.skipped.some(c => /Kids/.test(c.why)) ? `<p class="hint">Allow a title for Kids on its page (For kids), then read again: an import never repeats what's already here.</p>` : ""}</details>`);
    return items.join("");
  };
  const report = () => {
    const r = st.report, profs = st.profiles || [];
    const users = r.users.map(u => {
      const to = profs.find(p => p.id === u.profile);
      const warn = u.kids && to && !to.kids ? `<p class="hist-warn">${esc(u.name)} had limits in ${esc(r.source)}; ${esc(to.name)} isn't a Kids profile here.</p>` : "";
      return `<div class="hist-user"><div class="hist-head"><b>${esc(u.name)}</b>${u.kids ? ` <span class="tag">had limits</span>` : ""}<span aria-hidden="true">→</span>
          <select data-hist-person="${esc(u.key)}" aria-label="Sofa profile for ${esc(u.name)}"><option value="">Nobody (left out)</option>${profs.map(p => `<option value="${p.id}"${p.id === u.profile ? " selected" : ""}>${esc(p.name)}${p.kids ? " (Kids)" : ""}</option>`).join("")}</select></div>
        <p class="hist-nums">${count(u.titles, "with history")} · found ${count(u.matched.path + u.matched.ids + u.matched.title, "")}(${u.matched.path} by path, ${u.matched.ids} by id, ${u.matched.title} by title) · ${count(u.unmatched, "not in Sofa")} · ${count(u.conflicts, u.conflicts === 1 ? "conflict" : "conflicts")}${u.skipped ? " · " + count(u.skipped, "left out") : ""}${u.profile ? ` · ${count(u.new, "to write")} · ${count(u.same, "already here")}` : ""}</p>
        ${warn}${lists(u)}</div>`;
    }).join("");
    return `<h2>What would come in from ${esc(r.source)}</h2>
      <p>${count(r.titles, "titles with history")}, ${count(r.found, "found in Sofa")}: ${r.by.path} by path, ${r.by.ids} by IMDb, TMDB or TVDB id, ${r.by.title} by title. Pick whose history goes to which profile; nothing is written yet.</p>
      ${r.notes.map(n => `<p class="hint">${esc(n)}</p>`).join("")}
      <div class="hist-users">${users}</div>
      <div class="form-error" role="alert"></div>
      <div class="actions"><button class="btn primary" data-hist-import="1"${r.writes || r.likes ? "" : " disabled"}>Import ${plural(r.writes, "place")} and ${plural(r.likes, "like")}</button>
        <button class="btn ghost" data-hist-forget="1">Start again</button></div>
      <p class="hint">An import writes what's counted here and nothing else: never over a place in Sofa that's newer, and likes are only added. Places with no date in ${esc(r.source)} only go where Sofa has none.</p>`;
  };
  const done = () => `<h2>History brought in</h2>
    <p>${plural(st.result.progress, "title")} watched or started and ${plural(st.result.likes, "like")}, for ${plural(st.result.profiles, "profile")}. Nothing from ${esc(st.source)} is kept: what was read is forgotten.</p>
    <div class="actions"><button class="btn primary" data-dismiss="1">Done</button></div>`;
  d.addEventListener("change", e => {
    if (e.target.name === "source") pick(e.target.value);
    if (e.target.dataset.histPerson) show(null, { people: people() });
  });
  d.addEventListener("submit", e => {
    e.preventDefault();
    const f = e.target, src = f.source.value;
    Object.assign(form, { source: src, path: f.path.value.trim(), url: f.url.value.trim(), map: f.map.value });
    prefs.set("historyForm", form);                       // (never the token or key)
    show(null, { read: { source: src, path: form.path, url: form.url, secret: f.secret.value, map: form.map } });
    f.secret.value = "";
  });
  d.addEventListener("click", e => {
    if (e.target.closest("[data-hist-import]")) {
      e.target.closest("[data-hist-import]").disabled = true;
      show(null, { import: true, people: people() });
    } else if (e.target.closest("[data-hist-forget]")) show(null, { forget: true });
  });
  show();
}
/* Internet and HTTPS: encryption, an address, the router, the certificate, then letting the internet in. */
/* Sharing: a public library. Titles picked here (or with Share on their page) are what anyone with the link
   sees; the rest stays for the people who sign in. */
const shareSwitch = (key, on, label, hint) => `<div class="toggle"><div><b>${label}</b><span>${hint}</span></div>
  <button class="switch" role="switch" aria-checked="${!!on}" aria-label="${esc(label)}" data-share-setting="${key}"></button></div>`;
function srvSharing(d) {
  const x = d.sharing;
  if (!x) return `<p class="admin-lede">Loading…</p>`;
  const links = x.links.length ? x.links : x.path ? [{ where: "here", url: location.origin + x.path }] : [];
  const outside = links.find(l => l.where === "internet");
  const titles = x.titles.map(t => `<li class="share-title"><span class="share-poster">${t.poster ? `<img decoding="async" src="${esc(artSrc(t.poster, 160))}" alt="" loading="lazy">` : ""}</span>
      <span><b>${esc(t.title)}</b>${t.year ? " (" + esc(t.year) + ")" : ""}<br><span class="when">${t.kind === "show" ? "Show" : "Movie"}</span></span>
      <span class="row-actions"><a class="mini" href="#/${t.kind}/${encodeURIComponent(t.id)}">Open</a><button class="mini" data-share-title="${esc(t.id)}" data-on="0">Stop sharing</button></span></li>`).join("");
  return `<div class="panels">
    <div class="panel wide share-panel"><h2>Public library</h2>
      <p class="hint">Share some of your library with anyone who has a link: friends, family, or everyone. They see a copy of Sofa with only what you share here, they can only watch (no lists, no settings), and never the Adult section. Everything else stays private to the people who sign in.</p>
      ${shareSwitch("share_on", x.on, "Share a public library", x.on ? "On: the link below opens it." : "Off: nobody can see anything without signing in.")}
      ${x.on ? `<div class="guest-row"><div class="qr" id="guestQr" data-url="${esc((outside || links[0] || {}).url || "")}"></div>
        <div><div class="addr">${links.map(l => `<div><b>${l.where === "internet" ? "Share link" : l.where === "home" ? "At home" : "Share link"}</b><code>${esc(l.url)}</code>
          <button class="mini" data-copy="${esc(l.url)}">Copy</button></div>`).join("")}</div>
        ${outside ? "" : `<p class="hint" style="margin-top:10px">To share outside your home, give Sofa an address first (<a href="#/server/internet">Internet</a>: a free DuckDNS name and the router). From the internet, only the public library answers; signing in still needs to be at home${x.remote === "public" ? " or over HTTPS" : ""}.</p>`}
        <div class="row-actions"><button class="mini" data-share-new="1">Make a new link</button></div></div></div>
      <form class="inline-form share-form" id="shareName"><label class="field"><span>Shown to visitors as</span><input name="v" maxlength="60" placeholder="${esc(x.name)}" value="${esc(x.title)}"></label>
        <button class="btn" type="submit">Save</button></form>
      <form class="inline-form share-form" id="shareContact"><label class="field"><span>Copyright notices go to</span><input name="v" maxlength="120" placeholder="an email address or an https:// page" value="${esc(x.contact || "")}"></label>
        <button class="btn" type="submit">Save</button></form>
      <p class="hint">Shown to visitors on the About page. A public library needs somewhere for anyone whose work is on it to write.</p>
      ${shareSwitch("share_all", x.all, "Share everything", "Every show and movie (never the Adult section), not only the ones picked below.")}
      ${shareSwitch("share_live", x.live, "Live TV too", "Visitors get the channel lists you mark for visitors (Server → Live TV), each channel straight from where it's streamed. Only channels their owners stream for everyone belong here.")}
      ${shareSwitch("share_cinema", x.cinema, "Classic Cinema too", "The old films on Live TV's Classic Cinema tab. Share them only if you're sure they're public domain where your visitors are. The decades' recordings are never shared.")}
      ${shareSwitch("share_games", x.games, "Games too", "Visitors can play the Sofa Box's games in their browser, with a keyboard or a controller.")}
      ${shareSwitch("public_open", x.open, "Open to everyone at this address", "No link needed: the server's own address opens the public library from the internet. For a server that's only there to share.")}` : ""}</div>
    ${x.on ? `<div class="panel wide"><h2>Shared titles${x.all ? " (everything is shared)" : ""}</h2>
      <p class="hint">Share a show or movie from its page: open it and press <b>Share</b>.${x.all ? " With Share everything on, this list is what stays shared when you turn it off." : ""}</p>
      <ul class="list">${titles || `<li class="empty-row">Nothing picked yet.</li>`}</ul></div>` : ""}
  </div>`;
}
function srvInternet(d) {
  const n = d.internet;
  if (!n) return `<p class="admin-lede">Loading…</p>`;
  const h = n.https, lan = (n.lan || [])[0] || "this computer", until = h.not_after ? new Date(h.not_after * 1000).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" }) : "";
  const ok = (v, yes, no, unknown) => v === true ? `<span class="good">✓ ${yes}</span>` : v === false ? `<span class="bad">✗ ${no}</span>` : `<span class="hint">${unknown || ""}</span>`;
  const radio = (v, label, hint) => `<label class="net-choice"><input type="radio" name="https" value="${v}"${h.mode === v ? " checked" : ""}><span><b>${label}</b><small>${hint}</small></span></label>`;
  const where = n.remote === "public" && h.domain ? `https://${h.domain}` : "";
  const summary = n.remote === "public"
    ? `On the internet${where ? ` at <code>${esc(where)}</code>` : ""}, over HTTPS only. Everyone signs in; the Server page stays home-only.`
    : h.mode !== "off" ? `Home only, with HTTPS${h.listening ? ` on port ${esc(h.listening)}` : ""}.` : "Home network and Tailscale only. Nothing is reachable from the internet.";
  return `<div class="panels">
    <div class="panel wide"><h2>Internet and HTTPS</h2><p class="hint">${summary}</p>
      ${h.mode !== "off" && h.names.length ? `<p class="hint">Certificate for <b>${esc(h.names.join(", "))}</b>${until ? `, valid until ${esc(until)}` : ""}${h.issuer ? ` (from ${esc(h.issuer)})` : ""}.${h.mode === "letsencrypt" ? " It renews by itself." : ""}</p>` : ""}
      ${h.error ? `<div class="warn-box"><b>HTTPS problem</b><p>${esc(h.error)}</p></div>` : ""}${h.file_error ? `<div class="warn-box"><p>${esc(h.file_error)}</p></div>` : ""}
    </div>
    <form class="panel wide net-form" data-net-form="1"><h2>1. Encryption</h2>
      <div class="net-choices">
        ${radio("off", "Off", "Plain HTTP at home, like before.")}
        ${radio("self", "Sofa's own certificate", "Encrypted at home without a domain. Each browser asks once whether to trust it.")}
        ${radio("letsencrypt", "Free certificate from Let's Encrypt", "For your own address on the internet, trusted everywhere. Needs a domain (a free one works).")}
        ${radio("files", "My own certificate files", "From your company, Tailscale (tailscale cert) or anywhere else.")}
      </div>
      <h2>2. Your address</h2>
      <p class="hint">Your own domain (pointed at your home's internet address), or a free one: make a name at <a href="https://www.duckdns.org" target="_blank" rel="noopener">duckdns.org</a>, type <code>yourname.duckdns.org</code> here and paste its token. Sofa keeps it pointing at your home.</p>
      <div class="net-fields">
        <label>Domain<input name="domain" value="${esc(h.domain)}" placeholder="sofa.example.com or yourname.duckdns.org" autocomplete="off" spellcheck="false"></label>
        <label>DuckDNS token <small>(only for .duckdns.org)</small><input name="duckdns_token" type="password" placeholder="${n.duckdns_token ? "Saved (type to replace)" : "Paste it here"}" autocomplete="off"></label>
        <label>Email <small>(optional: Let's Encrypt writes if renewing ever fails)</small><input name="acme_email" type="email" value="${esc(n.acme_email)}" autocomplete="off"></label>
        <label>Certificate file <small>(own files only)</small><input name="cert_file" value="${esc(n.cert_file)}" placeholder="/path/to/fullchain.pem" spellcheck="false"></label>
        <label>Key file<input name="key_file" value="${esc(n.key_file)}" placeholder="/path/to/privkey.pem" spellcheck="false"></label>
        <label>HTTPS port <small>(on this computer)</small><input name="https_port" type="number" min="1" max="65535" value="${esc(h.port)}"></label>
      </div>
      <div class="actions"><button class="btn primary" type="submit">Save</button></div>
      ${n.duckdns.active ? `<p class="hint">DuckDNS: ${ok(n.duckdns.ok, "your address is up to date", n.duckdns.message || "not accepted", "checking…")}</p>` : ""}
    </form>
    <div class="panel wide"><h2>3. The router</h2>
      <p class="hint">The internet reaches your home at the router. It has to send two ports to this computer: <b>443</b> (HTTPS) to <code>${esc(lan)}:${esc(h.port)}</code>, and <b>80</b> to <code>${esc(lan)}:${esc(n.port)}</code> (Let's Encrypt checks your address there; browsers are sent on to HTTPS).</p>
      <div class="toggle"><div><b>Ask the router to do it (UPnP)</b><span>Most home routers can, when UPnP is on in their settings. Sofa asks again every few hours, as routers forget.${n.upnp.message ? " " + (n.upnp.ok ? `<span class="good">✓ ${esc(n.upnp.message)}</span>` : `<span class="bad">${esc(n.upnp.message)}</span>`) : ""}</span></div>
        <button class="switch" role="switch" aria-checked="${!!n.upnp.on}" data-net-upnp="1" aria-label="Ask the router to forward the ports"></button></div>
      <div class="actions"><button class="btn" data-net-ports="1">Try it now</button></div>
      <p class="hint">${n.public_ip ? `Your home's internet address: <code>${esc(n.public_ip)}</code>. ` : ""}${h.domain && n.public_ip ? ok(n.points_here, esc(h.domain) + " points here", esc(h.domain) + " doesn't point here yet (DNS can take a few minutes)") : ""}</p>
      ${n.dns_check ? `<p class="hint">A DuckDNS address gets its certificate over DNS: only port <b>443</b> is needed (many internet providers block 80).</p>` : ""}
      ${n.outside && n.outside.shared ? `<div class="warn-box"><b>Your internet provider shares one address between homes</b><p>The router's internet address (<code>${esc(n.outside.router_ip || "")}</code>) isn't the one the internet sees (<code>${esc(n.outside.public_ip || "")}</code>): that's "carrier-grade NAT", or a second router in front of this one. No port can be opened from here. Ask the provider for a public address (often free), put the other router in bridge mode, or use Tailscale instead.</p></div>` : ""}
    </div>
    <div class="panel wide"><h2>4. The certificate</h2>
      ${h.mode === "letsencrypt" ? `<p class="hint">Let's Encrypt checks that ${h.domain ? `<b>${esc(h.domain)}</b>` : "your domain"} reaches this computer, then gives Sofa a certificate for 90 days. Sofa renews it by itself.</p>
        ${h.busy ? `<p class="net-step"><i class="reading-spin" aria-hidden="true"></i>${esc(h.step || "Working")}…</p>` : `<div class="actions"><button class="btn primary" data-net-cert="1"${h.domain ? "" : " disabled"}>${h.names.length ? "Renew it now" : "Get the certificate"}</button></div>`}`
      : `<p class="hint">${h.mode === "self" ? "Sofa made its own certificate for " + esc((h.names || []).join(", ")) + "." : h.mode === "files" ? "Using your files." : "Choose a kind of encryption above first."}</p>`}
      ${h.listening ? `<p class="hint">HTTPS is answering on port ${esc(h.listening)}: <code>https://${esc(h.domain || lan)}${h.domain ? "" : ":" + esc(h.listening)}</code></p>` : ""}
    </div>
    <div class="panel wide"><h2>5. Let the internet in</h2>
      <div class="toggle"><div><b>Accept connections from the internet</b><span>Only over HTTPS, and everyone signs in. New passwords need 12 characters. 8 wrong passwords from one address lock it out for 15 minutes. The Server page and admin changes stay home-only (or over Tailscale).</span></div>
        <button class="switch" role="switch" aria-checked="${n.remote === "public"}" data-net-public="1" aria-label="Accept connections from the internet"${h.mode === "off" && !n.trust_proxy ? " disabled" : ""}></button></div>
      <div class="actions"><button class="btn" data-net-outside="1"${n.outside && n.outside.busy ? " disabled" : ""}>Check from outside</button></div>
      ${(o => !o || !o.at ? `<p class="hint">Asks the Sofa Box service, out on the internet, whether ${h.domain ? `<code>https://${esc(h.domain)}</code>` : "your address"} answers, and what your home's internet address is. It sends only your address, and only when you press this.</p>`
        : o.error ? `<p class="hint"><span class="bad">✗ ${esc(o.error)}</span></p>`
        : `<p class="hint">${o.reach ? ok(o.reach.ok, esc(o.reach.message), esc(o.reach.message)) : "Set your address first (step 2)."}${o.public_ip ? ` Seen from outside, your home is <code>${esc(o.public_ip)}</code>.` : ""}</p>`)(n.outside)}
      <p class="hint">Rather not open anything? Tailscale gives your own devices a private way in: <a href="https://github.com/krintoxi/sofa/blob/main/docs/remote-access.md" target="_blank" rel="noopener">docs/remote-access.md</a>.</p>
    </div>
  </div>`;
}
async function netSave(changes) {
  try { adminData.internet = await api("/api/admin/internet", changes); rerender(); }
  catch (e) { toast(e.message); }
}
document.addEventListener("submit", e => {
  const f = e.target.closest("[data-net-form]"); if (!f) return;
  e.preventDefault();
  const v = Object.fromEntries(new FormData(f));
  if (!v.duckdns_token) delete v.duckdns_token;                    // blank: keep the saved one
  document.activeElement && document.activeElement.blur();
  netSave(v).then(() => toast("Saved."));
});
document.addEventListener("change", e => {
  if (e.target.name === "https" && e.target.closest("[data-net-form]")) netSave({ https: e.target.value });
});
document.addEventListener("click", e => {
  const b = e.target.closest("[data-net-upnp],[data-net-ports],[data-net-cert],[data-net-public],[data-net-outside]"); if (!b) return;
  if (b.dataset.netOutside) { toast("Checking from outside…"); netSave({ check_outside: true }).then(() => { setTimeout(loadAdmin, 6000); setTimeout(loadAdmin, 15000); }); return; }
  if (b.dataset.netUpnp) netSave({ upnp: b.getAttribute("aria-checked") !== "true" });
  else if (b.dataset.netPorts) { toast("Asking the router…"); netSave({ open_ports: true }).then(() => setTimeout(loadAdmin, 4000)); }
  else if (b.dataset.netCert) netSave({ get_certificate: true }).then(() => setTimeout(loadAdmin, 1500));
  else if (b.dataset.netPublic) netSave({ remote: b.getAttribute("aria-checked") === "true" ? "home" : "public" });
});
function srvSettings(d) {
  const st = d.settings, s = d.server;
  const keyField = (key, label, hint, link) => `<form class="key-form" data-key-form="${key}"><div><b>${label}</b><span>${hint} ${link}</span></div>
    <div class="key-row"><input name="v" type="password" autocomplete="off" placeholder="${st[key] ? "Saved (type to replace)" : "Paste it here"}" aria-label="${esc(label)}">
    <button class="mini" type="submit">Save</button>${st[key] ? `<button class="mini danger" type="button" data-key-clear="${key}">Remove</button>` : ""}</div></form>`;
  const pv = d.privacy || {};
  return `<div class="panels">
    <div class="panel wide privacy-panel"><h2>Privacy</h2>
      <p class="hint">Sofa runs entirely on this computer: the app, the library, the pictures and the player. Nothing needs the internet to watch, from any device at home, and no outside service is told what you have or what you watch.</p>
      ${srvSwitch("no_logs", pv.no_logs, "Keep no logs", "Nothing about what happens on this server is written anywhere: no activity list, no server log file, no list of downloads or conversions, not where people signed in from. Watch progress, My List and settings are still kept (they're how Sofa works, not logs). Turning this on doesn't erase old logs: use Wipe all logs for that.")}
      ${srvSwitch("offline", pv.offline, "Work offline", "Never use the internet: no looking up details and artwork, no update checks, no saving videos from links, no Live TV channel lists. Everything already in the library keeps working, on every device at home." + (!pv.offline && !pv.online ? " <b>The internet can't be reached right now</b>; Sofa carries on without it." : ""))}
      <div class="toggle"><div><b>Wipe all logs</b><span>Erases every log Sofa has kept: the activity list, the Adult details log, the server log, finished downloads and conversions with their titles and links, and where people signed in from. The same is taken out of the backups. Erased rows are overwritten, so they can't be recovered from the files.</span></div>
        <button class="mini danger" data-wipe-logs="1">Wipe all logs</button></div></div>
    <div class="panel"><h2>This server</h2>
      <form class="key-form" data-name-form="1"><div><b>Name</b><span>What TVs and the browser tab call it.</span></div>
        <div class="key-row"><input name="v" value="${esc(s.name)}" maxlength="40" aria-label="Server name"><button class="mini" type="submit">Save</button></div></form>
      <div class="toggle"><div><b>Look</b><span>The theme every device starts with. Each person can still pick their own with the Theme button at the top.</span></div>
        <select class="mini-select" data-setting-select="theme" aria-label="Theme">${THEMES.map(t => `<option value="${t[0]}"${st.theme === t[0] ? " selected" : ""}>${t[1]}</option>`).join("")}</select></div>
      ${d.awake === "unavailable" ? "" : srvSwitch("keep_awake", d.awake === "on", "Keep this computer awake", "So Sofa is always there when the TV asks. The computer won't go to sleep by itself while Sofa runs; its screen still turns off. On a Mac, also switch on System Settings → Energy → Start up automatically after a power failure.")}
      ${srvSwitch("dlna", s.dlna, "Share with TVs", "Lets Roku, Fire TV (VLC) and smart TVs at home browse without signing in. The Adult section is never shared this way.")}
      <div class="toggle"><div><b>Remote access</b><span>${s.remote === "public" ? "Accepting internet connections, over HTTPS only." : "Home network and Tailscale only."}</span></div>
        <button class="mini" data-srv-tab="internet">Internet and HTTPS</button></div>
      <div class="toggle"><div><b>Backups</b><span>${d.backups.length ? "Last backup " + esc(ago(d.backups[0].made)) + ". " : "No backup yet. "}Accounts, watch history and settings are saved every night at ${esc(st.backup_time)} to <code>${esc(d.backup_folder)}</code>, keeping ${esc(st.backup_keep)}. Your media isn't included.</span></div>
        <button class="mini" data-admin="backup">Back up now</button></div></div>
    <div class="panel"><h2>Details and artwork</h2><p class="hint">Where Sofa looks up summaries, posters and episode titles.</p>
      ${srvSwitch("tvmaze", st.tvmaze, "Shows from TVmaze", "Free, no sign-up. Summaries, episode titles and artwork.")}
      ${srvSwitch("free_movie_lookup", st.free_movie_lookup, "Movies from the iTunes Store and Wikipedia", "Free, no sign-up. Used when there's no TMDB key.")}
      ${srvSwitch("disc_lookup", st.disc_lookup, "Music CD names from MusicBrainz", "Free, no sign-up. Only when you press Look the names up while saving a CD: what's sent is where the disc's tracks start.")}
      ${keyField("tmdb_api_key", "TMDB key (recommended for movies)", "The best movie posters, backgrounds and collections like \"Star Wars\". Free: sign up, then copy the \"API Key\".", `<a href="https://www.themoviedb.org/settings/api" target="_blank" rel="noopener">Get a key</a>`)}
      ${keyField("theporndb_api_key", "ThePornDB token (Adult section)", "Artwork and details for adult scenes and movies.", `<a href="https://theporndb.net/user/api-tokens" target="_blank" rel="noopener">Get a token</a>`)}</div>
    <div class="panel"><h2>Video</h2>
      <div class="toggle"><div><b>Video conversion</b><span>${s.ffmpeg ? "Ready (ffmpeg " + esc(s.ffmpeg) + (d.encoder ? ", " + esc(d.encoder) : "") + "). Files a device can't play are adapted as they stream." : "ffmpeg isn't installed, so only files a device already supports will play. On a Mac: brew install ffmpeg"}</span></div></div>
      <div class="actions"><button class="btn" data-srv-tab="convert">Converting settings</button></div></div>
  </div>`;
}
function srvUpdate(d) {
  const u = d.update || {};
  const image = !!u.container;        // Sofa from a container image: a new image is pulled, nothing is swapped in place
  const cmd = image ? "docker compose pull && docker compose up -d"
    : "curl -fsSL https://raw.githubusercontent.com/" + esc((u.repo || "krintoxi/sofa@main").split("@")[0]) + "/main/tools/update.sh | sh";
  let state;
  if (u.running) state = `<div class="alert"><b>Updating…</b><span>${esc(u.step || "")}</span></div>`;
  else if (u.error) state = `<div class="alert bad"><b>The update didn't work.</b><span>${esc(u.error)} The old version is still running. Try again, or use the Terminal command below.</span></div>`;
  else if (u.done) state = `<div class="alert"><b>Updated. Sofa is restarting…</b><span>This page reloads by itself in a moment.</span></div>`;
  else if (u.rolled_back) state = `<div class="alert bad"><b>The last update was undone.</b><span>${esc(u.rolled_back)}</span></div>`;
  else if (u.available) state = `<div class="alert"><b>A new version is ready${u.latest ? ": Sofa " + esc(u.latest) : ""}.</b><span>${esc(u.latest_message || "")}${u.latest_date ? " (" + esc(new Date(u.latest_date).toLocaleDateString()) + ")" : ""}${image ? " This Sofa runs from a container image, so it isn't updated here: on the computer that runs Docker, pull the new image and start it again (the command below)." : ""}</span></div>`;
  else if (u.checked) state = `<div class="alert soft"><b>You're up to date: Sofa ${esc(u.current || d.server.version)}${u.commit_date ? ", from " + esc(dateOf(u.commit_date)) : ""}.</b><span>Checked ${esc(ago(u.checked))}.</span></div>`;
  else state = `<div class="alert soft"><b>Not checked yet.</b></div>`;
  if (u.done) setTimeout(waitForRestart, 4000);
  return `<div class="panels"><div class="panel wide"><h2>Updates</h2>
    <p class="hint">${image ? "This Sofa runs from a container image, so an update is a new image: pull it and start it again on the computer that runs Docker. Nothing is swapped in place here." : "Updating replaces Sofa's own program files with the newest version from GitHub."} <b>Your shows, movies, music, accounts, watch history and settings are not touched.</b>${image ? "" : " Sofa backs up its settings and keeps a copy of the old version first, so nothing is lost if something goes wrong."}</p>
    ${state}${u.error && !u.running ? "" : ""}
    <dl class="kv"><dt>Running</dt><dd>Sofa ${esc(u.current || d.server.version)}${u.commit ? " · " + esc(u.commit.slice(0, 7)) : ""}${u.commit_date ? " · " + esc(dateOf(u.commit_date)) : ""}${u.installed_at ? `<small class="muted"> (installed ${esc(dateOf(u.installed_at * 1000))})</small>` : ""}</dd>
      <dt>Newest on GitHub</dt><dd>${u.latest ? "Sofa " + esc(u.latest) : "unknown"}${u.latest_commit ? " · " + esc(u.latest_commit.slice(0, 7)) : ""}${u.latest_date ? " · " + esc(dateOf(u.latest_date)) : ""}${u.latest_message ? `<small class="muted"> ${esc(u.latest_message)}</small>` : ""}</dd>
      ${u.box_os ? `<dt>For Sofa boxes</dt><dd>Sofa Box OS ${esc(u.box_os)}</dd>` : ""}
      <dt>Updates with</dt><dd>${image ? "a new container image (" + esc(String(u.container)) + ")" : u.method === "git" ? "git (this folder is a git clone)" : "a download from GitHub"}</dd></dl>
    <div class="actions" style="margin-top:16px">${u.available && !u.running && !image ? `<button class="btn primary" data-update="install">Update now</button>` : ""}
      <button class="btn" data-update="check"${u.running ? " disabled" : ""}>Check again</button></div></div>
    <div class="panel wide"><h2>${image ? "Updating the container" : "Updating by hand"}</h2><p class="hint">${image ? "In the folder with Sofa's compose.yml, on the computer that runs Docker:" : "If the button ever fails, or on a copy of Sofa older than this page, open Terminal on this computer and paste:"}</p>
      <code class="cmd">${cmd}</code><p class="hint" style="margin-top:10px">${image ? "Docker fetches the new image and starts Sofa again from it; ./data and ./media stay as they are. Details in docs/install.md." : "It finds your Sofa folder, stops Sofa, saves a backup, updates, and starts it again. Details in the README."}</p></div></div>`;
}
async function waitForRestart() {
  for (let i = 0; i < 40; i++) {
    await new Promise(r => setTimeout(r, 3000));
    try { const r = await fetch("/healthz", { cache: "no-store" }); if (r.ok) { const h = await r.json(); if (h.uptime < 60) { location.reload(); return; } } } catch (e) {}
  }
}
function srvActivity(d) {
  const kinds = ["all"].concat([...new Set(d.activity.map(a => a.kind))].sort());
  const names = { all: "Everything", inbox: "Inbox", review: "Needs review", scan: "Scans", login: "Sign-ins", account: "Accounts", settings: "Settings",
    live: "Live TV", convert: "Converting", playback: "Playback problems", update: "Updates", error: "Errors", backup: "Backups",
    download: "Downloads" };
  const list = d.activity.filter(a => activityKind === "all" || a.kind === activityKind);
  const report = `<div class="panel wide report-panel"><h2>Need help? Download a report</h2>
    <p class="hint">One text file with everything needed to see what Sofa is doing: version and tools, settings (no passwords, PINs or keys), folders and free space, what's in the Inbox and Needs Review, the queues, playback problems, this activity log with its details, and the server log. Send it to whoever helps you.</p>
    <div class="actions"><a class="btn primary" id="reportLink" href="/api/admin/report" download>Download a report</a>
      ${session.user.adult ? `<label class="check"><input type="checkbox" id="reportAdult"> Include Adult details (file names, links)</label>` : ""}</div></div>`;
  const pv = d.privacy || {};
  if (pv.no_logs) return `<div class="panel wide"><h2>Activity</h2>
    <p class="hint">No logs are kept (Server, Settings, Privacy): nothing that happens here is written down.
    ${pv.problems_unlogged ? `${plural(pv.problems_unlogged, "problem")} since Sofa started; what ${pv.problems_unlogged > 1 ? "they were isn't" : "it was isn't"} kept. To find out, switch logs on for a while.` : "No problems since Sofa started."}</p></div>` +
    (d.activity.length ? `<div class="panel wide"><h2>Older activity</h2><p class="hint">From before logs were switched off. Wipe all logs (Settings) erases it.</p>
      <ul class="list">${d.activity.slice(0, 50).map(actRow).join("")}</ul></div>` : "");
  return report + `<div class="panel wide"><h2>Activity</h2><div class="chips">${kinds.map(k => `<button data-act-kind="${k}" aria-pressed="${k === activityKind}">${esc(names[k] || k)}</button>`).join("")}</div>
    <ul class="list">${list.map(actRow).join("") || `<li class="empty-row">Nothing yet.</li>`}</ul></div>`;
}
function drawGuestQr() { drawQr($("#guestQr")); }
/* A QR code of box.dataset.url, drawn into box (the QR maker is fetched the first time). */
function drawQr(box) {
  if (!box || !box.dataset.url) return;
  const draw = () => { const q = window.qrcode(0, "M"); q.addData(box.dataset.url); q.make(); box.innerHTML = q.createSvgTag({ cellSize: 6, margin: 2, scalable: true }); };
  if (window.qrcode) return draw();
  const sc = document.createElement("script"); sc.src = "/client/vendor/qrcode.js"; sc.onload = draw; document.head.appendChild(sc);
}
async function adminAction(fn) {
  try { await fn(); } catch (e) { alertBox(e.message); }
  loadAdmin(true);
}
function alertBox(msg) { dialog(`<h2>That didn't work</h2><p>${esc(msg)}</p>`); }

/* ---------- router ---------- */
let enterTimer = 0;
function route(animate) {
  if (!discStarted && session && session.user && session.user.admin && !session.demo) { discStarted = true; loadDiscNow(); }
  gridRest.clear();
  const trailer = location.hash === trailerHash ? $("video.trailer") : null;     // the same page drawn again: it keeps playing
  if (trailer) clearTimeout(trailerTimer); else stopTrailer();
  if (!session || !session.user) return;
  if (location.hash.startsWith("#/add?")) {                 // the "Send to Sofa" bookmark
    const q = new URLSearchParams(location.hash.slice(6));
    history.replaceState(null, "", "#/");
    route();
    if (session.user.admin) addLinkDialog(q.get("adult") === "1" && session.user.adult, q.get("url") || "");
    else toast("Only admins can save videos from links.");
    return;
  }
  const hash = decodeURIComponent(location.hash.replace(/^#\/?/, ""));
  const [name, ...rest] = hash.split("/");
  if (name === "play") return playFromHash(rest.join("/"));
  if (name === "together") {                                // a room's link: Home underneath, and the room to join
    history.replaceState(null, "", "#/");
    route();
    Together.joinDialog(rest.join(""));
    return;
  }
  let html, nav = "";
  if ((name === "shows" || name === "movies") && name !== filterPage) { pageFilter = ""; seenFilter = "all"; langFilter = ""; filterPage = name; toolsOpen = false; }
  if (name === "show") { const arg = rest.join("/"); const cut = arg.lastIndexOf("|"); const sid = cut > 0 ? arg.slice(0, cut) : arg;
    html = viewShow(sid, cut > 0 ? arg.slice(cut + 1) : null); nav = (byId.get(sid) || {}).adult ? "adult" : "shows"; }
  else if (name === "shows") { html = viewShows(rest.join("/") || null); nav = "shows"; }
  else if (name === "movies") { html = viewMovies(null, null, null, rest.join("/") || null); nav = "movies"; }
  else if (name === "movie") { const m = byId.get(rest.join("/")); html = viewMovie(rest.join("/")); nav = m && m.adult ? "adult" : "movies"; }
  else if (name === "collection") { html = viewCollection(rest.join("/")); nav = "movies"; }
  else if (name === "free" && (rest[0] === "movies" || rest[0] === "shows")) { html = viewKeep(rest[0]); nav = rest[0]; }
  else if (name === "free" && (rest[0] === "movie" || rest[0] === "show")) { html = viewKeepTitle(rest[0], rest.slice(1).join("/")); nav = rest[0] + "s"; }
  else if (name === "adult" && session.user.adult_ask) { html = viewAdultAsk(); nav = "adult"; }
  else if (name === "adult" && session.user.adult) { html = viewAdult(rest); nav = "adult"; }
  else if (name === "search") { html = viewSearch(rest.join("/")); nav = "search"; }
  else if (name === "mylist") { html = viewMyList(); nav = "mylist"; }
  else if (name === "pair" && !session.user.guest) html = viewPair(rest.join("").replace(/\D/g, ""));
  else if (name === "live" && !session.user.kids) { html = viewLive(); nav = "live"; }
  else if (name === "music") { html = viewMusic(rest); nav = "music"; }
  else if (name === "server" && session.user.admin) { html = viewServer(rest[0]); nav = "server"; }
  else if (name === "disc" && session.user.admin) { html = viewDisc(rest.join("/")); nav = "home"; }
  else if (name === "capture" && session.user.admin) { html = viewCapture(rest.join("/")); nav = "server"; }
  else if (name === "more") { html = viewMore(); nav = "more"; }
  else if (name === "box" && window.SofaBox) { html = viewBox(); nav = "box"; }
  else if (name === "games" && gamesOn()) { html = viewGames(); nav = "games"; }
  else if (name === "sofabox" && !window.SofaBox) { html = viewSofaBox(); nav = "sofabox"; }
  else if (name === "about" && visitorMode()) { html = viewAbout(); nav = "more"; }
  else { html = viewHome(); nav = "home"; }
  $("#searchBtn").toggleAttribute("aria-current", nav === "search");
  document.querySelectorAll("[data-nav]").forEach(a => { if (a.dataset.nav === nav) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
  view.innerHTML = html;
  // (the public demo: the Sofa Box isn't sold beside free channels, so its link is off the Live TV page)
  $("#navSofaBox").hidden = !!window.SofaBox || (!!session.demo && nav === "live");
  fitBar();
  chipsInSight(view);
  if (animate !== false) revealRails(view); else view.querySelectorAll(".row").forEach(r => r.classList.add("rail-in"));
  if (animate !== false && motion() !== "off") {
    view.classList.remove("enter"); void view.offsetWidth; view.classList.add("enter");
    clearTimeout(enterTimer); enterTimer = setTimeout(() => view.classList.remove("enter"), 1100);
  }
  watchGrids();
  watchLiveMore();
  watchGuide();
  watchDial();
  updateNudges();
  startHero();
  const fd = $(".file-details[data-details]:not(.in-row)", view);
  if (fd) loadDetails(fd);
  if (trailer) keepTrailer(trailer); else if (animate !== false) startTrailer();
  if (nav === "server") drawGuestQr();
  if (nav === "search" && animate !== false && !rest.join("/")) { const b = $("#pageSearch"); if (b) b.focus(); }
  else if (animate !== false && document.documentElement.classList.contains("box") && document.activeElement &&
           document.activeElement.closest(".bar")) {     // chosen in the rail: into the page, and the rail closes
    pageFocus = null;
    const first = [...view.querySelectorAll(".hero .btn, .card, .seasons button, .episode .ep-thumb, " + FOCUSABLE)]
      .find(el => el.getBoundingClientRect().width && shown(el));
    if (first) first.focus({ preventScroll: true });
  }
}
function rerender() { const y = scrollY; route(false); scrollTo(0, y); }
/* After a redraw, focus the one of these that's in sight (Movies and Shows draw their sort twice: sofa.css shows one). */
function focusShown(sel) { const b = [...document.querySelectorAll(sel)].find(x => x.getClientRects().length); if (b) b.focus({ preventScroll: true }); }
/* A row of chips that scrolls sideways keeps the chosen one in sight (a genre far along the row was off the edge). */
function chipsInSight(root) {
  root.querySelectorAll(".genre-chips, .lang-filter, .srv-tabs, .admin .chips").forEach(row => {
    const on = row.querySelector('[aria-current="true"], [aria-current="page"], [aria-pressed="true"]');
    if (!on || row.scrollWidth <= row.clientWidth) return;
    const r = on.getBoundingClientRect(), box = row.getBoundingClientRect();
    if (r.left < box.left || r.right > box.right) row.scrollLeft += r.left - box.left - (box.width - r.width) / 2;
  });
}
window.addEventListener("hashchange", e => {
  // (back on Live TV after a while elsewhere: its channels are asked for again; the ones that stopped answering are gone)
  const backOnLive = liveData && !liveData.error && onLive() && !/#\/(adult\/)?live/.test(String(e.oldURL || ""));
  if (backOnLive && Date.now() - liveAt > 5 * 60000) liveData = null;
  else if (backOnLive && liveData.rev) {      // (sooner than that: only if a list was switched, added or removed meanwhile, on any device)
    const had = liveData;
    api("/api/live?rev=1", undefined, 8000).then(r => {
      if (r.rev && r.rev !== had.rev && liveData === had) { liveData = null; guideData = null; if (onLive() && !Player.isOpen()) rerender(); }
    }).catch(() => {});
  }
  route(); scrollTo(0, 0);
});
/* #/play/<id>: the box's Home pressed Resume (or a Continue watching tile). The title's own page goes underneath, and
   the video starts at once (the box's start card first): Back from the video goes back to Home. */
function playFromHash(id) {
  const it = byId.get(id), owner = it && (it.show || it);
  history.replaceState(null, "", !it ? "#/" : it.kind === "episode" ? "#/show/" + encodeURIComponent(owner.id) : "#/movie/" + encodeURIComponent(it.id));
  if (it && window.SofaBox) BoxCard.show({ label: "STARTING", title: owner.name || it.title });   // (before the page draws)
  route(false);
  if (it) Player.open(it, null, { home: true });
}
window.sofaRouteNow = () => route();      // the box sets the address and draws it at once, before the tab comes forward

/* ---------- interactions ---------- */
document.addEventListener("click", e => {
  const t = e.target.closest("[data-tools],[data-clear-filters],[data-lang-filter],[data-live-peek],[data-ep-details],[data-slide],[data-intros-recheck],[data-manage],[data-machine-test],[data-drive-use],[data-place-remove],[data-start-here],[data-new-pictures],[data-empty-deleted],[data-free-space],[data-retry-details],[data-adult-nav],[data-adult-age],[data-keep-tab],[data-keep-save],[data-preview-sound],[data-keep],[data-atop],[data-top-site],[data-asort],[data-afilter],[data-aview],[data-adult-play],[data-like],[data-download],[data-surprise],[data-pair-profile],[data-session-end],[data-forget],[data-seen],[data-wipe-logs],[data-trailer-sound],[data-trailer-replay],[data-redo-damaged],[data-add-link],[data-send-files],[data-dl-retry],[data-dl-cancel],[data-dl-clear],[data-dl-install],[data-enable-adult],[data-conv-retry],[data-conv-cancel],[data-conv-all],[data-conv-clear],[data-update],[data-user-adult],[data-user-kids],[data-dupes],[data-kids-title],[data-act-kind],[data-key-clear],[data-fix],[data-msort],[data-adult-tab],[data-play-start],[data-srv-tab],[data-mlike],[data-mplay],[data-mplay-one],[data-mplay-list],[data-mshuffle-list],[data-station],[data-mtab],[data-play-mv],[data-guest-clear],[data-play],[data-watched],[data-season],[data-sort],[data-nudge],[data-season-watched],[data-dismiss],[data-admin],[data-setting],[data-user-pass],[data-user-del],[data-live],[data-live-look],[data-rec-now],[data-fav],[data-group],[data-era],[data-preset],[data-live-remove],[data-live-down],[data-live-check],[data-share-setting],[data-share-new],[data-copy],[data-share-title]");
  if (!t) return;
  if (t.dataset.fix) { fixDialog(t.dataset.fix); return; }
  if (t.dataset.shareTitle) {                   // Share on a title's page (or Stop sharing in Server → Sharing)
    const id = t.dataset.shareTitle, on = t.dataset.on ? t.dataset.on === "1" : t.getAttribute("aria-pressed") !== "true";
    api("/api/admin/sharing", { item: { id, on } }).then(async r => {
      LIB.shared = r.titles.map(x => x.id); LIB.share = { on: r.on, all: r.all };
      if (location.hash.startsWith("#/server")) loadAdmin(); else rerender();
      toast(on ? (r.on ? "Shared: anyone with the share link can watch it." : "Shared. Switch the public library on in Server → Sharing to send the link.") : "Not shared any more.");
    }).catch(e => toast(e.message));
    return;
  }
  if (t.dataset.manage) { manageDialog(t.dataset.manage); return; }
  if (t.dataset.newPictures) { if (confirm("Take new pictures from the videos for the whole library? Only pictures Sofa took itself are replaced; covers stay. It runs in the background.")) adminAction(async () => { await api("/api/admin/pictures", {}); toast("Taking new pictures in the background. They appear as they're ready."); }); return; }
  if (t.dataset.driveUse !== undefined) { useDriveDialog(t.dataset.driveUse, t.dataset.driveName, t.dataset.driveExisting); return; }
  if (t.dataset.startHere) { if (confirm("Only if that drive isn't coming back, or the library is in the same place without it now. Sofa uses the folders there as they are, makes the ones that are missing, and lets go of what it kept for titles that aren't in them.")) adminAction(() => api("/api/admin/storage", { start_here: t.dataset.startHere })); return; }
  if (t.dataset.placeRemove) { if (confirm("Stop using this drive for the library? Nothing on it is deleted; its shows and movies just leave the library.")) adminAction(() => api("/api/admin/storage", { remove: t.dataset.placeRemove })); return; }
  if (t.dataset.machineTest) { adminAction(async () => { await api("/api/admin/machine", {}); toast("Testing… it takes about half a minute; this page shows the result."); }); return; }
  if (t.dataset.freeSpace) { if (confirm("Delete Sofa's own resized pictures, scrubbing previews and hover clips? Your media isn't touched; they're made again as needed.")) adminAction(async () => { await api("/api/admin/cache", { free: true }); toast("Space freed."); }); return; }
  if (t.dataset.retryDetails) { adminAction(async () => { const r = await api("/api/admin/cache", { retry_details: true }); toast("Looking again for " + plural(r.forgotten, "title") + " Sofa found nothing about."); }); return; }
  if (t.dataset.emptyDeleted) { if (confirm("Empty the Deleted folder? The videos in it are gone for good after this.")) adminAction(async () => { await api("/api/admin/deleted", { empty: true }); toast("The Deleted folder is empty."); }); return; }
  if (t.dataset.slide) { showSlide(+t.dataset.slide); startHero(); return; }
  if (t.dataset.introsRecheck) { if (confirm("Listen to every season again? Intros you marked by hand are kept.")) adminAction(() => api("/api/admin/intros", {})); return; }
  if (t.dataset.dlRetry) { adminAction(() => api("/api/admin/downloads", { retry: t.dataset.dlRetry })); return; }
  if (t.dataset.dlCancel) { adminAction(() => api("/api/admin/downloads", { cancel: t.dataset.dlCancel })); return; }
  if (t.dataset.dlClear) { adminAction(() => api("/api/admin/downloads", { clear: true })); return; }
  if (t.dataset.dlInstall) { t.disabled = true; t.textContent = "Installing…"; adminAction(() => api("/api/admin/downloads", { install_ytdlp: true })); return; }
  if (t.dataset.enableAdult) { adminAction(async () => { await api("/api/admin/users/" + session.user.id + "/adult", { on: true }); await boot(); location.hash = "#/adult"; }); return; }
  if (t.dataset.convRetry) { adminAction(() => api("/api/admin/convert", { retry: t.dataset.convRetry })); return; }
  if (t.dataset.convCancel) { adminAction(() => api("/api/admin/convert", { cancel: t.dataset.convCancel })); return; }
  if (t.dataset.convAll) { t.disabled = true; t.textContent = "Queueing…"; adminAction(async () => { const r = await api("/api/admin/convert", { all: true }); toast(plural(r.queued, "file") + " queued for converting."); }); return; }
  if (t.dataset.convClear) { adminAction(() => api("/api/admin/convert", { clear: true })); return; }
  if (t.dataset.update === "check") { t.disabled = true; t.textContent = "Checking…"; adminAction(() => api("/api/admin/update", { check: true })); return; }
  if (t.dataset.update === "install") {
    if (!confirm("Update Sofa now? Anyone watching will be interrupted for about a minute while it restarts. Your media and settings are not touched.")) return;
    t.disabled = true; t.textContent = "Starting…"; adminAction(() => api("/api/admin/update", { install: true })); return;
  }
  if (t.dataset.dupes) {
    const all = t.dataset.dupes === "*";
    if (all && !confirm("Keep the best copy of each and put the others in Deleted?")) return;
    t.disabled = true;
    api("/api/admin/duplicates", all ? { all: true } : { keys: [t.dataset.dupes] })
      .then(r => { toast(r.copies ? r.copies + (r.copies === 1 ? " spare copy" : " spare copies") + " in Deleted (" + bytes(r.freed) + "). Empty Deleted when you're sure." : "Nothing to do."); loadAdmin(); })
      .catch(e => { t.disabled = false; toast(e.message); });
    return;
  }
  if (t.dataset.userKids) { const on = t.getAttribute("aria-checked") !== "true"; adminAction(() => api("/api/admin/users/" + t.dataset.userKids + "/kids", { on }).then(() => { session.kids_profiles = session.kids_profiles || on; })); return; }
  if (t.dataset.kidsTitle) {
    const id = t.dataset.kidsTitle, on = t.getAttribute("aria-pressed") !== "true";
    api("/api/admin/kids", { id, allow: on }).then(async () => { await reloadLibrary(); rerender(); toast(on ? "Kids profiles can watch this now." : "Kids profiles won't see this."); }).catch(e => toast(e.message));
    return;
  }
  if (t.dataset.userAdult) { const on = t.getAttribute("aria-checked") !== "true"; adminAction(async () => { await api("/api/admin/users/" + t.dataset.userAdult + "/adult", { on }); if (+t.dataset.userAdult === session.user.id) boot(); }); return; }
  if (t.dataset.actKind) { activityKind = t.dataset.actKind; rerender(); return; }
  if (t.dataset.keyClear) { if (confirm("Remove this key?")) adminAction(() => api("/api/admin/settings", { [t.dataset.keyClear]: "" })); return; }
  if (t.dataset.msort) { prefs.set("msort", t.dataset.msort); rerender(); focusShown(`[data-msort="${t.dataset.msort}"]`); return; }
  if (t.dataset.adultTab) { location.hash = "#/adult/" + t.dataset.adultTab; return; }
  if (t.dataset.adultNav) { location.hash = "#/adult/" + t.dataset.adultNav.split("/").map(encodeURIComponent).join("/"); return; }
  if (t.dataset.previewSound !== undefined) { prefs.set("trailerSound", !clipSound()); rerender(); const b = $("[data-preview-sound]"); if (b) b.focus(); return; }
  if (t.dataset.asort) { prefs.set("asort", t.dataset.asort); rerender(); return; }
  if (t.dataset.keepTab) { location.hash = "#/free/" + t.dataset.keepTab; return; }
  if (t.dataset.keepSave) {
    t.disabled = true;
    api("/api/free/save", { kind: t.dataset.keepSave, id: t.dataset.id, only: t.dataset.only ? [t.dataset.only] : undefined }).then(r => {
      KEEP.status = r.status;
      toast(r.queued ? (t.dataset.keepSave === "show" ? `Saving ${plural(r.queued, "episode")} into Shows.` : "Saving it into Movies.") : "It's saved already.");
      rerender(); keepWatch();
    }, e => { t.disabled = false; toast(e.message); });
    return;
  }
  if (t.dataset.adultAge) {
    api("/api/adult/age", { ok: true }).then(async () => { await boot(); location.hash = "#/adult"; route(); }, err => toast(err.message));
    return;
  }
  if (t.dataset.atop) { prefs.set("atop", t.dataset.atop); rerender(); const b = $(`[data-atop="${t.dataset.atop}"]`); if (b) b.focus(); return; }
  if (t.dataset.topSite) {
    const turnOn = t.getAttribute("aria-pressed") !== "true";
    api("/api/admin/adult-sites", { site: t.dataset.topSite, on: turnOn }).then(async d => { aTop.sites = d.sites; aTop.lists.clear(); aTop.kept = null; session.adult_top = d.sites.some(x => x.on); rerender(); }, e => alertBox(e.message));
    return;
  }
  if (t.dataset.keep) {
    e.preventDefault();
    const [site, id] = t.dataset.keep.split(":"), keep = t.getAttribute("aria-pressed") !== "true";
    api("/api/adult/kept", { site, id, keep }).then(async () => {
      try { aTop.kept = await api("/api/adult/kept"); } catch (err) {}
      document.querySelectorAll(`[data-keep="${t.dataset.keep}"]`).forEach(b => { b.setAttribute("aria-pressed", keep); b.textContent = keep ? "♥ Kept" : b.classList.contains("keep-btn") ? "♡ Keep" : "♡ Keep the link"; });
      toast(keep ? "Kept: the link, not the video." : "Let go.");
      if (location.hash.startsWith("#/adult/kept")) rerender();
    }, err => toast(err.message));
    return;
  }
  if (t.dataset.aview) { prefs.set("aview", t.dataset.aview); rerender(); const b = $(`[data-aview="${t.dataset.aview}"]`); if (b) b.focus(); return; }
  if (t.dataset.afilter) { aFilter[t.dataset.afilter] = t.dataset.v; rerender(); const b = [...document.querySelectorAll(`[data-afilter="${t.dataset.afilter}"]`)].find(x => x.dataset.v === t.dataset.v); if (b) b.focus(); return; }
  if (t.dataset.adultPlay) {
    const list = t.dataset.adultPlay === "shuffle" ? adultList.slice().sort(() => Math.random() - 0.5) : adultList.slice();
    if (list.length) Player.open(list[0], list); return;
  }
  if (t.dataset.like) { toggleFav(t.dataset.like, t); return; }
  if (t.dataset.trailerSound) {
    const v = $("video.trailer") || $("video.hero-clip.on"); if (!v) return;
    v.muted = !v.muted; prefs.set("trailerSound", !v.muted); trailerSoundBtn(v);
    if (!v.muted) soloSound(v);
    return;
  }
  if (t.dataset.trailerReplay) { t.hidden = true; startTrailer(true); return; }
  if (t.dataset.wipeLogs) {
    if (!confirm("Erase every log Sofa has kept, here and in the backups? This can't be undone.")) return;
    t.disabled = true;
    api("/api/admin/privacy", { wipe: true }).then(r => { toast("All logs are erased" + (r.backups ? ", in " + plural(r.backups, "backup") + " too." : ".")); loadAdmin(); })
      .catch(e => { t.disabled = false; toast(e.message); });
    return;
  }
  if (t.dataset.sendFiles) { sendFilesDialog(t.dataset.sendFiles === "adult"); return; }
  if (t.dataset.redoDamaged) {
    t.disabled = true;
    api("/api/admin/convert", { redo_damaged: true }).then(() => toast("Looking for them. They show under Converting in a moment.")).catch(e => toast(e.message));
    return;
  }
  if (t.dataset.langFilter !== undefined) { langFilter = t.dataset.langFilter; rerender(); const b = $(`[data-lang-filter="${langFilter}"]`); if (b) b.focus(); return; }
  if (t.dataset.epDetails) {                         // an episode's file, under its row (asked for when opened)
    const row = t.closest(".episode"), open = row.nextElementSibling && row.nextElementSibling.matches(".file-details") ? row.nextElementSibling : null;
    t.setAttribute("aria-expanded", String(!open));
    if (open) open.remove(); else { row.insertAdjacentHTML("afterend", detailsBox(t.dataset.epDetails)); loadDetails(row.nextElementSibling); }
    return;
  }
  if (t.dataset.seen) { seenFilter = SEEN[t.dataset.seen] ? t.dataset.seen : "all"; rerender(); const b = $(`[data-seen="${t.dataset.seen}"]`); if (b) b.focus(); return; }
  if (t.dataset.pairProfile) {
    api("/api/pair/approve", { code: t.dataset.pairCode, profile: +t.dataset.pairProfile })
      .then(() => { $("#pairBody").innerHTML = `<p><b>Done.</b> The TV signs in by itself in a moment.</p><p><a class="btn" href="#/">Back to Home</a></p>`; })
      .catch(e => toast(e.message));
    return;
  }
  if (t.dataset.sessionEnd) {
    if (!confirm("Sign this device out?")) return;
    adminAction(() => api("/api/admin/sessions", { id: t.dataset.sessionEnd }));
    return;
  }
  if (t.dataset.tools !== undefined) { toolsOpen = !toolsOpen; rerender(); focusShown("[data-tools]"); return; }
  if (t.dataset.clearFilters !== undefined) { pageFilter = ""; seenFilter = "all"; langFilter = ""; rerender(); focusShown("#pageFilter"); return; }
  if (t.dataset.surprise) {                 // something you haven't watched, from what's on this page
    const hash = decodeURIComponent(location.hash.replace(/^#\/?/, "")).split("/"), genre = hash.slice(1).join("/");
    const all = t.dataset.surprise === "shows" ? shows : movies, gm = genreMap(all);
    const pool = applyFilters(genre && gm.has(genre) ? gm.get(genre) : all);
    const fresh = pool.filter(x => seenState(x) === "new"), pick = (fresh.length ? fresh : pool)[Math.floor(Math.random() * (fresh.length || pool.length))];
    if (!pick) { toast("Nothing here to pick from."); return; }
    location.hash = (pick.seasons ? "#/show/" : "#/movie/") + encodeURIComponent(pick.id);
    return;
  }
  if (t.dataset.download) { downloadDialog(t.dataset.download); return; }
  if (t.dataset.forget) {
    const x = byId.get(t.dataset.forget); if (!x) return;
    forget(x); closePop(); rerender();
    toast("Removed from Continue watching. It comes back when you watch it again."); return;
  }
  if (t.dataset.addLink) { addLinkDialog(t.dataset.addLink === "adult"); return; }
  if ((t.dataset.play || t.dataset.playStart) && Screens.target()) { e.preventDefault(); closePop(); Screens.play(t.dataset.play || t.dataset.playStart, !!t.dataset.playStart); return; }
  if (t.dataset.playStart) { setProgress(t.dataset.playStart, null, true); Player.open(byId.get(t.dataset.playStart)); return; }
  if (t.dataset.srvTab) { location.hash = "#/server/" + t.dataset.srvTab; return; }
  if (t.dataset.mlike) { e.stopPropagation(); setLike(t.dataset.mlike, !likes.has(t.dataset.mlike)); return; }
  if (t.dataset.mplay) { const ids = t.closest("[data-list]").dataset.list.split(","); MusicPlayer.play(ids, +t.dataset.idx); return; }
  if (t.dataset.mplayOne) { MusicPlayer.play([t.dataset.mplayOne], 0); return; }
  if (t.dataset.mplayList) { MusicPlayer.play(listFor(t.dataset.mplayList), 0, (mById.get(t.dataset.mplayList) || {}).title || (mById.get(t.dataset.mplayList) || {}).name || ""); return; }
  if (t.dataset.mshuffleList) { const ids = listFor(t.dataset.mshuffleList).sort(() => Math.random() - 0.5); MusicPlayer.play(ids, 0, "Shuffle"); return; }
  if (t.dataset.station) { startStation(t.dataset.station); return; }
  if (t.dataset.mtab) { location.hash = "#/music/" + t.dataset.mtab; return; }
  if (t.dataset.playMv) { Player.open(mById.get(t.dataset.playMv)); return; }
  if (t.dataset.guestClear) { if (confirm("Clear everything guests have watched and liked, and sign current guests out?")) adminAction(async () => { await api("/api/admin/guest/clear", {}); toast("Cleared. Guests start afresh."); }); return; }
  if (t.dataset.live) {
    const list = t.closest(".lv-b") ? liveData.channels.filter(c => !c.archive) : liveList();
    Player.openLive(list.find(c => c.id === t.dataset.live) || liveData.channels.find(c => c.id === t.dataset.live), list); return;
  }
  if (t.dataset.liveLook) {
    prefs.set("liveLook", t.dataset.liveLook); liveOpened = false; dialShown = null; rerender();
    const b = $(`[data-live-look="${CSS.escape(t.dataset.liveLook)}"]`); if (b && TV) b.focus({ preventScroll: true });
    return;
  }
  if (t.dataset.recNow) {
    const c = liveData.channels.find(x => x.id === t.dataset.recNow);
    if (c) dvrDo({ now: c.id }, r => r.recording.state === "conflict" ? "It can't record now: " + r.recording.why
      : "Recording " + r.recording.title + " until " + hhmm(r.recording.stop) + ".");
    return;
  }
  if (t.dataset.fav) {
    const c = liveData.channels.find(x => x.id === t.dataset.fav); c.fav = !c.fav;
    api("/api/live/favorite/" + c.id, { on: c.fav }).catch(() => {});
    t.setAttribute("aria-pressed", c.fav);              // (it stays in view where it is; the Favorites tab follows later)
    t.setAttribute("aria-label", c.fav ? "Remove from favorites" : "Add to favorites");
    return;
  }
  if (t.dataset.liveDown) { prefs.set("liveShowDown", t.dataset.liveDown === "1"); liveData = null; rerender(); return; }
  if (t.dataset.liveCheck) {
    adminAction(async () => { await api("/api/admin/live", { check: true }); toast("Sofa is looking at the channels now. It takes a while: a few at a time."); });
    return;
  }
  if (t.dataset.group) {
    liveGroup = t.dataset.group; liveQuery = ""; prefs.set(liveAdult ? "liveGroupX" : "liveGroup", liveGroup); dialShown = null; rerender();
    const b = $(`#dial .lv-cats [data-group="${CSS.escape(liveGroup)}"]`); if (b && TV) b.focus({ preventScroll: true });
    const rows = $("#dRows"); if (rows) rows.scrollTop = 0;
    return;
  }
  if (t.dataset.livePeek) { prefs.set("livePreview", t.dataset.livePeek === "1"); dialShown = null; watchDial(); return; }
  if (t.dataset.era) {
    liveEra = t.dataset.era; liveQuery = ""; prefs.set("liveEra", liveEra); guideShown = null; guideTries = 0; guideOffset = 0; stopPeek(); rerender();
    const tab = $(`[data-era="${CSS.escape(liveEra)}"]`); if (tab && TV && !isGuide()) tab.focus({ preventScroll: true });
    return;
  }
  if (t.dataset.preset) {
    t.disabled = true; t.textContent = "Adding " + t.dataset.name + "…";
    api("/api/admin/live", { add: { name: t.dataset.name, url: t.dataset.preset } })
      .then(r => { liveData = null; liveGroup = "All"; liveAdded(r); if (location.hash.startsWith("#/server")) loadAdmin(); else loadLive(); })
      .catch(ex => alertBox(ex.message));
    return;
  }
  if (t.dataset.liveRemove) { adminAction(async () => { await api("/api/admin/live", { remove: t.dataset.liveRemove }); liveData = null; }); return; }
  if (t.dataset.play) { e.preventDefault(); Player.open(byId.get(t.dataset.play)); }
  else if (t.dataset.watched) { setWatched(t.dataset.watched, !isDone(t.dataset.watched)); rerender(); }
  else if (t.dataset.season) {
    const id = decodeURIComponent(location.hash.replace(/^#\/?show\//, "")).split("|")[0];
    history.replaceState(null, "", "#/show/" + encodeURIComponent(id + "|" + t.dataset.season));
    rerender();
  }
  else if (t.dataset.sort) { prefs.set("sort", t.dataset.sort); rerender(); focusShown(`[data-sort="${t.dataset.sort}"]`); }
  else if (t.dataset.nudge) { const r = t.parentElement.querySelector(".rail"); r.scrollBy({ left: r.clientWidth * 0.85 * t.dataset.nudge, behavior: "smooth" }); }
  else if (t.dataset.seasonWatched) {
    const ids = [...$(".episodes").querySelectorAll("[data-watched]")].map(b => b.dataset.watched);
    const all = ids.every(isDone);
    ids.forEach(id => setWatched(id, !all));
    rerender();
  }
  else if (t.dataset.dismiss) { history.back(); }
  else if (t.dataset.admin === "backup") { t.disabled = true; t.textContent = "Backing up…"; adminAction(() => api("/api/admin/backup", {})); }
  else if (t.dataset.admin === "inbox") { t.disabled = true; t.textContent = "Sorting…"; adminAction(async () => { const r = await api("/api/admin/inbox", {}); toast(r.filed ? plural(r.filed, "file") + " filed." : "Nothing ready to file yet (Sofa waits until copies finish)."); await reloadLibrary(); }); }
  else if (t.dataset.admin === "scan") { t.disabled = true; t.textContent = "Checking…"; adminAction(async () => { await api("/api/admin/scan", {}); await reloadLibrary(); }); }
  else if (t.dataset.setting) {
    const on = t.getAttribute("aria-checked") !== "true";
    if (/^(archive_channels|retro_eras|live_headers|live_check)$/.test(t.dataset.setting)) { liveData = null; guideData = null; }
    adminAction(() => api("/api/admin/settings", { [t.dataset.setting]: on }));
  }
  else if (t.dataset.shareSetting) {
    const on = t.getAttribute("aria-checked") !== "true";
    adminAction(() => api("/api/admin/sharing", { [t.dataset.shareSetting]: on }));
  }
  else if (t.dataset.shareNew) {
    if (confirm("Make a new link? The old one stops working, and everyone watching with it is signed out.")) adminAction(() => api("/api/admin/sharing", { new_link: true }));
  }
  else if (t.dataset.copy) {
    (navigator.clipboard ? navigator.clipboard.writeText(t.dataset.copy) : Promise.reject()).then(() => toast("Copied."), () => prompt("Copy this:", t.dataset.copy));
  }
  else if (t.dataset.userPass) {
    const pw = prompt("New password for " + t.dataset.userName + " (8 or more characters):");
    if (pw) adminAction(async () => { await api("/api/admin/users/" + t.dataset.userPass + "/password", { password: pw }); toast("Saved. " + t.dataset.userName + " signs in with the new password."); });
  }
  else if (t.dataset.userDel) {
    if (confirm("Remove " + t.dataset.userName + "? Their watch history goes too.")) adminAction(() => api("/api/admin/users/" + t.dataset.userDel + "/delete", {}));
  }
});
document.addEventListener("change", e => {
  if (e.target.dataset.newTo !== undefined) { adminAction(async () => { await api("/api/admin/storage", { new_to: e.target.dataset.newTo }); toast("New things go there now."); }); return; }
  if (e.target.id === "reportAdult") { $("#reportLink").href = "/api/admin/report" + (e.target.checked ? "?adult=1" : ""); return; }
  const sel = e.target.closest("[data-setting-select]"); if (!sel) return;
  const v = ["max_transcodes", "dvr_pad_before", "dvr_pad_after"].includes(sel.dataset.settingSelect) ? +sel.value : sel.dataset.settingSelect === "gentle" ? (sel.value === "auto" ? "auto" : sel.value === "on") : sel.value;
  adminAction(async () => { await api("/api/admin/settings", { [sel.dataset.settingSelect]: v }); if (sel.dataset.settingSelect === "theme") { session.theme = v; applyLook(); } });
});
document.addEventListener("submit", e => {
  if (e.target.id === "shareName") {
    e.preventDefault();
    const v = e.target.v.value.trim();
    adminAction(async () => { await api("/api/admin/sharing", { share_title: v }); toast("Saved."); });
    return;
  }
  if (e.target.id === "shareContact") {
    e.preventDefault();
    const v = e.target.v.value.trim();
    adminAction(async () => { await api("/api/admin/sharing", { share_contact: v }); toast("Saved."); });
    return;
  }
  if (e.target.dataset.quietForm) {
    e.preventDefault();
    adminAction(async () => { await api("/api/admin/settings", { quiet_hours: e.target.v.value.trim() }); toast("Saved."); });
    return;
  }
  if (e.target.dataset.keyForm || e.target.dataset.nameForm) {
    e.preventDefault();
    const key = e.target.dataset.keyForm || "name", v = e.target.v.value.trim();
    if (!v) return;
    adminAction(async () => { await api("/api/admin/settings", { [key]: v }); toast(key === "name" ? "Saved." : "Saved. Sofa is looking things up again."); if (key === "name") boot(); });
    return;
  }
  if (e.target.id === "addTuner" || e.target.id === "addGuide") {
    e.preventDefault();
    const f = e.target, err = $(".form-error", f), tuner = f.id === "addTuner";
    err.textContent = tuner ? "Asking it…" : "Adding it…";
    api("/api/admin/tuners", tuner ? { add: f.addr.value.trim() } : { guide_add: f.where.value.trim() })
      .then(() => { f.reset(); err.textContent = ""; liveData = null; guideData = null; toast(tuner ? "Added. Switch it on to bring its channels into Live TV." : "Added. Sofa is reading it now."); loadAdmin(true); })
      .catch(ex => { err.textContent = ex.message; });
    return;
  }
  if (e.target.id === "addList") {
    e.preventDefault();
    const f = e.target, err = $(".form-error", f);
    err.textContent = "Downloading the list…";
    api("/api/admin/live", { add: { name: f.name.value, url: f.url.value, adult: f.adult.checked } })
      .then(r => { f.reset(); err.textContent = ""; liveData = null; liveAdded(r); loadAdmin(true); })
      .catch(ex => { err.textContent = ex.message; });
    return;
  }
  if (e.target.id !== "addUser") return;
  e.preventDefault();
  const f = e.target, err = $(".form-error", f);
  api("/api/admin/users", { name: f.name.value, password: f.password.value, admin: f.admin.checked, adult: f.adult.checked })
    .then(() => { f.reset(); err.textContent = ""; loadAdmin(true); })
    .catch(ex => { err.textContent = ex.message; });
});
// (a row scrolling sends this for each step of its glide: only that row is looked at, and its arrows touched only when
// they change; every row on the page, every step, was a Pi 3's press slower)
document.addEventListener("scroll", e => { if (e.target.classList && e.target.classList.contains("rail")) updateNudges(e.target); }, true);
function updateNudges(one) {
  (one ? [one] : document.querySelectorAll(".rail")).forEach(r => {
    const w = r.parentElement, prev = $(".prev", w), next = $(".next", w);
    const atStart = r.scrollLeft < 8, atEnd = r.scrollLeft + r.clientWidth > r.scrollWidth - 8;
    if (prev && prev.disabled !== atStart) prev.disabled = atStart;
    if (next && next.disabled !== atEnd) next.disabled = atEnd;
  });
}
/* The header stays on one line. Until 1.5.53 it didn't on most screens: between 761 and 1180 px wide (a tablet held
   upright) the sections scrolled sideways with no bar to show it, Home alone in sight, and on a laptop an admin's Sign
   out and Theme were past the right edge. Now, while it doesn't fit, it folds a step at a time (sofa.css, data-fit):
   Theme and Sign out (the profile button has both), then search as its button, then the sections past My List under
   More. On a phone the sections are tabs at the bottom; a Sofa Box has its rail. More is lit when the page shown is
   one of its own. */
function fitBar() {
  const bar = $("#bar"), nav = $("#nav"), more = $(".nav-more", nav);
  const room = !nav.hidden && innerWidth > 760 && !document.documentElement.classList.contains("box");
  // (where its last control ends, against where the bar's padding starts: its scrollWidth leaves that padding out)
  const over = () => { const r = bar.getBoundingClientRect(), end = r.right - parseFloat(getComputedStyle(bar).paddingRight);
    return [...bar.children].some(c => c.getBoundingClientRect().right > end + 0.5); };
  let level = 0;
  bar.removeAttribute("data-fit");
  while (room && level < 3 && over()) bar.dataset.fit = ++level;
  const cur = $('a[aria-current="page"]', nav);
  if (more) more.classList.toggle("lit", !!cur && cur !== more && !cur.offsetWidth);
}
let fitFrame = 0;
const fitSoon = () => { cancelAnimationFrame(fitFrame); fitFrame = requestAnimationFrame(fitBar); };
window.addEventListener("resize", () => { updateNudges(); fitSoon(); });
if (document.fonts && document.fonts.ready) document.fonts.ready.then(fitSoon);       // (the words are wider in the real font)
window.addEventListener("scroll", () => { $("#bar").classList.toggle("scrolled", scrollY > 24); }, { passive: true });
document.addEventListener("error", e => {
  const img = e.target;
  if (img.tagName !== "IMG") return;
  const f = img.closest(".frame"); if (f) f.classList.add("noimg");
  img.remove();
}, true);

/* Search as you type: a panel under the box with the best matches and their pictures.
   Enter (or "See all results") opens the full results page. Arrow keys and the remote move through it. */
let searchTimer;
const suggest = document.createElement("div");
suggest.className = "suggest"; suggest.hidden = true; suggest.setAttribute("role", "listbox"); suggest.setAttribute("aria-label", "Suggestions");
document.body.appendChild(suggest);
function closeSuggest() { suggest.hidden = true; suggest.classList.remove("on"); }
function openSuggest(q) {
  const { sh, mv, eps } = searchAll(q);
  const titles = sh.slice(0, 5).concat(mv.slice(0, 5)).sort((a, b) => sh.indexOf(a) + mv.indexOf(a) + 2 - (sh.indexOf(b) + mv.indexOf(b) + 2)).slice(0, 6);
  const row = (href, art, wide, name, sub) => `<a class="sg-item" role="option" href="${esc(href)}">
      <span class="sg-art${wide ? " wide" : ""}">${art ? `<img decoding="async" src="${esc(artSrc(art, 240))}" alt="" loading="lazy">` : `<span class="placeholder" style="--h:${hue(name)}"></span>`}</span>
      <span class="sg-text"><b>${esc(name)}</b><small>${esc(sub)}</small></span></a>`;
  const items = titles.map(x => x.seasons
      ? row("#/show/" + encodeURIComponent(x.id), x.poster, false, x.name, ["Show", years(x), plural(x.regularSeasons, "season")].filter(Boolean).join(" · "))
      : row("#/movie/" + encodeURIComponent(x.id), x.poster, false, x.title, ["Movie", x.year, (x.genres || [])[0]].filter(Boolean).join(" · ")))
    .concat(eps.slice(0, 4).map(ep => row("#/show/" + encodeURIComponent(ep.show.id) + "|" + (ep.kind === "extra" ? "extras" : ep.s),
      ep.thumb || ep.show.backdrop || ep.show.poster, true, title(ep), ep.show.name + " · " + epCode(ep))));
  // (with nothing to show, no "See all results": it led to a page that said the same)
  suggest.innerHTML = items.length ? items.join("") + `<a class="sg-all" href="#/search/${encodeURIComponent(q.trim())}">See all results for "${esc(q.trim())}"</a>`
    : `<p class="sg-none">Nothing matches "${esc(q.trim())}" yet.</p>`;
  const r = $("#searchBox").getBoundingClientRect();
  const w = Math.min(440, innerWidth - 24);
  suggest.style.cssText = `top:${r.bottom + 8}px;left:${Math.max(12, Math.min(innerWidth - w - 12, r.right - w))}px;width:${w}px`;
  suggest.hidden = false;
  requestAnimationFrame(() => suggest.classList.add("on"));
}
$("#q").addEventListener("input", e => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => { const v = e.target.value; if (v.trim()) openSuggest(v); else closeSuggest(); }, 120);
});
$("#q").addEventListener("focus", e => { if (e.target.value.trim()) openSuggest(e.target.value); });
$("#q").addEventListener("keydown", e => {
  if (e.key === "Enter" && e.target.value.trim()) { e.preventDefault(); closeSuggest(); location.hash = "#/search/" + encodeURIComponent(e.target.value.trim()); }
  else if (e.key === "Escape") { closeSuggest(); }
  else if (e.key === "ArrowDown" && !suggest.hidden) { e.preventDefault(); e.stopPropagation(); const f = $("a", suggest); if (f) f.focus(); }
});
suggest.addEventListener("keydown", e => {
  const items = [...suggest.querySelectorAll("a")], i = items.indexOf(document.activeElement);
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault(); e.stopPropagation();
    const next = i + (e.key === "ArrowDown" ? 1 : -1);
    if (next < 0) $("#q").focus(); else if (items[next]) items[next].focus();
  } else if (e.key === "Escape" || e.key === "Backspace") { e.preventDefault(); e.stopPropagation(); closeSuggest(); $("#q").focus(); }
});
suggest.addEventListener("click", e => { if (e.target.closest("a")) setTimeout(closeSuggest, 0); });
document.addEventListener("pointerdown", e => { if (!suggest.hidden && !suggest.contains(e.target) && !$("#searchBox").contains(e.target)) closeSuggest(); });
window.addEventListener("hashchange", closeSuggest);
$("#lookBtn").addEventListener("click", () => appearanceDialog());
if (window.SofaBox) {                     // on the Sofa box, its own settings are in the menu
  const a = document.createElement("a"); a.href = "#/box"; a.dataset.nav = "box"; a.className = "nav-extra";
  a.innerHTML = "<span>Box</span>"; $("#nav .nav-more").before(a);
  if (!/^(127\.0\.0\.1|localhost)(:|$)/.test(location.host)) {     // Sofa at its own address on the box: the box's Settings
    a.addEventListener("click", e => { e.preventDefault(); boxGo("settings"); });
  }
}
function boxGo(to) {                       // the box's home screen, at its Settings or its server chooser
  fetch("/box/api/sofa/chooser", { method: "POST", headers: { "Content-Type": "application/json", "X-Sofa-Box": "1" }, body: JSON.stringify({ to }) }).catch(() => {});
}
/* Servers: the Sofas (and others) this device knows. On the box it's the box's list; elsewhere this
   browser keeps one, and picking a server opens it. */
function knownServers() {
  const here = { url: location.origin, name: session.name, here: true };
  const list = (prefs.get("servers", []) || []).filter(x => x && x.url && x.url !== location.origin);
  return [here].concat(list);
}
function rememberServer() {
  if (window.SofaBox || !session || !session.user) return;
  const list = (prefs.get("servers", []) || []).filter(x => x.url !== location.origin);
  prefs.set("servers", [{ url: location.origin, name: session.name, share: !!session.user.visitor }].concat(list).slice(0, 12));
}
function serversDialog() {
  const box = !!(window.SofaBox && NATIVE && NATIVE.servers);
  let list = [];
  try { list = box ? JSON.parse(NATIVE.servers() || "[]") : knownServers(); } catch (e) { list = []; }
  const KIND = { sofa: "Sofa", jellyfin: "Jellyfin", emby: "Emby", plex: "Plex" }, WHERE = { home: "At home", internet: "On the internet", box: "On this box" };
  const rows = list.map((x, i) => `<button class="server-row${x.current || x.here ? " on" : ""}" data-server="${i}">
      <span class="server-ic">${esc((x.name || "?").charAt(0).toUpperCase())}</span>
      <span><b>${esc(x.name || x.url)}</b><small>${box ? esc((KIND[x.kind] || "") + " · " + (WHERE[x.where] || "")) : esc(x.url.replace(/^https?:\/\//, ""))}</small></span>
      ${x.current || x.here ? `<i class="pill">Watching</i>` : ""}</button>`).join("");
  const d = openDialog(`<h2>Servers</h2><p class="hint">${box ? "The servers this box plays from. Picking one opens it; you stay signed in to each." : "Sofa servers you've opened on this device. Paste a share link or an address to add one."}</p>
    <div class="server-list">${rows}</div>
    ${box ? `<div class="actions"><button class="btn primary" data-servers-box="1">Add or change servers</button><button class="btn ghost" data-dismiss="1">Close</button></div>`
      : `<form class="inline-form" id="addServer"><label class="field"><span>Address or share link</span><input name="v" placeholder="https://sofa.example.com/s/…" autocomplete="off" spellcheck="false"></label>
        <button class="btn" type="submit">Open</button></form><div class="actions"><button class="btn ghost" data-dismiss="1">Close</button></div>`}`);
  d.addEventListener("click", e => {
    const b = e.target.closest("[data-server]");
    if (b) {
      const x = list[+b.dataset.server];
      if (x.current || x.here) { closeDialog(); return; }
      if (box) { NATIVE.choose(x.id); closeDialog(); } else location.href = x.share ? x.url + "/" : x.url;
      return;
    }
    if (e.target.closest("[data-servers-box]")) { closeDialog(); boxGo("sofa"); }
  });
  const f = $("#addServer", d);
  if (f) f.addEventListener("submit", e => {
    e.preventDefault();
    let v = f.v.value.trim(); if (!v) return;
    if (!/^https?:\/\//i.test(v)) v = (/^(\d|localhost)/.test(v) ? "http://" : "https://") + v;
    let u; try { u = new URL(v); } catch (err) { toast("That doesn't look like an address."); return; }
    const list2 = (prefs.get("servers", []) || []).filter(x => x.url !== u.origin);
    prefs.set("servers", [{ url: u.origin, name: u.hostname }].concat(list2).slice(0, 12));
    location.href = u.href;
  });
  const first = $(".server-row", d); if (first) first.focus();
}
async function signOut() {
  const visitor = session && session.user && session.user.visitor;
  if (window.SofaBox) prefs.set("boxSignIn", Date.now());      // (a box: the sign-in screen next, not straight back as Guest)
  await api("/api/logout", {}).catch(() => {});
  if (visitor) { location.href = "/?signin=1"; return; }      // from the public library to the sign-in page
  location.hash = "#/"; boot();
}
$("#signOut").addEventListener("click", signOut);

function dialog(html) {
  openDialog(`${html}<div class="actions"><button class="btn primary" data-dismiss="1">OK</button></div>`);
}
/* A dialog layer: Back, Escape, the scrim and any [data-dismiss] close it. Returns the dialog box. */
function openDialog(html, wide) {
  history.pushState({ sofaLayer: "dialog" }, "");
  const d = document.createElement("div");
  d.className = "dialog-scrim";
  d.innerHTML = `<div class="dialog${wide ? " wide" : ""}" role="dialog" aria-modal="true">${html}</div>`;
  d.addEventListener("click", e => { if (e.target === d) history.back(); });
  document.body.appendChild(d);
  const f = $("input, [data-dismiss], button", d); if (f) f.focus();
  return $(".dialog", d);
}
function closeDialog() { if (document.querySelector(".dialog-scrim")) history.back(); }
/* Links out of Sofa, on a TV. A TV has no browser to come back from (the Fire TV app, a Sofa Box, a TV's own browser):
   a link to another site (the EdgeVenture.uk credit, GitHub, where to get a key) shows its address and a QR code to
   open it on a phone instead. The Fire TV app sends here any page that tries to leave Sofa by itself. */
function outsideLink(url) {
  const d = openDialog(`<h2>Open it on your phone</h2>
    <p>Point your phone's camera at the code, or type the address.</p>
    <div class="out-link"><div class="qr" data-url="${esc(url)}"></div><code>${esc(url.replace(/^https?:\/\//, "").replace(/\/$/, ""))}</code></div>
    <div class="actions"><button class="btn primary" data-dismiss="1">OK</button></div>`);
  drawQr($(".qr", d));
}
window.sofaExternal = url => { if (/^https?:\/\//i.test(url)) outsideLink(url); };
document.addEventListener("click", e => {
  if (!TV && !window.SofaBox) return;
  const a = e.target.closest("a[href]"); if (!a) return;
  let u; try { u = new URL(a.getAttribute("href"), location.href); } catch (err) { return; }
  if (!/^https?:$/.test(u.protocol) || u.origin === location.origin) return;
  e.preventDefault();
  outsideLink(u.href);
}, true);
let toastTimer = 0;
window.SofaToast = msg => toast(msg);           // for the Sofa box agent
function toast(msg) {
  let t = $("#toast");
  if (!t) { t = document.createElement("div"); t.id = "toast"; t.className = "toast"; t.setAttribute("role", "status"); }
  const host = document.fullscreenElement || document.body;   // (full screen shows only the player: it goes in there)
  if (t.parentNode !== host) host.appendChild(t);
  t.textContent = msg; t.classList.add("on");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("on"), 4200);
}

/* ---------- fixing a show's or movie's details (admins) ---------- */
function fixDialog(id) {
  const entry = byId.get(id); if (!entry) return;
  const isShow = !!entry.seasons;
  const d = openDialog(`<h2>${entry.source ? "Fix the details" : "Find the details"}</h2>
    <p>${isShow ? "Search for the show" : "Search for the movie"} and pick the right one. Sofa downloads its artwork and description, and remembers your choice.</p>
    <form class="fix-form"><input name="q" value="${esc(entry.name || entry.title)}" aria-label="Title" autocomplete="off">
      ${isShow ? "" : `<input name="year" value="${esc(entry.year || "")}" placeholder="Year" aria-label="Year" inputmode="numeric" maxlength="4">`}
      <button class="btn primary" type="submit">Search</button></form>
    <div class="fix-results" aria-live="polite"><p class="count">Searching…</p></div>
    <div class="actions"><button class="btn" data-fix-title="1">Just use the title I typed</button>
      <button class="btn ghost" data-fix-none="1">Show no details</button><button class="btn ghost" data-dismiss="1">Cancel</button></div>`, true);
  const form = $(".fix-form", d), box = $(".fix-results", d);
  async function search() {
    box.innerHTML = `<p class="count">Searching…</p>`;
    try {
      const r = await api("/api/admin/match?id=" + encodeURIComponent(id) + "&q=" + encodeURIComponent(form.q.value) + (form.year ? "&year=" + encodeURIComponent(form.year.value) : ""));
      const tip = !isShow && !r.keys.tmdb ? `<p class="hint">Tip: add a free TMDB key on the Server page (Settings) for the best movie artwork.</p>` : "";
      box.innerHTML = r.results.length ? `<ul class="picks">${r.results.map(x => `<li><button data-pick-src="${esc(x.source)}" data-pick-id="${esc(x.id)}">
        <span class="pk-art">${x.poster ? `<img decoding="async" src="${esc(x.poster)}" alt="" referrerpolicy="no-referrer" loading="lazy">` : ""}</span>
        <span class="pk-text"><b>${esc(x.title)}</b><span>${esc([x.year, x.detail].filter(Boolean).join(" · "))}</span></span></button></li>`).join("")}</ul>${tip}`
        : `<p class="count">Nothing found for "${esc(form.q.value)}". Try fewer words, or another spelling.</p>${tip}`;
    } catch (e) { box.innerHTML = `<p class="form-error">${esc(e.message)}</p>`; }
  }
  async function send(body) {
    try {
      await api("/api/admin/match", Object.assign({ id }, body));
      closeDialog(); toast("Saved. New details and artwork appear in a few seconds.");
      setTimeout(reloadLibrary, 3500); setTimeout(reloadLibrary, 9000);
    } catch (e) { box.innerHTML = `<p class="form-error">${esc(e.message)}</p>`; }
  }
  form.addEventListener("submit", e => { e.preventDefault(); search(); });
  d.addEventListener("click", e => {
    const t = e.target.closest("[data-pick-src],[data-fix-title],[data-fix-none]"); if (!t) return;
    if (t.dataset.pickSrc) send({ pick: { source: t.dataset.pickSrc, id: t.dataset.pickId } });
    else if (t.dataset.fixTitle) send({ title: form.q.value, year: form.year ? form.year.value : "" });
    else send({ none: true });
  });
  search();
}

/* ---------- "Who's watching?": profiles ---------- */
const avatar = (p, id) => `<span class="av av-${(p.avatar || 0) % 8}"${id ? ` id="${id}"` : ""} aria-hidden="true">${esc((p.name || "?").trim().charAt(0).toUpperCase())}</span>`;
$("#whoBtn").addEventListener("click", () => session.profiles && !session.user.visitor ? profilePicker(false) : accountDialog());
$("#castBtn").addEventListener("click", () => Screens.choose());
/* On a TV the header has room only for the avatar: Theme and Sign out are behind it. */
function accountDialog() {
  const v = session.user.visitor, share = session.share || {};
  const d = openDialog(`<h2>${esc(v ? share.title : session.user.name)}</h2>${v ? `<p class="hint">A public library: what's shared here, for anyone with the link.</p>` : ""}
    <div class="actions"><button class="btn" data-pick-theme="1">Theme</button>${Together.offered() ? `<button class="btn" data-pick-room="1">Watch together</button>` : ""}<button class="btn" data-pick-servers="1">Servers</button>${v && !share.home ? "" : `<button class="btn" data-sign-out="1">${v ? "Sign in" : session.user.guest ? "Leave" : "Sign out"}</button>`}
      <button class="btn ghost" data-dismiss="1">Close</button></div>`);
  d.addEventListener("click", e => {
    if (e.target.closest("[data-pick-servers]")) { closeDialog(); setTimeout(serversDialog, 60); }
    else if (e.target.closest("[data-pick-theme]")) { closeDialog(); setTimeout(appearanceDialog, 60); }
    else if (e.target.closest("[data-pick-room]")) { closeDialog(); setTimeout(() => Together.joinDialog(), 60); }
    else if (e.target.closest("[data-sign-out]")) { closeDialog(); signOut(); }
  });
  const f = $("[data-pick-theme]", d); if (f) f.focus();
}
async function profilePicker(auto) {
  let r;
  try { r = await api("/api/profiles"); } catch (e) { if (!auto) toast(e.message); return; }
  sessionStorage.setItem("sofaPicked", "1");
  const d = openDialog(`<div class="gate-inner"><h2>Who's watching?</h2>
    <div class="profiles">${r.profiles.map(p => `<button class="profile" data-profile="${p.id}">
      <span class="tile">${avatar(p)}${p.locked && p.id !== r.me ? `<i class="lock" aria-label="Locked">${icon("i-lock")}</i>` : ""}</span>
      <span class="pname">${esc(p.name)}</span>${p.kids ? `<span class="kids-tag">Kids</span>` : ""}${p.id === r.me ? `<span class="me">Watching now</span>` : ""}</button>`).join("")}</div>
    <div class="actions center"><button class="btn ghost" data-my-profile="1">Your profile: color and PIN</button>
      ${auto ? "" : `${TV ? "" : `<button class="btn ghost" data-go-pair="1">Pair a TV</button>`}<button class="btn ghost" data-pick-theme="1">Theme</button><button class="btn ghost" data-pick-servers="1">Servers</button><button class="btn ghost" data-sign-out="1">${session.user.guest ? "Leave" : "Sign out"}</button><button class="btn ghost" data-dismiss="1">Close</button>`}</div></div>`);
  d.classList.add("gate"); d.parentElement.classList.add("gate-scrim");
  const first = $(`[data-profile="${r.me}"]`, d) || $("[data-profile]", d); if (first) first.focus();
  d.addEventListener("click", e => {
    if (e.target.closest("[data-my-profile]")) { closeDialog(); setTimeout(profileDialog, 60); return; }
    if (e.target.closest("[data-pick-theme]")) { closeDialog(); setTimeout(appearanceDialog, 60); return; }
    if (e.target.closest("[data-pick-servers]")) { closeDialog(); setTimeout(serversDialog, 60); return; }
    if (e.target.closest("[data-sign-out]")) { closeDialog(); signOut(); return; }
    if (e.target.closest("[data-go-pair]")) { closeDialog(); setTimeout(() => { location.hash = "#/pair"; }, 80); return; }
    const b = e.target.closest("[data-profile]"); if (!b) return;
    const p = r.profiles.find(x => x.id === +b.dataset.profile);
    if (p.id === r.me) { closeDialog(); return; }
    if (!p.locked) return switchTo(p, null, d);
    codePrompt(d, p);
  });
}
function codePrompt(d, p) {
  const pin = p.pin;
  $(".gate-inner", d).innerHTML = `<div class="code-head">${avatar(p)}<h2>${esc(p.name)}</h2>
      <p>${pin ? "Type the PIN for this profile." : session.user.kids ? "Leaving a Kids profile needs this profile's password (or set a PIN for it)." : "This profile can see Adult or run the server, so it needs its password."}</p></div>
    ${pin ? `<div class="pin-dots" aria-live="polite">${"<i></i>".repeat(4)}</div>
      <div class="pin-pad">${[1, 2, 3, 4, 5, 6, 7, 8, 9, "", 0, "⌫"].map(k => k === "" ? "<span></span>" : `<button data-key="${k}">${k}</button>`).join("")}</div>`
      : `<form class="code-form"><input type="password" name="code" autocomplete="current-password" aria-label="Password" placeholder="Password"><button class="btn primary">Continue</button></form>`}
    <div class="form-error" role="alert"></div>
    <div class="actions center"><button class="btn ghost" data-back-profiles="1">Back</button></div>`;
  let code = "";
  const dots = () => $(".pin-dots", d) && $(".pin-dots", d).querySelectorAll("i").forEach((i, n) => i.classList.toggle("on", n < code.length));
  const tryCode = async () => {
    const ok = await switchTo(p, code, d);
    if (!ok) { code = ""; dots(); const pd = $(".pin-dots", d); if (pd) { pd.classList.remove("shake"); void pd.offsetWidth; pd.classList.add("shake"); } }
  };
  const press = k => { if (k === "⌫") code = code.slice(0, -1); else if (code.length < 4) code += k; dots(); if (pin && code.length === 4) tryCode(); };
  d.onclick = e => {
    const k = e.target.closest("[data-key]"); if (k) return press(k.dataset.key);
    if (e.target.closest("[data-back-profiles]")) { closeDialog(); setTimeout(() => profilePicker(false), 60); }
  };
  d.onkeydown = e => { if (pin && /^\d$/.test(e.key)) { e.preventDefault(); press(e.key); } else if (pin && e.key === "Backspace") { e.preventDefault(); press("⌫"); } };
  const f = $(".code-form", d);
  if (f) { f.addEventListener("submit", e => { e.preventDefault(); code = f.code.value; tryCode(); }); f.code.focus(); }
  else $("[data-key]", d).focus();
}
async function switchTo(p, code, d) {
  try {
    await api("/api/profiles/switch", { id: p.id, code });
    closeDialog(); location.hash = "#/";
    await boot(); toast("Hi, " + p.name + ".");
    return true;
  } catch (e) { const err = $(".form-error", d); if (err) err.textContent = e.message; return false; }
}
function profileDialog() {
  const u = session.user;
  const d = openDialog(`<h2>Your profile</h2><p>How ${esc(u.name)} looks in "Who's watching?".</p>
    <div class="av-pick" role="group" aria-label="Color">${[0, 1, 2, 3, 4, 5, 6, 7].map(i => `<button data-av="${i}" aria-pressed="${u.avatar === i}" aria-label="Color ${i + 1}">${avatar({ name: u.name, avatar: i })}</button>`).join("")}</div>
    <h3 class="dlg-sub">PIN</h3>
    <p class="hint">${u.admin || u.adult ? "Your profile can see Adult or run the server, so switching to it asks for this PIN (or your password, without one)." : "With a PIN, switching to your profile asks for it."}</p>
    <form class="pin-form"><input name="pin" inputmode="numeric" maxlength="4" pattern="\\d{4}" placeholder="New PIN (4 digits)" aria-label="New PIN">
      <input name="password" type="password" autocomplete="current-password" placeholder="Your password" aria-label="Your password">
      <button class="btn primary">${u.pin ? "Change PIN" : "Set PIN"}</button>${u.pin ? `<button class="btn ghost" type="button" data-clear-pin="1">Remove PIN</button>` : ""}</form>
    <div class="form-error" role="alert"></div>
    <div class="actions"><button class="btn ghost" data-dismiss="1">Done</button></div>`);
  const err = $(".form-error", d), f = $(".pin-form", d);
  d.addEventListener("click", async e => {
    const a = e.target.closest("[data-av]");
    if (a) { try { await api("/api/profile", { avatar: +a.dataset.av }); u.avatar = +a.dataset.av; d.querySelectorAll("[data-av]").forEach(b => b.setAttribute("aria-pressed", b === a)); $("#whoAv").outerHTML = avatar(u, "whoAv"); } catch (ex) { err.textContent = ex.message; } }
    if (e.target.closest("[data-clear-pin]")) {
      try { await api("/api/profile", { pin: "", password: f.password.value }); u.pin = false; closeDialog(); toast("PIN removed."); } catch (ex) { err.textContent = ex.message; }
    }
  });
  f.addEventListener("submit", async e => {
    e.preventDefault();
    try { await api("/api/profile", { pin: f.pin.value, password: f.password.value }); u.pin = true; closeDialog(); toast("PIN saved."); } catch (ex) { err.textContent = ex.message; }
  });
}

/* ---------- managing a title (admins): new pictures, move it, delete it ---------- */
function manageDialog(id) {
  const x = byId.get(id); if (!x) return;
  const isShow = !!x.seasons, name = isShow ? x.name : x.kind === "episode" ? (x.show ? x.show.name + " · " : "") + epCode(x) + " " + title(x) : x.title;
  const owner = isShow ? x.id : x.kind === "episode" ? (x.show || {}).id : x.id;
  const d = openDialog(`<h2>Manage</h2><p class="fileline">${esc(name)}${x.file ? " · " + esc(x.file) : ""}</p>
    <div class="manage-list">
      <button data-m="pictures">${icon("i-image")}<span><b>Take new pictures from the video${isShow ? "s" : ""}</b><small>Replaces pictures Sofa took itself (like ones from the very start). Covers stay.</small></span></button>
      ${isShow ? `<button data-m="ahead">${icon("i-tv")}<span><b>Copies for the TV</b><small>For a box or TV that can't play these files as they are: the episodes are converted ahead, a few at a time, at the lowest priority, and play without waiting. Each goes once it's been watched.</small></span></button>` : ""}
      <button data-m="move">${icon("i-next-arrow")}<span><b>Move ${isShow ? "the whole show" : "it"} somewhere else</b><small>${isShow ? "To Shows or to an Adult category." : "It's in the wrong place, or it's actually a movie, an episode or adult."}</small></span></button>
      ${(isShow || x.kind === "movie") && (LIB.places || []).filter(p => p.connected).length > 1 ? `<button data-m="drive">${icon("i-sofa")}<span><b>Move it to another drive</b><small>Make room here, or keep a whole show on one drive.</small></span></button>` : ""}
      <button data-m="delete" class="danger">${icon("i-trash")}<span><b>Delete ${isShow ? "the whole show" : "it"}</b><small>It goes to the Deleted folder first, so you can still get it back.</small></span></button>
    </div><div class="form-error" role="alert"></div>
    <div class="actions"><button class="btn ghost" data-dismiss="1">Close</button></div>`);
  let ahead = null;                    // the show's copies for the TV: asked for already? (then the button stops them)
  if (isShow) api("/api/admin/ahead/" + encodeURIComponent(x.id)).then(s => {
    ahead = s; const b = $('[data-m="ahead"]', d); if (!b || !s.whole) return;
    b.querySelector("b").textContent = "No more copies for the TV";
    b.querySelector("small").textContent = `${s.ready} ready${s.bytes ? " (" + bytes(s.bytes) + ")" : ""}, ${s.coming} coming. Stopping deletes the copies; the show plays as before.`;
  }).catch(() => {});
  d.addEventListener("click", async e => {
    const b = e.target.closest("[data-m]"); if (!b) return;
    const err = $(".form-error", d);
    if (b.dataset.m === "ahead") {
      try {
        const off = !!(ahead && ahead.whole), r = await api("/api/admin/ahead", off ? { show: x.id, on: false } : { show: x.id });
        closeDialog();
        toast(off ? "The copies for the TV are deleted." : r.queued ? `${plural(r.queued, "episode")} queued. Each plays as it is on the TV once its copy is ready.` : "Every episode is watched or has its copy already.");
      } catch (ex) { err.textContent = ex.message; }
      return;
    }
    if (b.dataset.m === "pictures") {
      try { await api("/api/admin/pictures", { id: owner }); closeDialog(); toast("Taking new pictures. They show up in a minute or two."); [20000, 60000].forEach(t => setTimeout(reloadLibrary, t)); }
      catch (ex) { err.textContent = ex.message; }
    } else if (b.dataset.m === "move") { closeDialog(); setTimeout(() => moveDialog(id), 60); }
    else if (b.dataset.m === "drive") { closeDialog(); setTimeout(() => moveDriveDialog(id), 60); }
    else { closeDialog(); setTimeout(() => deleteDialog(id), 60); }
  });
}
async function relocate(id, target) {
  const x = byId.get(id), back = x && x.adult ? "#/adult" : x && (x.seasons || x.kind === "episode") ? "#/shows" : "#/movies";
  const r = await api("/api/admin/relocate", { id, target });
  closeDialog(); toast(r.message);
  await reloadLibrary();
  const here = location.hash.split("/")[2];
  if (here && !byId.has(decodeURIComponent(here))) location.hash = back; else rerender();
  [8000, 30000].forEach(t => setTimeout(async () => { await reloadLibrary(); if (!Player.isOpen()) rerender(); }, t));
}
function deleteDialog(id) {
  const x = byId.get(id); if (!x) return;
  const name = x.seasons ? x.name : x.kind === "episode" ? epCode(x) + " " + title(x) : x.title;
  const d = openDialog(`<h2>Delete ${x.seasons ? "this show" : "this video"}?</h2>
    <p><b>${esc(name)}</b> goes to the <b>Deleted</b> folder on the server${adminData && adminData.library && adminData.library.folders ? ` (<code>${esc(adminData.library.deleted_folder)}</code>)` : ""}. It's really gone only when you empty that folder (Server, Library).</p>
    <div class="form-error" role="alert"></div>
    <div class="actions"><button class="btn danger" data-really="1">Delete</button><button class="btn ghost" data-dismiss="1">Cancel</button></div>`);
  d.addEventListener("click", async e => {
    if (!e.target.closest("[data-really]")) return;
    try { await relocate(id, { kind: "delete" }); } catch (ex) { $(".form-error", d).textContent = ex.message; }
  });
}
function moveDialog(id) {
  const x = byId.get(id); if (!x) return;
  const isShow = !!x.seasons, ep = x.kind === "episode" ? x : null;
  const cats = (LIB.adult && LIB.adult.categories) || [];
  const kinds = isShow ? [["shows", "Shows"]].concat(session.user.adult ? [["adult", "Adult"]] : [])
    : [["movie", "A movie"], ["episode", "An episode"]].concat(session.user.adult ? [["adult", "Adult"]] : [], [["review", "Needs Review"]]);
  // a show: nothing chosen until you choose (a show moved to Adult by one press of Move it was too easy)
  const first = isShow ? null : x.adult ? "movie" : ep ? "episode" : "movie";
  const catList = [...new Set(cats.concat(isShow ? ["Shows", "Collections"] : ["Movies", "Hentai", "Collections"]))];
  let cat = x.category || (isShow ? "Shows" : "Movies");
  const d = openDialog(`<h2>Move ${isShow ? "the show" : "it"}</h2>
    <p class="fileline">${esc(isShow ? x.name : x.file || x.title)}</p>
    <h3 class="dlg-sub">${isShow ? "Where does it belong?" : "What is it?"}</h3>
    <div class="sorter inline" role="group" aria-label="What it is">${kinds.map(k => `<button type="button" data-kind="${k[0]}" aria-pressed="${k[0] === first}">${k[1]}</button>`).join("")}</div>
    <form class="move-form">
      <div class="mv" data-for="movie"><input name="title" placeholder="Title" aria-label="Movie title" value="${esc(!isShow && !ep ? x.title || "" : "")}">
        <input name="year" placeholder="Year" aria-label="Year" inputmode="numeric" maxlength="4" value="${esc(!isShow && !ep ? x.year || "" : "")}"></div>
      <div class="mv" data-for="episode"><input name="show" list="mvShows" placeholder="Show" aria-label="Show" value="${esc(ep && ep.show ? ep.show.name : "")}">
        <datalist id="mvShows">${shows.map(s => `<option value="${esc(s.name)}">`).join("")}</datalist>
        <input name="season" placeholder="Season" aria-label="Season" inputmode="numeric" value="${esc(ep ? ep.s : "1")}">
        <input name="episode" placeholder="Episode" aria-label="Episode" inputmode="numeric" value="${esc(ep ? ep.e : "")}"></div>
      <div class="mv" data-for="adult"><div class="sorter inline cats" role="group" aria-label="Category">${catList.map(c => `<button type="button" data-cat="${esc(c)}" aria-pressed="${c === cat}">${esc(c)}</button>`).join("")}<button type="button" data-cat="" aria-pressed="false">Another…</button></div>
        <input name="category" placeholder="The new category's name" aria-label="New category" maxlength="40" hidden>
        ${isShow ? "" : `<input name="atitle" placeholder="Title" aria-label="Title" value="${esc(x.title || "")}">`}</div>
      <div class="mv" data-for="shows"><p class="hint">The show's folder moves to Shows, with everything in it.</p></div>
      <div class="mv" data-for="review"><p class="hint">It goes to the Needs Review folder, to sort out by hand.</p></div>
      <div class="form-error" role="alert"></div>
      <div class="actions"><button class="btn primary" type="submit">Move it</button><button class="btn ghost" type="button" data-dismiss="1">Cancel</button></div>
    </form>`);
  const form = $(".move-form", d);
  let kind = first;
  const show = () => { d.querySelectorAll(".mv").forEach(m => m.hidden = m.dataset.for !== kind); d.querySelectorAll("[data-kind]").forEach(b => b.setAttribute("aria-pressed", b.dataset.kind === kind));
    $("button[type=submit]", form).disabled = !kind; };
  show();
  d.addEventListener("click", e => {
    const b = e.target.closest("[data-kind]"); if (b) { kind = b.dataset.kind; show(); }
    const c = e.target.closest("[data-cat]");
    if (c) { cat = c.dataset.cat; d.querySelectorAll("[data-cat]").forEach(x => x.setAttribute("aria-pressed", x === c));
      const other = form.elements.category; other.hidden = !!cat; if (!cat) other.focus(); }
  });
  form.addEventListener("submit", async e => {
    e.preventDefault();
    const f = form.elements, target = { kind };
    if (kind === "movie") Object.assign(target, { title: f.title.value, year: f.year.value });
    if (kind === "episode") Object.assign(target, { show: f.show.value, season: f.season.value, episode: f.episode.value });
    if (kind === "adult") Object.assign(target, { category: cat || f.category.value.trim(), title: f.atitle ? f.atitle.value : "" });
    if (kind === "adult" && !target.category) { $(".form-error", form).textContent = "Pick a category, or type the new one's name."; return; }
    const btn = $("button[type=submit]", form); btn.disabled = true; btn.textContent = "Moving…";
    try { await relocate(id, target); } catch (ex) { $(".form-error", form).textContent = ex.message; btn.disabled = false; btn.textContent = "Move it"; }
  });
}

/* ---------- TV remote: arrow keys move focus to the nearest thing in that direction ---------- */
const FOCUSABLE = "a[href], button:not([disabled]):not([tabindex='-1']), input, select, [tabindex='0'], [data-mplay]";
const ARROWS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
function shown(el) { return !el.closest("[hidden]") && getComputedStyle(el).visibility !== "hidden"; }
function focusables(scope) {
  return [...scope.querySelectorAll(FOCUSABLE)].filter(el => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && shown(el);
  });
}
/* On a Sofa Box, the rail down the left: Left from the page goes to the page you're on there (not whatever is level
   with you), Right goes back to where you were on the page, and choosing in it takes you into the page (route). */
let pageFocus = null;
document.addEventListener("focusin", e => { if (e.target.closest && !e.target.closest(".bar") && e.target.closest("#view")) pageFocus = e.target; });
function railTarget() {
  const bar = $("#bar"), here = bar.querySelector("[data-nav][aria-current='page'], #searchBtn[aria-current]");
  return here && here.getBoundingClientRect().width ? here : bar.querySelector("[data-nav]");
}
/* Move focus to the nearest focusable thing in direction `dir` inside `scope`. True if it moved. Every candidate's place
   is read (one layout), but only the nearest few are checked for being shown: on a Pi 3, asking every card on a page
   for its style made each press slow. `row`: left and right keep to what's level with you while there's anything there
   (the player's: in a wide, short window what's just below can be nearer than the far end of the row you're on). */
function spatialMove(dir, scope, first, row) {
  const els = [...scope.querySelectorAll(FOCUSABLE)], active = document.activeElement;
  if (!els.length) return false;
  const boxed = document.documentElement.classList.contains("box");
  const go = (el, how) => {
    el.focus({ preventScroll: true });
    el.scrollIntoView(how || { block: boxed && !el.closest(".bar") ? "center" : "nearest", inline: "nearest", behavior: TV && !boxed ? "auto" : "smooth" });
    return true;
  };
  if (!active || active === document.body || !els.includes(active)) {
    const f = (first && [...scope.querySelectorAll(first)].find(el => el.getBoundingClientRect().width && shown(el))) || focusables(scope)[0];
    return f ? go(f, { block: "nearest", inline: "nearest" }) : false;
  }
  if (boxed && scope === document) {
    const inBar = active.closest(".bar");
    if (inBar && dir[0] === 1 && pageFocus && pageFocus.isConnected && pageFocus.getBoundingClientRect().width && shown(pageFocus)) return go(pageFocus);
    if (!inBar && dir[0] === -1) {
      const a = active.getBoundingClientRect(), left = els.some(el => { if (el.closest(".bar")) return false;
        const r = el.getBoundingClientRect(); return r.width && r.right <= a.left + 4 && r.bottom > a.top && r.top < a.bottom; });
      if (!left) { const t = railTarget(); if (t) return go(t, { block: "nearest" }); }
    }
  }
  const a = active.getBoundingClientRect(), ax = a.left + a.width / 2, ay = a.top + a.height / 2;
  const scored = [];
  els.forEach(el => {
    if (el === active) return;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) return;
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    const dx = x - ax, dy = y - ay, along = dx * dir[0] + dy * dir[1];
    if (along <= 4) return;
    const off = row && dir[0] && !(r.bottom > a.top && r.top < a.bottom) ? 1e6 : 0;
    scored.push([off + along + Math.abs(dir[0] ? dy : dx) * 2.5, el]);
  });
  scored.sort((p, q) => p[0] - q[0]);
  const best = (scored.find(([, el]) => shown(el)) || [])[1];
  if (!best) return false;
  // smooth, but on TV sticks (slow to scroll); a Sofa Box scrolls smoothly (html.box)
  // (on a Sofa box the row in focus glides to the middle of the screen, as TV apps do; elsewhere just into view)
  return go(best);
}
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && document.querySelector(".dialog-scrim") && !Player.isOpen()) { e.preventDefault(); closeDialog(); return; }
  const dir = ARROWS[e.key];
  if (!dir || Player.isOpen() || e.metaKey || e.ctrlKey || e.altKey) return;
  const active = document.activeElement;
  if (active && (active.tagName === "INPUT" && active.type !== "checkbox" && (dir[0] !== 0 || active.type === "range"))) return;
  document.body.classList.add("tv-nav");
  const scrim = document.querySelector(".dialog-scrim");            // a dialog keeps the remote inside it
  if (spatialMove(dir, scrim || document, scrim ? null : ".hero .btn, .card, .seasons button, .episode .ep-thumb")) e.preventDefault();
});
document.addEventListener("mousedown", () => document.body.classList.remove("tv-nav"));
// "/" goes to search (a keyboard's habit, and a controller's Y on the Sofa box).
document.addEventListener("keydown", e => {
  if (e.key !== "/" || Player.isOpen() || e.metaKey || e.ctrlKey || e.altKey) return;
  const a = document.activeElement;
  if (a && (a.tagName === "INPUT" || a.tagName === "TEXTAREA" || a.tagName === "SELECT" || a.isContentEditable)) return;
  e.preventDefault(); location.hash = "#/search";
});
// Song rows and queue entries are list items: OK / Enter plays them like a click. So do Recordings' rows on a TV.
document.addEventListener("keydown", e => {
  if ((e.key === "Enter" || e.key === " ") && e.target.matches && e.target.matches("[data-mplay],[data-qjump],[data-rec-more],[data-rec-rule]")) { e.preventDefault(); e.target.click(); }
});

/* ---------- the phone remote: "Play on" another screen ----------
   Every open Sofa page is a screen. A phone sees its person's other open screens (the TV, a laptop),
   sends one something to play and controls it from a bar at the bottom; the TV waits for commands
   and says what it's playing. It all goes through the Sofa computer, at home, and nothing is kept. */
const Screens = (function () {
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const id = (() => {
    try { let v = sessionStorage.getItem("sofaScreen"); if (!v) { v = Math.random().toString(36).slice(2, 12) + Date.now().toString(36).slice(-4); sessionStorage.setItem("sofaScreen", v); } return v; }
    catch (e) { return Math.random().toString(36).slice(2, 14); }
  })();
  const ua = navigator.userAgent;
  const defaultName = () => /AFT/.test(ua) ? "Fire TV" : window.SofaBox || (TV && /Linux (aarch64|armv7l)/.test(ua) && !/Android/.test(ua)) ? "Sofa box" : TV ? "TV" : /iPhone/.test(ua) ? "iPhone" : /iPad/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1) ? "iPad"
    : /Android/.test(ua) ? "Android" : /Mac/.test(ua) ? "Mac" : /Windows/.test(ua) ? "Windows PC" : "Browser";
  const name = () => prefs.get("screenName", "") || defaultName();
  let target = null, others = [], listening = false, reported = "", bar = null, pollTimer = 0;

  async function listen() {                    // wait for commands from the person's phone, all the time
    if (listening) return; listening = true;
    while (session && session.user) {
      if (document.hidden && !TV) { await wait(3000); continue; }
      try {
        const r = await api("/api/screen/wait?id=" + id + "&name=" + encodeURIComponent(name()) + "&tv=" + (TV ? 1 : 0));
        (r.commands || []).forEach(run);
      } catch (e) { await wait(5000); }
    }
    listening = false;
  }
  function run(c) {
    if (c.cmd === "play") {
      const it = byId.get(c.item); if (!it) return;
      if (c.t === 0) setProgress(it.id, null, true);
      Player.open(it);
      if (c.from) toast("Playing from " + c.from);
    } else Player.control(c);
    setTimeout(report, 900);
  }
  function report() {                          // what this screen is playing, for the remote's bar
    const st = Player.status(), key = JSON.stringify(st);
    if (key === reported && !st.item) return;
    reported = key;
    api("/api/screen/state", { id, state: st }).catch(() => {});
  }
  setInterval(() => { if (session && session.user && (Player.isOpen() || reported !== "{}")) report(); }, 4000);

  async function refresh() {                   // this person's other screens (for the Play on button)
    clearTimeout(pollTimer);
    if (session && session.user && !document.hidden) {
      try { others = (await api("/api/screens?me=" + id)).screens || []; } catch (e) { others = []; }
      if (target && !others.some(s => s.id === target.id)) { toast(target.name + " isn't open any more."); target = null; }
      const b = $("#castBtn");
      if (b) { b.hidden = !others.length && !target; b.classList.toggle("on", !!target); b.setAttribute("aria-label", target ? "Playing on " + target.name : "Play on another screen"); }
      paint();
    }
    pollTimer = setTimeout(refresh, target ? 2000 : 20000);
  }
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });

  function nowPlaying(s) {
    const it = s.state && s.state.item && byId.get(s.state.item);
    return it ? (s.state.paused ? "Paused: " : "Playing ") + (it.kind === "episode" ? (it.show ? it.show.name : "") + " " + epCode(it) : title(it)) : "Nothing playing";
  }
  function choose() {
    const d = openDialog(`<h2>Play on</h2><div class="cast-list">
      <button class="cast-item" data-cast="" aria-pressed="${!target}"><b>This ${esc(defaultName())}</b><span>Play here, as usual</span></button>
      ${others.map(s => `<button class="cast-item" data-cast="${esc(s.id)}" aria-pressed="${!!target && target.id === s.id}"><b>${esc(s.name)}</b><span>${esc(nowPlaying(s))}</span></button>`).join("")}</div>
      <p class="hint">${session.user.guest ? "The TVs in this house show up here while Sofa is open on them. You can pause or stop only what you started." : "A screen shows up here while Sofa is open on it, signed in as you. Give this one a name under Theme."}</p>`);
    d.addEventListener("click", e => {
      const b = e.target.closest("[data-cast]"); if (!b) return;
      const s = others.find(x => x.id === b.dataset.cast);
      target = s ? { id: s.id, name: s.name } : null;
      closeDialog(); refresh();
      if (s) toast("Now Play sends things to " + s.name + ".");
    });
  }
  async function send(command) {
    if (!target) return;
    try { await api("/api/screens/" + target.id, { command, name: name() }); setTimeout(refresh, 800); }
    catch (e) { toast(e.message); if (e.status === 404) { target = null; refresh(); } }
  }
  function paint() {                           // the remote: a bar at the bottom while playing on another screen
    if (!target) { if (bar) bar.hidden = true; document.body.classList.remove("has-remote"); return; }
    if (!bar) {
      bar = document.createElement("div"); bar.className = "remote-bar"; bar.setAttribute("role", "region"); bar.setAttribute("aria-label", "Remote");
      document.body.appendChild(bar);
      bar.addEventListener("click", e => {
        const b = e.target.closest("[data-rc]");
        if (b) { const a = b.dataset.rc; send(a === "back" ? { cmd: "skip", by: -10 } : a === "fwd" ? { cmd: "skip", by: 30 } : { cmd: a }); return; }
        const sc = e.target.closest(".rb-scrub");
        if (sc && sc.dataset.d) { const r = sc.getBoundingClientRect(); send({ cmd: "seek", t: Math.round((e.clientX - r.left) / r.width * +sc.dataset.d) }); return; }
        if (e.target.closest("[data-rc-leave]")) { target = null; refresh(); }
      });
    }
    const s = others.find(x => x.id === target.id) || { state: {} }, st = s.state || {}, it = st.item && byId.get(st.item);
    const owner = it ? it.show || it : null, art = it ? it.thumb || (owner && (owner.backdrop || owner.poster)) : "";
    bar.hidden = false; document.body.classList.add("has-remote");
    bar.innerHTML = `<div class="rb-top">${art ? `<img decoding="async" src="${esc(artSrc(art, 240))}" alt="">` : `<span class="rb-noart">${icon("i-cast")}</span>`}
        <div class="rb-text"><b>${esc(it ? owner.name || owner.title : "Nothing playing")}</b><span>${esc([it ? (it.kind === "episode" ? epCode(it) + (it.title ? " · " + it.title : "") : "") : "Press Play on anything", "on " + target.name].filter(Boolean).join(" · "))}</span></div>
        <button class="rb-leave" data-rc-leave="1" aria-label="Play here again" title="Play here again">${icon("i-close")}</button></div>
      ${it && st.d ? `<div class="rb-scrub" data-d="${st.d}"><i style="width:${Math.min(100, st.t / st.d * 100)}%"></i></div><div class="rb-time"><span>${clock(st.t)}</span><span>${clock(st.d)}</span></div>` : ""}
      ${it ? `<div class="rb-btns"><button data-rc="back" aria-label="Back 10 seconds">${icon("i-rew")}</button>
        <button class="rb-main" data-rc="toggle" aria-label="${st.paused ? "Play" : "Pause"}">${icon(st.paused ? "i-play" : "i-pause")}</button>
        <button data-rc="fwd" aria-label="Forward 30 seconds">${icon("i-fwd")}</button>
        ${it.kind === "episode" ? `<button data-rc="next" aria-label="Next episode">${icon("i-skip")}</button>` : ""}
        <button data-rc="stop" aria-label="Stop">${icon("i-stop")}</button></div>` : ""}`;
  }
  return {
    start() { if (!session.user.guest) listen(); refresh(); },      // a guest only sends (to the house's TVs)
    id,
    target: () => target,
    choose,
    play(itemId, fromStart) { send({ cmd: "play", item: itemId, t: fromStart ? 0 : undefined }); },
    name, defaultName
  };
})();

/* ---------- the box's start card (a Sofa box) ----------
   On a Sofa box a video plays in the box's own player (mpv, on the Pi's video chip), which comes up over this page a
   moment after the press: Sofa says how it plays (converting it first, maybe) and mpv starts. Until it's there, this
   page shows the very card the player starts with (deploy/sofa-box/sofa-player.lua), in the same place, so the TV goes
   from the press to the card to the picture, with nothing between. If the box can't play it, the card says so: the
   page's own player is no help on a box (the same file, played by the browser rather than the box's player). */
const SLOW_BOX = !!(window.SofaBox && window.SofaBox.slow);        // a Pi 3: no video in the page while browsing
const H24 = !/[ap]\.?\s?m/i.test(new Date(2020, 0, 1, 15).toLocaleTimeString([], { hour: "numeric" }));
const BoxCard = (() => {
  let el = null, shown = 0;              // (each card shown has its number: a start whose card went is called off)
  function make() {
    el = document.createElement("div");
    el.className = "box-card"; el.hidden = true; el.setAttribute("role", "status");
    el.innerHTML = `<div class="bc-label"></div><div class="bc-title"></div><div class="bc-sub"></div><div class="bc-at"></div>
      <div class="bc-note"></div><div class="bc-hint"></div>`;
    document.body.appendChild(el);
  }
  function show(o) {                     // {label, title, sub, at}
    if (!el) make();
    el.classList.remove("failed"); el.classList.toggle("no-sub", !o.sub);
    $(".bc-label", el).textContent = o.label; $(".bc-title", el).textContent = o.title || "";
    $(".bc-sub", el).textContent = o.sub || "";
    $(".bc-at", el).innerHTML = (o.at ? "from " + esc(clock(o.at)) + "&ensp;&ensp;" : "") + "<i>•••</i>";
    $(".bc-note", el).textContent = ""; $(".bc-hint", el).textContent = "Back stops it";
    el.hidden = false;
    return ++shown;
  }
  function fail(why) {
    if (!el) make();
    el.classList.add("failed"); el.hidden = false;
    $(".bc-label", el).textContent = "THIS DIDN'T PLAY";
    $(".bc-at", el).textContent = ""; $(".bc-note", el).textContent = why || "";
    $(".bc-hint", el).textContent = "Back goes back";
  }
  const hide = () => { if (el) el.hidden = true; };
  const on = () => !!el && !el.hidden;
  const failed = () => on() && el.classList.contains("failed");
  const still = n => !n || (on() && n === shown && !failed());     // that card is still up (Back hasn't taken it away)
  // Back while it's up: a start that's taking too long stops; a failure goes away
  document.addEventListener("keydown", e => {
    if (!on() || !["Escape", "Backspace", "BrowserBack", "GoBack"].includes(e.key)) return;
    e.preventDefault(); e.stopImmediatePropagation();
    if (!failed() && NATIVE) NATIVE.control(JSON.stringify({ cmd: "stop" }));
    hide();
  }, true);
  return { show, fail, hide, on, still };
})();

/* ---------- player ---------- */
const Player = (function () {
  const el = $("#player"), video = $("video", el), canvas = $("canvas", el), ctx = canvas.getContext("2d");
  const scrub = $(".scrub", el), fill = $(".fill", el), buf = $(".buf", el), knob = $(".knob", el), hoverTime = $(".hover-time", el);
  const timeEl = $(".p-time", el), modeEl = $(".p-mode", el), chip = $(".p-chip", el), nextCard = $(".p-next", el), errorBox = $(".p-error", el);
  const flash = $(".p-flash", el), toggleBtn = $('[data-act="toggle"]', el), volume = $(".vol input", el), recBtn = $('[data-act="rec"]', el);
  const ccBtn = $('[data-act="cc"]', el), ccMenu = $(".cc-menu", el), discBtn = $('[data-act="disc-save"]', el);
  const spinner = $(".p-spinner", el), pauseInfo = $(".p-pause-info", el), epsPanel = $(".p-eps", el), helpBox = $(".p-help", el);
  const seekHint = $(".p-seekhint", el), endsEl = $(".p-ends", el), epsBtn = $('[data-act="eps"]', el), pipBtn = $('[data-act="pip"]', el);
  const roomBox = $(".p-room", el), roomBtn = $('[data-act="room"]', el);
  let subDelay = 0;           // seconds the subtitles are moved (+ later, - earlier), for this video
  let audioChoice = null, burnChoice = null, pauseTimer = 0, spinTimer = 0, lastTap = { t: 0, x: 0 }, tapTimer = 0;
  const skipBtn = $(".p-skip", el), optsBox = $(".p-opts", el), stillBox = $(".p-still", el), thumbEl = $(".p-thumb", el), htLabel = $(".ht-label", el);
  let trick = null, markers = [], skipShown = null, autoNexts = 0, lastInput = Date.now(), introStart = null;
  const marksEl = document.createElement("div"); marksEl.className = "marks"; $(".track", scrub).appendChild(marksEl);
  function drawMarks() {
    const d = total();
    marksEl.innerHTML = d ? markers.map(m => `<i class="mk-${esc(m.kind)}" title="${esc(m.kind)}" style="left:${m.start / d * 100}%;width:${Math.max(0.4, (m.end - m.start) / d * 100)}%"></i>`).join("") : "";
  }
  const opt = (k, d) => prefs.get("p." + k, d), setOpt = (k, v) => prefs.set("p." + k, v);
  const SPEEDS = [1, 1.25, 1.5, 2, 0.75];
  // Converted video is HLS. Apple's own HLS player is the best there is; Android's (what Silk on a Fire TV
  // uses) treats Sofa's growing playlist as live TV: when the converter is only just ahead, it stalls and then
  // jumps forward, skipping a few seconds. hls.js waits instead, so it plays everywhere else.
  const UA = navigator.userAgent, MSE = window.ManagedMediaSource || window.MediaSource;
  const appleHls = /iPhone|iPad|iPod/.test(UA) || (/Macintosh/.test(UA) && /Safari\//.test(UA) && !/Chrome|Chromium|Edg\/|Firefox|Silk/.test(UA));
  const nativeHls = !!video.canPlayType("application/vnd.apple.mpegurl") && (appleHls || !MSE);
  // A codec counts when the element plays it and, for converted video through hls.js, so does MediaSource.
  const plays = type => !!video.canPlayType(type) && (nativeHls || !MSE || !!(MSE.isTypeSupported && MSE.isTypeSupported(type)));
  // What this page's own player plays; inside the Fire TV app or on a Sofa box, the device's player says what it plays
  // (nativeCaps). The page's player (trailers, and a video the device's player couldn't start) asks for what it
  // plays itself: asked with the device's caps, Sofa sent MKV or AC3 the browser can't play (a black screen).
  const nativeCaps = NATIVE ? JSON.parse(NATIVE.caps()) : null;
  const caps = {
    mkv: !!(video.canPlayType('video/x-matroska; codecs="avc1.64001F, mp4a.40.2"') || video.canPlayType("video/x-matroska")),
    hevc: plays('video/mp4; codecs="hvc1.1.6.L93.B0"'),
    hevc10: plays('video/mp4; codecs="hvc1.2.4.L120.B0"'),
    ac3: plays('audio/mp4; codecs="ac-3"') || plays('audio/mp4; codecs="ec-3"'),
    vp9: !!video.canPlayType('video/webm; codecs="vp9"')
  };
  let item = null, next = null, plan = null, offset = 0, hlsSession = null, subIndex = -1;
  let speed = 1;              // the speed chosen (in a room the player may run a hair faster or slower to keep in step)
  let lastSave = 0, idleTimer = 0, ambientTimer = 0, nextHidden = false, dragging = false, returnFocus = null;

  if ("filter" in ctx) ctx.filter = "blur(1.5px)";
  volume.value = prefs.get("volume", 1);
  video.volume = +volume.value;
  video.muted = prefs.get("muted", false);
  setAmbient(TV ? false : prefs.get("ambient", true));   // the glow costs too much on TV sticks

  const live = () => plan && plan.mode !== "direct";
  const now = () => offset + (video.currentTime || 0);
  const total = () => (plan && plan.duration) || (isFinite(video.duration) ? video.duration : 0);

  let pushed = false;
  function enterHistory() {
    if (!pushed) { history.pushState({ sofaLayer: "player" }, ""); pushed = true; }
    if (TV && !document.fullscreenElement && el.requestFullscreen) el.requestFullscreen().catch(() => {});
  }
  function requestClose() { if (pushed) history.back(); else close(); }   // Back, Escape and the ← button all end here
  let playQueue = null;
  async function open(it, queue, how) {
    if (!it) return;
    stopTrailer();
    if (Together.on() && !(how && how.room) && (it.adult || (it.show && it.show.adult))) {
      if (!Together.maySteer()) return;
      Together.leave("A room doesn't play anything from the Adult section, so you left the room.");
    }
    if (Together.on() && !(how && how.room)) {
      if (it.id === Together.item()) how = { room: true, at: Together.where(), rate: speed };     // (Try again: where the room is)
      else {                                       // another title: the room goes on to it, if this screen steers
        if (!Together.maySteer()) return;
        Together.steer("item", { item: it.id, t: 0 });
        how = { room: true, at: 0, rate: speed };
      }
    }
    const inRoom = !!(how && how.room);
    // (in a room, the page's own player: the Fire TV app's player can't keep in step to a fraction of a second)
    if (NATIVE && !nativeFailed.has(it.id) && it.kind !== "track" && !inRoom) return nativeOpen(it, queue, how);
    playQueue = queue && queue.includes(it) ? queue : null;
    MusicPlayer.pause();
    enterHistory();
    if (hls) { hls.destroy(); hls = null; }
    el.classList.remove("is-live"); liveList_ = null;
    video.removeAttribute("src"); video.load();
    returnFocus = document.activeElement;
    item = it; next = playQueue ? playQueue[playQueue.indexOf(it) + 1] || null : nextAfter(it); nextHidden = false; audioChoice = null; subDelay = 0;
    autoCap = null; stalls = []; burnChoice = null;
    errorBox.hidden = chip.hidden = nextCard.hidden = ccMenu.hidden = epsPanel.hidden = helpBox.hidden = pauseInfo.hidden = true;
    const owner = it.show || it;
    $(".p-show", el).textContent = owner.name || it.title;
    $(".p-title", el).textContent = it.kind === "movie" ? [it.year, it.studio].filter(Boolean).join(" · ") : subtitleFor(it);
    epsBtn.hidden = it.kind !== "episode";
    trick = null; markers = []; skipShown = null; skipBtn.hidden = optsBox.hidden = stillBox.hidden = true;
    loadTrick(it);
    pipBtn.hidden = TV || !document.pictureInPictureEnabled;
    recBtn.hidden = true; liveCh = null; roomBox.hidden = true; Together.paintButton(roomBtn, !(it.adult || owner.adult));
    showSpinner("Loading…");
    $('[data-act="next"]', el).hidden = !next;
    el.hidden = false;
    document.body.style.overflow = "hidden";
    speed = inRoom && how.rate ? how.rate : 1; video.playbackRate = speed; $(".speed", el).textContent = speed + "×";
    let pl;
    try {
      pl = await api("/api/play/" + encodeURIComponent(it.id) + "?" + capsQuery());
    } catch (e) { return item === it && showError("This video can't be played", e.message); }
    if (item !== it) return;                     // (another title was chosen meanwhile)
    plan = pl;
    if (plan.mode === "unsupported") return showError("This video can't be played here", plan.message);
    plan.audio = plan.audio || []; plan.picture_subtitles = plan.picture_subtitles || []; plan.firstMode = plan.mode;
    markers = plan.markers || []; drawMarks();
    const wantAudio = prefs.get("audioLang", null), defAudio = plan.audio.find(a => a.default);
    const pickAudio = wantAudio && defAudio && !sameLang(defAudio, wantAudio) && plan.audio.find(a => sameLang(a, wantAudio));
    if (pickAudio) { audioChoice = pickAudio.index; if (plan.mode === "direct") plan.mode = "remux"; }
    const wantSub = prefs.get("subLang", null);
    subIndex = prefs.get("subs", false) && plan.subtitles.length ? Math.max(0, plan.subtitles.findIndex(s => sameLang(s, wantSub))) : -1;
    if (plan.mode !== "direct") showSpinner("Getting the video ready…", plan.why && plan.why.length ? "Adapting " + plan.why.join(", ") + " for this device" : "");
    modeEl.hidden = plan.mode === "direct";
    modeEl.textContent = plan.mode === "remux" ? "Repackaged" : "Converted";
    modeEl.title = plan.why && plan.why.length ? "Adapted for this device: " + plan.why.join(", ") : "";
    ccBtn.hidden = !plan.subtitles.length && !plan.picture_subtitles.length && plan.audio.length < 2;
    const p = prog(it.id);
    const resumeAt = inRoom ? Math.max(0, Math.min(how.at || 0, plan.duration ? plan.duration - 1 : Infinity))   // where the room is
      : p && !p.done && p.t > 30 && (!plan.duration || p.t < plan.duration - 30) ? p.t : 0;
    await load(resumeAt);
    applyNight();
    if (resumeAt && !inRoom) {
      chip.firstElementChild.textContent = "Resumed at " + clock(resumeAt);
      chip.hidden = false;
      setTimeout(() => { chip.hidden = true; }, 7000);
    }
    wake();
    toggleBtn.focus();
  }
  async function load(at) {
    loading++;                               // (a room waits for it: it asked for the same part again and again meanwhile)
    try { await loadAt(at); } finally { loading--; }
  }
  async function loadAt(at) {
    at = Math.max(0, at || 0);
    endHold(false); loadedAt = Date.now();
    const picture = prefs.get("quality", "") || autoCap || "";
    if (plan.mode === "direct") {
      offset = 0;
      if (!video.getAttribute("src")) {
        video.src = plan.url;
        // (whichever comes, the other stops listening too: one was left on the player for every video opened)
        await new Promise(r => { const ways = ["loadedmetadata", "error"], done = () => { ways.forEach(w => video.removeEventListener(w, done)); r(); };
          ways.forEach(w => video.addEventListener(w, done)); });
      }
      if (at) video.currentTime = at;
    } else if (nativeHls || await hlsJsReady()) {
      // Converted video comes as short HLS segments: steady buffering, and a closed tab can't jam the converter.
      try {
        const h = await api("/api/hls/" + encodeURIComponent(item.id) + "?mode=" + plan.mode + "&t=" + at.toFixed(1) + (hlsSession ? "&replace=" + hlsSession : "") +
                            (audioChoice != null ? "&audio=" + audioChoice : "") + (picture ? "&h=" + picture : "") +
                            (burnChoice != null ? "&burn=" + burnChoice : "") + "&" + capsQuery());
        // (repackaged video starts on the keyframe before `at`: Sofa says where, and the picture starts at `at` all the same)
        hlsSession = h.session; offset = h.start != null && h.start <= at ? h.start : at;
        if (hls) { hls.destroy(); hls = null; }
        if (nativeHls) video.src = h.url;
        else {
          // The playlist grows while Sofa converts: start at its beginning (hls.js never jumps ahead to "live"
          // by itself), and keep a minute and a half behind for ←, not more (TV sticks have little memory).
          hls = new window.Hls({ startPosition: at - offset > 0.05 ? at - offset : 0, maxBufferLength: 60, maxMaxBufferLength: 180, backBufferLength: 90,
                                 maxBufferHole: 0.5, manifestLoadingTimeOut: 30000,
                                 levelLoadingTimeOut: 30000, fragLoadingTimeOut: 40000 });
          hls.on(window.Hls.Events.ERROR, (_, data) => { if (data.fatal) playbackFailed(); });
          hls.loadSource(h.url); hls.attachMedia(video);
        }
      } catch (e) { return showError("This video can't be played right now", e.message); }
    } else {
      offset = at;
      video.src = (plan.mode === "direct" ? plan.url : "/media/" + encodeURIComponent(item.id) + "/stream?mode=" + plan.mode) + "&t=" + at.toFixed(1) +
                  (audioChoice != null ? "&audio=" + audioChoice : "") + (picture && plan.mode === "transcode" ? "&h=" + picture : "") +
                  (burnChoice != null ? "&burn=" + burnChoice : "") + "&" + capsQuery();
    }
    setSubtitles(subIndex);
    loadPlay = video.paused;                 // (the new part starting, not somebody pressing play: a paused room stays paused)
    video.play().catch(() => { loadPlay = false; });
    paint();
  }
  /* Converted video on a computer that's only just keeping up: instead of stopping every few seconds,
     wait once for some video to be ready; if it still keeps stopping, make the picture smaller (lighter to
     convert, and to send over weak Wi-Fi). Sofa remembers that for the next video like it. */
  let holding = 0, holdTimer = 0, holdResume = false, stalls = [], autoCap = null, loadedAt = 0, loading = 0, loadPlay = false, keyAt = 0, mediaKeyAt = 0;
  const HOLD_FOR = 10;
  function aheadOf() {
    const b = video.buffered, t = video.currentTime;
    for (let i = 0; i < b.length; i++) if (b.start(i) <= t + 0.3 && b.end(i) > t) return b.end(i) - t;
    return 0;
  }
  function stalled() {
    if (!item || !live() || el.classList.contains("is-live") || holding || video.seeking || video.paused) return;
    if (Date.now() - loadedAt < 8000 || video.currentTime < 2 || (total() && now() > total() - 15)) return;
    // Waiting once just after starting is normal. Twice more within ten minutes: the computer can't keep up.
    if (Date.now() - loadedAt > 25000) stalls = stalls.filter(at => Date.now() - at < 600000).concat(Date.now());
    const smaller = [540, 360].find(x => x < video.videoHeight - 20);
    if (stalls.length >= 2 && plan.mode === "transcode" && !prefs.get("quality", "") && smaller) {
      stalls = []; autoCap = smaller;
      showSpinner("Making the picture a little smaller…", "This computer can't convert this video quite fast enough, so it kept stopping.");
      load(now()).then(() => {
        chip.firstElementChild.textContent = "Smaller picture, so it stops stopping (Options → Picture)";
        chip.hidden = false; setTimeout(() => { chip.hidden = true; }, 8000);
      });
      return;
    }
    holding = Date.now();
    keysSee("playing");
    video.pause();
    showSpinner("Getting the next part ready…", "Waiting for a few seconds of video, so it doesn't keep stopping.");
    holdTimer = setInterval(() => {
      const ahead = aheadOf();
      if (ahead >= HOLD_FOR || (total() && now() + ahead >= total() - 1) || Date.now() - holding > 30000) endHold(true);
    }, 400);
  }
  function endHold(play) {
    if (!holding) return;
    holding = 0; clearInterval(holdTimer); keysSee("none");
    if (play) { holdResume = true; hideSpinner(); video.play().catch(() => {}); }
  }
  function userPause() {             // a pause pressed while it's waiting: stay paused when the video's ready
    if (holding) { endHold(false); hideSpinner(); setPlayingUI(); save(true); } else video.pause();
  }
  // What a play/pause key is for just now, for the browser: the wait above is still playing, to whoever is watching
  function keysSee(state) { if ("mediaSession" in navigator) navigator.mediaSession.playbackState = state; }
  /* A media key, headphones or the system's controls, while a video is open (the page has one set of them, and the music
     player asks for them first: see below). Pressed by somebody even with the page behind another tab or the phone locked. */
  function mediaKey(action) {
    if (Date.now() - keyAt < 500) return;          // (the page had the same press as a key, and has done it: a remote's)
    mediaKeyAt = Date.now();
    const playing = holding || !video.paused;
    if (action === (playing ? "pause" : "play")) toggle();
  }
  let hlsJsOk = null;
  async function hlsJsReady() {
    if (hlsJsOk === null) { try { await loadHlsJs(); hlsJsOk = window.Hls.isSupported(); } catch (e) { hlsJsOk = false; } }
    return hlsJsOk;
  }
  async function playbackFailed() {
    if (!item || el.classList.contains("is-live")) return;
    let why = "";
    try { const p = await api("/api/play/" + encodeURIComponent(item.id) + "?probe=1"); why = p.error ? p.error.message : ""; } catch (e) {}
    showError("This video stopped", why ? "The server said: " + why
      : "The file may have moved, or the server couldn't read it. An admin can convert it to MP4 from the Server page.");
  }
  function stopServerStream() { if (hlsSession) { api("/api/hls/stop", {}).catch(() => {}); hlsSession = null; } }
  function seekTo(t) {
    t = Math.max(0, Math.min(total() ? total() - 1 : t, t));
    if (!live()) { video.currentTime = t; return t; }
    const bufferedEnd = video.buffered.length ? offset + video.buffered.end(video.buffered.length - 1) : 0;
    if (t >= offset && t <= bufferedEnd) video.currentTime = t - offset;   // already have it
    else load(t);
    return t;
  }
  // A skip someone pressed (the line, a number key, Skip Intro, Start over, the phone remote): in a room, the room's
  function userSeek(t) {
    if (!Together.maySteer()) return;
    Together.steer("seek", { t: seekTo(t) });
  }
  function close() {
    if (Together.on()) Together.leave("You left the room.");
    pushed = false; endHold(false); roomBox.hidden = true;
    clearTimeout(sleepTimer); sleepPlan = {};
    if (hls) { hls.destroy(); hls = null; }
    el.classList.remove("is-live"); liveList_ = null; discEnd();
    save(true);
    video.pause();
    video.removeAttribute("src"); video.load();
    [...video.querySelectorAll("track")].forEach(t => t.remove());
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    el.hidden = true; document.body.style.overflow = "";
    stopAmbient();
    stopServerStream();
    hideSpinner(); clearTimeout(pauseTimer); skipBtn.hidden = optsBox.hidden = stillBox.hidden = true; delete nextCard.dataset.credits;
    if (document.pictureInPictureElement) document.exitPictureInPicture().catch(() => {});
    item = null; plan = null;
    rerender();
    if (returnFocus && document.contains(returnFocus)) returnFocus.focus();
  }
  function save(force) {
    if (!item || !total()) return;
    const t = now(), d = total();
    if (!force && Date.now() - lastSave < 5000) return;
    lastSave = Date.now();
    const prev = progress[item.id] || {};
    if (t < 5 && !prev.done && !force) return;
    const finished = t / d >= 0.93 || d - t < 45;
    setProgress(item.id, { t: finished ? d : t, d, done: finished || (prev.done && t < 5) }, force);
  }
  function playNext(auto) {
    if (!next) return;
    if (Together.on() && !(auto === true ? Together.steers() : Together.maySteer())) return;   // the room moves on for them
    autoNexts = auto === true && Date.now() - lastInput > 60000 ? autoNexts + 1 : 0;
    save(true); stopServerStream(); const n = next; video.removeAttribute("src"); delete nextCard.dataset.credits;
    open(n, playQueue).then(() => {
      if (autoNexts >= 3 && opt("still", true) && !Together.on()) { video.pause(); stillBox.hidden = false; $(".btn", stillBox).focus(); }
    });
  }
  function showError(heading, msg) {
    hideSpinner();
    const canConvert = session.user.admin && item && !el.classList.contains("is-live");
    errorBox.innerHTML = `<h2>${esc(heading)}</h2><p>${esc(msg || "")}</p><div class="actions"><button class="btn" data-act="close">Back to library</button>
      ${item && !el.classList.contains("is-live") ? `<button class="btn" data-act="retry">Try again</button>` : ""}
      ${canConvert ? `<button class="btn primary" data-act="convert">Convert this file to MP4</button>` : ""}</div>`;
    errorBox.hidden = false; wake();
  }
  function setSubtitles(i) {
    [...video.querySelectorAll("track")].forEach(t => t.remove());
    subIndex = plan && i >= 0 && i < plan.subtitles.length ? i : -1;
    ccBtn.setAttribute("aria-pressed", subIndex >= 0);
    if (subIndex < 0) return;
    const s = plan.subtitles[subIndex];
    const tr = document.createElement("track");
    tr.kind = "subtitles"; tr.label = trackLabel(s); tr.srclang = s.code ? langBase(s.code) : (s.lang || "und").slice(0, 2);
    tr.src = s.url + (offset || subDelay ? "?offset=" + (offset - subDelay).toFixed(2) : "");
    tr.default = true;
    video.appendChild(tr);
    tr.addEventListener("load", () => { tr.track.mode = "showing"; });
    tr.track.mode = "showing";
  }
  const currentAudio = () => audioChoice != null ? audioChoice : ((plan.audio || []).find(a => a.default) || {}).index;
  function ccMenuOpen() {
    const aud = plan.audio || [];
    ccMenu.innerHTML = (aud.length > 1 ? `<div class="cc-col"><h4>Audio</h4>${aud.map(a =>
        `<button role="menuitemradio" aria-checked="${a.index === currentAudio()}" data-aud="${a.index}"${a.by === "name" ? ` title="${esc(FROM_NAME)}"` : ""}>${esc(trackLabel(a))}</button>`).join("")}</div>` : "") +
      `<div class="cc-col"><h4>Subtitles</h4><button role="menuitemradio" aria-checked="${subIndex < 0 && burnChoice == null}" data-sub="-1">Off</button>${
        plan.subtitles.map((s, i) => `<button role="menuitemradio" aria-checked="${i === subIndex}" data-sub="${i}">${esc(trackLabel(s))}</button>`).join("")}${
        plan.picture_subtitles.map(s => `<button role="menuitemradio" aria-checked="${s.index === burnChoice}" data-burn="${s.index}" title="Drawn onto the picture (Blu-ray and DVD subtitles are pictures). Sofa converts the video to do it.">${esc(trackLabel(s))} <small>on the picture</small></button>`).join("") ||
        (plan.subtitles.length ? "" : `<p class="cc-none">This video has no subtitles. Put a .srt file with the same name next to it.</p>`)}</div>`;
    ccMenu.hidden = false; epsPanel.hidden = true;
    $("[aria-checked='true']", ccMenu).focus();
  }
  ccMenu.addEventListener("click", e => {
    const b = e.target.closest("[data-sub],[data-aud],[data-burn]"); if (!b) return;
    const burn = b.dataset.burn != null ? +b.dataset.burn : null;
    if (burn !== burnChoice && (burn != null || burnChoice != null)) {     // drawing subtitles on (or stopping): a new stream
      burnChoice = burn; setSubtitles(-1);
      if (burn == null && b.dataset.sub !== "-1") setSubtitles(+b.dataset.sub);
      prefs.set("subs", burn != null || subIndex >= 0);
      plan.mode = burn != null ? "transcode" : audioChoice != null && plan.firstMode === "direct" ? "remux" : plan.firstMode;
      modeEl.hidden = plan.mode === "direct"; modeEl.textContent = plan.mode === "remux" ? "Repackaged" : "Converted";
      ccMenu.hidden = true; ccBtn.focus();
      showSpinner(burn != null ? "Putting the subtitles on the picture…" : "Taking the subtitles off…"); load(now());
      return;
    }
    if (burn != null) { ccMenu.hidden = true; ccBtn.focus(); return; }
    if (b.dataset.aud) {
      const idx = +b.dataset.aud, a = plan.audio.find(x => x.index === idx);
      ccMenu.hidden = true; ccBtn.focus();
      if (idx === currentAudio()) return;
      audioChoice = idx; prefs.set("audioLang", a && a.code ? langBase(a.code) : a && a.lang !== "und" ? a.lang : null);
      if (plan.mode === "direct") plan.mode = "remux";
      modeEl.hidden = false; modeEl.textContent = "Repackaged";
      showSpinner("Switching sound track…"); load(now());
      return;
    }
    setSubtitles(+b.dataset.sub); prefs.set("subs", subIndex >= 0);
    if (subIndex >= 0) prefs.set("subLang", plan.subtitles[subIndex].code ? langBase(plan.subtitles[subIndex].code) : plan.subtitles[subIndex].lang);
    ccMenu.hidden = true; ccBtn.focus();
  });

  /* scrubbing previews */
  async function loadTrick(it, again) {
    try {
      const t = await api("/media/" + encodeURIComponent(it.id) + "/trick.json");
      if (item !== it) return;
      if (t.sheets) trick = Object.assign(t, { base: "/media/" + encodeURIComponent(it.id) + "/trick/" });
      else if (t.pending && !again) setTimeout(() => { if (item === it) loadTrick(it, true); }, 25000);
    } catch (e) {}
  }
  function showThumb(sec) {
    if (!trick) { thumbEl.hidden = true; return; }
    const n = Math.min(trick.count - 1, Math.floor(sec / trick.interval)), per = trick.cols * trick.rows;
    const sheet = Math.floor(n / per), pos = n % per;
    if (sheet >= trick.sheets) { thumbEl.hidden = true; return; }
    const k = TV ? 1.25 : 1, w = trick.w * k, h = trick.h * k;
    thumbEl.style.width = w + "px"; thumbEl.style.height = h + "px";
    thumbEl.style.backgroundImage = `url("${trick.base}${sheet}.jpg${madeBy("?")}")`;
    thumbEl.style.backgroundSize = `${trick.cols * w}px ${trick.rows * h}px`;
    thumbEl.style.backgroundPosition = `-${(pos % trick.cols) * w}px -${Math.floor(pos / trick.cols) * h}px`;
    const part = markers.find(m => sec >= m.start && sec < m.end);
    thumbEl.dataset.part = part ? { intro: "Intro", recap: "Recap", credits: "Credits" }[part.kind] || "" : "";
    thumbEl.hidden = false;
  }

  /* Skip Intro / Skip Recap / credits: buttons that appear at the right moment */
  const SKIP_LABEL = { intro: "Skip Intro", recap: "Skip Recap", credits: "Skip Credits" };
  function checkMarkers(t) {
    if (!markers.length || el.classList.contains("is-live")) return;
    const m = markers.find(x => t >= x.start - 0.5 && t < x.end - 1.5);
    const credits = markers.find(x => x.kind === "credits" && t >= x.start - 0.5);
    if (credits && next && !nextHidden && opt("autoplay", true)) { skipBtn.hidden = true; return showNextCard(credits); }
    if (m && m.kind !== "credits" && opt("autoskip", false) && skipShown !== m && Together.steers()) { skipShown = m; userSeek(m.end); toast("Skipped the " + m.kind); return; }
    if (m && (m.kind !== "credits" || !next)) {
      if (skipShown !== m) { skipShown = m; skipBtn.textContent = SKIP_LABEL[m.kind]; skipBtn.dataset.to = m.end; skipBtn.hidden = false;
        if (TV && !openPanel()) skipBtn.focus({ preventScroll: true }); }    // on a TV, OK skips (like Netflix)
    } else if (!skipBtn.hidden) {
      const had = document.activeElement === skipBtn;
      skipBtn.hidden = true; skipShown = null;
      if (had) toggleBtn.focus({ preventScroll: true });
    }
  }
  function showNextCard(credits) {
    if (sleepPlan.mode === "end") return;                  // the sleep timer stops here instead
    if (!Together.steers()) return;                        // (in a room the host's screen goes on to the next one)
    if (!nextCard.hidden) return;
    $(".frame", nextCard).innerHTML = thumbFor(next);
    $(".name", nextCard).textContent = subtitleFor(next);
    $(".label", nextCard).textContent = "Next episode";
    $('[data-act="cancel-next"]', nextCard).textContent = "Watch credits";
    nextCard.hidden = false; nextCard.dataset.credits = "1";
    nextCard.dataset.at = Date.now();
    if (TV && !openPanel()) $(".btn.primary", nextCard).focus({ preventScroll: true });
  }

  /* sleep timer: stop at the end of this episode, or after a while */
  let sleepPlan = {}, sleepTimer = 0;
  function setSleep(v) {
    clearTimeout(sleepTimer); sleepPlan = {};
    if (v === "end") sleepPlan = { mode: "end" };
    else if (v === "30" || v === "60") {
      sleepPlan = { mode: v, at: Date.now() + v * 60000 };
      sleepTimer = setTimeout(() => goToSleep(), v * 60000);
    }
    if (v !== "off") toast(v === "end" ? "Sofa stops at the end of this one." : "Sofa stops in " + (v === "60" ? "an hour." : "30 minutes."));
  }
  function goToSleep() {
    if (Together.on()) Together.leave();                  // (the room goes on without this screen)
    sleepPlan = {}; nextCard.hidden = true; endHold(false); video.pause(); save(true);
    toast("Good night. The sleep timer stopped playing; press Play to carry on.");
  }

  /* the options menu */
  /* Night mode: loud scenes quieter and voices clearer, worked out on this device (a lift for speech and a
     compressor). Not on iPhone and iPad, where Safari can go silent when video sound is processed. */
  const APPLE_TOUCH = /iPad|iPhone|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
  const nightOk = !APPLE_TOUCH && !!(window.AudioContext || window.webkitAudioContext);
  let night = null;
  async function applyNight() {
    const on = nightOk && opt("night", false);
    if (!night) {
      if (!on) return;
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      try { await ctx.resume(); } catch (e) {}
      if (ctx.state !== "running") { ctx.close(); return; }      // not allowed until a button is pressed: sound stays as it is
      const voice = ctx.createBiquadFilter(), comp = ctx.createDynamicsCompressor(), lift = ctx.createGain();
      voice.type = "peaking"; voice.frequency.value = 2500; voice.Q.value = 0.8; voice.gain.value = 5;
      comp.threshold.value = -32; comp.knee.value = 24; comp.ratio.value = 6; comp.attack.value = 0.005; comp.release.value = 0.3;
      lift.gain.value = 1.8;
      voice.connect(comp); comp.connect(lift); lift.connect(ctx.destination);
      night = { ctx, src: ctx.createMediaElementSource(video), voice };
    }
    night.src.disconnect();
    night.src.connect(on ? night.voice : night.ctx.destination);
    if (night.ctx.state !== "running") night.ctx.resume().catch(() => {});
  }
  function optsOpen() {
    const row = (key, label, hint, def) => `<div class="toggle"><div><b>${label}</b><span>${hint}</span></div>
      <button class="switch small" role="switch" aria-checked="${opt(key, def)}" data-opt="${key}" aria-label="${esc(label)}"></button></div>`;
    const info = plan && plan.mode !== "live" ? `<div class="po-info"><b>Playing</b><span>${esc({ direct: "The original file, as it is", remux: "Repackaged live for this device", transcode: "Converted live for this device" }[plan.mode] || plan.mode)}${plan.why && plan.why.length ? " (" + esc(plan.why.join(", ")) + ")" : ""}${video.videoWidth ? " · " + video.videoWidth + "×" + video.videoHeight : ""}</span></div>` : "";
    optsBox.innerHTML = `<h4>Options</h4>
      ${row("autoplay", "Play the next episode", "Starts the next one when this ends, or when the credits start.", true)}
      ${row("autoskip", "Skip intros by themselves", "Otherwise a Skip Intro button appears.", false)}
      ${row("still", "Ask \"Are you still watching?\"", "After three episodes in a row with no buttons pressed.", true)}
      ${nightOk ? row("night", "Night mode", "Loud scenes quieter, voices clearer. For late nights and thin TV speakers.", false) : ""}
      ${plan && plan.mode === "transcode" ? `<div class="toggle"><div><b>Picture</b><span>For video converted as it plays. Lower is lighter for an older computer or weak Wi-Fi.</span></div><div class="sorter inline">${[["", autoCap ? "Auto (" + autoCap + "p now)" : "Auto"], ["1080", "1080p"], ["720", "720p"], ["480", "480p"]].map(q =>
        `<button data-opt-quality="${q[0]}" aria-pressed="${prefs.get("quality", "") === q[0]}">${q[1]}</button>`).join("")}</div></div>` : ""}
      <div class="toggle"><div><b>Sleep timer</b><span>${sleepPlan.mode === "end" ? "Stops at the end of this " + (item && item.kind === "episode" ? "episode" : "video") + "." : sleepPlan.at ? "Stops at " + new Date(sleepPlan.at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) + "." : "Off."}</span></div>
        <div class="sorter inline">${[["off", "Off"], ["end", "End of this"], ["30", "30 min"], ["60", "1 hour"]].map(o =>
          `<button data-opt-sleep="${o[0]}" aria-pressed="${(sleepPlan.mode || "off") === o[0]}">${o[1]}</button>`).join("")}</div></div>
      <div class="toggle"><div><b>Speed</b></div><div class="sorter inline">${[0.75, 1, 1.25, 1.5, 2].map(s => `<button data-opt-speed="${s}" aria-pressed="${speed === s}">${s}×</button>`).join("")}</div></div>
      <div class="toggle"><div><b>Subtitle size</b></div><div class="sorter inline">${[["s", "S"], ["m", "M"], ["l", "L"], ["xl", "XL"]].map(x => `<button data-opt-subsize="${x[0]}" aria-pressed="${prefs.get("subSize", "m") === x[0]}">${x[1]}</button>`).join("")}</div></div>
      <div class="toggle"><div><b>Subtitle style</b></div><div class="sorter inline">${[["box", "On a dark box"], ["outline", "Outlined"]].map(x => `<button data-opt-substyle="${x[0]}" aria-pressed="${prefs.get("subStyle", "box") === x[0]}">${x[1]}</button>`).join("")}</div></div>
      ${subIndex >= 0 ? `<div class="toggle"><div><b>Subtitle timing</b><span>${subDelay ? "Shown " + Math.abs(subDelay).toFixed(1) + " s " + (subDelay > 0 ? "later" : "earlier") + " than the file says." : "As the file has them. Out of sync? Move them."}</span></div>
        <div class="sorter inline"><button data-opt-subdelay="-0.5" aria-label="Subtitles earlier">− 0.5 s</button><button data-opt-subdelay="0" aria-pressed="${!subDelay}">${subDelay ? (subDelay > 0 ? "+" : "") + subDelay.toFixed(1) + " s" : "In sync"}</button><button data-opt-subdelay="0.5" aria-label="Subtitles later">+ 0.5 s</button></div></div>` : ""}
      ${info}
      ${session.user.admin && markers.length ? `<div class="po-info"><b>Intro and credits</b><span>${markers.map(m => esc(m.kind) + " " + clock(m.start) + "–" + clock(m.end)).join(", ")}</span>
        <div class="row-actions">${markers.map(m => `<button class="mini danger" data-opt-clear="${m.kind}">Wrong ${esc(m.kind)}</button>`).join("")}</div></div>` : ""}
      ${session.user.admin && item && item.kind === "episode" ? `<div class="po-info"><b>Mark the intro by hand</b>
        <span>Pause where the intro starts, press "Starts here"; then where it ends, press one of the "Ends here" buttons.${introStart != null ? " Start: " + esc(clock(introStart)) + "." : ""}</span>
        <div class="row-actions"><button class="mini" data-opt-mark="start">Starts here (${esc(clock(now()))})</button>
        <button class="mini" data-opt-mark="episode">Ends here: this episode</button><button class="mini" data-opt-mark="season">Ends here: whole season</button></div></div>` : ""}`;
    optsBox.hidden = false; ccMenu.hidden = epsPanel.hidden = true;
    const f = $("button", optsBox); if (f) f.focus();
  }
  optsBox.addEventListener("click", async e => {
    const b = e.target.closest("[data-opt],[data-opt-speed],[data-opt-subsize],[data-opt-substyle],[data-opt-subdelay],[data-opt-clear],[data-opt-mark],[data-opt-quality],[data-opt-sleep]"); if (!b) return;
    if (b.dataset.optSubstyle) { prefs.set("subStyle", b.dataset.optSubstyle); applySubSize(); optsOpen(); $(`[data-opt-substyle="${b.dataset.optSubstyle}"]`, optsBox).focus(); return; }
    if (b.dataset.optSubdelay !== undefined) {
      const step = +b.dataset.optSubdelay;
      subDelay = step ? Math.round((subDelay + step) * 10) / 10 : 0;
      setSubtitles(subIndex); optsOpen();
      const f = $(`[data-opt-subdelay="${b.dataset.optSubdelay}"]`, optsBox); if (f) f.focus();
      return;
    }
    if (b.dataset.optQuality !== undefined) {
      prefs.set("quality", b.dataset.optQuality); showSpinner("Changing the picture…"); load(now()); optsOpen(); return;
    }
    if (b.dataset.optSleep) { setSleep(b.dataset.optSleep); optsOpen(); return; }
    if (b.dataset.opt) { const on = b.getAttribute("aria-checked") !== "true"; setOpt(b.dataset.opt, on); b.setAttribute("aria-checked", on); if (b.dataset.opt === "night") applyNight(); return; }
    if (b.dataset.optSpeed) setSpeed(+b.dataset.optSpeed);
    else if (b.dataset.optSubsize) { prefs.set("subSize", b.dataset.optSubsize); applySubSize(); }
    else if (b.dataset.optClear) {
      try { await api("/api/admin/markers/" + encodeURIComponent(item.id), { kind: b.dataset.optClear, clear: true }); markers = markers.filter(m => m.kind !== b.dataset.optClear); skipBtn.hidden = true; toast("Got it. Sofa won't offer that skip on this episode."); } catch (ex) { toast(ex.message); }
    } else if (b.dataset.optMark === "start") {
      introStart = now(); toast("Intro starts at " + clock(introStart) + ". Now find where it ends.");
    } else if (b.dataset.optMark) {
      const start = introStart != null && introStart < now() ? introStart : 0, season = b.dataset.optMark === "season";
      try {
        const r = await api("/api/admin/markers/" + encodeURIComponent(item.id), { kind: "intro", start, end: now(), season });
        markers = r.markers; drawMarks(); introStart = null;
        toast("Saved: intro " + clock(start) + " to " + clock(now()) + (season ? " for " + plural(r.episodes, "episode") + "." : "."));
      } catch (ex) { toast(ex.message); }
    }
    optsOpen();
  });

  /* waiting for video: a spinner that says what's happening */
  function showSpinner(text, hint) {
    $(".p-spin-text", spinner).textContent = text || "Loading…";
    $(".p-spin-hint", spinner).textContent = hint || "";
    spinner.hidden = false;
    clearTimeout(spinTimer);
    spinTimer = setTimeout(() => {
      if (spinner.hidden || !plan || plan.mode === "direct") return;
      $(".p-spin-hint", spinner).textContent = "Still working on it. Converting can take a few seconds the first time." +
        (session.user.admin ? " Converting this file to MP4 (Server page, Converting) makes it start instantly." : "");
    }, 12000);
  }
  function hideSpinner() { spinner.hidden = true; clearTimeout(spinTimer); }

  /* paused for a moment: show what this is */
  function showPauseInfo() {
    if (!item || el.classList.contains("is-live")) return;
    const owner = item.show || item;
    pauseInfo.innerHTML = `<div class="pi-kicker">You're watching</div><h2>${esc(owner.name || item.title)}</h2>
      ${item.kind === "episode" ? `<div class="pi-sub">${esc(epCode(item))} · ${esc(title(item))}</div>` : item.year ? `<div class="pi-sub">${esc(item.year)}</div>` : ""}
      ${item.summary || owner.summary ? `<p>${esc(item.summary || owner.summary)}</p>` : ""}`;
    pauseInfo.hidden = false;
  }

  /* the episode list inside the player */
  function epsOpen(seasonN) {
    if (!item || !item.show) return;
    const show = item.show, season = show.seasons.find(s => s.n === seasonN) || item.season || show.seasons[0];
    epsPanel.innerHTML = `<div class="pe-head"><h3>${esc(show.name)}</h3><button class="ibtn" data-eps-close="1" aria-label="Close">${icon("i-back")}</button></div>
      <div class="chips">${show.seasons.map(s => `<button data-eps-season="${s.n}" aria-pressed="${s === season}">${esc(seasonName(s.n))}</button>`).join("")}</div>
      <div class="pe-list">${season.episodes.map(ep => `<button class="pe-item${ep === item ? " now" : ""}" data-eps-play="${esc(ep.id)}">
        <span class="frame">${thumbFor(ep)}${pct(ep.id) && !isDone(ep.id) ? `<span class="progress"><i style="width:${pct(ep.id)}%"></i></span>` : ""}${isDone(ep.id) ? `<span class="seen-badge">${icon("i-check")}</span>` : ""}</span>
        <span class="pe-text"><b>${esc(datedEp(ep) ? (ep.title ? epDay(ep, true) + " · " : "") : ep.e + ". ")}${esc(title(ep))}</b>${ep === item ? `<span class="now-tag">Playing</span>` : ""}${ep.summary ? `<span class="pe-sum">${esc(ep.summary)}</span>` : ""}</span></button>`).join("")}</div>`;
    epsPanel.hidden = false; ccMenu.hidden = true; helpBox.hidden = true;
    const cur = $(".pe-item.now", epsPanel) || $(".pe-item", epsPanel);
    if (cur) { cur.scrollIntoView({ block: "center" }); cur.focus({ preventScroll: true }); }
  }
  epsPanel.addEventListener("click", e => {
    const b = e.target.closest("[data-eps-play],[data-eps-season],[data-eps-close]"); if (!b) return;
    if (b.dataset.epsClose) { epsPanel.hidden = true; epsBtn.focus(); }
    else if (b.dataset.epsSeason) epsOpen(+b.dataset.epsSeason);
    else if (!Together.maySteer()) epsPanel.hidden = true;
    else { const ep = byId.get(b.dataset.epsPlay); if (ep && ep !== item) { save(true); stopServerStream(); video.removeAttribute("src"); epsPanel.hidden = true; open(ep); } else epsPanel.hidden = true; }
  });

  const SHORTCUTS = [["Space or K", "Play / pause"], ["← / J", "Back 10 seconds"], ["→", "Forward 10 seconds"], ["L", "Forward 30 seconds"],
    ["↑ ↓", "Volume"], ["M", "Mute"], ["F", "Full screen"], ["C", "Audio and subtitles"], ["E", "Episodes"], ["N", "Next episode"],
    ["P", "Picture in picture"], ["S", "Skip intro / recap"], ["< >", "Slower / faster"], ["0 to 9", "Jump to 0% to 90%"], ["Esc", "Close"], ["?", "This list"]];
  function helpToggle() {
    if (!helpBox.hidden) { helpBox.hidden = true; return; }
    helpBox.innerHTML = `<h3>Keyboard shortcuts</h3><dl>${SHORTCUTS.map(s => `<dt><kbd>${esc(s[0])}</kbd></dt><dd>${esc(s[1])}</dd>`).join("")}</dl>
      <p>On a phone: double-tap the left or right side to skip 10 seconds.</p><button class="btn" data-help-close="1">Close</button>`;
    helpBox.hidden = false; ccMenu.hidden = epsPanel.hidden = true; $("button", helpBox).focus();
  }
  helpBox.addEventListener("click", e => { if (e.target.closest("[data-help-close]")) helpBox.hidden = true; });
  // AirPlay (Safari on iPhone, iPad and Mac): the button shows when an Apple TV or AirPlay speaker is around.
  const airBtn = $('[data-act="airplay"]', el);
  if (window.WebKitPlaybackTargetAvailabilityEvent) {
    video.addEventListener("webkitplaybacktargetavailabilitychanged", e => { airBtn.hidden = e.availability !== "available"; });
    airBtn.addEventListener("click", () => video.webkitShowPlaybackTargetPicker());
  }
  function togglePip() {
    if (document.pictureInPictureElement) document.exitPictureInPicture().catch(() => {});
    else if (video.requestPictureInPicture) video.requestPictureInPicture().catch(() => {});
  }
  function flashSeek(text, side) {
    seekHint.textContent = text; seekHint.className = "p-seekhint " + side;
    void seekHint.offsetWidth; seekHint.classList.add("go");
  }
  function paint() {
    const d = total(), t = seekTarget != null ? seekTarget : now();
    const r = d ? Math.min(1, t / d) : 0;
    if (!dragging) { fill.style.width = r * 100 + "%"; knob.style.left = r * 100 + "%"; }
    scrub.setAttribute("aria-valuemax", Math.floor(d)); scrub.setAttribute("aria-valuenow", Math.floor(t));
    scrub.setAttribute("aria-valuetext", clock(t) + " of " + clock(d));
    timeEl.textContent = clock(t) + " / " + clock(d);
    endsEl.textContent = d && !el.classList.contains("is-live") ? "ends " + new Date(Date.now() + (d - t) * 1000 / (video.playbackRate || 1)).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" }) : "";
    if (video.buffered.length && d) buf.style.width = Math.min(100, ((offset + video.buffered.end(video.buffered.length - 1)) / d) * 100) + "%";
    const left = d - t;
    if (next && d && left <= 30 && left > 0 && !nextHidden && opt("autoplay", true) && Together.steers()) {
      if (nextCard.hidden) {
        $(".frame", nextCard).innerHTML = thumbFor(next);
        $(".name", nextCard).textContent = subtitleFor(next);
        $('[data-act="cancel-next"]', nextCard).textContent = "Hide";
        nextCard.hidden = false;
        if (TV && !openPanel()) $(".btn.primary", nextCard).focus({ preventScroll: true });
      }
      $(".label", nextCard).textContent = "Next episode in " + Math.ceil(left) + "s";
    } else if (!nextCard.hidden && nextCard.dataset.credits) {
      const wait = 10 - Math.floor((Date.now() - +nextCard.dataset.at) / 1000);    // credits: count down 10 s, then go
      $(".label", nextCard).textContent = "Next episode in " + Math.max(0, wait) + "s";
      if (wait <= 0 && !video.paused) { delete nextCard.dataset.credits; playNext(true); }
    } else if (!nextCard.hidden && left > 30) nextCard.hidden = true;
  }
  function setPlayingUI() {
    const playing = !video.paused;
    $("use", toggleBtn).setAttribute("href", playing ? "#i-pause" : "#i-play");
    toggleBtn.setAttribute("aria-label", playing ? "Pause" : "Play");
    if (playing && el.classList.contains("ambient")) startAmbient(); else stopAmbient();
  }
  function toggle() {
    if (Together.on() && !Together.steers()) {      // not steering: Play joins back in where the room is; nothing else
      if (!Together.paused() && video.paused && !holding) video.play().catch(() => {}); else Together.maySteer();
      return;
    }
    if (holding || !video.paused) userPause(); else video.play().catch(() => {});
    Together.steer(video.paused || holding ? "pause" : "play");
    $("use", flash).setAttribute("href", video.paused ? "#i-pause" : "#i-play");
    flash.classList.remove("go"); void flash.offsetWidth; flash.classList.add("go");
  }
  let seekTarget = null, seekTimer = 0, previewTimer = 0;
  function seekBy(s) {
    if (!total()) return wake();
    if (!el.classList.contains("is-live") && !Together.maySteer()) return wake();
    if (live() && !el.classList.contains("is-live")) {
      // Converted video: pressing →→→ quickly lands once, instead of restarting the converter on every press.
      seekTarget = Math.max(0, Math.min(total() - 1, (seekTarget != null ? seekTarget : now()) + s));
      clearTimeout(seekTimer);
      seekTimer = setTimeout(() => { const t = seekTarget; seekTarget = null; Together.steer("seek", { t: seekTo(t) }); }, 700);
      previewAt(seekTarget); paint();
    } else { Together.steer("seek", { t: seekTo(now() + s) }); previewAt(Math.max(0, now())); }
    if (!lastTap.touchDbl) flashSeek((s < 0 ? "− " : "+ ") + Math.abs(s) + " s", s < 0 ? "left" : "right");
    wake();
  }
  function previewAt(sec) {
    const d = total(); if (!d) return;
    hoverTime.style.left = Math.min(100, sec / d * 100) + "%"; htLabel.textContent = clock(sec); showThumb(sec);
    scrub.classList.add("previewing"); clearTimeout(previewTimer);
    previewTimer = setTimeout(() => scrub.classList.remove("previewing"), 1600);
  }
  function wake() {
    el.classList.remove("idle");
    clearTimeout(idleTimer);
    idleTimer = setTimeout(() => { if (!video.paused && !dragging && !openPanel()) el.classList.add("idle"); }, TV ? 6000 : 2800);
  }
  function setAmbient(on) {
    el.classList.toggle("ambient", on);
    $('[data-act="ambient"]', el).setAttribute("aria-pressed", on);
    prefs.set("ambient", on);
    if (on && !video.paused) startAmbient(); else stopAmbient();
  }
  function startAmbient() {
    if (ambientTimer) return;
    const draw = () => { try { if (video.readyState >= 2) ctx.drawImage(video, 0, 0, canvas.width, canvas.height); } catch (e) {} };
    draw(); ambientTimer = setInterval(draw, 160);
  }
  function stopAmbient() { clearInterval(ambientTimer); ambientTimer = 0; }
  function ratioAt(x) { const r = scrub.getBoundingClientRect(); return Math.max(0, Math.min(1, (x - r.left) / r.width)); }

  video.addEventListener("timeupdate", () => { paint(); save(false); checkMarkers(now()); });
  ["keydown", "pointerdown"].forEach(ev => el.addEventListener(ev, () => { lastInput = Date.now(); }, true));
  video.addEventListener("progress", paint);
  video.addEventListener("durationchange", () => { paint(); drawMarks(); });
  video.addEventListener("play", () => { if (holdResume) { holdResume = false; return; } setPlayingUI(); wake(); clearTimeout(pauseTimer); pauseInfo.hidden = true; });
  video.addEventListener("pause", () => { if (holding) return; setPlayingUI(); save(true); wake(); clearTimeout(pauseTimer);
    if (!video.ended) pauseTimer = setTimeout(() => { if (video.paused && !el.hidden && errorBox.hidden) showPauseInfo(); }, 2500); });
  // A pause or a play nobody pressed here (headphones, a keyboard's media keys, the system's controls): on a screen that
  // steers a room, the room's too. (Not a load, the end, or the room's own: those aren't anyone's. A wait for video or a
  // skip under way never pauses it by itself, so a pause that comes in the middle of one is somebody's.)
  video.addEventListener("pause", () => {
    if (holding || video.ended || !video.readyState || Date.now() - loadedAt < 1500) return;
    if (document.hidden) return;               // (a phone locked, or another app in front: the phone paused it, not a person)
    if (Together.on() && Together.steers() && !Together.paused()) Together.steer("pause");
  });
  video.addEventListener("play", () => {
    if (loadPlay) { loadPlay = false; return; }
    if (!spinner.hidden || Date.now() - loadedAt < 1500 || el.hidden) return;      // (a video starting: the room decides)
    if (Together.on() && Together.steers() && Together.paused()) Together.steer("play");
  });
  video.addEventListener("waiting", () => {
    if (el.hidden || !errorBox.hidden) return;
    showSpinner(plan && plan.mode !== "direct" ? "Getting the next part ready…" : "Loading…");
    stalled();
  });
  ["playing", "canplay", "seeked"].forEach(ev => video.addEventListener(ev, () => { if (!holding && (!video.paused || ev !== "seeked")) hideSpinner(); }));
  video.addEventListener("ended", () => {
    save(true);
    if (sleepPlan.mode === "end") return goToSleep();
    if (next && !nextHidden && opt("autoplay", true)) playNext(true); else wake();
  });
  video.addEventListener("error", () => {
    if (el.classList.contains("is-live") && archiveNext && archiveNext()) return;
    if (el.classList.contains("is-live") && liveFallback && liveFallback()) return;
    if (el.classList.contains("is-live") && video.getAttribute("src")) return showError("This channel isn't available right now", "Free channels come and go. Try another one, or try this one later.");
    if (!item || (!video.getAttribute("src") && !hls)) return;
    playbackFailed();
  });
  video.addEventListener("click", e => { if (e.pointerType !== "touch" && !lastTap.touch) toggle(); lastTap.touch = false; });
  video.addEventListener("dblclick", e => { if (!lastTap.touchDbl) fullscreen(); lastTap.touchDbl = false; });
  // Phones: tap shows the controls (or pauses when they're showing); double-tap a side skips 10 seconds.
  video.addEventListener("pointerup", e => {
    if (e.pointerType !== "touch") return;
    lastTap.touch = true;
    const now_ = Date.now(), r = video.getBoundingClientRect(), side = e.clientX < r.left + r.width / 2 ? "left" : "right";
    if (now_ - lastTap.t < 320 && Math.abs(e.clientX - lastTap.x) < 80) {
      clearTimeout(tapTimer); lastTap.t = 0; lastTap.touchDbl = true;
      seekBy(side === "left" ? -10 : 10); flashSeek(side === "left" ? "− 10 s" : "+ 10 s", side); return;
    }
    lastTap.t = now_; lastTap.x = e.clientX;
    const wasIdle = el.classList.contains("idle");
    clearTimeout(tapTimer);
    tapTimer = setTimeout(() => { if (wasIdle) wake(); else toggle(); }, 330);
  });
  el.addEventListener("mousemove", wake);

  scrub.addEventListener("pointerdown", e => {
    dragging = true; scrub.classList.add("drag"); scrub.setPointerCapture(e.pointerId);
    const r = ratioAt(e.clientX); fill.style.width = knob.style.left = r * 100 + "%";
  });
  scrub.addEventListener("pointermove", e => {
    const r = ratioAt(e.clientX);
    htLabel.textContent = clock(r * total()); hoverTime.style.left = r * 100 + "%"; showThumb(r * total());
    if (dragging) fill.style.width = knob.style.left = r * 100 + "%";
  });
  scrub.addEventListener("pointerup", e => {
    if (!dragging) return;
    dragging = false; scrub.classList.remove("drag");
    if (total()) userSeek(ratioAt(e.clientX) * total());
    wake();
  });
  volume.addEventListener("input", () => { video.volume = +volume.value; video.muted = +volume.value === 0; prefs.set("volume", +volume.value); });
  video.addEventListener("volumechange", () => {
    $('[data-act="mute"] use', el).setAttribute("href", video.muted || !video.volume ? "#i-mute" : "#i-vol");
    $('[data-act="mute"]', el).setAttribute("aria-label", video.muted ? "Unmute" : "Mute");
    prefs.set("muted", video.muted);
  });
  video.dispatchEvent(new Event("volumechange"));

  function fullscreen() {
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    else if (el.requestFullscreen) el.requestFullscreen().catch(() => {});
    else if (video.webkitEnterFullscreen) video.webkitEnterFullscreen();
  }
  document.addEventListener("fullscreenchange", () => {
    const on = !!document.fullscreenElement;
    $('[data-act="full"] use', el).setAttribute("href", on ? "#i-unfull" : "#i-full");
    $('[data-act="full"]', el).setAttribute("aria-label", on ? "Exit full screen" : "Full screen");
  });

  el.addEventListener("click", e => {
    const b = e.target.closest("[data-act]"); if (!b) return;
    const a = b.dataset.act;
    if (a === "close") requestClose();
    else if (a === "toggle") toggle();
    else if (a === "rew") seekBy(-10);
    else if (a === "fwd") seekBy(30);
    else if (a === "mute") video.muted = !video.muted;
    else if (a === "next") { if (el.classList.contains("is-live")) zap(1); else playNext(); }
    else if (a === "cancel-next") { nextHidden = true; nextCard.hidden = true; delete nextCard.dataset.credits; toggleBtn.focus({ preventScroll: true }); }
    else if (a === "skip") { userSeek(+skipBtn.dataset.to); skipBtn.hidden = true; toggleBtn.focus({ preventScroll: true }); }
    else if (a === "opts") { if (optsBox.hidden) optsOpen(); else optsBox.hidden = true; }
    else if (a === "still-yes") { autoNexts = 0; stillBox.hidden = true; video.play().catch(() => {}); }
    else if (a === "restart") { userSeek(0); chip.hidden = true; }
    else if (a === "full") fullscreen();
    else if (a === "ambient") setAmbient(!el.classList.contains("ambient"));
    else if (a === "cc") { if (ccMenu.hidden) ccMenuOpen(); else ccMenu.hidden = true; }
    else if (a === "eps") { if (epsPanel.hidden) epsOpen(); else epsPanel.hidden = true; }
    else if (a === "pip") togglePip();
    else if (a === "rec") recPress();
    else if (a === "disc-save" && discOn) { discBtn.disabled = true; discQuick(discOn.drive).then(ok => { discBtn.disabled = ok; if (ok) $("span", discBtn).textContent = "Saving to your library"; }); }
    else if (a === "help") helpToggle();
    else if (a === "retry") { const it = item; errorBox.hidden = true; hlsSession = null; video.removeAttribute("src"); open(it); }
    else if (a === "convert") {
      api("/api/admin/convert", { items: [item.id] }).then(r => {
        $(".p-error p", el).textContent = r.queued ? "Queued. Sofa is converting it in the background; watch its progress on the Server page (Converting). It will play directly once done."
          : "It's already queued or converted. See the Server page (Converting).";
        b.remove();
      }).catch(ex => { $(".p-error p", el).textContent = ex.message; });
    }
    else if (a === "speed") setSpeed(SPEEDS[(SPEEDS.indexOf(speed) + 1) % SPEEDS.length]);
    else if (a === "room") roomToggle();
  });
  document.addEventListener("keydown", e => {
    if (el.hidden || e.metaKey || e.ctrlKey || e.altKey) return;
    if (document.querySelector(".dialog-scrim")) return;       // a dialog over the player (a room's code being typed) has the keys
    const k = e.key;
    lastInput = Date.now();
    if (k === "MediaPlayPause") {                              // (or the same press came as a media key first)
      if (lastInput - mediaKeyAt < 500) { e.preventDefault(); return; }
      keyAt = lastInput;
    }
    // An open panel (episodes, audio/subtitles, options, shortcuts, "still watching?", an error) keeps the remote inside it.
    const panel = openPanel();
    if (panel && ARROWS[k]) { e.preventDefault(); spatialMove(ARROWS[k], panel, ".now, [aria-checked='true'], .btn.primary, button"); wake(); return; }
    if (panel && (k === "Escape" || k === "Backspace") && panel !== errorBox && panel !== stillBox) { e.preventDefault(); closePanels(); return; }
    if ((k === "s" || k === "S") && !skipBtn.hidden) { e.preventDefault(); skipBtn.click(); return; }
    if (TV && ARROWS[k] && !panel) { e.preventDefault(); remoteArrow(k); return; }
    if (/^[0-9]$/.test(k) && total() && !el.classList.contains("is-live") && !(e.target.closest && e.target.closest("input"))) { e.preventDefault(); userSeek(total() * (+k) / 10); wake(); return; }
    const onButton = e.target.closest && e.target.closest("button") && (k === " " || k === "Enter");
    if (onButton) return;
    const controlsHidden = el.classList.contains("idle");
    const map = {
      " ": toggle, k: toggle, Enter: toggle, MediaPlayPause: toggle,
      ArrowLeft: () => seekBy(-10), j: () => seekBy(-10), ArrowRight: () => seekBy(10), l: () => seekBy(30),
      p: togglePip, r: recPress, MediaRecord: recPress, w: roomToggle, e: () => { if (!epsBtn.hidden) { if (epsPanel.hidden) epsOpen(); else epsPanel.hidden = true; } }, "?": helpToggle,
      "<": () => speedBy(-1), ">": () => speedBy(1), ",": () => speedBy(-1), ".": () => speedBy(1),
      MediaRewind: () => seekBy(-10), MediaFastForward: () => seekBy(30),
      ArrowUp: () => { video.volume = Math.min(1, video.volume + 0.1); volume.value = video.volume; },
      ArrowDown: () => { video.volume = Math.max(0, video.volume - 0.1); volume.value = video.volume; },
      f: fullscreen, m: () => { video.muted = !video.muted; }, n: playNext, c: () => { if (plan && !ccBtn.hidden) { if (ccMenu.hidden) ccMenuOpen(); else ccMenu.hidden = true; } },
      PageUp: () => zap(-1), PageDown: () => zap(1), ChannelUp: () => zap(-1), ChannelDown: () => zap(1),
      Escape: () => { if (!document.fullscreenElement) requestClose(); }, Backspace: requestClose, GoBack: requestClose
    };
    if (e.target === volume && /^Arrow/.test(k)) return;
    // With controls showing, arrows move between buttons (TV remotes); hidden, they seek.
    if (!controlsHidden && /^Arrow(Up|Down)$/.test(k) && e.target.closest && e.target.closest(".p-row")) return;
    // Live TV with the controls out of the way: up/down on the remote change channel.
    if (controlsHidden && el.classList.contains("is-live") && /^Arrow(Up|Down)$/.test(k)) { e.preventDefault(); zap(k === "ArrowUp" ? -1 : 1); wake(); return; }
    if (map[k]) { e.preventDefault(); map[k](); wake(); }
  });

  /* The TV remote (Fire TV Silk, Android TV): like Netflix on a TV.
     Controls hidden: left/right skip 10 s, up/down (or OK) bring the controls up on the timeline.
     On the timeline: left/right skip, OK pauses, down goes to the buttons. Live TV: up/down change channel. */
  const panels = () => [stillBox, errorBox, helpBox, optsBox, roomBox, epsPanel, ccMenu];
  function openPanel() { return panels().find(x => !x.hidden) || null; }
  function closePanels() {
    const back = !epsPanel.hidden ? epsBtn : !ccMenu.hidden ? ccBtn : !optsBox.hidden ? $('[data-act="opts"]', el) : !roomBox.hidden ? roomBtn : toggleBtn;
    helpBox.hidden = optsBox.hidden = roomBox.hidden = epsPanel.hidden = ccMenu.hidden = true;
    if (back && !back.hidden) back.focus(); else toggleBtn.focus();
    wake();
  }
  function remoteArrow(k) {
    const isLive = el.classList.contains("is-live"), horiz = k === "ArrowLeft" || k === "ArrowRight";
    const hidden = el.classList.contains("idle");
    document.body.classList.add("tv-nav");
    if (hidden) {
      if (isLive && !horiz) { zap(k === "ArrowUp" ? -1 : 1); wake(); return; }
      if (horiz && !isLive) { seekBy(k === "ArrowLeft" ? -10 : 10); wake(); scrub.focus({ preventScroll: true }); return; }
      wake(); (isLive ? toggleBtn : scrub).focus({ preventScroll: true }); return;
    }
    if (document.activeElement === scrub && horiz) { seekBy(k === "ArrowLeft" ? -10 : 10); wake(); return; }
    if (!spatialMove(ARROWS[k], el, isLive ? '[data-act="toggle"]' : ".scrub", true) && k === "ArrowUp" && document.activeElement !== skipBtn && !skipBtn.hidden) skipBtn.focus();
    wake();
  }
  scrub.addEventListener("keydown", e => {
    if ((e.key === "Enter" || e.key === " ") && !TV) return;
    if (e.key === "Enter") { e.preventDefault(); e.stopPropagation(); toggle(); wake(); }
  });
  window.addEventListener("pagehide", () => {
    save(true);
    if (hlsSession) fetch("/api/hls/stop", { method: "POST", keepalive: true, credentials: "same-origin",
                                             headers: { "Content-Type": "application/json", "X-Sofa": "1" }, body: "{}" }).catch(() => {});
  });
  function speedBy(step) {
    const list = [0.75, 1, 1.25, 1.5, 2], i = Math.max(0, list.indexOf(speed));
    if (setSpeed(list[Math.max(0, Math.min(list.length - 1, i + step))])) flashSeek(speed + "×", "mid");
  }
  function setSpeed(r, follow) {              // follow: the room said so (not a press here)
    if (!follow && !Together.maySteer()) return false;
    speed = r; video.playbackRate = r; $(".speed", el).textContent = r + "×";
    if (!follow) Together.steer("rate", { rate: r });
    return true;
  }
  /* Watch together: the room's panel, and what the room (client: Together) needs of this player */
  function roomToggle() {
    if (!roomBox.hidden) { roomBox.hidden = true; roomBtn.focus(); return; }
    if (!item || roomBtn.hidden) return;
    helpBox.hidden = optsBox.hidden = epsPanel.hidden = ccMenu.hidden = true;
    Together.paint(roomBox); roomBox.hidden = false; wake();
    const f = $("button", roomBox); if (f) f.focus();
  }
  const sync = {
    item: () => item && !el.hidden && !el.classList.contains("is-live") ? item.id : null,
    at: () => now(),
    rate: () => speed,
    paused: () => video.paused && !holding,
    // still getting the video, or a skip under way: not the moment to measure where it is
    busy: playing => !plan || loading || holding || video.seeking || seekTarget != null || !errorBox.hidden || video.readyState < (playing ? 3 : 1),
    live: () => live(),
    seek: t => seekTo(t),
    play: () => { if (!holding) return video.play(); return Promise.resolve(); },
    pause: () => { if (holding) endHold(false); video.pause(); },
    nudge: k => { const r = speed * (1 + k); if (Math.abs(video.playbackRate - r) > 0.0005) video.playbackRate = r; },
    speed: r => { if (r !== speed) setSpeed(r, true); },
    open: (it, at, rate) => open(it, null, { room: true, at, rate }),
    panel: () => roomBox, button: () => roomBtn
  };
  // What's been watched is kept this many seconds behind (← and J on a keyboard go back in it; a remote doesn't).
  // hls.js keeps all of it unless it's told: a channel left on filled whatever memory the browser would give it.
  const LIVE_BEHIND = TV ? 30 : 90;
  let hls = null, liveList_ = null, liveIdx = 0, archiveTuned = 0, archiveNext = null, archiveEnded = null, liveTuned = 0, liveFallback = null;
  // REC: what's on the channel at home, from now to the end of its programme (an hour without a guide); again, it stops
  let liveCh = null, recArmed = 0;
  const recNow = () => liveCh && dvrData && dvrData.recordings.find(r => r.channel === liveCh.id && (r.state === "recording" ||
    (r.state === "scheduled" && r.start <= Date.now() / 1000 + 60)));
  function recShow() {
    if (recBtn.hidden || !liveCh) return;
    if (!dvrData && !dvrLoading) { loadDvr().then(recShow); return; }
    const r = recNow();
    recBtn.setAttribute("aria-pressed", !!r);
    recBtn.setAttribute("aria-label", r ? "Recording: press to stop" : "Record");
    recBtn.title = r ? "Recording " + r.title + " until " + hhmm(r.stop) + ". Press to stop (R)" : "Record what's on (R)";
  }
  async function recPress() {
    const ch = liveCh;
    if (!ch || recBtn.hidden) return;
    const r = recNow();
    try {
      if (r) {
        if (TV ? Date.now() - recArmed > 4000 : !confirm("Stop recording " + r.title + "? What's recorded so far is kept and filed.")) {
          if (TV) { recArmed = Date.now(); toast("Press REC again to stop recording."); }
          return;
        }
        recArmed = 0;
        await api("/api/dvr", { cancel: r.id });
        toast("Stopped. What's recorded is filed.");
      } else {
        const x = (await api("/api/dvr", { now: ch.id })).recording;
        toast(x.state === "conflict" ? "It can't record now: " + x.why : "Recording " + x.title + " until " + hhmm(x.stop) + ".");
      }
    } catch (e) { toast(e.message); }
    await loadDvr();                                    // (and Live TV's Recordings tab is there on the way back)
    if (liveCh === ch) recShow();
  }
  const filmName = f => f.title + (f.year ? " (" + f.year + ")" : "");
  function loadHlsJs() {
    if (window.Hls) return Promise.resolve();
    return new Promise((res, rej) => { const sc = document.createElement("script"); sc.src = "/client/vendor/hls.min.js"; sc.onload = res; sc.onerror = rej; document.head.appendChild(sc); });
  }
  // The channels next up and next down: their playlists are fetched ahead by Sofa (no video), so a change of channel
  // starts from what's already there. At home only: away, a channel plays straight from where it's streamed.
  function warmNear(ch, list) {
    if (!list || list.length < 2 || ch.archive || ch.src || ch.tuner) return;
    const i = list.indexOf(ch), near = [list[(i + 1) % list.length], list[(i - 1 + list.length) % list.length]].filter(c => c && c !== ch && !c.archive && !c.tuner && !c.down);
    if (near.length) api("/api/live/warm", { ids: near.map(c => c.id) }).catch(() => {});
  }
  async function openLive(ch, list, tried) {
    if (!ch) return;
    stopDialPeek();                                     // (one picture of a channel at a time)
    if (!ch.archive) liveSeen(ch.id);
    // an Internet Archive channel: films on the channel's clock, played from archive.org (sofa/archive.py)
    let onAir = null;
    if (ch.archive) {
      try { onAir = await api("/api/live/archive/" + ch.id + "/now"); }
      catch (e) { toast(ch.name + " isn't available right now. " + e.message); return; }
    }
    // on a Sofa box, and in the Fire TV and Android TV app from 1.2 (NATIVE.live): the device's own player, on its video
    // chip; up and down change the channel there. A tuner's channel goes
    // by its own number (5.1), and a channel that may be recorded says so (`rec`: at home, and never a Visitor's, a Kids
    // profile's or a guest's): the box's player has REC for those, and its guide for a tuner's (Sofa Box OS 1.1.92)
    if (NATIVE && (window.SofaBox || NATIVE.live) && !nativeFailed.has("live:" + ch.id)) {
      // An adult channel's name stays on the Adult page: the box's player, its phone remote and "what's playing" get
      // the number alone.
      const xxx = !!ch.adult, called = c => c.adult ? "Channel " + (c.number || "") : c.name;
      MusicPlayer.pause();
      if (window.SofaBox) BoxCard.show({ label: "LIVE TV", title: called(ch), sub: xxx ? "" : [ch.guide_number || ch.number, onAir ? filmName(onAir.film) : ch.about || ch.group || ""].filter(Boolean).join(" · ") });
      // Up and down on the box go through the channels sent with this one: 600 of them at most, the ones around it
      // (a longer list used to send this one alone, and up and down did nothing).
      const whole = list || [ch], at = Math.max(0, whole.indexOf(ch)), may = dvrMay();
      const all = whole.length <= 600 ? whole : Array.from({ length: 600 }, (_, k) => whole[(at - 300 + k + whole.length) % whole.length]);
      const to = c => ({ id: c.id, name: called(c), group: c.adult ? "" : c.group || "", archive: !!c.archive, number: c.guide_number || c.number || null,
                         tuner: !!c.tuner, rec: !!(may && c.recordable && !c.archive),
                         alt: c.src ? [] : c.alt || [],     // (the same channel from other lists, for the app's player to try)
                         url: c.src || location.origin + (c.archive ? "/api/live/archive/" + c.id + "/now" : "/live/" + c.id + "/index.m3u8") });
      nativeItem = { id: "live:" + ch.id, live: true, channel: ch, list: whole }; nativeQueue = null;
      warmNear(ch, whole);
      NATIVE.play(JSON.stringify({ item: null, live: true, adult: xxx, title: called(ch), sub: xxx ? "" : onAir ? filmName(onAir.film) : ch.group || "", at: Math.max(0, all.indexOf(ch)),
        number: ch.guide_number || ch.number || null, programs: onAir ? [onAir.film].concat(onAir.next).map(f => ({ title: f.title, year: f.year || null, ad: !!f.ad })) : [],
        url: onAir ? onAir.film.url : to(ch).url, start_at: onAir ? onAir.offset : 0, then: onAir ? onAir.next.map(f => f.url) : [],
        channels: all.map(to), duration: 0, subtitles: [], markers: [], h24: H24 }));
      return;
    }
    MusicPlayer.pause();
    enterHistory();
    returnFocus = returnFocus || document.activeElement;
    liveList_ = list || [ch]; liveIdx = Math.max(0, liveList_.indexOf(ch.seat || ch));    // (a stand-in keeps its channel's place)
    warmNear(ch.seat || ch, liveList_);
    item = null; plan = { mode: "live", subtitles: [] }; offset = 0; next = null;
    el.classList.add("is-live");
    errorBox.hidden = chip.hidden = nextCard.hidden = ccMenu.hidden = epsPanel.hidden = helpBox.hidden = pauseInfo.hidden = true;
    ccBtn.hidden = epsBtn.hidden = true; pipBtn.hidden = TV || !document.pictureInPictureEnabled;
    liveCh = ch; recBtn.hidden = !(ch.recordable && dvrMay()); recShow(); roomBtn.hidden = roomBox.hidden = true;
    showSpinner("Tuning in…");
    const shown = ch.guide_number || ch.number;         // (a tuner's channel by its own number: 5.1)
    $(".p-show", el).innerHTML = (shown ? `<b class="p-num">${esc(shown)}</b>` : "") + esc(ch.name) + '<span class="live-badge">LIVE</span>';
    archiveNext = null;
    $(".p-title", el).textContent = (ch.about ? ch.about + " · " : "") + ch.group + (liveList_.length > 1 ? "  (Page Up / Page Down changes channel)" : "");
    $('[data-act="next"]', el).hidden = liveList_.length < 2;
    modeEl.hidden = true;
    el.hidden = false; document.body.style.overflow = "hidden";
    if (hls) { hls.destroy(); hls = null; }
    const myTune = ++liveTuned;
    liveFallback = null;
    if (onAir) {                                        // a film from archive.org, from where the channel is now
      $(".p-title", el).textContent = filmName(onAir.film) + (liveList_.length > 1 ? "  (Page Up / Page Down changes channel)" : "");
      const tuned = ++archiveTuned;
      let skipped = 0;                                  // a tape the archive can't send: the next one, from its start
      archiveNext = () => {
        const f = onAir.next[skipped++];
        if (tuned !== archiveTuned || !f || skipped > 3) return false;
        $(".p-title", el).textContent = filmName(f);
        video.src = f.url; video.play().catch(() => {});
        return true;
      };
      video.src = onAir.film.url;
      video.addEventListener("loadedmetadata", () => { try { video.currentTime = onAir.offset; } catch (e) {} }, { once: true });
      video.removeEventListener("ended", archiveEnded);     // (the last channel's, when it was left before its film ended)
      archiveEnded = () => { if (tuned === archiveTuned && el.classList.contains("is-live")) openLive(ch, liveList_); };
      video.addEventListener("ended", archiveEnded, { once: true });
      video.play().catch(() => {});
      wake(); toggleBtn.focus();
      return;
    }
    // At home through Sofa. Away from home (and on a public Sofa) straight from where the channel is streamed, or not at
    // all: a channel that won't play that way on this device is left out of its list here from now on (liveNoDirect).
    const src = ch.src || "/live/" + ch.id + "/index.m3u8";
    // The same channel from another list (`alt`): when this one doesn't play, the next is tried before giving up.
    const spare = ch.src ? null : (ch.alt || []).filter(id => id !== ch.id && !(tried || []).includes(id))[0];   // (at home: away, each has its own address)
    if (spare) liveFallback = () => {
      if (myTune !== liveTuned || !el.classList.contains("is-live")) return false;
      liveFallback = null;
      openLive(Object.assign({}, ch, { id: spare, src: undefined, seat: ch.seat || ch }), list, (tried || []).concat(ch.id));
      return true;
    };
    else if (ch.src) liveFallback = () => {
      if (myTune !== liveTuned || !el.classList.contains("is-live")) return false;
      liveFallback = null; noDirect(ch.id);
      showError(ch.name + " doesn't play here", "Away from home, a channel plays straight from where it's streamed, and this one doesn't allow that on this device. It's left out of the list here from now on.");
      return true;
    };
    if (nativeHls) { video.src = src; }
    else {
      try { await loadHlsJs(); } catch (e) { return showError("Live TV couldn't start", "The video library for live streams didn't load."); }
      if (myTune !== liveTuned) return;                 // another channel was chosen meanwhile
      if (!window.Hls.isSupported()) { video.src = src; }
      else {
        hls = new window.Hls({ liveDurationInfinity: true, backBufferLength: LIVE_BEHIND });
        hls.on(window.Hls.Events.ERROR, (_, data) => {
          if (!data.fatal) return;
          if (!ch.src) api("/api/live/failed/" + ch.id, {}).catch(() => {});      // (Sofa looks at it itself, next)
          if (liveFallback && liveFallback()) return;
          if (ch.tuner) showError(ch.name + " didn't come in", "Every tuner may be in use (someone watching, or a recording), or the antenna lost the signal. Try again in a moment.");
          else showError(ch.name + " isn't available right now", "Free channels come and go. Try another one, or try this one later.");
        });
        hls.loadSource(src); hls.attachMedia(video);
      }
    }
    video.play().catch(() => {});
    wake(); toggleBtn.focus();
  }
  // A DVD from the drive: converted as it plays (sofa/disc.py), so like Live TV it plays on from where it is; Save this
  // disc is in the bar, and the stream stops when the player closes.
  let discOn = null;
  async function openDisc(p) {
    MusicPlayer.pause();
    enterHistory();
    returnFocus = returnFocus || document.activeElement;
    liveList_ = null; item = null; plan = { mode: "live", subtitles: [] }; offset = 0; next = null; liveCh = null; discOn = p;
    el.classList.add("is-live", "is-disc");
    errorBox.hidden = chip.hidden = nextCard.hidden = ccMenu.hidden = epsPanel.hidden = helpBox.hidden = pauseInfo.hidden = true;
    ccBtn.hidden = epsBtn.hidden = recBtn.hidden = roomBtn.hidden = roomBox.hidden = true; pipBtn.hidden = TV || !document.pictureInPictureEnabled;
    discBtn.hidden = false; discBtn.disabled = false;
    $(".p-show", el).innerHTML = esc(p.name) + '<span class="live-badge disc-badge">DVD</span>';
    $(".p-title", el).textContent = "Title " + p.title + " · " + longTime(p.seconds);
    $('[data-act="next"]', el).hidden = true; modeEl.hidden = true;
    el.hidden = false; document.body.style.overflow = "hidden";
    showSpinner("Starting the disc…");
    if (hls) { hls.destroy(); hls = null; }
    const failed = async () => {
      let why = "";
      try { why = (await api("/api/admin/disc/playing?session=" + p.session)).error || ""; } catch (e) {}
      if (discOn === p) showError("The disc stopped playing", why || "The drive stopped answering. Take the disc out, put it back in and try again.");
    };
    if (nativeHls) { video.src = p.url; video.addEventListener("error", failed, { once: true }); }
    else {
      try { await loadHlsJs(); } catch (e) { return showError("The disc couldn't start", "The video library for streams didn't load."); }
      if (discOn !== p) return;
      if (!window.Hls.isSupported()) video.src = p.url;
      else {
        hls = new window.Hls({ backBufferLength: LIVE_BEHIND });
        hls.on(window.Hls.Events.ERROR, (_, data) => { if (data.fatal) failed(); });
        hls.loadSource(p.url); hls.attachMedia(video);
      }
    }
    video.play().catch(() => {});
    wake(); toggleBtn.focus();
  }
  function discEnd() {
    if (!discOn) return;
    api("/api/admin/disc", { action: "play_stop", session: discOn.session }).catch(() => {});
    discOn = null; discBtn.hidden = true; el.classList.remove("is-disc");
  }
  function zap(step) {
    if (!liveList_ || liveList_.length < 2) return;
    liveIdx = (liveIdx + step + liveList_.length) % liveList_.length;
    openLive(liveList_[liveIdx], liveList_);
  }
  window.SofaVideoOpen = () => !el.hidden;
  window.addEventListener("popstate", () => {
    const scrim = document.querySelector(".dialog-scrim");
    if (scrim) { scrim.remove(); return; }
    if (el.hidden) return;
    const panel = openPanel();
    if (panel && panel !== errorBox && panel !== stillBox) {        // Back closes the panel and keeps watching
      closePanels(); history.pushState({ sofaLayer: "player" }, ""); return;
    }
    close();
  });
  const capsQuery = device => {
    const c = device && nativeCaps ? nativeCaps : caps;
    return Object.keys(c).map(k => k + "=" + (typeof c[k] === "number" ? c[k] : c[k] ? 1 : 0)).join("&");
  };
  /* Inside the Fire TV app: Android's own player plays it (the file as it is, mostly), and says where it
     stopped when it's closed (window.sofaNativeDone). */
  // a video the device's own player couldn't start plays here; the next one tries the device's player again
  let nativeItem = null, nativeQueue = null, nativeHome = false;
  const nativeFailed = new Set();
  const nativeSub = it => it.kind === "episode" ? subtitleFor(it) : it.kind === "movie" ? String(it.year || "") : "";
  async function nativeOpen(it, queue, how) {
    const box = !!window.SofaBox, owner = it.show || it, adult = !!(it.adult || owner.adult), pr = prog(it.id);
    const card = at => box && BoxCard.show({ label: at ? "RESUMING" : "STARTING", title: adult ? "Playing" : owner.name || it.title,
                                             sub: adult ? "" : nativeSub(it), at });
    let shown = card(pr && !pr.done && pr.t > 30 ? pr.t : 0);  // (at once: what follows takes a moment on a Pi)
    const giveUp = e => { if (box) BoxCard.hide(); toast(e.message); };
    let p;
    try { p = await api("/api/play/" + encodeURIComponent(it.id) + "?" + capsQuery(true)); } catch (e) { giveUp(e); return; }
    if (!BoxCard.still(shown)) return;                          // Back on the card meanwhile: it doesn't start
    let url = p.url, hls = "";
    const start = pr && !pr.done && pr.t > 30 && (!p.duration || pr.t < p.duration - 30) ? pr.t : 0;
    let from = start;                  // where the stream's first picture really is
    if (!start && pr && pr.t > 30) shown = card(0);
    if (p.mode !== "direct") {        // converted from where they left off: the app adds `offset` to what it plays
      const h = prefs.get("quality", "") || p.max_height || "";
      // (the same request from another place, for a skip further than Sofa has converted: as load(at) does here)
      hls = "/api/hls/" + encodeURIComponent(it.id) + "?mode=" + p.mode + (h ? "&h=" + h : "") + "&" + capsQuery(true);
      try { const r = await api(hls + "&t=" + start.toFixed(1)); url = r.url; if (r.start != null && r.start <= start) from = r.start; }
      catch (e) { giveUp(e); return; }
      if (!BoxCard.still(shown)) return;
    }
    MusicPlayer.pause();                 // (as the page's own player does: music went on under a film in the device's)
    nativeItem = it; nativeQueue = queue && queue.includes(it) ? queue : null; nativeHome = !!(how && how.home);
    // (the device's player starts at the stream's first picture, as before; `offset` is where that really is in the video)
    const shift = p.mode === "direct" ? 0 : from;
    NATIVE.play(JSON.stringify({ item: it.id, url: location.origin + url, start: p.mode === "direct" ? start : 0, offset: shift, duration: p.duration || 0,
      hls: hls && location.origin + hls, title: owner.name || it.title, sub: nativeSub(it), adult, h24: H24,
      mode: p.mode, why: p.why || [],         // (how Sofa sends it, and why: the box's report says so; never a title)
      subtitles: p.subtitles.map(t => ({ url: location.origin + t.url + (shift ? "?offset=" + shift.toFixed(2) : ""), lang: t.lang, label: trackLabel(t) })),
      audio: p.mode === "direct" ? (p.audio || []).map(a => ({ label: trackLabel(a) })) : [],    // (its menu names them so)
      markers: p.markers || [] }));
  }
  window.sofaNativePlaying = () => BoxCard.hide();        // the box's player shows the picture now
  window.sofaNativeDone = r => {
    const it = nativeItem; nativeItem = null;
    if (!it) return;                   // (not the one this page started: its card stays as it is)
    if (!(r && r.failed && window.SofaBox)) BoxCard.hide();
    const home = nativeHome; nativeHome = false;
    // (the channel on when it stopped: the remote may have changed it in the device's player)
    const ch = it.live ? (r && r.channel && (it.list || []).find(c => c.id === r.channel)) || it.channel : null;
    if (r && r.failed && it.live) {    // a channel the device's player couldn't open: Sofa is told, and looks at it itself
      if (ch && !ch.archive && !ch.src) api("/api/live/failed/" + ch.id, {}).catch(() => {});
    }
    if (r && r.failed && window.SofaBox) {   // on a box: say so, on the card (the page's player would be the same file, slower)
      BoxCard.fail((it.live ? "This channel isn't available on the box right now." : "The box's player couldn't open it.") +
                   (r.error ? " It said: " + r.error : ""));
      return;
    }
    if (r && r.failed) {               // the device's own player couldn't start it: this page plays it instead
      nativeFailed.add(it.live ? "live:" + ch.id : it.id);
      // (from where it got to: a video that stopped part way through goes on from there, not from where it began)
      if (!it.live && r.d > 0 && r.t > 30 && r.t < r.d - 30) progress[it.id] = { t: r.t, d: r.d, done: false, at: Date.now() };
      // (a Sofa Box said so on its card above: this is the Fire TV or Android TV app, a TV's own player)
      toast("This TV's player couldn't play" + (it.live ? " this channel" : " this") + (r.error ? " (" + r.error + ")" : "") + ", so it plays here instead.");
      return it.live ? openLive(ch, it.list) : open(it, nativeQueue);
    }
    if (it.live) {                     // an archive channel's films ran out in the box's player: what's on next
      if (ch && !ch.archive) liveSeen(ch.id);          // (Last watched: the one watched last, not the one it opened on)
      if (r && r.ended && ch && ch.archive) return openLive(ch, it.list);
      rerender(); return;
    }
    if (r && r.d) progress[it.id] = { t: r.done ? r.d : r.t, d: r.d, done: !!r.done, at: Date.now() };
    const next = nativeQueue ? nativeQueue[nativeQueue.indexOf(it) + 1] : nextAfter(it);
    if (r && r.ended && next && opt("autoplay", true)) return open(next, nativeQueue, { home });
    rerender();
    if (home && !(r && r.ended))       // played from the box's Home (Resume) and stopped: back to Home
      fetch("/box/api/home", { method: "POST", headers: { "X-Sofa-Box": "1" } }).catch(() => {});
  };
  const nativeStatus = () => nativeItem ? JSON.parse(NATIVE.status() || "{}") : null;
  // For the phone remote: what's playing, and doing what it asks.
  const status = () => nativeItem ? nativeStatus() || {} : item && !el.classList.contains("is-live") ? { item: item.id, t: Math.round(now()), d: Math.round(total()), paused: video.paused && !holding } : {};
  function control(c) {
    if (nativeItem) return NATIVE.control(JSON.stringify(c));
    if (!item || el.classList.contains("is-live")) return;
    if (c.cmd === "toggle") toggle();
    else if (c.cmd === "pause") { if (!Together.on()) userPause(); else if (!video.paused || holding) toggle(); }
    else if (c.cmd === "resume") { if (Together.on()) { if (video.paused) toggle(); } else if (holding) endHold(true); else video.play().catch(() => {}); }
    else if (c.cmd === "seek" && c.t != null) userSeek(+c.t);
    else if (c.cmd === "skip" && c.by) seekBy(+c.by);
    else if (c.cmd === "next") playNext();
    else if (c.cmd === "stop") requestClose();
    wake();
  }
  return { open, openLive, openDisc, zap, capsQuery, status, control, mediaKey, sync, hlsLib: loadHlsJs, nativeHls, isLive: () => el.classList.contains("is-live"), isOpen: () => !el.hidden };
})();

/* ---------- watching together (sofa/together.py) ----------
   A room: people on this Sofa watching one title in step, each on their own screen. The room keeps one timeline on
   Sofa's clock (where the video was, at what moment, paused or not, how fast). Every screen, the host's too, works out
   where it should be now and keeps its own player there: a touch faster or slower for a small gap (a few per cent,
   which nobody hears), a jump for a big one. What the one who steers presses goes to the room first. */
const Together = (() => {
  const local = () => performance.now() / 1000;
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  // Further off than this (seconds): a jump, not a nudge. Just after joining or a skip, when a jump is expected
  // anyway, a smaller gap is jumped too; while watching, only a big one (a jump shows; a nudge doesn't).
  const JUMP = 1, JUMP_CONVERTED = 2.5, JUMP_SETTLING = 0.25, JUMP_SETTLING_CONVERTED = 0.4;
  const NUDGE_MAX = 0.08, NUDGE_GAIN = 0.5, CLOSE_ENOUGH = 0.015;
  let room = null, since = -1, gen = 0, tick = 0, away = null, mine = -1, shown = -1;
  let offset = null, samples = [], sampledAt = 0, rtt = 0; // Sofa's clock minus this one's (seconds); its round trip
  const GOOD_RTT = 0.3;      // a slower answer could be off by half its round trip: kept, but asked again soon
  let lag = 0, state = "loading", lastJump = -9, lead = 0, jumped = 0, opening = null, playRefused = false, settleUntil = 0;
  let pressing = 0;                                        // presses here on their way to Sofa
  const S = () => Player.sync;
  const offered = () => !!(session && session.user && !session.user.guest && !session.user.visitor && !window.SofaBox);
  const on = () => !!room;
  const steers = () => !room || !!room.may_steer;
  function maySteer() {
    if (steers()) return true;
    toast((room.host || "The host") + " is steering this room.");
    return false;
  }
  const where = () => !room || offset == null ? 0 : room.paused ? room.pos : room.pos + (local() + offset - room.at) * room.rate;

  /* Sofa's clock: a short request, the middle of its round trip; the quickest of the last few counts */
  async function sample() {
    const t0 = local(), r = await api("/api/together/clock"), t1 = local();
    samples.push({ rtt: t1 - t0, off: r.now - (t0 + t1) / 2 });
    if (samples.length > 8) samples.shift();
    const best = samples.reduce((a, b) => b.rtt < a.rtt ? b : a);
    offset = best.off; rtt = best.rtt;
    sampledAt = local();
  }
  async function lineUp(n) { for (let i = 0; i < n; i++) { try { await sample(); } catch (e) { await sleep(300); } } }

  function begin(r) {
    room = r; since = r.rev; mine = r.rev; shown = r.last ? r.last.rev : -1; away = r.away || null;
    lag = 0; state = "loading"; lastJump = -9; jumped = 0; playRefused = false;
    gen++; clearInterval(tick); tick = setInterval(keep, 250);
    listen(gen);
    paintAll();
  }
  function stop(why) {
    if (!room) return;
    room = null; gen++; clearInterval(tick); tick = 0; opening = null;
    try { S().nudge(0); } catch (e) {}
    paintAll();
    if (why) toast(why);
  }
  async function listen(g) {                 // news from the room
    while (room && g === gen) {
      try {
        const r = await api("/api/together/" + room.code + "/wait?tab=" + Screens.id + "&since=" + since, undefined, 45000);
        if (g !== gen || !room) return;
        if (r.gone) return stop(r.gone);
        apply(r);
        if (pressing) await sleep(150);          // (its answer brings the news; no need to ask again and again)
      } catch (e) {
        if (g !== gen) return;
        if (e.status === 403 || e.status === 404 || e.status === 410) return stop(e.message);
        await sleep(3000);
      }
    }
  }
  function apply(r, answer) {
    if (!room || r.code !== room.code) return;
    // (news from before a press here, still on its way: only who's in the room, not where the video is)
    const fresh = r.rev > since && (answer || !pressing), before = room.item;
    Object.assign(room, fresh ? r : { members: r.members, host: r.host, is_host: r.is_host, may_steer: r.may_steer, everyone: r.everyone });
    if (fresh) since = r.rev;
    if (r.away !== undefined) away = r.away;
    if (fresh && r.last && r.last.rev > shown) { shown = r.last.rev; if (r.last.rev !== mine) say(r.last); }
    paintAll();
    if (fresh && r.last && ["seek", "item", "play", "rate"].includes(r.last.act)) settleUntil = local() + 6;
    if (S().item() !== room.item || (fresh && before !== room.item)) follow(); else keep();
  }
  function say(x) {
    const it = byId.get(room.item), what = it ? (it.show ? it.show.name + " " + epCode(it) : title(it)) : "something else";
    const msg = { play: x.by + " pressed play", pause: x.by + " paused", seek: x.by + " skipped to " + clock(x.t || 0),
      rate: x.by + " set the speed to " + room.rate + "×", item: x.by + " put on " + what, joined: x.by + " joined the room",
      left: x.by + " left the room", host: room.is_host ? "You're the host now" : x.by + " is the host now",
      everyone: "Everyone can steer now", "host-only": "Only " + room.host + " steers now" }[x.act];
    if (msg) toast(msg + ".");
  }
  function follow() {                        // the room's title, at the room's place, in this page's own player
    const it = byId.get(room.item);
    if (!it) { leave("The room is playing something that isn't in your library here."); return; }
    if (opening === room.item) return;
    opening = room.item; jumped = 0;
    Promise.resolve(S().open(it, where(), room.rate)).then(() => { opening = null; settleUntil = local() + 8; keep(); }, () => { opening = null; });
  }
  /* Four times a second: where this player is against where the room is */
  function keep() {
    const before = state;
    track();
    if (state !== before && room) paintAll();              // (this screen's "in step" in the room's list)
  }
  function track() {
    if (!room || offset == null || opening) return;
    const p = S();
    if (p.item() !== room.item) return;
    if (local() - sampledAt > (rtt > GOOD_RTT ? 2 : 15)) { sampledAt = local(); sample().catch(() => {}); }
    p.speed(room.rate);
    const want = where();
    if (room.paused) {
      p.nudge(0);
      if (!p.paused()) p.pause();
      if (p.busy(false)) { state = "loading"; return; }
      lag = p.at() - want; state = "ok";
      if (Math.abs(lag) > 0.1 && local() - lastJump > 0.8) { lastJump = local(); p.seek(want); }
      return;
    }
    if (p.paused()) {
      if (!playRefused) p.play().catch(() => {           // the browser wants a press first
        playRefused = true; toast("Press Play to watch along with the room.");
      });
      return;
    }
    playRefused = false;
    if (p.busy(true)) { state = "loading"; p.nudge(0); return; }
    lag = p.at() - want;
    const settling = local() < settleUntil;
    if (Math.abs(lag) > (settling ? (p.live() ? JUMP_SETTLING_CONVERTED : JUMP_SETTLING) : p.live() ? JUMP_CONVERTED : JUMP)) {
      state = "behind"; p.nudge(0);
      if (local() - lastJump > (settling ? (p.live() ? 2 : 1) : p.live() ? 4 : 1.5)) { lastJump = local(); jumped = local(); p.seek(want + lead); }
      return;
    }
    state = "ok";
    // A jump lands a little late (the player finds a frame to start from): the next one aims that much further on
    if (jumped && local() - jumped > 0.75) { lead = Math.max(0, Math.min(1.5, lead - lag * 0.7)); jumped = 0; }
    p.nudge(Math.abs(lag) < CLOSE_ENOUGH ? 0 : Math.max(-NUDGE_MAX, Math.min(NUDGE_MAX, -lag * NUDGE_GAIN)));
  }

  async function steer(act, o) {             // a press on this screen, for the room (shown here at once)
    if (!room) return;
    o = o || {};
    const body = { tab: Screens.id, act };
    if (act === "everyone") body.everyone = !!o.everyone;
    else {
      body.t = Math.max(0, o.t != null ? o.t : act === "item" ? 0 : S().at());
      if (act === "rate") body.rate = o.rate;
      if (act === "item") body.item = o.item;
      if (offset != null) {
        room.pos = body.t; room.at = local() + offset;
        if (act === "pause") room.paused = true;
        if (act === "play" || act === "item") room.paused = false;
        if (act === "rate") room.rate = o.rate;
        if (act === "item") room.item = o.item;
      }
      lastJump = local();                    // (this player is already there)
    }
    pressing++;
    try { const r = await api("/api/together/" + room.code + "/steer", body); pressing--; mine = r.rev; apply(r, true); }
    catch (e) {
      pressing--; toast(e.message);
      if (e.status === 410) stop();
      else { since = -1; gen++; listen(gen); }  // (not taken: the room as it is, at once, puts this screen back)
    }
  }
  async function start() {
    const p = S(), id = p.item();
    if (!id || room) return;
    const box = p.panel();
    box.innerHTML = `<h4>Watch together</h4><p class="room-how">Starting a room…</p>`;
    try {
      await lineUp(3);
      begin(await api("/api/together", { tab: Screens.id, device: Screens.name(), item: id, t: p.at(), paused: p.paused(), rate: p.rate() }));
      const f = $("[data-room]", box); if (f) f.focus();
    } catch (e) { toast(e.message); paintAll(); }
  }
  async function join(code) {
    if (room && room.code === code) return;
    if (room) leave();
    try {
      await lineUp(3);
      begin(await api("/api/together/" + code + "/join", { tab: Screens.id, device: Screens.name() }));
      follow();
    } catch (e) { toast(e.message); }
  }
  function leave(why) {
    if (!room) return;
    api("/api/together/" + room.code + "/leave", { tab: Screens.id }).catch(() => {});
    stop(why);
  }
  async function end() {
    if (!room) return;
    try { await api("/api/together/" + room.code + "/leave", { tab: Screens.id, end: true }); stop("You ended the room."); }
    catch (e) { toast(e.message); }
  }
  window.addEventListener("pagehide", () => {
    if (room) fetch("/api/together/" + room.code + "/leave", { method: "POST", keepalive: true, credentials: "same-origin",
                    headers: { "Content-Type": "application/json", "X-Sofa": "1" }, body: JSON.stringify({ tab: Screens.id }) }).catch(() => {});
  });

  /* the room's panel in the player (W, or the people button up top) */
  const link = base => base + "/#/together/" + room.code;
  // (how this screen is doing, as it is now: the others' would be as of their last word, up to half a minute old)
  const here = () => state === "loading" ? "loading" : state === "behind" ? "catching up" : "in step";
  const people = () => room.members.map(m => `<li>${avatar(m)}<span><b>${esc(m.name)}${m.you ? " (this screen)" : ""}</b>
    <small>${[m.host ? "Host" : "", m.device, m.you ? here() : ""].filter(Boolean).map(esc).join(" · ")}</small></span></li>`).join("");
  function paint(box) {
    if (!room) {
      box.innerHTML = `<h4>Watch together</h4>
        <p class="room-how">Start a room and others on this Sofa join from their own screens, with its code or its link, signed in as
          themselves. Play, pause, skips and speed follow you.</p>
        <div class="actions"><button class="btn primary" data-room="start">Start a room</button></div>
        <p class="room-how">Someone else's room: your profile's menu, Watch together.</p>`;
      return;
    }
    const here = link(location.origin), far = away && away !== location.origin ? link(away) : "";
    box.innerHTML = `<h4>Watching together</h4>
      <div class="room-share"><div>
      <div class="room-code" aria-label="Room code: ${room.code.split("").join(" ")}">${room.code.slice(0, 3)}<i></i>${room.code.slice(3)}</div>
      <p class="room-how">On another screen: your profile, Watch together, and this code. Or the link${far ? "s" : ""}:</p>
      <div class="room-link"><code>${esc(here)}</code>${navigator.clipboard ? `<button class="mini" data-room="copy" data-url="${esc(here)}">Copy</button>` : ""}</div>
      ${far ? `<div class="room-link"><code>${esc(far)}</code>${navigator.clipboard ? `<button class="mini" data-room="copy" data-url="${esc(far)}">Copy</button>` : ""}<small>from away</small></div>` : ""}
      </div><div class="qr room-qr" data-url="${esc(far || here)}" aria-label="The link as a QR code"></div></div>
      <ul class="room-people">${people()}</ul>
      ${room.is_host ? `<div class="toggle"><div><b>Everyone can steer</b><span>Off: only you play, pause, skip and change the speed.</span></div>
        <button class="switch small" role="switch" aria-checked="${!!room.everyone}" data-room="everyone" aria-label="Everyone can steer"></button></div>`
        : `<p class="room-how room-steer">${room.everyone ? "Everyone can steer." : esc(room.host) + " steers: play, pause, skips and speed follow them."}</p>`}
      <div class="actions"><button class="btn" data-room="leave">Leave the room</button>${room.is_host ? `<button class="btn" data-room="end">End it for everyone</button>` : ""}</div>`;
    drawQr($(".room-qr", box));
  }
  function paintAll() {
    let p; try { p = S(); } catch (e) { return; }
    paintButton(p.button());
    const box = p.panel();
    if (box.hidden) return;
    // open: only what changed, so the remote's place in it stays put
    const list = $(".room-people", box), sw = $('[data-room="everyone"]', box);
    if (room && list && !!sw === !!room.is_host) {
      list.innerHTML = people();
      if (sw) sw.setAttribute("aria-checked", !!room.everyone);
      const st = $(".room-steer", box);
      if (st) st.textContent = room.everyone ? "Everyone can steer." : room.host + " steers: play, pause, skips and speed follow them.";
    } else {
      const had = document.activeElement && box.contains(document.activeElement);
      paint(box);
      if (had) { const f = $("[data-room]", box); if (f) f.focus(); }
    }
  }
  function paintButton(b, fresh) {             // fresh: a new video (false: one a room can't play, from the Adult section)
    if (!b) return;
    if (fresh !== undefined) b.hidden = !offered() || (!fresh && !room);
    b.setAttribute("aria-pressed", !!room);
    b.setAttribute("aria-label", room ? "Watching together: " + plural(room.members.length, "screen") : "Watch together");
    const n = $(".p-room-n", b);
    n.hidden = !room; n.textContent = room ? room.members.length : "";
  }
  document.addEventListener("click", e => {
    const b = e.target.closest("[data-room]"); if (!b) return;
    const a = b.dataset.room;
    if (a === "start") start();
    else if (a === "leave") { leave("You left the room."); }
    else if (a === "end") end();
    else if (a === "everyone") steer("everyone", { everyone: b.getAttribute("aria-checked") !== "true" });
    else if (a === "copy" && navigator.clipboard) navigator.clipboard.writeText(b.dataset.url).then(() => toast("Link copied."), () => {});
  });

  /* joining: the code (or the link, #/together/<code>) */
  const normal = c => String(c || "").toUpperCase().replace(/[^BCDFGHJKLMNPQRSTVWXZ]/g, "").slice(0, 6);
  function joinDialog(code) {
    if (!offered()) {
      toast(window.SofaBox ? "Watching together isn't on the Sofa Box yet. Join from a phone, a computer or a Fire TV."
        : "Watching together is for this Sofa's profiles. Sign in to one first.");
      return;
    }
    const d = openDialog(`<h2>Watch together</h2>
      <p class="hint">The room's code is on the screen of whoever started it: six letters.</p>
      <form class="room-join"><input name="code" maxlength="8" autocomplete="off" autocapitalize="characters" spellcheck="false"
        aria-label="Room code" placeholder="Room code" value="${esc(normal(code))}"><button class="btn">Find it</button></form>
      <div class="room-found" aria-live="polite"></div>`);
    const found = $(".room-found", d), input = $("input", d);
    async function look(c) {
      found.innerHTML = `<p class="hint">Looking…</p>`;
      let r;
      try { r = await api("/api/together/" + c); } catch (e) { found.innerHTML = `<p class="hint">${esc(e.message)}</p>`; return; }
      const it = byId.get(r.item);
      if (!it) { found.innerHTML = `<p class="hint">That room is playing something that isn't in your library here.</p>`; return; }
      const owner = it.show || it;
      found.innerHTML = `<div class="room-title"><span class="frame">${frameImg(it.thumb || owner.backdrop || owner.poster, "", owner.name || it.title, 320)}</span>
        <div><b>${esc(owner.name || it.title)}</b><span>${esc(it.kind === "episode" ? epCode(it) + (it.title ? " · " + it.title : "") : it.year || "")}</span>
        <span>${esc(r.host ? r.host + "'s room" : "A room")}</span></div></div>
        <div class="actions"><button class="btn primary" data-join="${esc(r.code)}">Join and watch</button><button class="btn ghost" data-dismiss="1">Not now</button></div>`;
      $("[data-join]", found).focus();
    }
    $("form", d).addEventListener("submit", e => { e.preventDefault(); const c = normal(input.value); if (c.length === 6) look(c); else found.innerHTML = `<p class="hint">A room's code is six letters.</p>`; });
    d.addEventListener("click", e => {
      const b = e.target.closest("[data-join]");
      if (b) { closeDialog(); join(b.dataset.join); }
      else if (e.target.closest("[data-dismiss]")) closeDialog();
    });
    if (normal(code).length === 6) look(normal(code));
  }

  return { on, offered, steers, maySteer, steer, leave, paint, paintButton, joinDialog,
           item: () => room ? room.item : null, where, paused: () => !!(room && room.paused),
           // (for the tests: how far off this screen is, and what it thinks of Sofa's clock)
           debug: () => room ? { code: room.code, host: !!room.is_host, everyone: !!room.everyone, lag, state, offset, rtt, lead, rev: since,
                                 origin: performance.timeOrigin, members: room.members.length } : null };
})();

// What this page's player is doing, and the phone remote's controls for it (Sofa's tests drive two screens with them)
window.sofaPlayerState = () => ({ ready: !!(session && session.user) && byId.size > 0, item: Player.sync.item(),
                                  at: Player.sync.item() ? Player.sync.at() : null, rate: Player.sync.rate(), room: Together.debug() });
window.sofaPlayerControl = c => Player.control(c);

/* ---------- music ---------- */
let MUSIC = null;
const mById = new Map();
let likes = new Set(), recent = [];
let musicTab = prefs.get("musicTab", "home");
async function loadMusic() {
  try {
    MUSIC = await api("/api/music");
  } catch (e) { MUSIC = { tracks: [], albums: [], artists: [], videos: [], likes: [], recent: [], error: e.message }; }
  mById.clear();
  MUSIC.tracks.forEach(t => { t.kind = "track"; mById.set(t.id, t); });
  MUSIC.albums.forEach(a => mById.set(a.id, a));
  MUSIC.artists.forEach(a => mById.set(a.id, a));
  MUSIC.videos.forEach(v => { v.kind = "musicvideo"; mById.set(v.id, v); });
  likes = new Set(MUSIC.likes || []); recent = MUSIC.recent || [];
  if (location.hash.startsWith("#/music")) rerender();
}
const durText = s => s ? clock(s) : "";
function squareCard(kind, o) {
  const round = kind === "artist";
  const href = "#/music/" + kind + "/" + encodeURIComponent(o.id);
  const sub = kind === "album" ? (o.title === "Singles" ? "Singles" : o.artist + (o.year ? ", " + o.year : ""))
    : plural(o.tracks, "song");
  return `<a class="card sq${round ? " round" : ""}" href="${href}">
    <span class="frame${o.art ? "" : " noimg"}">${frameImg(o.art, "", kind === "album" ? o.title : o.name)}</span>
    <span class="t1">${esc(kind === "album" ? (o.title === "Singles" ? o.artist : o.title) : o.name)}</span>
    <span class="t2">${esc(sub)}</span></a>`;
}
function videoCard(v) {
  return `<button class="card wide" data-play-mv="${esc(v.id)}">
    <span class="frame">${frameImg(v.thumb, "", v.title, 480)}<span class="play-glyph">${icon("i-play")}</span></span>
    <span class="t1">${esc(v.title)}</span><span class="t2">${esc(v.artist)}${v.duration ? ", " + durText(v.duration) : ""}</span></button>`;
}
function trackRows(list, opts) {
  opts = opts || {};
  const cur = MusicPlayer.currentId();
  return `<ol class="tracks" data-list="${esc(list.map(t => t.id).join(","))}">${list.map((t, i) => `
    <li class="track${t.id === cur ? " playing" : ""}" data-mplay="${esc(t.id)}" data-idx="${i}" tabindex="0">
      <span class="num">${opts.numbers ? (t.n || i + 1) : i + 1}</span>
      <span class="art">${t.art ? `<img decoding="async" src="${esc(artSrc(t.art, 240))}" alt="" loading="lazy">` : ""}</span>
      <span class="name"><b>${esc(t.title)}</b><span>${esc(t.artist)}</span></span>
      <span class="alb">${esc(t.album === "Singles" ? "Single" : t.album)}</span>
      <span class="dur">${esc(durText(t.duration))}</span>
      <button class="heart" data-mlike="${esc(t.id)}" aria-pressed="${likes.has(t.id)}" aria-label="${likes.has(t.id) ? "Unlike" : "Like"} ${esc(t.title)}">♥</button>
    </li>`).join("")}</ol>`;
}
function stations() {
  const count = (key) => {
    const m = new Map();
    MUSIC.tracks.forEach(t => { const v = t[key]; if (v) m.set(v, (m.get(v) || 0) + 1); });
    return [...m.entries()].filter(([, n]) => n >= 3).sort((a, b) => b[1] - a[1]).slice(0, 8);
  };
  const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
  return [`<button class="station" data-station="all">Shuffle everything <small>${MUSIC.tracks.length}</small></button>`]
    .concat(likes.size ? [`<button class="station" data-station="liked">Your likes <small>${likes.size}</small></button>`] : [])
    .concat(count("genre").map(([g, n]) => `<button class="station" data-station="genre:${esc(g)}">${esc(cap(g))} <small>${n}</small></button>`))
    .concat(count("mood").map(([m, n]) => `<button class="station" data-station="mood:${esc(m)}">${esc(cap(m))} <small>${n}</small></button>`))
    .join("");
}
function startStation(key) {
  let pool = MUSIC.tracks.slice();
  let name = "Shuffle everything";
  if (key === "liked") { pool = pool.filter(t => likes.has(t.id)); name = "Your likes"; }
  else if (key.startsWith("genre:")) { const g = key.slice(6); pool = pool.filter(t => t.genre === g); name = g; }
  else if (key.startsWith("mood:")) { const m = key.slice(5); pool = pool.filter(t => t.mood === m); name = m; }
  // Liked songs come up a little sooner (Edge Music's station weighting, simplified).
  const scored = pool.map(t => ({ t, r: Math.random() + (likes.has(t.id) ? 0.35 : 0) })).sort((a, b) => b.r - a.r).map(x => x.t);
  MusicPlayer.play(scored.map(t => t.id), 0, name + " station");
}
function viewMusic(rest) {
  setGlow("");
  if (!MUSIC) { loadMusic(); return `<section class="page"><div class="page-head"><h1>Music</h1></div><p class="count">Loading…</p></section>`; }
  const [sub, id] = [rest[0], rest.slice(1).join("/")];
  if (sub === "album") return viewAlbum(mById.get(id));
  if (sub === "artist") return viewArtist(mById.get(id));
  if (sub) musicTab = sub;
  prefs.set("musicTab", musicTab);
  const tabs = [["home", "For you"], ["albums", "Albums"], ["artists", "Artists"], ["songs", "Songs"], ["videos", "Videos"], ["liked", "Liked"]];
  const head = `<div class="page-head"><h1>Music</h1><span class="count">${plural(MUSIC.tracks.length, "song")}, ${plural(MUSIC.videos.length, "video")}</span></div>
    <div class="chips music-tabs" role="tablist">${tabs.map(([k, l]) => `<button role="tab" data-mtab="${k}" aria-pressed="${k === musicTab}">${l}</button>`).join("")}</div>`;
  if (!MUSIC.tracks.length && !MUSIC.videos.length) {
    return `<section class="page">${head}<p class="count" style="max-width:60ch">No music yet. Drop songs into the Inbox (or <b>Inbox/Music</b>) and music videos into <b>Inbox/Music Videos</b>.</p></section>`;
  }
  let body = "";
  const albumsReal = MUSIC.albums.filter(a => a.title !== "Singles");
  if (musicTab === "albums") body = `<div class="squares">${MUSIC.albums.map(a => squareCard("album", a)).join("")}</div>`;
  else if (musicTab === "artists") body = `<div class="squares">${MUSIC.artists.map(a => squareCard("artist", a)).join("")}</div>`;
  else if (musicTab === "songs") body = `<div class="actions" style="margin-bottom:14px"><button class="btn primary" data-mplay-list="all">${icon("i-play")}Play all</button><button class="btn" data-station="all">${icon("i-shuffle")}Shuffle</button></div></section>` + trackRows(MUSIC.tracks) + "<section>";
  else if (musicTab === "videos") body = `<div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(280px,1fr))">${MUSIC.videos.map(videoCard).join("")}</div>`;
  else if (musicTab === "liked") {
    const liked = [...likes].map(id => mById.get(id)).filter(Boolean);
    body = liked.length ? `<div class="actions" style="margin-bottom:14px"><button class="btn primary" data-station="liked">${icon("i-play")}Play your likes</button></div></section>` + trackRows(liked) + "<section>"
      : `<p class="count">Tap ♥ on a song to keep it here.</p>`;
  } else {
    const rec = recent.map(id => mById.get(id)).filter(Boolean).slice(0, 14);
    const newest = MUSIC.albums.slice().sort((a, b) => b.added - a.added).slice(0, 12);
    body = `<div class="station-row">${stations()}</div></section>` +
      rail("Played recently", "squares-rail", rec.map(t => `<button class="card sq" data-mplay-one="${esc(t.id)}"><span class="frame${t.art ? "" : " noimg"}">${frameImg(t.art, "", t.title)}<span class="play-glyph">${icon("i-play")}</span></span><span class="t1">${esc(t.title)}</span><span class="t2">${esc(t.artist)}</span></button>`)) +
      rail("Albums", "squares-rail", albumsReal.map(a => squareCard("album", a)), "#/music/albums") +
      rail("Artists", "squares-rail", MUSIC.artists.map(a => squareCard("artist", a)), "#/music/artists") +
      rail("Music videos", "wide", MUSIC.videos.map(videoCard), "#/music/videos") +
      rail("New", "squares-rail", newest.map(a => squareCard("album", a))) + "<section>";
  }
  return `<section class="page">${head}${body}</section>`;
}
function viewAlbum(a) {
  if (!a || !a.tracks) return viewMissing();
  const list = a.tracks.map(id => mById.get(id)).filter(Boolean);
  const total = list.reduce((s, t) => s + (t.duration || 0), 0);
  setGlow(a.art);
  return `<section class="album-head"><div class="cover">${a.art ? `<img decoding="async" src="${esc(artSrc(a.art, 720))}" alt="">` : ""}</div>
    <div><p class="kind">${a.title === "Singles" ? "Singles" : list.length <= 3 ? "EP" : "Album"}</p>
    <h1>${esc(a.title === "Singles" ? a.artist : a.title)}</h1>
    <p class="facts"><a href="#/music/artist/${encodeURIComponent(a.artist_id)}">${esc(a.artist)}</a>${a.year ? `<span>${a.year}</span>` : ""}<span>${plural(list.length, "song")}, ${Math.round(total / 60)} min</span></p>
    <div class="actions"><button class="btn primary" data-mplay-list="${esc(a.id)}">${icon("i-play")}Play</button>
      <button class="btn" data-mshuffle-list="${esc(a.id)}">${icon("i-shuffle")}Shuffle</button></div></div></section>
    <div style="margin-top:20px">${trackRows(list, { numbers: true })}</div>`;
}
function viewArtist(ar) {
  if (!ar || ar.tracks === undefined) return viewMissing();
  const albums = MUSIC.albums.filter(a => a.artist_id === ar.id);
  const list = MUSIC.tracks.filter(t => t.artist_id === ar.id);
  const vids = MUSIC.videos.filter(v => v.artist_id === ar.id);
  setGlow(ar.art);
  return `<section class="album-head"><div class="cover round">${ar.art ? `<img decoding="async" src="${esc(artSrc(ar.art, 720))}" alt="">` : ""}</div>
    <div><p class="kind">Artist</p><h1>${esc(ar.name)}</h1>
    <p class="facts"><span>${plural(list.length, "song")}</span>${vids.length ? `<span>${plural(vids.length, "video")}</span>` : ""}</p>
    <div class="actions"><button class="btn primary" data-mplay-list="${esc(ar.id)}">${icon("i-play")}Play</button>
      <button class="btn" data-mshuffle-list="${esc(ar.id)}">${icon("i-shuffle")}Shuffle</button></div></div></section>
    ${rail("Albums", "squares-rail", albums.map(a => squareCard("album", a)))}
    ${vids.length ? rail("Videos", "wide", vids.map(videoCard)) : ""}
    <section class="row"><div class="row-head"><h2>Songs</h2></div></section>${trackRows(list)}`;
}
function listFor(id) {
  if (id === "all") return MUSIC.tracks.map(t => t.id);
  const o = mById.get(id);
  if (!o) return [];
  if (o.tracks && Array.isArray(o.tracks)) return o.tracks.slice();
  return MUSIC.tracks.filter(t => t.artist_id === id).map(t => t.id);
}
function setLike(id, on) {
  if (on) likes.add(id); else likes.delete(id);
  api("/api/music/like/" + encodeURIComponent(id), { on }).catch(() => {});
  document.querySelectorAll(`[data-mlike="${CSS.escape(id)}"], .mbar [data-m="like"]`).forEach(b => {
    if (b.dataset.mlike === id || (b.dataset.m === "like" && MusicPlayer.currentId() === id)) b.setAttribute("aria-pressed", on);
  });
}

const MusicPlayer = (function () {
  const audio = $("#music"), bar = $("#mbar"), qpanel = $("#qpanel"), sleepMenu = $("#sleepMenu");
  const seek = $(".line input", bar), cur = $(".cur", bar), dur = $(".dur", bar), vol = $('[data-m="volume"]', bar);
  let queue = [], idx = -1, order = [], shuffle = prefs.get("mShuffle", false), repeat = prefs.get("mRepeat", "off");
  let label = "", sleepAt = 0, sleepEnd = false, sleepTimer = 0, seeking = false;
  audio.volume = prefs.get("mVolume", 1); vol.value = audio.volume;

  const current = () => (idx >= 0 ? mById.get(queue[order[idx]]) : null);
  function buildOrder(startPos) {
    order = queue.map((_, i) => i);
    if (shuffle) {
      const first = order.splice(startPos, 1)[0];
      for (let i = order.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [order[i], order[j]] = [order[j], order[i]]; }
      order.unshift(first);
      return 0;
    }
    return startPos;
  }
  async function load(autoplay) {
    const t = current();
    if (!t) return;
    let url = "/media/" + encodeURIComponent(t.id) + "/file";
    try { const p = await api("/api/play/" + encodeURIComponent(t.id)); url = p.url; } catch (e) {}
    audio.src = url;
    if (autoplay) audio.play().catch(() => {});
    api("/api/music/played/" + encodeURIComponent(t.id), {}).catch(() => {});
    recent = [t.id].concat(recent.filter(x => x !== t.id)).slice(0, 60);
    paintNow(); save();
    if ("mediaSession" in navigator) {
      navigator.mediaSession.metadata = new MediaMetadata({ title: t.title, artist: t.artist, album: t.album === "Singles" ? "" : t.album,
        artwork: t.art ? [{ src: location.origin + artSrc(t.art, 720), sizes: "512x512", type: "image/jpeg" }] : [] });
    }
  }
  function play(ids, start, name) {
    if (!ids.length) return;
    if (window.SofaVideoOpen && window.SofaVideoOpen()) return;
    queue = ids.slice(); label = name || ""; idx = buildOrder(Math.max(0, start || 0));
    bar.hidden = false; document.body.classList.add("has-bar");
    load(true);
  }
  function step(n, auto) {
    if (!queue.length) return;
    if (auto && repeat === "one") { audio.currentTime = 0; audio.play().catch(() => {}); return; }
    if (sleepEnd && auto) { stopSleep(); audio.pause(); return; }
    let next = idx + n;
    if (next >= order.length) { if (repeat === "all" || !auto) next = 0; else { audio.pause(); return; } }
    if (next < 0) next = 0;
    if (n < 0 && audio.currentTime > 4) { audio.currentTime = 0; return; }
    idx = next; load(true);
  }
  function paintNow() {
    const t = current();
    if (!t) return;
    $(".now .art", bar).innerHTML = t.art ? `<img decoding="async" src="${esc(artSrc(t.art, 240))}" alt="">` : "";
    $(".now b", bar).textContent = t.title;
    $(".now div span", bar).textContent = t.artist + (label ? ", " + label : "");
    $('[data-m="like"]', bar).setAttribute("aria-pressed", likes.has(t.id));
    $('[data-m="shuffle"]', bar).setAttribute("aria-pressed", shuffle);
    $('[data-m="repeat"]', bar).setAttribute("aria-pressed", repeat !== "off");
    $('[data-m="repeat"]', bar).setAttribute("aria-label", repeat === "one" ? "Repeat this song" : repeat === "all" ? "Repeat all" : "Repeat off");
    document.querySelectorAll(".track").forEach(r => r.classList.toggle("playing", r.dataset.mplay === t.id));
    if (!qpanel.hidden) paintQueue();
  }
  function paintPlay() {
    $('[data-m="toggle"] use', bar).setAttribute("href", audio.paused ? "#i-play" : "#i-pause");
    $('[data-m="toggle"]', bar).setAttribute("aria-label", audio.paused ? "Play" : "Pause");
    if ("mediaSession" in navigator) navigator.mediaSession.playbackState = audio.paused ? "paused" : "playing";
  }
  function paintQueue() {
    const upcoming = order.slice(idx).map(i => mById.get(queue[i])).filter(Boolean);
    qpanel.innerHTML = `<h3>Up next${label ? ": " + esc(label) : ""}</h3>` + (upcoming.length
      ? upcoming.map((t, k) => `<div class="track${k === 0 ? " playing" : ""}" data-qjump="${idx + k}"><span class="art">${t.art ? `<img decoding="async" src="${esc(artSrc(t.art, 240))}" alt="" loading="lazy">` : ""}</span>
        <span class="name"><b>${esc(t.title)}</b><span>${esc(t.artist)}</span></span><span class="dur">${esc(durText(t.duration))}</span></div>`).join("")
      : `<p class="count">Nothing queued.</p>`);
  }
  function save() { prefs.set("mState", { queue, idx, order, label, t: audio.currentTime || 0 }); }
  function restore() {
    const s = prefs.get("mState", null);
    if (!s || !s.queue || !s.queue.length || !MUSIC) return;
    queue = s.queue.filter(id => mById.has(id));
    if (!queue.length) return;
    order = s.order && s.order.length === s.queue.length ? s.order : queue.map((_, i) => i);
    idx = Math.min(s.idx, order.length - 1); label = s.label || "";
    bar.hidden = false; document.body.classList.add("has-bar");
    load(false).then(() => { audio.addEventListener("loadedmetadata", () => { if (s.t) audio.currentTime = s.t; }, { once: true }); });
  }
  function stopSleep() { clearTimeout(sleepTimer); sleepAt = 0; sleepEnd = false; $('[data-m="sleep"]', bar).innerHTML = icon("i-moon"); }
  function setSleep(min) {
    stopSleep();
    if (min === "end") { sleepEnd = true; $('[data-m="sleep"]', bar).textContent = "End of song"; return; }
    if (!min) return;
    sleepAt = Date.now() + min * 60000;
    sleepTimer = setTimeout(() => { audio.pause(); stopSleep(); }, min * 60000);
    $('[data-m="sleep"]', bar).textContent = min + " min";
  }

  audio.addEventListener("timeupdate", () => {
    if (!seeking && audio.duration) seek.value = Math.round((audio.currentTime / audio.duration) * 1000);
    cur.textContent = clock(audio.currentTime); dur.textContent = clock(audio.duration || (current() || {}).duration || 0);
    if ("mediaSession" in navigator && audio.duration && navigator.mediaSession.setPositionState) {
      try { navigator.mediaSession.setPositionState({ duration: audio.duration, position: audio.currentTime, playbackRate: 1 }); } catch (e) {}
    }
    if (Math.floor(audio.currentTime) % 10 === 0) save();
  });
  audio.addEventListener("play", paintPlay);
  audio.addEventListener("pause", () => { paintPlay(); save(); });
  audio.addEventListener("ended", () => step(1, true));
  audio.addEventListener("error", () => { if (audio.getAttribute("src")) setTimeout(() => step(1, true), 1500); });
  seek.addEventListener("input", () => { seeking = true; });
  seek.addEventListener("change", () => { if (audio.duration) audio.currentTime = (seek.value / 1000) * audio.duration; seeking = false; });
  vol.addEventListener("input", () => { audio.volume = +vol.value; audio.muted = false; prefs.set("mVolume", audio.volume); });
  if ("mediaSession" in navigator) {
    // (with a video open they're the video's: play and pause are, and the rest don't start the music under it)
    const h = (a, f) => { try { navigator.mediaSession.setActionHandler(a, d => Player.isOpen() ? Player.mediaKey(a) : f(d)); } catch (e) {} };
    h("play", () => audio.play()); h("pause", () => audio.pause());
    h("previoustrack", () => step(-1)); h("nexttrack", () => step(1));
    h("seekto", d => { if (d.seekTime != null) audio.currentTime = d.seekTime; });
  }
  bar.addEventListener("click", e => {
    const b = e.target.closest("[data-m]"); if (!b) return;
    const a = b.dataset.m;
    if (a === "toggle") { if (audio.paused) audio.play().catch(() => {}); else audio.pause(); }
    else if (a === "next") step(1);
    else if (a === "prev") step(-1);
    else if (a === "shuffle") {
      shuffle = !shuffle; prefs.set("mShuffle", shuffle);
      const playing = order[idx]; idx = shuffle ? buildOrder(playing) : playing;
      if (!shuffle) order = queue.map((_, i) => i);
      paintNow();
    }
    else if (a === "repeat") { repeat = { off: "all", all: "one", one: "off" }[repeat]; prefs.set("mRepeat", repeat); paintNow(); }
    else if (a === "like") { const t = current(); if (t) setLike(t.id, !likes.has(t.id)); }
    else if (a === "queue") { sleepMenu.hidden = true; qpanel.hidden = !qpanel.hidden; if (!qpanel.hidden) paintQueue(); }
    else if (a === "mute") { audio.muted = !audio.muted; $("use", b).setAttribute("href", audio.muted ? "#i-mute" : "#i-vol"); }
    else if (a === "sleep") {
      qpanel.hidden = true;
      sleepMenu.innerHTML = [[0, sleepAt || sleepEnd ? "Turn off sleep timer" : "No sleep timer"], [15, "In 15 minutes"], [30, "In 30 minutes"], [60, "In 1 hour"], ["end", "At the end of this song"]]
        .map(([v, l]) => `<button data-sleep="${v}">${l}</button>`).join("");
      sleepMenu.hidden = !sleepMenu.hidden;
    }
  });
  qpanel.addEventListener("click", e => { const r = e.target.closest("[data-qjump]"); if (r) { idx = +r.dataset.qjump; load(true); } });
  sleepMenu.addEventListener("click", e => { const b = e.target.closest("[data-sleep]"); if (!b) return; const v = b.dataset.sleep; setSleep(v === "end" ? "end" : +v); sleepMenu.hidden = true; });
  return { play, restore, currentId: () => (current() || {}).id || null, pause: () => audio.pause() };
})();

/* ---------- boot ---------- */
async function reloadLibrary() {
  const [lib, prog] = await Promise.all([api("/api/library"), api("/api/progress")]);
  progress = visitorMode() ? prefs.get("visitorProgress:" + location.host, {}) || {} : prog; indexLibrary(lib);
  $("#foot").innerHTML = esc(lib.reading ? "Reading the library... " : "Library updated " + new Date(lib.generated * 1000).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) + (session.demo ? ". " : ". New files in the Inbox show up on their own. "))
    + `<a href="?tv=${TV ? 0 : 1}" class="link-btn">${TV ? "Turn off TV mode on this device" : "Use TV mode on this device"}</a>`
    + (visitorMode() ? ` <a href="#/about" class="link-btn">About, privacy and copyright</a>` : "")
    + `<span class="credit">Sofa ${esc(session.version || "")} · Project by <a href="https://edgeventure.uk" target="_blank" rel="noopener">EdgeVenture.uk</a></span>`;
}
let refreshing = 0;
async function boot() {
  try { session = await api("/api/session"); }
  catch (e) { view.innerHTML = `<section class="empty"><h1>Can't reach the server</h1><p>${esc(e.message)}</p></section>`; return; }
  document.title = session.name;
  $("#brandName").textContent = session.name;
  if (session.needs_setup) return authView("setup");
  if (!session.user) return authView("login");
  $("#nav").hidden = $("#searchBox").hidden = $("#searchBtn").hidden = $("#who").hidden = false;
  const visitor = !!session.user.visitor, share = session.share || {};
  document.documentElement.classList.toggle("visitor", visitor);
  $("#navServer").hidden = !session.user.admin;
  $("#navAdult").hidden = !(session.user.adult || session.user.adult_ask);
  $('[data-nav="live"]').hidden = !!session.user.kids || (visitor && !share.live);
  $('[data-nav="music"]').hidden = $('[data-nav="mylist"]').hidden = visitor;
  $("#navGames").hidden = !gamesOn();
  $("#navSofaBox").hidden = !!window.SofaBox;              // on a box it's the box's own home screen that has it all
  applyLook();
  $("#whoName").innerHTML = visitor ? `<span class="pub-tag">Public</span>${esc(share.title)}` : esc(session.user.name);
  $("#whoAv").outerHTML = avatar(session.user, "whoAv");
  $("#whoBtn").disabled = false;           // the menu also has Theme, Servers, Pair a TV and Sign out (all a phone has)
  $("#signOut").textContent = visitor ? "Sign in" : session.user.guest ? "Leave" : "Sign out";
  $("#signOut").hidden = visitor && !share.home;        // from the internet, a home-only Sofa takes no sign-ins
  rememberServer();
  view.innerHTML = "";
  await reloadLibrary();
  route();
  if (!visitor) Screens.start();
  setTimeout(installOffer, 3500);
  if (FIRE_TV && NATIVE) api("/api/apps").then(a => { appsInfo = a; if (!location.hash || location.hash === "#/") rerender(); }).catch(() => {});
  // On a TV, Sofa asks who's watching each time it's opened (when there's more than one profile).
  if (TV && session.profiles > 1 && !sessionStorage.getItem("sofaPicked")) setTimeout(() => profilePicker(true), 400);
  // Sofa just started and is still reading the library: look again every few seconds until it's done.
  const waitForLibrary = () => LIB.reading && setTimeout(async () => {
    try { await reloadLibrary(); if (!LIB.reading && !Player.isOpen()) rerender(); } catch (e) {}
    waitForLibrary();
  }, 3000);
  waitForLibrary();
  if (!visitor) loadMusic().then(() => MusicPlayer.restore());
  // Pick up new episodes while the page stays open.
  if (!refreshing) {
    let looked = Date.now();
    const look = async () => {
      if (Player.isOpen() || document.hidden || !session || !session.user) return;     // (a page nobody sees rests: it looks when it's back in front)
      looked = Date.now();
      try { const lib = await api("/api/library?since=" + LIB.generated); if (!lib.same && lib.generated !== LIB.generated) { indexLibrary(lib); rerender(); } } catch (e) {}
    };
    refreshing = setInterval(look, 60000);
    document.addEventListener("visibilitychange", () => { if (Date.now() - looked > 60000) look(); });
  }
}
/* ---------- game controllers (Xbox, PlayStation, 8BitDo…) ----------
   For the Sofa box (a Raspberry Pi on the TV) or any computer: the D-pad or left stick moves like a TV
   remote's arrows, A is OK, B (or View/Select) is Back, X or Start (☰) plays and pauses, LB/LT skip 10 s
   back and RB/RT 30 s on, Y is search (or subtitles while playing). */
(function gamepads() {
  if (!navigator.getGamepads || window.SofaBox) return;      // the Sofa box turns controllers into keys itself
  const DIRS = { 12: "ArrowUp", 13: "ArrowDown", 14: "ArrowLeft", 15: "ArrowRight" };
  let running = false, was = {}, repeatAt = {};
  const key = k => {
    const a = document.activeElement, ev = new KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true });
    (a && a !== document.body ? a : document).dispatchEvent(ev);
    return ev.defaultPrevented;
  };
  function ok() {
    const a = document.activeElement;
    if (!key("Enter") && a && a !== document.body && a.click) a.click();   // nothing took it: press what's focused
  }
  function back() {
    if (Player.isOpen()) key("Backspace");      // closes a panel first, then the player (Escape is for leaving full screen)
    else if (document.querySelector(".dialog-scrim")) closeDialog();
    else history.back();
  }
  const playing = () => Player.isOpen();
  const press = {
    0: ok, 1: back, 8: back,
    2: () => playing() && Player.control({ cmd: "toggle" }), 9: () => playing() && Player.control({ cmd: "toggle" }),
    4: () => playing() && Player.control({ cmd: "skip", by: -10 }), 6: () => playing() && Player.control({ cmd: "skip", by: -10 }),
    5: () => playing() && Player.control({ cmd: "skip", by: 30 }), 7: () => playing() && Player.control({ cmd: "skip", by: 30 }),
    3: () => { if (playing()) key("c"); else { const q = $("#q"); if (q) { q.focus(); q.select && q.select(); } } }
  };
  function held(pad) {           // which of our buttons are down right now (the stick counts as the D-pad)
    const down = new Set();
    pad.buttons.forEach((b, i) => { if (b && (b.pressed || b.value > 0.6)) down.add(i); });
    const [x = 0, y = 0] = pad.axes;
    if (y < -0.6) down.add(12); if (y > 0.6) down.add(13); if (x < -0.6) down.add(14); if (x > 0.6) down.add(15);
    return down;
  }
  function tick() {
    const pads = [...navigator.getGamepads()].filter(Boolean);
    if (!pads.length) { running = false; return; }
    const now = performance.now(), down = new Set();
    pads.forEach(p => held(p).forEach(i => down.add(i)));
    if (GamePlayer.isOpen()) {     // the game reads the controller itself; the Xbox/PS button leaves it
      if (down.has(16) && !was[16]) history.back();
      was = {}; down.forEach(i => { was[i] = true; });
      requestAnimationFrame(tick);
      return;
    }
    down.forEach(i => {
      if (DIRS[i]) {             // arrows repeat while held, like a remote
        if (!was[i]) { key(DIRS[i]); repeatAt[i] = now + 420; }
        else if (now >= repeatAt[i]) { key(DIRS[i]); repeatAt[i] = now + 130; }
      } else if (!was[i] && press[i]) press[i]();
    });
    was = {}; down.forEach(i => { was[i] = true; });
    requestAnimationFrame(tick);
  }
  const start = () => { if (!running) { running = true; document.body.classList.add("tv-nav"); requestAnimationFrame(tick); } };
  window.addEventListener("gamepadconnected", start);
  if ([...navigator.getGamepads()].some(Boolean)) start();
})();
function hideSplash() {
  const sp = $("#splash"); if (!sp) return;
  const wait = sp.classList.contains("quick") ? 0 : Math.max(0, 1300 - performance.now());   // Quick: as soon as Sofa's ready
  setTimeout(() => { sp.classList.add("gone"); setTimeout(() => sp.remove(), 800); }, wait);
}
boot().finally(hideSplash);
})();
