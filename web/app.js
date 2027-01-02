"use strict";
/* استوديو الدف — front-end (vanilla JS, no build step) */

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "html") el.innerHTML = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat()) if (c !== null && c !== undefined && c !== false) el.append(c.nodeType ? c : document.createTextNode(c));
  return el;
}

/* ====================================================================== icons (one line style everywhere) */
const ICON_PATHS = {
  upload: '<path d="M12 15V4m0 0 4.5 4.5M12 4 7.5 8.5"/><path d="M4 15v3a2.5 2.5 0 0 0 2.5 2.5h11A2.5 2.5 0 0 0 20 18v-3"/>',
  link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  play: '<path d="M8 5.5v13l10.5-6.5z" fill="currentColor" stroke="none"/>',
  x: '<path d="M6 6l12 12M18 6 6 18"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.7v.1"/>',
  mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7"/>',
  group: '<circle cx="9" cy="8" r="3.2"/><path d="M3 20a6 6 0 0 1 12 0"/><circle cx="17" cy="9" r="2.6"/><path d="M15.6 14.3A5 5 0 0 1 21 19"/>',
  daf: '<circle cx="12" cy="12" r="8.8"/><circle cx="12" cy="12" r="5.6"/>',
  clap: '<path d="M8.5 12.5V6.8a1.4 1.4 0 0 1 2.8 0v4.7M11.3 11V5.4a1.4 1.4 0 0 1 2.8 0V11M14.1 11V6.6a1.4 1.4 0 0 1 2.8 0v6.9a6.6 6.6 0 0 1-6.6 6.5h-.6a6 6 0 0 1-5-2.7L3.6 14a1.4 1.4 0 0 1 2.3-1.6l2.6 3"/><path d="M19.5 4.5 21 3M20.5 8h2"/>',
  cut: '<circle cx="6" cy="6" r="2.8"/><circle cx="6" cy="18" r="2.8"/><path d="M20 4 8.2 15.8M14.5 14.5 20 20M8.2 8.2 12 12"/>',
  ruler: '<path d="M4.5 16.5 16.5 4.5l3 3-12 12z"/><path d="M8 13l1.6 1.6M10.6 10.4l1.6 1.6M13.2 7.8l1.6 1.6"/>',
  voices: '<path d="M4 5.5h11v8H9l-3.5 3v-3H4z"/><path d="M15 9.5h5v7.5h-1.5v2.5L15.5 17H11v-3.5"/>',
  moon: '<path d="M20 14.6A8.2 8.2 0 0 1 9.4 4a8.2 8.2 0 1 0 10.6 10.6z"/>',
  film: '<rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M7.5 4.5v15M16.5 4.5v15M3 9.5h4.5M3 14.5h4.5M16.5 9.5H21M16.5 14.5H21"/>',
  speaker: '<path d="M4 9.5v5h3.5l5 4v-13l-5 4z"/><path d="M16 9a4.5 4.5 0 0 1 0 6M18.6 6.4a8.2 8.2 0 0 1 0 11.2"/>',
  download: '<path d="M12 4v11m0 0 4.5-4.5M12 15l-4.5-4.5"/><path d="M5 19.5h14"/>',
  sliders: '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
  wand: '<path d="M12 3.5l1.7 4.6 4.6 1.7-4.6 1.7L12 16.1l-1.7-4.6-4.6-1.7 4.6-1.7z"/><path d="M18.5 15.5l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/>',
  chev: '<path d="m6 9 6 6 6-6"/>',
  back: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  next: '<path d="m9 6 6 6-6 6"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6"/><path d="M6 7l1 12.5A1.5 1.5 0 0 0 8.5 21h7a1.5 1.5 0 0 0 1.5-1.5L18 7M9 7V4.5h6V7"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  music: '<path d="M9 18V5.5l11-2V16"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="17.5" cy="16" r="2.5"/>',
  undo: '<path d="M8.5 5 4 9.5 8.5 14"/><path d="M4 9.5h10a5.5 5.5 0 0 1 0 11h-3"/>',
  redo: '<path d="M15.5 5 20 9.5 15.5 14"/><path d="M20 9.5H10a5.5 5.5 0 0 0 0 11h3"/>',
  minus: '<path d="M5 12h14"/>',
  fit: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
  edit: '<path d="M4 20h4L19.5 8.5a2.1 2.1 0 0 0-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>',
};
function ICON(name) {
  return `<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON_PATHS[name] || ""}</svg>`;
}
function paintIcons(root = document) {
  $$("[data-ic]", root).forEach((el) => { if (!el.firstElementChild) el.innerHTML = ICON(el.dataset.ic); });
}
function svgIcon(name) { const d = document.createElement("div"); d.innerHTML = ICON(name); return d.firstChild; }

async function errText(r) {
  try { const j = await r.json(); return typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch { return r.statusText; }
}
const api = {
  async get(u) { const r = await fetch(u, { cache: "no-store" }); if (!r.ok) throw new Error(await errText(r)); return r.json(); },
  async post(u, b) {
    const r = await fetch(u, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b || {}) });
    if (!r.ok) throw new Error(await errText(r)); return r.json();
  },
  async del(u) { const r = await fetch(u, { method: "DELETE" }); if (!r.ok) throw new Error(await errText(r)); return r.json(); },
};

function toast(msg, err = false) {
  const el = $("#toast");
  el.textContent = tMsg(msg); el.className = "toast" + (err ? " err" : "");
  clearTimeout(el._tm); el._tm = setTimeout(() => el.classList.add("hidden"), 4200);
}
const fmt = (s) => { if (!isFinite(s) || s < 0) s = 0; const m = Math.floor(s / 60); return `${m}:${String(Math.floor(s % 60)).padStart(2, "0")}`; };
const dbToLin = (db) => (db <= -40 ? 0 : Math.pow(10, db / 20));

const LEVELS = { 0: t("بدون دف"), 1: t("هادي"), 2: t("متوسط"), 3: t("حماسي") };
const LEVEL_HEX = { 0: "#5a5249", 1: "#4fb3b0", 2: "#e0a93f", 3: "#ec6b3a" };
// the drawings take their colours from the theme (white or black)
let _pal = null;
function pal() {
  if (_pal) return _pal;
  const cs = getComputedStyle(document.documentElement), v = (n) => cs.getPropertyValue(n).trim();
  _pal = { voice: v("--cv-voice"), src: v("--cv-src"), srcDim: v("--cv-src-dim"), daf: v("--cv-daf"), text: v("--cv-text"),
    line: v("--cv-line"), sel: v("--cv-sel"), accent: v("--accent"), badText: v("--bad-text"), clap: v("--clap"), fg: v("--text") };
  return _pal;
}
const CHAR_NAMES = { calm: t("هادئة"), medium: t("متوسطة"), energetic: t("حماسية") };
const FEEL_NAMES = { straight: t("مستقيم 4/4"), triplet: t("ثلاثي 6/8") };
const STEP_LABELS = {
  download: t("تنزيل من الرابط"), decode: t("قراءة الملف"), separate: t("فصل الصوت عن الموسيقى"), clean: t("تنظيف مضاعف للصوت"),
  voices: t("فصل المنشد عن الفرقة"),
  analyze: t("تحليل الإيقاع والسكتات وسرعة الكلام"), arrange: t("اختيار الإيقاع وتوزيع الدف"), render: t("عزف الدف والتصفيق"),
  export: t("المكساج والتصدير"), video: t("تجهيز الفيديو"), marks: t("تحديدك للسكتات والقص"),
};
// every choice: [value, button, what it does (shown under the buttons)]
const SETTINGS_UI = {
  mood: { label: t("إحساس الأغنية"), options: [
    ["auto", t("تلقائي"), t("الموقع يقرّر من سرعة الأغنية وكلامها")],
    ["sad", t("حزينة"), t("دف أخف وأهدى وثابت، صوته تحت صوت المنشد، بدون تصفيق ولا لفّات، ويدخل بهدوء بعد الموال")],
    ["happy", t("سعيدة"), t("دف أنشط وأوضح، وتصفيق في القفلات")]] },
  style: { label: t("قوة الدف"), options: [
    ["auto", t("تلقائي"), t("حسب إحساس الأغنية: المقاطع العادية أخف والقفلات أقوى")],
    ["calm", t("هادي"), t("ضربات قليلة وخفيفة طول الأغنية")],
    ["medium", t("متوسط"), t("ضربات متوسطة طول الأغنية")],
    ["energetic", t("حماسي"), t("ضربات أكثر وأقوى طول الأغنية")]] },
  variation: { label: t("روح الدف"), options: [
    ["soul", t("فيه روح"), t("نفس الإيقاع ونفس السرعة طول الأغنية، بس مثل العازف: لمسة خفيفة كل كم مازورة، ولفّة آخر الجملة")],
    ["steady", t("ثابت"), t("نفس المازورة تتكرر بالضبط طول الأغنية")]] },
  claps: { label: t("التصفيق"), options: [
    ["auto", t("تلقائي"), t("في القفلات والمقاطع الحماسية بس (والأغنية الحزينة بدون تصفيق)")],
    ["on", t("مع تصفيق"), t("تصفيق مع الدف وين ما يشتغل")],
    ["off", t("بدون"), t("دف بس، بدون تصفيق")]] },
  silence: { label: t("السكتات الطويلة"), options: [
    ["auto", t("تلقائي"), t("القصيرة يكمّلها الدف، والطويلة تنقص")],
    ["fill", t("يكمّلها الدف"), t("ما ينقص شي من الأغنية")],
    ["trim", t("تنقص"), t("كل سكتة طويلة تنقص، والإيقاع يبقى موزون")]] },
  follow: { label: t("متى يشتغل الدف"), options: [
    ["auto", t("مثل الأصلية"), t("الدف يشتغل وين ما الأغنية الأصلية فيها إيقاع، ويسكت وين ما يسكت (مثل الموال)")],
    ["off", t("طول الأغنية"), t("الدف يشتغل من أول الغناء لآخره")]] },
  meter: { label: t("وزن الإيقاع"), options: [
    ["auto", t("تلقائي"), t("الموقع يعرف الوزن من إيقاع الأغنية")],
    ["4", t("رباعي"), t("العدّ على أربع (١-٢-٣-٤)، وهو وزن أغلب الأغاني")],
    ["68", t("سداسي"), t("إيقاع متمايل، كل عدّة فيها ثلاث نقرات (٦/٨). يفيد لو الدف طلع مو راكب، خصوصاً مع الأغاني اللي بدون موسيقى")]] },
  edges: { label: t("بداية ونهاية الكليب"), options: [
    ["trim", t("قص الزوائد"), t("الكلام والمؤثرات والصورة بدون صوت قبل الأغنية وبعدها تنقص من الصوت والفيديو")],
    ["keep", t("خلّها مثل ما هي"), t("ما ينقص شي من البداية ولا النهاية")]] },
};
const MARK_OPTS = [
  ["auto", t("الموقع يحددها"), t("الموقع يحدد السكتات والقص، والتعديل متاح بعد ما تجهز النتيجة")],
  ["me", t("أحددها بنفسي قبل الدف"), t("يطلع صوت المنشد بس، والتحديد بالسحب: وين ينقص ووين يسكت الدف، وبعدها ينضاف الدف")]];

const state = {
  lib: null,
  settings: { mood: "auto", meter: "auto", style: "auto", claps: "auto", silence: "auto", variation: "soul", family: "auto", kit: "auto", clap_sound: "auto", intro: "auto", intro_bars: 2, mawwal: "silent", follow: "auto", edges: "trim", max_gap_seconds: 8, gate: true },
  quality: "hq", doublePass: false, file: null,
  job: null, poll: null, overrides: {}, gains: { vocals: 0, lead: 0, back: 0, daf: 0, claps: 0 }, muted: {}, outPeaks: null, mutes: [],
  player: null,
  // the user's own marks (song seconds) and what the daf would do with them (instant preview)
  markFirst: false, marks: [], words: [], plan: null, planError: null, srcPeaks: null, voice: null, cur: null, curBase: null,
  // which tab is open: the upload choices, the panel beside the song, the library
  optTab: "song", inspTab: "mix", libTab: "fam",
  voiceCheck: null, voicesNew: false, mediaLoading: null,
};
// what the choices start at: «كل الخيارات» shows how many of them were changed
const START_SETTINGS = JSON.parse(JSON.stringify(state.settings));

/* ====================================================================== tabs */
function showTab(name) {
  window.scrollTo(0, 0);
  $$(".tabs button").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  $$(".tab").forEach((t) => t.classList.toggle("active", t.id === "tab-" + name));
  // the player bar shows only with the song open in the studio: away from it, the song pauses
  if (name !== "studio") { if (state.player) state.player.pause(); if (state.voice) state.voice.pause(); }
  if (name !== "library") stopPattern();
  updateTbar();
  if (name === "history") renderHistory();
  if (name === "library") renderLibrary();
}
$$("[data-tab]").forEach((b) => b.addEventListener("click", (e) => { e.preventDefault(); showTab(b.dataset.tab); setHash(b.dataset.tab); }));

/* ====================================================================== status */
async function pollStatus() {
  try {
    const s = await api.get("/api/status");
    const el = $("#status");
    el.className = "status " + (s.models === "ready" ? "ok" : s.models.startsWith("error") ? "err" : "");
    $(".txt", el).textContent = s.models === "ready" ? t`جاهز${s.gpu ? " • " + s.gpu.replace("NVIDIA GeForce ", "") : ""}` :
      s.models.startsWith("error") ? t("خطأ في تحميل النماذج") : t("يجهّز نماذج الذكاء…");
    if (s.models !== "ready") setTimeout(pollStatus, 3000);
  } catch { setTimeout(pollStatus, 4000); }
}

/* ====================================================================== settings UI */
function segControl(opts, value, onChange) {
  const seg = h("div", { class: "seg" });
  for (const [v, label] of opts) {
    const b = h("button", { type: "button", class: v === value ? "on" : "" }, label);
    b.addEventListener("click", () => { $$("button", seg).forEach((x) => x.classList.remove("on")); b.classList.add("on"); onChange(v); });
    seg.append(b);
  }
  return seg;
}
function hinted(opts, value, onChange) {
  // buttons, and under them a line that says what the chosen one does
  const hint = h("div", { class: "hint" });
  const show = (v) => { const o = opts.find((x) => x[0] === v); hint.textContent = (o && o[2]) || ""; };
  const seg = segControl(opts.map((o) => [o[0], o[1]]), value, (v) => { show(v); onChange(v); });
  show(value);
  return h("div", {}, seg, hint);
}
function setting(label, control, extra = "") {
  return h("div", { class: "setting" }, h("label", { class: "lbl " + extra }, label), control);
}
function choice(key, obj, extra = "", label = null) {
  const d = SETTINGS_UI[key];
  return setting(label || d.label, hinted(d.options, obj[key], (v) => (obj[key] = v)), extra);
}
function group(title, ...items) {
  return h("div", { class: "set-group" }, h("div", { class: "set-title" }, title), h("div", { class: "set-grid" }, ...items));
}
const INTRO_OPTS = [["auto", t("تلقائي"), t("دف قصير قبل الغناء إذا الأصلية تبدأ بإيقاع، وبدونه إذا تبدأ بموال")],
  ["none", t("تبدأ الأغنية فوراً"), t("بدون دف قبل الغناء")], ["daf", t("دف قصير قبلها"), t("الدف يبدأ قبل الغناء بالمدة اللي تختارها")]];
function introControl(cur, barSec, showMawwal = true) {
  // cur: settings object (intro, intro_bars, mawwal) changed in place; barSec: length of one bar, if known
  const secs = (n) => (barSec ? t`${(n * barSec).toFixed(1)}ث` : t`~${n * 2}ث`);
  const lenBox = h("div", { class: "seg-sub" + (cur.intro === "daf" ? "" : " hidden") },
    h("span", { class: "muted" }, t("مدة الدف:")),
    segControl([["1", t`مازورة · ${secs(1)}`], ["2", t`مازورتين · ${secs(2)}`], ["4", t`4 موازير · ${secs(4)}`]],
      String(cur.intro_bars || 2), (v) => (cur.intro_bars = +v)));
  const seg = hinted(INTRO_OPTS, cur.intro || "auto", (v) => { cur.intro = v; lenBox.classList.toggle("hidden", v !== "daf"); });
  const mw = showMawwal ? h("div", { class: "seg-sub" }, h("span", { class: "muted" }, t("إذا بدأت بموال:")),
    segControl([["silent", t("سكوت بدون دف")], ["daf", t("دف هادي معه")]], cur.mawwal || "silent", (v) => (cur.mawwal = v))) : null;
  return h("div", {}, seg, lenBox, mw);
}
function familyOptions(sel, value) {
  sel.innerHTML = "";
  sel.append(h("option", { value: "auto" }, t("تلقائي — الأنسب لسرعة الأغنية")));
  if (!state.lib) return;
  const g1 = h("optgroup", { label: t("إيقاعات من الموسوعة") });
  for (const f of state.lib.families) g1.append(h("option", { value: f.id }, `${tName(f.name)} — ${Math.round(f.bpm)} BPM${f.has_claps ? t(" · تصفيق") : ""}`));
  const g2 = h("optgroup", { label: t("إيقاعات عربية أساسية") });
  for (const f of state.lib.builtin) g2.append(h("option", { value: f.id }, `${tName(f.name)} — ${tName(f.desc)}`));
  sel.append(g1, g2);
  sel.value = value || "auto";
}
function kitOptions(sel, value, autoLabel = t("تلقائي — دف حقيقي من نفس الإيقاع")) {
  sel.innerHTML = "";
  sel.append(h("option", { value: "auto" }, autoLabel));
  if (state.lib) {
    const g = h("optgroup", { label: t("دف حقيقي من الموسوعة") });
    for (const k of state.lib.kits) g.append(h("option", { value: k.id }, tName(k.name)));
    sel.append(g);
  }
  sel.value = value || "auto";
  if (sel.selectedIndex < 0) sel.value = "auto"; // a choice that no longer exists
}
function clapOptions(sel, value, autoLabel = t("تلقائي — الأنسب لصوت الدف")) {
  sel.innerHTML = "";
  sel.append(h("option", { value: "auto" }, autoLabel));
  if (state.lib && (state.lib.claps || []).length) {
    const g = h("optgroup", { label: t("تصفيق حقيقي من الموسوعة") });
    for (const c of state.lib.claps) g.append(h("option", { value: c.id, title: tName(c.desc || "") }, tName(c.name)));
    sel.append(g);
  }
  sel.value = value || "auto";
  if (sel.selectedIndex < 0) sel.value = "auto";
}
// the clap sound that plays for a kit: the one chosen, else the kit's own (from the same recording), else the default
function clapFor(kitId, choice) {
  const claps = (state.lib && state.lib.claps) || [];
  if (choice && choice !== "auto" && claps.some((c) => c.id === choice)) return choice;
  const k = state.lib && state.lib.kits.find((x) => x.id === kitId);
  return (k && k.clap) || (state.lib && state.lib.default_clap) || null;
}
async function previewClaps(btn, kitId, choice) {
  // a few claps in a row, played exactly as the song would: a take and a second hand a moment after
  if (!state.lib) return;
  if (lp.btn === btn) { stopPattern(); return; }
  stopPattern();
  lp.btn = btn; btn._icon = btn.innerHTML; btn.classList.add("on"); btn.innerHTML = ICON_PAUSE;
  const ctx = lctx();
  const kit = await kitBuffers(kitId || state.lib.default_kit, clapFor(kitId || state.lib.default_kit, choice));
  if (lp.btn !== btn) return;
  const t0 = ctx.currentTime + 0.06, beat = 0.34;
  inSession(lpSession(), () => [0, 1, 2, 2.5, 3, 4, 5, 6, 6.5, 7].forEach((b, i) => clapHit(kit, t0 + b * beat, i % 4 === 0 ? 1 : 0.85, i)));
  lp.timer = setTimeout(() => { if (lp.btn === btn) stopPattern(); }, (8 * beat + 0.5) * 1000);
}
function clapPicker(obj, kitOf) {
  // obj.clap_sound is changed in place; kitOf() gives the daf kit (for «تلقائي»)
  const sel = h("select", { onchange: (e) => (obj.clap_sound = e.target.value) });
  clapOptions(sel, obj.clap_sound); obj.clap_sound = sel.value;
  const play = h("button", { type: "button", class: "playbtn", title: t("اسمع صوت التصفيق"), html: ICON_PLAY });
  play.addEventListener("click", () => previewClaps(play, kitOf(), sel.value));
  return h("div", { class: "sel-row" }, sel, play);
}

const OPT_TABS = [["song", t("الأغنية")], ["daf", t("الدف")], ["claps", t("التصفيق")], ["cuts", t("السكتات والقص")], ["adv", t("متقدمة")]];
function buildUploadSettings() {
  const S = state.settings;
  // the row under the song: its feel (the choice that matters most), and a button for all the others
  const quick = $("#quick"); quick.innerHTML = "";
  const chev = svgIcon("chev"); chev.classList.add("chev");
  const toggle = h("button", { type: "button", class: "btn opt-toggle", "aria-controls": "options" },
    svgIcon("sliders"), h("span", {}, t("كل الخيارات")), h("span", { class: "cnt hidden", id: "opt-count" }), chev);
  quick.append(h("div", { class: "q-mood" }, h("span", { class: "q-lbl" }, SETTINGS_UI.mood.label),
    hinted(SETTINGS_UI.mood.options, S.mood, (v) => (S.mood = v))), toggle);
  const panel = $("#options");
  const setOpen = (on, save) => {
    panel.classList.toggle("hidden", !on); toggle.classList.toggle("on", on); toggle.setAttribute("aria-expanded", on ? "true" : "false");
    if (save) { try { localStorage.setItem("daf-opts", on ? "1" : "0"); } catch { } }
  };
  toggle.addEventListener("click", () => setOpen(panel.classList.contains("hidden"), true));
  let open = false; try { open = localStorage.getItem("daf-opts") === "1"; } catch { }
  setOpen(open, false);

  // all the other choices, in tabs
  const fam = h("select", { onchange: (e) => (S.family = e.target.value) });
  familyOptions(fam, S.family);
  const kit = h("select", { onchange: (e) => (S.kit = e.target.value) });
  kitOptions(kit, S.kit); S.kit = kit.value;
  const kitNow = () => (!state.lib ? null : S.kit !== "auto" ? S.kit : realKit(state.lib.families.find((f) => f.id === S.family)));
  const gap = h("b", {}, t`${S.max_gap_seconds} ث`);
  const panes = {
    song: [setting(t("المقدمة"), introControl(S)), choice("follow", S), choice("edges", S)],
    daf: [choice("style", S), choice("variation", S), choice("meter", S), setting(t("الإيقاع"), fam), setting(t("صوت الدف"), kit)],
    claps: [choice("claps", S), setting(t("صوت التصفيق"), clapPicker(S, kitNow))],
    cuts: [choice("silence", S),
      setting(t("مين يحدد السكتات والقص"), hinted(MARK_OPTS, state.markFirst ? "me" : "auto", (v) => (state.markFirst = v === "me")))],
    adv: [
      setting(t("جودة فصل الصوت"), segControl([["hq", t("عالية (Roformer)")], ["fast", t("سريعة (Demucs)")]], state.quality, (v) => (state.quality = v))),
      setting(t("أطول سكتة نخليها (الباقي ينقص)"), h("div", { class: "range-row" },
        h("input", { type: "range", min: 4, max: 20, step: 1, value: S.max_gap_seconds,
          oninput: (e) => { S.max_gap_seconds = +e.target.value; gap.textContent = t`${e.target.value} ث`; } }), gap)),
      h("label", { class: "check" }, h("input", { type: "checkbox", checked: state.doublePass, onchange: (e) => (state.doublePass = e.target.checked) }),
        t("تنظيف مضاعف (يمرّر الصوت مرتين لإزالة أي بقايا موسيقى)")),
      h("label", { class: "check" }, h("input", { type: "checkbox", checked: S.gate, onchange: (e) => (S.gate = e.target.checked) }),
        t("تصفية السكتات من أي بقايا موسيقى"))],
  };
  const tabs = $("#opt-tabs"), body = $("#settings");
  tabs.innerHTML = ""; body.innerHTML = "";
  for (const [k, label] of OPT_TABS) {
    const on = k === state.optTab;
    const b = h("button", { type: "button", role: "tab", class: on ? "on" : "", "aria-selected": on ? "true" : "false" }, label);
    b.addEventListener("click", () => {
      state.optTab = k;
      $$("button", tabs).forEach((x) => { const y = x === b; x.classList.toggle("on", y); x.setAttribute("aria-selected", y ? "true" : "false"); });
      $$(".opt-pane", body).forEach((p) => p.classList.toggle("hidden", p.dataset.pane !== k));
    });
    tabs.append(b);
    body.append(h("div", { class: "opt-pane" + (on ? "" : " hidden"), role: "tabpanel", "data-pane": k }, ...panes[k]));
  }
  updateOptCount();
}
function changedOptions() {
  const S = state.settings;
  let n = 0;
  for (const k of Object.keys(START_SETTINGS)) {
    if (k === "mood" || (k === "intro_bars" && S.intro !== "daf")) continue;
    if (String(S[k]) !== String(START_SETTINGS[k])) n++;
  }
  return n + (state.quality !== "hq" ? 1 : 0) + (state.doublePass ? 1 : 0) + (state.markFirst ? 1 : 0);
}
function updateOptCount() {
  const el = $("#opt-count"); if (!el) return;
  const n = changedOptions();
  el.textContent = String(n); el.classList.toggle("hidden", !n);
}
["click", "change", "input"].forEach((ev) => $("#options").addEventListener(ev, updateOptCount));

/* ====================================================================== upload */
function updateStart() {
  const ok = !!state.file || $("#url").value.trim().length > 8;
  const b = $("#start");
  b.disabled = !ok;
  b.title = ok ? "" : t("يبدأ بعد اختيار ملف أو وضع رابط");
}
function setFile(f) {
  state.file = f || null;
  $("#drop").classList.toggle("has-file", !!f);
  $("#drop-title").textContent = f ? f.name : t("اسحب الأغنية هنا أو اضغط لاختيار ملف");
  $("#drop-sub").textContent = f ? t`${(f.size / 1048576).toFixed(1)} MB · جاهز للمعالجة` : t("صوت أو فيديو: MP3، WAV، M4A، MP4…");
  $("#file-clear").classList.toggle("hidden", !f);
  if (f) $("#url").value = ""; else $("#file").value = "";
  updateStart();
}
$("#file").addEventListener("change", (e) => setFile(e.target.files[0]));
$("#file-clear").addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); setFile(null); });
$("#url").addEventListener("input", () => { if ($("#url").value.trim() && state.file) setFile(null); updateStart(); });
$("#url").addEventListener("keydown", (e) => { if (e.key === "Enter" && !$("#start").disabled) $("#start").click(); });
const drop = $("#drop");
["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
drop.addEventListener("drop", (e) => { const f = e.dataTransfer.files[0]; if (f) setFile(f); });

$("#start").addEventListener("click", () => {
  const fd = new FormData();
  if (state.file) fd.append("file", state.file);
  else fd.append("url", $("#url").value.trim());
  fd.append("settings", JSON.stringify(state.settings));
  fd.append("quality", state.quality);
  fd.append("double_pass", state.doublePass ? "true" : "false");
  fd.append("mark_first", state.markFirst ? "true" : "false");
  showProgress({ name: state.file ? state.file.name : t("من الرابط"), progress: 0, step: state.file ? "upload" : "download", status: "queued", url: !state.file, mark_first: state.markFirst });
  const xhr = new XMLHttpRequest();
  xhr.open("POST", "/api/jobs");
  xhr.upload.onprogress = (e) => { if (e.lengthComputable) setProgressUpload(e.loaded / e.total); };
  state.uploading = true;
  xhr.onloadend = () => { state.uploading = false; };
  xhr.onload = () => {
    if (xhr.status >= 200 && xhr.status < 300) { const job = JSON.parse(xhr.responseText); setHash("job/" + job.id); watchJob(job.id); }
    else { let m = xhr.statusText; try { m = JSON.parse(xhr.responseText).detail; } catch { } showError(m); }
  };
  xhr.onerror = () => showError(t("تعذّر الاتصال بالخادم"));
  xhr.send(fd);
});

/* ====================================================================== progress */
function showView(id) {
  ["upload-view", "progress-view", "result-view", "mark-view"].forEach((v) => { const el = $("#" + v); if (el) el.classList.toggle("hidden", v !== id); });
  if (id !== "mark-view" && state.voice) state.voice.stop();
  if (id !== "result-view" && state.player) state.player.pause();
  closePop();
  updateTbar();
}
const markViewOn = () => { const el = $("#mark-view"); return !!el && !el.classList.contains("hidden"); };
function stepsFor(job) {
  const s = [];
  if (job.url) s.push("download");
  s.push("decode", "separate");
  if (job.double_pass) s.push("clean");
  if (job.quality !== "fast") s.push("voices");
  s.push("analyze");
  if (job.mark_first) s.push("marks");
  s.push("arrange", "render", "export");
  return s;
}
function showProgress(job) {
  showView("progress-view");
  $("#prog-err").classList.add("hidden");
  state.etaS = {};
  $("#prog-title").textContent = job.name === "من الرابط" ? t("من الرابط") : job.name || t("جارٍ المعالجة…");
  renderProgress(job);
}
function setProgressUpload(f) {
  $("#prog-sub").textContent = t`رفع الملف… ${Math.round(f * 100)}%`;
}
function renderProgress(job) {
  if (job.name && job.name !== "من الرابط") $("#prog-title").textContent = job.name;
  const pct = Math.round((job.progress || 0) * 100);
  $("#prog-pct").textContent = pct + "%";
  $("#prog-bar").style.width = pct + "%";
  const steps = stepsFor(job);
  const cur = steps.indexOf(job.step);
  $("#prog-steps").innerHTML = "";
  steps.forEach((s, i) => {
    const cls = job.status === "done" || i < cur ? "done" : i === cur ? "now" : "";
    $("#prog-steps").append(h("li", { class: cls }, h("span", { class: "st" }, cls === "done" ? "✓" : ""), STEP_LABELS[s]));
  });
  let sub = "";
  if (job.status === "queued" && job.queue_position > 1) sub = t`في الطابور — قبلك ${job.queue_position - 1}`;
  else if (job.step_name) sub = tMsg(job.step_name);
  $("#prog-sub").textContent = sub;
  paintEta(job);
}

// the time left: the server works it out from this computer's own pace (and the songs before it in
// the queue); here it only counts down smoothly between two looks, so the number does not jump about
function etaSmooth(key, target) {
  const now = performance.now() / 1000, all = state.etaS || (state.etaS = {}), e = all[key];
  let v = target;
  if (e) {
    const counted = Math.max(0, e.v - (now - e.at));
    v = Math.abs(target - counted) > Math.max(6, 0.2 * target) ? target : counted * 0.7 + target * 0.3;
  }
  all[key] = { v, at: now };
  return v;
}
function etaLeft(sec) {
  if (sec < 8) return t("ثواني ويجهز");
  if (sec < 60) { const n = Math.max(5, Math.round(sec / 5) * 5); return t`باقي تقريباً ${n <= 10 ? t`${n} ثواني` : t`${n} ثانية`}`; }
  const r = Math.round(sec / 10) * 10;
  return t`باقي تقريباً ${t`${Math.floor(r / 60)}:${String(r % 60).padStart(2, "0")} دقيقة`}`;
}
function paintEta(job) {
  const box = $("#prog-eta"); if (!box) return;
  const on = job.status === "queued" || job.status === "running";
  box.classList.toggle("hidden", !on);
  if (!on) return;
  const txt = $("#prog-eta-txt");
  if (job.eta === null || job.eta === undefined) { txt.textContent = t("يحسب الوقت المتبقي…"); return; }
  const sec = etaSmooth("job", job.eta);
  let s = etaLeft(sec);
  if (sec >= 45) s += " · " + t`يجهز الساعة ${new Date(Date.now() + sec * 1000).toLocaleTimeString(LOCALE, { hour: "numeric", minute: "2-digit" })}`;
  txt.textContent = s;
}
function showError(msg) {
  $("#prog-err").textContent = t("صار خطأ: ") + tMsg(msg);
  $("#prog-err").classList.remove("hidden");
}
$("#prog-back").addEventListener("click", () => { stopPoll(); showView("upload-view"); setHash("studio"); });

function stopPoll() { if (state.poll) clearInterval(state.poll); state.poll = null; }
function watchJob(id, onDone) {
  stopPoll();
  let busy = false, finished = false;
  const tick = async () => {
    if (busy || finished) return; // one request at a time; never open the result twice
    busy = true;
    try {
      const job = await api.get(`/api/jobs/${id}`);
      if (finished) return;
      if (job.status === "done") { finished = true; stopPoll(); (onDone || openResult)(job); }
      else if (job.status === "marking" && !onDone) { finished = true; stopPoll(); openMarking(job); }
      else if (job.status === "error") {
        finished = true; stopPoll();
        if (onDone) { toast(job.message || t("خطأ"), true); onDone(job, true); }
        else { renderProgress(job); showError(job.message || t("خطأ غير معروف")); }
      }
      else if (!onDone) renderProgress(job);
      else if (state.onRerenderTick) state.onRerenderTick(job);
    } catch (e) { /* keep polling */ }
    finally { busy = false; }
  };
  tick();
  state.poll = setInterval(tick, 1000);
}

/* ====================================================================== player */
async function fetchDecode(ctx, url) {
  const r = await fetch(url, { cache: "no-store" });
  if (!r.ok) throw new Error(t("تعذّر تحميل الصوت"));
  const ab = await r.arrayBuffer();
  return await ctx.decodeAudioData(ab);
}
function outToSrc(t, runs) {
  if (!runs || !runs.length) return t;
  for (const [a, b, o] of runs) if (t >= o && t < o + (b - a)) return Math.max(0, a + (t - o));
  if (t < runs[0][2]) return Math.max(0, runs[0][0]);
  const l = runs[runs.length - 1]; return l[1];
}
function srcToOut(t, runs) {
  if (!runs || !runs.length) return t;
  for (const [a, b, o] of runs) if (t >= a && t < b) return o + (t - a);
  for (const [a, , o] of runs) if (t < a) return o;
  const l = runs[runs.length - 1]; return l[2] + (l[1] - l[0]);
}

// the player plays only the result: the singing voice (the lead singer and his group apart, when the song
// has them) + real daf + claps (never the original music)
const twoVoices = (job) => !!(job && job.result && job.result.voices && job.result.two_voices);
const partsOf = (job) => (twoVoices(job) ? ["lead", "back", "daf", "claps"] : ["vocals", "daf", "claps"]);
class Player {
  constructor() { this.ctx = null; this.buf = {}; this.nodes = {}; this.srcs = []; this.playing = false; this.offset = 0; this.dur = 0; this.simple = false; this.parts = []; this.trial = null; this.ab = "cur"; }
  async load(job) {
    this.stop(); this.buf = {}; this.dur = 0; this.trial = null; this.ab = "cur";
    const base = `/api/jobs/${job.id}/file/`, v = `?v=${job.version}-${Date.now()}`;
    this.parts = partsOf(job);
    this.simple = (job.result.duration_out || 0) > 600; // very long: stream the mix instead of live stems
    if (this.simple) {
      if (!this.el) { this.el = new Audio(); this.el.addEventListener("ended", () => { this.playing = false; }); }
      this.el.src = base + "render/mix.mp3" + v;
      this.dur = job.result.duration_out;
      return;
    }
    if (!this.ctx) {
      this.ctx = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 44100 });
      this.master = this.ctx.createGain(); this.master.connect(this.ctx.destination);
    }
    for (const n of this.parts) if (!this.nodes[n]) { this.nodes[n] = this.ctx.createGain(); this.nodes[n].connect(this.master); }
    const bufs = await Promise.all(this.parts.map((n) => fetchDecode(this.ctx, base + `render/${n}.flac` + v)));
    this.parts.forEach((n, i) => (this.buf[n] = bufs[i]));
    this.dur = Math.max(...bufs.map((b) => b.duration));
    this.applyGains();
  }
  // the same song with other parts (its two voices were found): the new sound takes over where the old one was
  async swap(job) {
    if (this.simple || !this.ctx) return;
    const base = `/api/jobs/${job.id}/file/`, v = `?v=${job.version}-${Date.now()}`;
    const parts = partsOf(job);
    const bufs = await Promise.all(parts.map((n) => fetchDecode(this.ctx, base + `render/${n}.flac` + v)));
    const was = this.playing, at = this.time();
    this.stopSources(); this.playing = false;
    this.parts = parts; this.buf = {};
    for (const n of parts) if (!this.nodes[n]) { this.nodes[n] = this.ctx.createGain(); this.nodes[n].connect(this.master); }
    parts.forEach((n, i) => (this.buf[n] = bufs[i]));
    this.dur = Math.max(...bufs.map((b) => b.duration));
    this.offset = Math.min(at, this.dur - 0.05);
    this.applyGains();
    if (was) this.play();
  }
  duration() { return this.dur || 0; }
  time() {
    if (this.simple) return this.el ? this.el.currentTime : 0;
    return this.playing ? Math.min(this.duration(), this.ctx.currentTime - this.t0) : this.offset;
  }
  play() {
    // the song played to its end: play it again from the start
    if (this.simple) { if (this.el.ended || this.el.currentTime >= this.duration() - 0.1) this.el.currentTime = 0; this.el.play(); this.playing = true; return; }
    if (this.ctx.state === "suspended") this.ctx.resume();
    if (this.offset >= this.duration() - 0.1) this.offset = 0;
    this.stopSources();
    const when = this.ctx.currentTime + 0.03;
    const start = (buf, node) => {
      const s = this.ctx.createBufferSource(); s.buffer = buf; s.connect(node);
      s.start(when, Math.min(this.offset, buf.duration - 0.01)); this.srcs.push(s);
    };
    for (const n of this.parts) start(this.buf[n], this.nodes[n]);
    if (this.trial) for (const n of ["daf", "claps"]) start(this.trial[n], this.nodes["t_" + n]);
    this.t0 = when - this.offset; this.playing = true;
  }
  pause() { if (this.simple) { this.el.pause(); this.playing = false; return; } this.offset = this.time(); this.stopSources(); this.playing = false; }
  stopSources() { for (const s of this.srcs) { try { s.stop(); } catch { } } this.srcs = []; }
  stop() { if (this.simple && this.el) this.el.pause(); else this.stopSources(); this.playing = false; this.offset = 0; }
  seek(t) {
    t = Math.max(0, Math.min(this.duration() - 0.05, t));
    if (this.simple) { this.el.currentTime = t; return; }
    const was = this.playing; this.offset = t; if (was) this.play();
  }
  applyGains() {
    if (this.simple || !this.ctx) return;
    const tr = !!this.trial && this.ab === "try";
    for (const n of this.parts) {
      const g = state.muted[n] ? 0 : dbToLin(state.gains[n] || 0);
      const perc = n === "daf" || n === "claps";
      this.nodes[n].gain.setTargetAtTime(perc && tr ? 0 : g, this.ctx.currentTime, 0.02);
      if (perc && this.nodes["t_" + n]) this.nodes["t_" + n].gain.setTargetAtTime(tr ? g : 0, this.ctx.currentTime, 0.02);
    }
  }
  // another daf tried on the song: it plays together with the current one, and only one of the two
  // is heard (the switch is instant, on the same moment of the song)
  async loadTrial(job) {
    if (this.simple || !this.ctx) return false;
    const base = `/api/jobs/${job.id}/file/render/trial/`, v = `?v=${Date.now()}`;
    const [d, c] = await Promise.all([fetchDecode(this.ctx, base + "daf.flac" + v), fetchDecode(this.ctx, base + "claps.flac" + v)]);
    for (const n of ["daf", "claps"]) if (!this.nodes["t_" + n]) { this.nodes["t_" + n] = this.ctx.createGain(); this.nodes["t_" + n].gain.value = 0; this.nodes["t_" + n].connect(this.master); }
    const was = this.playing, at = this.time();
    this.stopSources(); this.playing = false;
    this.trial = { daf: d, claps: c }; this.ab = "try";
    this.applyGains();
    this.offset = at; if (was) this.play();
    return true;
  }
  setAB(which) { this.ab = which; this.applyGains(); }
  dropTrial() {
    if (!this.trial) return;
    const was = this.playing, at = this.time();
    this.stopSources(); this.playing = false;
    this.trial = null; this.ab = "cur"; this.applyGains();
    this.offset = at; if (was) this.play();
  }
}

// the marking page plays the singing voice alone (the music removed), in the song's own time
class VoicePlayer {
  constructor() { this.ctx = null; this.buf = null; this.lead = null; this.mutes = []; this.srcs = []; this.playing = false; this.offset = 0; this.dur = 0; this.t0 = 0; }
  async load(url, leadUrl) {
    this.stop(); this.buf = null; this.lead = null; this.dur = 0;
    if (!this.ctx) this.ctx = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 44100 });
    const [v, l] = await Promise.all([fetchDecode(this.ctx, url), leadUrl ? fetchDecode(this.ctx, leadUrl).catch(() => null) : null]);
    this.buf = v; this.lead = l;
    this.dur = this.buf.duration;
  }
  // [from, from + len] of the voice from ``when``, with the user's silenced parts taken out: the whole
  // voice times (1 - group taken) plus the lead alone times (group taken - lead taken), so silencing
  // the lead leaves the group, and silencing the group leaves the lead
  _start(when, from, len, gainNode) {
    const out = gainNode || this.ctx.destination;
    const s = this.ctx.createBufferSource(); s.buffer = this.buf;
    const ms = (this.mutes || []).filter((m) => m.t1 + 0.1 > from && m.t0 - 0.1 < from + len);
    if (!ms.length || (!this.lead && !ms.some((m) => m.voice === "all"))) { s.connect(out); s.start(when, from, len); return [s]; }
    const l = this.lead ? this.ctx.createBufferSource() : null; if (l) l.buffer = this.lead;
    const gv = this.ctx.createGain(), gl = this.ctx.createGain();
    s.connect(gv); gv.connect(out); if (l) { l.connect(gl); gl.connect(out); }
    const w = (tt, voice) => {
      let x = 0;
      for (const m of ms) if (m.voice === voice) {
        const f = m.fade || 0.03;
        x = Math.max(x, Math.max(0, Math.min(1, (tt - (m.t0 - f / 2)) / f, ((m.t1 + f / 2) - tt) / f)));
      }
      return x;
    };
    const pts = new Set([from, from + len]);
    for (const m of ms) { const f = m.fade || 0.03; for (const p of [m.t0 - f / 2, m.t0 + f / 2, m.t1 - f / 2, m.t1 + f / 2]) if (p > from && p < from + len) pts.add(p); }
    [...pts].sort((a, b) => a - b).forEach((p, i) => {
      const wa = w(p, "all"), at = when + (p - from);
      const wb = l ? Math.max(w(p, "back"), wa) : wa, wl = l ? Math.max(w(p, "lead"), wa) : wa;
      if (i === 0) { gv.gain.setValueAtTime(1 - wb, at); gl.gain.setValueAtTime(wb - wl, at); }
      else { gv.gain.linearRampToValueAtTime(1 - wb, at); gl.gain.linearRampToValueAtTime(wb - wl, at); }
    });
    s.start(when, from, len);
    if (!l) return [s];
    if (from < this.lead.duration - 0.01) l.start(when, from, Math.min(len, this.lead.duration - from));
    return [s, l];
  }
  duration() { return this.dur || 0; }
  time() { return this.playing ? Math.min(this.duration(), this.ctx.currentTime - this.t0) : this.offset; }
  play() {
    if (!this.buf) return;
    this.stopPreview();
    if (this.ctx.state === "suspended") this.ctx.resume();
    if (this.offset >= this.dur - 0.1) this.offset = 0; // played to its end: again from the start
    this.stopSource();
    const when = this.ctx.currentTime + 0.03, from = Math.min(this.offset, this.dur - 0.01);
    this.srcs = this._start(when, from, this.dur - from);
    this.t0 = when - this.offset; this.playing = true;
  }
  pause() { if (!this.playing) return; this.offset = this.time(); this.stopSource(); this.playing = false; }
  stopSource() { for (const s of this.srcs) { try { s.stop(); } catch { } } this.srcs = []; }
  stop() { this.stopSource(); this.stopPreview(); this.playing = false; this.offset = 0; }
  seek(t) {
    t = Math.max(0, Math.min(this.duration() - 0.05, t));
    this.stopPreview();
    const was = this.playing; this.offset = t; this.playing = false; if (was) this.play();
  }
  // a part alone (the selection), or a removed word's join as the result will sound: the voice up to
  // the word, then the voice after it, crossfaded the same way (the voice only)
  playRange(a, b) { this._preview([{ from: a, to: b, at: 0 }]); }
  previewJoin(a, b, fade, pre = 2, post = 2) {
    const s = Math.max(0, a - pre), half = fade / 2;
    this._preview([{ from: s, to: a + half, at: 0, out: fade }, { from: b - half, to: b + post, at: a - half - s, in: fade }]);
  }
  _preview(parts) {
    if (!this.buf) return;
    this.pause(); this.stopPreview();
    if (this.ctx.state === "suspended") this.ctx.resume();
    const curve = (up) => Float32Array.from({ length: 64 }, (_, i) => (up ? Math.sin : Math.cos)((i / 63) * Math.PI / 2));
    const t0 = this.ctx.currentTime + 0.04;
    this.pv = [];
    for (const p of parts) {
      const from = Math.max(0, p.from), to = Math.min(this.dur, p.to), len = to - from;
      if (len < 0.01) continue;
      const g = this.ctx.createGain(); g.connect(this.ctx.destination);
      const at = t0 + Math.max(0, p.at);
      if (p.in && p.in < len) g.gain.setValueCurveAtTime(curve(true), at, p.in);
      if (p.out && p.out < len) g.gain.setValueCurveAtTime(curve(false), at + len - p.out, p.out);
      this.pv.push(...this._start(at, from, len, g));
    }
  }
  stopPreview() { for (const s of this.pv || []) { try { s.stop(); } catch { } } this.pv = []; }
}

/* ====================================================================== waveform lanes */
function setupCanvas(wrap, height) {
  const c = $("canvas", wrap);
  const dpr = window.devicePixelRatio || 1;
  const w = wrap.clientWidth;
  c.width = Math.max(300, w * dpr); c.height = height * dpr; c.style.height = height + "px";
  return { c, g: c.getContext("2d"), dpr, w: c.width, hgt: c.height };
}
function drawPeaks(g, peaks, x0, w, y0, hgt, color) {
  if (!peaks || !peaks.length) return;
  g.fillStyle = color;
  const mid = y0 + hgt / 2, n = peaks.length;
  for (let i = 0; i < w; i++) {
    const p = peaks[Math.min(n - 1, Math.floor((i / w) * n))];
    const a = Math.max(1, p * hgt * 0.46);
    g.fillRect(x0 + i, mid - a, 1, a * 2);
  }
}
function drawOutLane(job, peaks) {
  const wrap = $("#cv-out"); if (!wrap) return;
  const { c, g, dpr, w, hgt } = setupCanvas(wrap, 132);
  const dur = peaks.duration_out || job.result.duration_out;
  const X = (t) => (t / dur) * w;
  g.clearRect(0, 0, w, hgt);
  for (const s of job.result.sections) {
    if (s.out_t0 === null || s.out_t0 === undefined) continue;
    const x0 = X(s.out_t0), x1 = X(s.out_t1), col = LEVEL_HEX[s.level] || LEVEL_HEX[0];
    g.fillStyle = col + "2e"; g.fillRect(x0, 0, x1 - x0, hgt);
    g.fillStyle = col; g.fillRect(x0, 0, x1 - x0, 6 * dpr);
    if (s.claps) { g.fillStyle = pal().clap; for (let x = x0 + 3 * dpr; x < x1 - 2 * dpr; x += 7 * dpr) g.fillRect(x, 8 * dpr, 3 * dpr, 3 * dpr); }
    if (state.overrides[s.id]) { g.strokeStyle = pal().accent; g.lineWidth = 2 * dpr; g.strokeRect(x0 + dpr, dpr, x1 - x0 - 2 * dpr, hgt - 2 * dpr); }
    g.fillStyle = "#00000055"; g.fillRect(x1 - dpr, 0, dpr, hgt);
    if (x1 - x0 > 60 * dpr) {
      const rtl = document.documentElement.dir === "rtl";
      g.fillStyle = pal().text; g.font = `${11 * dpr}px "IBM Plex Sans Arabic", Tahoma`; g.textAlign = rtl ? "right" : "left";
      // the name stays inside its own part: drop the level, then shorten, when the part is narrow
      const room = x1 - x0 - 10 * dpr, name = tMsg(s.name);
      let txt = `${name} · ${LEVELS[s.level]}`;
      if (g.measureText(txt).width > room) {
        txt = name;
        if (g.measureText(txt).width > room) {
          while (txt.length > 1 && g.measureText(txt + "…").width > room) txt = txt.slice(0, -1);
          txt = txt.trimEnd() + "…";
        }
      }
      g.fillText(txt, rtl ? x1 - 5 * dpr : x0 + 5 * dpr, 24 * dpr);
    }
  }
  // bars where the daf rests inside a section (a silence the user marked, or the original resting)
  for (const b of job.result.bars_out || []) {
    if (b.level > 0) continue;
    const x0 = X(b.t0), x1 = X(b.t0 + b.L);
    g.fillStyle = "#0000002e"; g.fillRect(x0, 6 * dpr, x1 - x0, hgt - 6 * dpr);
    g.fillStyle = LEVEL_HEX[0]; g.fillRect(x0, 0, x1 - x0, 6 * dpr);
  }
  drawPeaks(g, peaks.daf, 0, w, 30 * dpr, hgt - 34 * dpr, pal().daf);
  drawPeaks(g, peaks.vocals, 0, w, 30 * dpr, hgt - 34 * dpr, pal().voice);
  wrap._static = g.getImageData(0, 0, w, hgt);
  wrap._dur = dur;
  wrap._ver = (wrap._ver || 0) + 1;
  _lastHead = "";
}
// the user's marks: cut = take the part out · silent = the daf rests · keep = bring back a part the site cut
const MARK_KINDS = {
  cut: { label: t("قص"), color: "#e66b58", icon: "✂" },
  silent: { label: t("بدون دف"), color: "#9aa7bd", icon: "🔇" },
  keep: { label: t("رجّعته"), color: "#6fc3df", icon: "↩" },
};
function hatch(g, x0, x1, hgt, dpr, label) {
  g.fillStyle = "rgba(230,107,88,.22)"; g.fillRect(x0, 0, x1 - x0, hgt);
  g.strokeStyle = "rgba(230,107,88,.55)"; g.lineWidth = dpr;
  for (let x = x0 - hgt; x < x1; x += 8 * dpr) { g.beginPath(); g.moveTo(Math.max(x, x0), x < x0 ? hgt - (x0 - x) : hgt); g.lineTo(Math.min(x + hgt, x1), x + hgt > x1 ? hgt - (x1 - x) : 0); g.stroke(); }
  if (label && x1 - x0 > 46 * dpr) { g.fillStyle = pal().badText; g.font = `${11 * dpr}px "IBM Plex Sans Arabic", Tahoma`; g.textAlign = "center"; g.fillText(label, (x0 + x1) / 2, hgt / 2 + 4 * dpr); }
}
// parts of the song left out: from the instant preview when there is one, else from the finished result
function cutRanges(dur) {
  const out = [];
  if (state.plan && state.plan.bars) {
    for (const [a, b, keep] of state.plan.bars) {
      if (keep) continue;
      const l = out[out.length - 1];
      if (l && a - l[1] < 0.05) l[1] = b; else out.push([a, b]);
    }
    return out;
  }
  const runs = (state.job && state.job.result && state.job.result.runs) || [];
  if (!runs.length) return out;
  let cur = 0;
  for (const [a, b] of runs) { if (a > cur + 0.05) out.push([cur, a]); cur = Math.max(cur, b); }
  if (cur < dur - 0.05) out.push([cur, dur]);
  return out;
}
// every lane again (a new size, or the other theme)
function redrawLanes() {
  if (state.job && state.job.result && state.outPeaks && $("#cv-out") && !markViewOn()) drawOutLane(state.job, state.outPeaks);
  redrawSourceLanes();
}
// the editor draws the song's own time again (a new size, the other theme, a new plan)
function redrawSourceLanes() { ED.ver++; }
// what moves on a lane: the part being selected, the time under the mouse, the playhead
function laneOverlay(wrap, t) {
  const c = $("canvas", wrap), g = c.getContext("2d"), dpr = window.devicePixelRatio || 1;
  g.putImageData(wrap._static, 0, 0);
  const X = (s) => (s / wrap._dur) * c.width;
  g.font = `${10.5 * dpr}px "IBM Plex Sans Arabic", Tahoma`;
  g.direction = "ltr"; // times read left to right, like the lane
  if (wrap._sel) {
    const x0 = X(wrap._sel[0]), x1 = X(wrap._sel[1]);
    g.fillStyle = pal().sel; g.fillRect(x0, 0, x1 - x0, c.height);
    g.strokeStyle = pal().accent; g.lineWidth = 1.5 * dpr; g.strokeRect(x0, dpr, Math.max(1, x1 - x0), c.height - 2 * dpr);
    g.fillStyle = pal().accent; g.textAlign = "center"; g.fillText(`${fmt(wrap._sel[0])} – ${fmt(wrap._sel[1])}`, (x0 + x1) / 2, 20 * dpr);
  } else if (wrap._hover !== null && wrap._hover !== undefined) {
    const x = X(wrap._hover), right = x > c.width - 48 * dpr;
    g.fillStyle = pal().line; g.fillRect(x, 0, dpr, c.height);
    g.fillStyle = pal().fg; g.textAlign = right ? "right" : "left"; g.fillText(fmt(wrap._hover), x + (right ? -5 : 5) * dpr, 20 * dpr);
  }
  if (t !== null && t !== undefined) { const x = X(t); g.fillStyle = pal().accent; g.fillRect(x - 1, 0, 2 * dpr, c.height); }
}
let _lastHead = "";
function drawPlayheads() {
  const markOn = markViewOn();
  const p = markOn ? state.voice : state.player;
  const now = p && p.dur ? p.time() : 0;
  lyricsTick(markOn, p, now);
  if (markOn) {
    edFrame(p, now);
    paintTbar(p, now);
    if (p && p.playing && now >= p.duration() - 0.05) p.pause();
    return;
  }
  const lanes = ["#cv-out"];
  const parts = [markOn, now.toFixed(3), p ? p.playing : 0, p ? p.dur : 0];
  for (const id of lanes) { const w = $(id); parts.push(w ? `${w._ver || 0}:${w._static ? w._static.width : 0}:${w._sel ? w._sel.join(",") : ""}:${w._hover ?? ""}` : "-"); }
  const key = parts.join("|");
  if (key === _lastHead) return;
  _lastHead = key;
  if (p) { const w = $("#cv-out"); if (w && w._static) laneOverlay(w, now); }
  paintTbar(p, now);
  if (p && p.playing && now >= p.duration() - 0.05) p.pause();
}
const ICON_PLAY = '<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z" fill="currentColor"/></svg>';
const ICON_PAUSE = '<svg viewBox="0 0 24 24"><path d="M7 5h4v14H7zM13 5h4v14h-4z" fill="currentColor"/></svg>';
// the player bar along the bottom: the song open in the studio (its result, or the voice while marking)
const TB = { dragging: false };
function activePlayer() { return markViewOn() ? state.voice : !$("#result-view").classList.contains("hidden") ? state.player : null; }
function updateTbar() {
  const on = $("#tab-studio").classList.contains("active") && (!$("#result-view").classList.contains("hidden") || markViewOn());
  $("#tbar").classList.toggle("hidden", !on);
  document.body.classList.toggle("has-tbar", on);
  _lastHead = "";
  if (on) requestAnimationFrame(fitInspector);
}
function tbarSong(title, sub) { $("#tb-title").textContent = title || ""; $("#tb-sub").textContent = sub || ""; }
function paintTbar(p, now) {
  const d = p && p.dur ? p.duration() : 0;
  if (!TB.dragging) { $("#tb-cur").textContent = fmt(now); $("#tb-seek").value = d ? Math.round((now / d) * 1000) : 0; }
  if (d) $("#tb-dur").textContent = fmt(d);
  const b = $("#tb-play"), on = !!(p && p.playing);
  if (b._playing !== on) { b._playing = on; b.innerHTML = on ? ICON_PAUSE : ICON_PLAY; b.setAttribute("aria-label", on ? t("إيقاف") : t("تشغيل")); }
}
$("#tb-play").addEventListener("click", () => { const p = activePlayer(); if (!p || !p.dur) return; p.playing ? p.pause() : p.play(); });
$("#tb-seek").addEventListener("input", (e) => { TB.dragging = true; const p = activePlayer(); if (p && p.dur) $("#tb-cur").textContent = fmt((e.target.value / 1000) * p.duration()); });
$("#tb-seek").addEventListener("change", (e) => { TB.dragging = false; const p = activePlayer(); if (p && p.dur) p.seek((e.target.value / 1000) * p.duration()); _lastHead = ""; });
(function loop() { drawPlayheads(); requestAnimationFrame(loop); })();

/* ====================================================================== the words of the song
   Written once per song by a speech model from the voice alone, each word with its time (the song's own
   seconds). A word takes the song there: in the result (through its runs), or in the editor, where it is
   also selected (shift: up to it) so it can be removed. Double click: correct it by hand. */
// one box in the result page and one in the editor: each keeps its own words (card._els) and lit word
var LY = { job: null, data: null, q: "", poll: 0, follow: true };
function lyricsCard(job, where) {
  const card = h("div", { class: (where === "editor" ? "ly-box" : "card") + " lyrics-card", "data-where": where });
  if (LY.job !== job.id) { LY.job = job.id; LY.data = null; LY.q = ""; }
  paintLyricsBox(job, card);
  if (job.lyrics === "done" && !LY.data) loadLyrics(job);
  else if (job.lyrics === "queued" || job.lyrics === "running") pollLyrics(job);
  return card;
}
async function loadLyrics(job) {
  try {
    LY.data = await api.get(`/api/jobs/${job.id}/file/lyrics.json?v=${Date.now()}`);
  } catch (e) { LY.data = null; }
  if (state.job === job) paintLyrics(job);
}
async function startLyrics(job, again = false) {
  try {
    const j = await api.post(`/api/jobs/${job.id}/lyrics${again ? "?again=true" : ""}`);
    Object.assign(job, { lyrics: j.lyrics, lyrics_progress: j.lyrics_progress, lyrics_note: j.lyrics_note });
    paintLyrics(job); pollLyrics(job);
  } catch (e) { toast(e.message, true); }
}
async function pollLyrics(job) {
  const seq = ++LY.poll;
  for (;;) {
    await new Promise((ok) => setTimeout(ok, 1500));
    if (seq !== LY.poll || state.job !== job) return;
    let r; try { r = await api.get(`/api/jobs/${job.id}`); } catch { continue; }
    if (seq !== LY.poll || state.job !== job) return;
    Object.assign(job, { lyrics: r.lyrics, lyrics_progress: r.lyrics_progress, lyrics_note: r.lyrics_note, lyrics_words: r.lyrics_words });
    if (r.lyrics === "done") { LY.data = null; await loadLyrics(job); return; }
    paintLyrics(job);
    if (r.lyrics !== "queued" && r.lyrics !== "running") return;
  }
}
// the parts removed (they are not in the result any more)
function lyGone(w) { return (state.words || []).some((o) => w.t0 < o.t1 - 0.02 && w.t1 > o.t0 + 0.02); }
function paintLyrics(job) { for (const c of document.querySelectorAll(".lyrics-card")) paintLyricsBox(job, c); }
function paintLyricsBox(job, card) {
  const where = card.dataset.where, ed = where === "editor";
  card.innerHTML = ""; card._els = []; card._cur = -1;
  const head = h("div", { class: "card-head" + (ed ? " sub" : "") },
    h(ed ? "h3" : "h2", {}, t("كلمات الأغنية")),
    h("span", { class: "muted" }, ed
      ? t("الضغط على كلمة يحددها وينقلك لها · Shift مع الضغط يحدد لين الكلمة · دبل كلك يصححها")
      : t("الضغط على أي كلمة ينقلك لمكانها في الأغنية · دبل كلك يصححها")));
  card.append(head);
  const st = job.lyrics;
  if (st === "queued" || st === "running") {
    const f = Math.max(0.02, +job.lyrics_progress || 0);
    card.append(h("div", { class: "ly-wait" },
      h("div", { class: "bar" }, h("i", { style: `width:${Math.round(f * 100)}%` })),
      h("span", { class: "muted mini" }, st === "queued" ? t("بالانتظار…") : (job.lyrics_note ? t(job.lyrics_note) : t`يكتب الكلمات… ${Math.round(f * 100)}%`))));
    return;
  }
  if (st !== "done" || !LY.data) {
    const go = h("button", { type: "button", class: "btn primary small" }, t("📝 اكتب كلمات الأغنية"));
    go.addEventListener("click", () => { go.disabled = true; startLyrics(job, st === "failed"); });
    card.append(h("div", { class: "ly-empty" },
      st === "failed" ? h("div", { class: "notice soft" }, t("ما قدر يكتب الكلمات هالمرة. جرّب مرة ثانية.")) : null,
      h("div", { class: "row" }, go,
        h("span", { class: "muted mini" }, t("مرة وحدة لكل أغنية، وتاخذ تقريبًا ربع مدة الأغنية. أول مرة ينزل نموذج الكلمات (حوالي 3 جيجا)."))),
      st === "done" ? h("span", { class: "muted mini" }, t("يحمّل الكلمات…")) : null));
    return;
  }
  const data = LY.data;
  if (!data.words.length) {
    card.append(h("div", { class: "muted mini" }, t("ما لقى كلام مغنّى واضح في هذي الأغنية.")));
  }
  // search: the words that match light up, Enter goes to the next one
  const q = h("input", { type: "search", class: "ly-search", placeholder: t("دوّر على كلمة…"), value: LY.q, "aria-label": t("دوّر على كلمة") });
  const qn = h("span", { class: "muted mini ly-qn" });
  const follow = h("label", { class: "ly-follow muted mini" },
    h("input", { type: "checkbox", ...(LY.follow ? { checked: "" } : {}) }), h("span", {}, t("تابع الكلمة الحالية")));
  follow.querySelector("input").addEventListener("change", (e) => { LY.follow = e.target.checked; });
  const again = h("button", { type: "button", class: "link-btn" }, t("اكتبها من جديد"));
  again.addEventListener("click", () => { if (confirm(t("تنكتب الكلمات من جديد، وتروح تصحيحاتك. أكمل؟"))) startLyrics(job, true); });
  card.append(h("div", { class: "ly-tools" }, q, qn, h("span", { class: "grow" }), follow, again));
  const box = h("div", { class: "ly-text", dir: "rtl" });
  data.lines.forEach((ln) => {
    const line = h("div", { class: "ly-line" });
    for (const i of ln) {
      const w = data.words[i];
      const gone = !ed && lyGone(w);
      const el = h("span", { class: "ly-w" + (gone ? " gone" : "") + (w.orig ? " fixed" : ""), title: gone ? t("انحذفت من النتيجة") : fmtS(w.t0) }, w.w);
      el._i = i;
      el.addEventListener("click", (e) => lyGo(job, i, e.shiftKey, where));
      el.addEventListener("dblclick", (e) => { e.preventDefault(); lyEdit(job, el, i); });
      card._els[i] = el;
      line.append(el, " ");
    }
    box.append(line);
  });
  card.append(box,
    h("p", { class: "muted mini ly-note" }, t("الكلمات مكتوبة آليًا من صوت الغناء، وممكن بعضها يغلط خصوصًا مع المد واللهجة. الكلمة اللي تصححها تنحفظ.")));
  let hits = [], hit = -1;
  const find = () => {
    LY.q = q.value.trim();
    const norm = (x) => x.replace(/[\u064B-\u0652\u0640]/g, "").replace(/[أإآ]/g, "ا").replace(/ة/g, "ه").replace(/ى/g, "ي");
    const n = norm(LY.q);
    hits = []; hit = -1;
    card._els.forEach((el, i) => { if (!el) return; const on = !!n && norm(data.words[i].w).includes(n); el.classList.toggle("hit", on); if (on) hits.push(i); });
    qn.textContent = n ? (hits.length ? t`${hits.length} مرة` : t("ما لقيتها")) : "";
  };
  q.addEventListener("input", find);
  q.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || !hits.length) return;
    e.preventDefault();
    hit = (hit + (e.shiftKey ? -1 : 1) + hits.length) % hits.length;
    const i = hits[hit];
    qn.textContent = t`${hit + 1} من ${hits.length}`;
    lyGo(job, i, false, where);
    card._els[i].scrollIntoView({ block: "nearest" });
  });
  if (LY.q) find();
}
// a word takes the song there (in the editor it is also selected, to remove it)
function lyGo(job, i, extend, where) {
  const w = LY.data && LY.data.words[i]; if (!w) return;
  if (where === "editor") {
    const s = extend && ED.sel ? [Math.min(ED.sel[0], w.t0), Math.max(ED.sel[1], w.t1)] : [w.t0, w.t1];
    ED.sel = s; paintSelbar(); edShow(s[0], s[1]);
    const v = state.voice; if (v && v.dur) { v.seek(s[0]); if (!v.playing) v.play(); }
    return;
  }
  const p = state.player; if (!p || !p.dur) return;
  if (lyGone(w)) { toast(t("هذي الكلمة انحذفت من النتيجة")); return; }
  p.seek(srcToOut(w.t0, (job.result && job.result.runs) || []));
  if (!p.playing) p.play();
}
function lyEdit(job, el, i) {
  const w = LY.data.words[i];
  const inp = h("input", { type: "text", class: "ly-edit", value: w.w, dir: "rtl", size: Math.max(3, w.w.length + 1) });
  el.replaceWith(inp); inp.focus(); inp.select();
  let done = false;
  const finish = async (save) => {
    if (done) return; done = true;
    const txt = inp.value.trim();
    if (!save || txt === w.w) { inp.replaceWith(el); return; }
    try {
      LY.data = await api.post(`/api/jobs/${job.id}/lyrics/word`, { i, text: txt });
      paintLyrics(job);
    } catch (e) { toast(e.message, true); inp.replaceWith(el); }
  };
  inp.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); finish(true); } else if (e.key === "Escape") finish(false); });
  inp.addEventListener("blur", () => finish(true));
}
// the word being sung now lights up (and the words scroll to it while playing)
function lyricsTick(markOn, p, now) {
  if (!LY || !LY.data || !p || !p.dur) return;
  const card = document.querySelector(`.lyrics-card[data-where="${markOn ? "editor" : "result"}"]`);
  if (!card || !card._els || !card._els.length) return;
  let t0 = now;
  if (!markOn) t0 = outToSrc(now, (state.job && state.job.result && state.job.result.runs) || []);
  const ws = LY.data.words;
  let lo = 0, hi = ws.length - 1, k = -1;
  while (lo <= hi) { const m = (lo + hi) >> 1; if (ws[m].t0 <= t0 + 0.02) { k = m; lo = m + 1; } else hi = m - 1; }
  if (k >= 0 && t0 > ws[k].t1 + 0.6) k = -1; // between lines: nothing lit
  if (k === card._cur) return;
  if (card._cur >= 0 && card._els[card._cur]) card._els[card._cur].classList.remove("now");
  card._cur = k;
  const el = k >= 0 ? card._els[k] : null;
  if (!el) return;
  el.classList.add("now");
  if (LY.follow && p.playing) {
    const box = el.closest(".ly-text");
    if (box) {
      const r = el.getBoundingClientRect(), b = box.getBoundingClientRect();
      if (r.top < b.top + 8 || r.bottom > b.bottom - 8) box.scrollTop += r.top - b.top - box.clientHeight / 3;
    }
  }
}

/* ====================================================================== marks: the user's cuts and daf silences */
const MARK_LAYER = { cut: "cut", keep: "cut", silent: "daf" };
// a new mark paints over the marks of its layer (cut / keep share one layer, silent has its own)
function paintMark(list, m) {
  const out = [];
  for (const o of list) {
    if (MARK_LAYER[o.kind] !== MARK_LAYER[m.kind] || o.t1 <= m.t0 || o.t0 >= m.t1) { out.push(o); continue; }
    if (o.t0 < m.t0) out.push(Object.assign({}, o, { t1: m.t0 }));
    if (o.t1 > m.t1) out.push(Object.assign({}, o, { t0: m.t1 }));
  }
  out.push(m);
  out.sort((p, q) => (MARK_LAYER[p.kind] === MARK_LAYER[q.kind] ? p.t0 - q.t0 : MARK_LAYER[p.kind] < MARK_LAYER[q.kind] ? -1 : 1));
  const merged = [];
  for (const x of out) {
    const l = merged[merged.length - 1];
    if (l && l.kind === x.kind && x.t0 <= l.t1 + 1e-3) l.t1 = Math.max(l.t1, x.t1); else merged.push(Object.assign({}, x));
  }
  return merged.filter((x) => x.t1 - x.t0 >= 0.05);
}
function addMark(kind, a, b) { edPush(); state.marks = paintMark(state.marks, { t0: +a.toFixed(3), t1: +b.toFixed(3), kind }); marksChanged(); }
function removeMarkAt(i) { edPush(); state.marks.splice(i, 1); marksChanged(); }
// the user's marks and removed words inside [a, b] taken away (one step to undo)
function clearEditsIn(a, b) {
  edPush();
  // a removed part across an edge of the selection keeps its part outside it (no longer on the beat)
  const was = state.words;
  state.words = cutOut(was, a, b).map((w) => (was.includes(w) ? w : Object.assign({}, w, { mode: "exact", raw: [w.t0, w.t1] })));
  state.mutes = cutOut(state.mutes, a, b);
  const out = [];
  for (const o of state.marks) {
    if (o.t1 <= a || o.t0 >= b) { out.push(o); continue; }
    if (o.t0 < a) out.push(Object.assign({}, o, { t1: a }));
    if (o.t1 > b) out.push(Object.assign({}, o, { t0: b }));
  }
  state.marks = out.filter((x) => x.t1 - x.t0 >= 0.05);
  marksChanged();
}
function marksChanged() { editsChanged(); }
// parts of a list of [t0, t1] items with [a, b] taken away (an item across an edge is cut there)
function cutOut(list, a, b) {
  const out = [];
  for (const o of list || []) {
    if (o.t1 <= a || o.t0 >= b) { out.push(o); continue; }
    if (o.t0 < a) out.push(Object.assign({}, o, { t1: +a.toFixed(3) }));
    if (o.t1 > b) out.push(Object.assign({}, o, { t0: +b.toFixed(3) }));
  }
  return out.filter((x) => x.t1 - x.t0 >= 0.05);
}

let _planTimer = null, _planSeq = 0;
function schedulePlan() { clearTimeout(_planTimer); _planTimer = setTimeout(refreshPlan, 150); paintPending(); }
// what the daf would do with the current settings and marks (instant: no sound is made)
async function refreshPlan() {
  const job = state.job; if (!job) return;
  const seq = ++_planSeq;
  const settings = Object.assign({}, state.cur || {}, { overrides: state.overrides || {}, marks: state.marks, words: state.words, mutes: state.mutes });
  try {
    const plan = await api.post(`/api/jobs/${job.id}/plan`, { settings });
    if (seq !== _planSeq || state.job !== job) return;
    state.plan = plan; state.planError = null;
  } catch (e) {
    if (seq !== _planSeq || state.job !== job) return;
    state.planError = e.message;
  }
  redrawSourceLanes(); updateMarksPending();
}
function updateMarksPending() {
  const plan = state.plan;
  const hb = $("#mk-bar");
  if (hb && plan) hb.textContent = t`كل مازورة ≈ ${plan.bar_seconds.toFixed(1)} ث — تسكيت الدف يتقرّب لأقرب مازورة عشان يبقى إيقاع الدف موزون`;
  if (!markViewOn()) return;
  const hint = $("#mk-go-hint"), go = $("#mk-go");
  if (hint) {
    let txt = "";
    if (state.planError) txt = state.planError;
    else if (plan) {
      const intro = plan.intro_bars ? t` ومعها مقدمة دف (${barsWord(plan.intro_bars)})` : "";
      txt = t`المدة بعد الدف تقريباً ${fmt(plan.duration_out)}، والأصلية ${fmt(plan.duration)}${intro}`;
      if (ED.mode === "before" && !state.marks.length && !state.words.length && !state.mutes.length) txt += t(" · بدون تحديد: الموقع يقرر كل شي");
      if (ED.mode === "after") txt += editsPending() ? t(" · فيه تعديلات ما تطبّقت") : t(" · كل التعديلات مطبّقة");
    }
    hint.textContent = txt;
    hint.classList.toggle("err-text", !!state.planError);
  }
  if (go) go.disabled = !!state.planError;
}
// whole bars only: the bars a selection covers most of (or the bar under a short selection)
function snapToBars(a, b) {
  const bars = state.plan && state.plan.bars;
  if (!bars || !bars.length) return [a, b];
  const inside = bars.filter(([t0, t1]) => Math.min(b, t1) - Math.max(a, t0) >= 0.5 * (t1 - t0));
  if (inside.length) return [inside[0][0], inside[inside.length - 1][1]];
  const m = (a + b) / 2;
  const bar = bars.find(([t0, t1]) => m >= t0 && m < t1) || bars[bars.length - 1];
  return [bar[0], bar[1]];
}
function barsWord(n) { return n === 1 ? t("مازورة وحدة") : n === 2 ? t("مازورتين") : n <= 10 ? t`${n} موازير` : t`${n} مازورة`; }
function marksPanel() {
  return h("div", { class: "marks-panel" },
    h("div", { class: "card-head sub" }, h("h3", {}, t("القص والسكتات")), h("span", { class: "muted", id: "mk-bar" }, t("تسكيت الدف يتقرّب لأقرب مازورة عشان يبقى إيقاع الدف موزون"))),
    h("div", { class: "marks-list", id: "marks-list" }));
}
function renderMarksList() {
  const box = $("#marks-list"); if (!box) return;
  box.innerHTML = "";
  if (!state.marks.length) { box.append(h("div", { class: "muted mini" }, t("ما فيه تحديدات للحين."))); return; }
  const rows = state.marks.map((m, i) => [m, i]).sort((p, q) => p[0].t0 - q[0].t0);
  for (const [m, i] of rows) {
    const k = MARK_KINDS[m.kind] || MARK_KINDS.cut;
    box.append(h("div", { class: "mark-item", style: `--c:${k.color}` },
      h("span", { class: "sw" }),
      h("span", {}, h("b", {}, `${k.icon} ${k.label}`), " ", h("span", { class: "tm" }, `${fmt(m.t0)} – ${fmt(m.t1)}`),
        h("span", { class: "muted" }, t` · ${(m.t1 - m.t0).toFixed(1)} ث`)),
      h("button", { type: "button", class: "icon-btn", title: t("اسمع من قبله بشوي"), "aria-label": t("اسمع من قبله بشوي"), onclick: () => playMark(m) }, svgIcon("play")),
      h("button", { type: "button", class: "icon-btn danger", title: t("شيل هذا التحديد"), "aria-label": t("شيل هذا التحديد"), onclick: () => removeMarkAt(i) }, svgIcon("x"))));
  }
}
function playMark(m) {
  const p = state.voice; if (!p || !p.dur) return;
  edShow(m.t0, m.t1);
  p.seek(Math.max(0, m.t0 - 1.5));
  if (!p.playing) p.play();
}

/* ====================================================================== the editor */
// one page for every edit of the song, in the song's own time: words taken out, parts cut, the daf
// resting. It opens before the daf is added (the song stops there when the user chose to mark first)
// and from the result. It plays the singing voice only, never the music.
const ED = { mode: "before", v0: 0, span: 0, sel: null, hover: null, drag: null, beats: [], mip: null,
  hist: [], redo: [], ver: 0, key: "", layer: null, layerKey: "", ovLayer: null, ovKey: "", busy: false, open: {} };
const ED_MIN_SPAN = 1.5; // the closest view: about a second and a half across the page
const WORD_COL = "#d9485f";
const MUTE_COL = { lead: "#5b9be6", back: "#a77fe0", all: "#e08a4a" };
const MUTE_NAME = () => ({ lead: t("🎤 المنشد مشال"), back: t("👥 الفرقة مشالة"), all: t("🤫 الصوت مسكّت") });
const edDur = () => (state.voice && state.voice.dur) || (state.srcPeaks && state.srcPeaks.duration) || (state.job && state.job.duration) || 0;
const fmtS = (s) => { if (!isFinite(s) || s < 0) s = 0; const m = Math.floor(s / 60), r = s - m * 60; return `${m}:${r.toFixed(1).padStart(4, "0")}`; };
const secs = (s) => t`${s.toFixed(s < 10 ? 2 : 1)} ث`;

// before the daf: the user edits first, then «كمّل وأضف الدف»
async function openMarking(job) {
  stopPoll();
  if (state.player) state.player.stop();
  state.job = job; state.cur = null; state.overrides = {};
  state.marks = ((job.settings && job.settings.marks) || []).map((m) => Object.assign({}, m));
  state.words = ((job.settings && job.settings.words) || []).map((w) => Object.assign({}, w));
  state.mutes = ((job.settings && job.settings.mutes) || []).map((m) => Object.assign({}, m));
  state.plan = null; state.planError = null; state.srcPeaks = null; state.outPeaks = null;
  state.gains = Object.assign({ vocals: 0, lead: 0, back: 0, daf: 0, claps: 0 }, job.gains || {});
  $("#result-view").innerHTML = "";
  ED.mode = "before";
  await enterEditor(job);
}
// from the result: the same page, and «طبّق» arranges the daf again on the edited song
async function openEditor() {
  const job = state.job; if (!job || !job.result) return;
  ED.mode = "after";
  await enterEditor(job);
}
async function enterEditor(job) {
  Object.assign(ED, { two: false, hist: [], redo: [], sel: null, hover: null, drag: null, mip: null, beats: [], v0: 0, span: 0, key: "", layerKey: "", ovKey: "", open: {} });
  ED.ver++;
  showView("mark-view"); window.scrollTo(0, 0);
  buildEditor(job);
  tbarSong(job.name || t("الأغنية"), t("الصوت بس، بدون موسيقى"));
  $("#tb-dur").textContent = fmt(job.duration || 0);
  const ld = $("#tb-loading"); ld.textContent = t("يحمّل الصوت…"); ld.classList.remove("hidden");
  renderMarksList(); renderWordsList(); paintUndo(); updateMarksPending();
  const base = `/api/jobs/${job.id}/file/`;
  try {
    const info = await api.post(`/api/jobs/${job.id}/editor`, {});
    if (state.job !== job) return;
    ED.beats = info.beats || [];
    ED.two = !!info.two_voices;
    renderMutesList(); paintSelbar();
    loadMizmar(job);
  } catch (e) { toast(e.message, true); }
  if (!state.srcPeaks) { try { state.srcPeaks = await api.get(base + "peaks_src.json"); } catch (e) { toast(t("تعذّر رسم الموجة: ") + e.message, true); } }
  if (state.job !== job) return;
  edFit(); ED.ver++;
  window.onresize = redrawLanes;
  refreshPlan();
  state.voice = state.voice || new VoicePlayer();
  await edLoadVoice(job);
  if (state.job === job) ld.classList.add("hidden");
}
// the voice the editor plays (the whole voice, and the lead singer alone when the song has him apart)
async function edLoadVoice(job) {
  const base = `/api/jobs/${job.id}/file/`, v = state.voice;
  try {
    await v.load(base + "voice.flac?v=" + Date.now(), ED.two ? base + "lead_voice.flac?v=" + Date.now() : null);
    if (state.job !== job) return;
    v.mutes = state.mutes;
    ED.mip = edMipmap(v.buf); ED.ver++;
    $("#tb-dur").textContent = fmt(v.duration());
    if (!ED.span) edFit();
  } catch (e) { toast(e.message, true); }
}
function buildEditor(job) {
  const before = ED.mode === "before";
  const root = $("#mark-view"); root.innerHTML = "";
  const go = before
    ? h("button", { type: "button", class: "btn primary big", id: "mk-go" }, svgIcon("daf"), h("span", {}, t("كمّل وأضف الدف")))
    : h("button", { type: "button", class: "btn primary big", id: "mk-go" }, svgIcon("wand"), h("span", {}, t("طبّق")));
  go.addEventListener("click", () => (before ? continueAfterMarks(job, go) : edApply()));
  const back = () => h("button", { type: "button", class: "btn", onclick: edBack }, svgIcon("back"), h("span", {}, t("رجوع للنتيجة")));
  const tool = (ic, label, fn, id) => h("button", { type: "button", class: "icon-btn", title: label, "aria-label": label, id, onclick: fn }, svgIcon(ic));
  const zoom = h("input", { type: "range", id: "ed-zoom", min: 0, max: 1000, step: 1, value: 0, "aria-label": t("التكبير") });
  zoom.addEventListener("input", () => {
    const d = edDur(); if (!d) return;
    edZoomAt(ED.v0 + ED.span / 2, d * Math.pow(Math.min(1, ED_MIN_SPAN / d), zoom.value / 1000), 0.5);
  });
  root.append(
    resTop(job.name || t("الأغنية"),
      h("p", { class: "res-sub" }, before
        ? t("انفصل الصوت عن الموسيقى. قبل ما ينضاف الدف يمديك تحذف كلمات، وتقص أجزاء، وتسكّت الدف في أي مكان، أو «كمّل وأضف الدف» والموقع يقرر كل شي.")
        : t("عدّل الأغنية ثم اضغط «طبّق»: الدف يتوزع من جديد على الأغنية بعد التعديل.")),
      before ? [newSongBtn()] : [back()]),
    h("div", { class: "card editor-card" },
      h("div", { class: "card-head" }, h("h2", {}, t("المحرر")), h("span", { class: "muted" }, t("بالسحب يتحدد جزء · Ctrl مع العجلة للتكبير · العجلة للتحريك"))),
      h("div", { class: "ed-tools" },
        tool("undo", t("تراجع (Ctrl+Z)"), edUndo, "ed-undo"), tool("redo", t("إعادة (Ctrl+Y)"), edRedo, "ed-redo"),
        h("span", { class: "ed-sep" }),
        tool("minus", t("تصغير"), () => edZoomBy(1.6)), zoom, tool("plus", t("تكبير"), () => edZoomBy(1 / 1.6)),
        tool("fit", t("الأغنية كاملة"), edFit),
        h("span", { class: "muted mini ed-span", id: "ed-span" }, "")),
      h("div", { class: "canvas-wrap ed-ov", id: "ed-ov", title: t("الأغنية كاملة: الضغط أو السحب ينقل الجزء الظاهر") }, h("canvas")),
      h("div", { class: "canvas-wrap ed-main", id: "ed-main" }, h("canvas")),
      h("div", { class: "ed-selbar hidden", id: "ed-selbar" }),
      edLegend(),
      lyricsCard(job, "editor"),
      h("div", { class: "ed-panels" },
        h("div", { class: "words-panel" },
          h("div", { class: "card-head sub" }, h("h3", {}, t("الكلمات والأجزاء المحذوفة"), " ", h("span", { class: "muted", id: "words-n" }, "")),
            h("span", { class: "muted" }, t("تنشال مع وقتها من كل الأصوات، والدف يتوزع من جديد"))),
          h("div", { class: "marks-list", id: "words-list" }),
          h("div", { class: "card-head sub mutes-head" }, h("h3", {}, t("صوت مسكّت"), " ", h("span", { class: "muted", id: "mutes-n" }, "")),
            h("span", { class: "muted" }, t("الصوت كله، أو المنشد بس، أو الفرقة بس. والوقت والدف يبقون"))),
          h("div", { class: "marks-list", id: "mutes-list" }),
          h("div", { class: "card-head sub mutes-head" }, h("h3", {}, t("أماكن فيها مزمار محتمل"), " ", h("span", { class: "muted", id: "miz-n" }, "")),
            h("span", { id: "miz-all" })),
          h("div", { class: "marks-list", id: "miz-list" }, h("div", { class: "muted mini" }, t("يدوّر على أماكن المزمار…")))),
        marksPanel()),
      h("div", { class: "mark-go" }, go, h("span", { class: "muted", id: "mk-go-hint" }, ""))));
  edBind();
}
function edLegend() {
  return h("div", { class: "legend" },
    h("span", { style: `--c:${LEVEL_HEX[2]}` }, t("الشريط فوق = شدّة الدف")),
    h("span", { style: `--c:${WORD_COL}` }, t("محذوف")),
    h("span", { style: `--c:${MUTE_COL.lead}` }, t("المنشد مشال")),
    h("span", { style: `--c:${MUTE_COL.back}` }, t("الفرقة مشالة")),
    h("span", { style: `--c:${MUTE_COL.all}` }, t("الصوت مسكّت · المنقّط = مزمار محتمل")),
    h("span", { style: "--c:rgba(230,107,88,.6)" }, t("مخطط بالأحمر = مقصوص")),
    ...Object.values(MARK_KINDS).map((k) => h("span", { style: `--c:${k.color}` }, t`تحديدك: ${k.label}`)),
    h("span", { style: "--c:rgba(150,150,150,.8)" }, t("الخطوط الرفيعة = النبضات (عند التكبير)")));
}
async function continueAfterMarks(job, btn) {
  btn.disabled = true;
  try {
    const j = await api.post(`/api/jobs/${job.id}/render`, { settings: { marks: state.marks, words: state.words, mutes: state.mutes }, gains: state.gains });
    showProgress(Object.assign({}, job, j, { step: "arrange", mark_first: true }));
    watchJob(job.id);
  } catch (e) { btn.disabled = false; toast(e.message, true); }
}
// back to the result (the edits stay, waiting for «طبّق»)
function edBack() {
  const job = state.job; if (!job || !job.result) return;
  ED.sel = null;
  showView("result-view");
  tbarSong(job.name || t("النتيجة"), t("النسخة بالدف"));
  if (state.player && state.player.dur) $("#tb-dur").textContent = fmt(state.player.duration());
  window.onresize = redrawLanes;
  requestAnimationFrame(() => { redrawLanes(); fitInspector(); });
  paintEditsSummary(); paintPending();
}
function edApply() {
  edBack();
  openInspector("arr", true);
  const b = $("#re-apply"); if (b && !b.disabled) b.click();
}

// ---------------------------------------------------------------- the part of the song shown
function edSetView(v0, span) {
  const d = edDur(); if (!d) return;
  span = Math.max(Math.min(ED_MIN_SPAN, d), Math.min(d, span));
  ED.span = span; ED.v0 = Math.max(0, Math.min(d - span, v0));
  const z = $("#ed-zoom");
  if (z) { const k = Math.log(span / d) / Math.log(Math.min(1, ED_MIN_SPAN / d)); z.value = isFinite(k) ? Math.round(k * 1000) : 0; }
  const s = $("#ed-span");
  if (s) s.textContent = span >= d - 1e-3 ? t("الأغنية كاملة") : t`ظاهر ${span < 10 ? span.toFixed(1) : Math.round(span)} ث`;
}
function edFit() { edSetView(0, edDur()); }
// zoom keeping the moment under the mouse (or the middle) where it is
function edZoomAt(tc, span, frac) {
  const d = edDur(); if (!d) return;
  const f = frac === undefined ? (ED.span ? (tc - ED.v0) / ED.span : 0.5) : frac;
  const s = Math.max(Math.min(ED_MIN_SPAN, d), Math.min(d, span));
  edSetView(tc - f * s, s);
}
function edZoomBy(k) { edZoomAt(ED.v0 + ED.span / 2, ED.span * k, 0.5); }
function edShow(a, b) { const span = Math.max(ED_MIN_SPAN * 2, (b - a) * 5); edSetView((a + b) / 2 - span / 2, span); }

// ---------------------------------------------------------------- the mouse and the keys
function edBind() {
  const wrap = $("#ed-main"), ov = $("#ed-ov");
  const tAt = (e) => { const r = wrap.getBoundingClientRect(); return ED.v0 + Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * ED.span; };
  const px = () => wrap.getBoundingClientRect().width / (ED.span || 1);
  const edge = (tt) => { const s = ED.sel; if (!s) return null; if (Math.abs(tt - s[0]) * px() < 7) return "a"; if (Math.abs(tt - s[1]) * px() < 7) return "b"; return null; };
  wrap.addEventListener("wheel", (e) => {
    if (!ED.span) return;
    e.preventDefault();
    if (e.ctrlKey || e.metaKey) edZoomAt(tAt(e), ED.span * Math.exp(e.deltaY * 0.0022));
    else { const d = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY; edSetView(ED.v0 + (d / wrap.clientWidth) * ED.span, ED.span); }
  }, { passive: false });
  wrap.addEventListener("pointerdown", (e) => {
    if (e.button !== 0 || !ED.span) return;
    const tt = tAt(e);
    ED.drag = { mode: edge(tt) || "new", x: e.clientX, t: tt, moved: false };
    try { wrap.setPointerCapture(e.pointerId); } catch { }
    paintSelbar();
  });
  wrap.addEventListener("pointermove", (e) => {
    if (!ED.span) return;
    const tt = tAt(e), d = ED.drag;
    if (!d) { ED.hover = e.pointerType === "mouse" ? tt : null; wrap.style.cursor = edge(tt) ? "ew-resize" : ""; return; }
    if (!d.moved && Math.abs(e.clientX - d.x) <= 4) return;
    d.moved = true;
    if (d.mode === "new") ED.sel = [Math.min(d.t, tt), Math.max(d.t, tt)];
    else if (d.mode === "a") ED.sel = [Math.min(tt, ED.sel[1] - 0.03), ED.sel[1]];
    else ED.sel = [ED.sel[0], Math.max(tt, ED.sel[0] + 0.03)];
  });
  wrap.addEventListener("pointerleave", () => { ED.hover = null; });
  const end = (e, cancel) => {
    const d = ED.drag; if (!d) return;
    ED.drag = null;
    if (!cancel && !d.moved && d.mode === "new") { ED.sel = null; const v = state.voice; if (v && v.dur) v.seek(tAt(e)); }
    else if (ED.sel && ED.sel[1] - ED.sel[0] < 0.03) ED.sel = null;
    paintSelbar();
  };
  wrap.addEventListener("pointerup", (e) => end(e, false));
  wrap.addEventListener("pointercancel", (e) => end(e, true));
  // the whole song along the top: a click or a drag moves the part shown
  let ovDown = false;
  const ovMove = (e) => { const r = ov.getBoundingClientRect(); const tc = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * edDur(); edSetView(tc - ED.span / 2, ED.span); };
  ov.addEventListener("pointerdown", (e) => { if (e.button !== 0 || !ED.span) return; ovDown = true; try { ov.setPointerCapture(e.pointerId); } catch { } ovMove(e); });
  ov.addEventListener("pointermove", (e) => { if (ovDown) ovMove(e); });
  ov.addEventListener("pointerup", () => { ovDown = false; });
  ov.addEventListener("pointercancel", () => { ovDown = false; });
}
function edKey(e) {
  if (!markViewOn() || e.target.matches("input, select, textarea")) return false;
  if ((e.ctrlKey || e.metaKey) && (e.code === "KeyZ" || e.code === "KeyY")) {
    e.preventDefault();
    if (e.code === "KeyY" || e.shiftKey) edRedo(); else edUndo();
    return true;
  }
  if (e.ctrlKey || e.metaKey || e.altKey) return false;
  if (e.key === "Delete" && ED.sel) { e.preventDefault(); addWord(ED.sel[0], ED.sel[1]); return true; }
  if (e.key === "Escape" && ED.sel) { ED.sel = null; paintSelbar(); return true; }
  if (e.key === "+" || e.key === "=") { edZoomBy(1 / 1.6); return true; }
  if (e.key === "-") { edZoomBy(1.6); return true; }
  return false;
}

// ---------------------------------------------------------------- what to do with a selection
function paintSelbar() {
  const bar = $("#ed-selbar"); if (!bar) return;
  const s = ED.sel;
  bar.classList.toggle("hidden", !s || !!ED.drag);
  if (!s || ED.drag) return;
  const [a, b] = s;
  const bars = state.plan && state.plan.bars ? state.plan.bars.filter((r) => r[1] > a + 1e-3 && r[0] < b - 1e-3) : [];
  const anyCut = bars.some((r) => !r[2]);
  const over = (o) => o.t1 > a + 1e-3 && o.t0 < b - 1e-3;
  const mine = state.marks.some(over) || state.words.some(over) || state.mutes.some(over);
  const done = () => { ED.sel = null; paintSelbar(); };
  const barAct = (kind) => () => { const [x, y] = snapToBars(a, b); addMark(kind, x, y); done(); };
  bar.innerHTML = "";
  bar.append(...[
    h("span", { class: "ed-sel-tm", dir: "ltr" }, `${fmtS(a)} – ${fmtS(b)}`),
    h("span", { class: "muted mini" }, secs(b - a)),
    h("button", { type: "button", class: "btn small", onclick: () => state.voice && state.voice.playRange(a, b) }, svgIcon("play"), h("span", {}, t("اسمع"))),
    h("button", { type: "button", class: "btn small primary", disabled: ED.busy, title: t("ينشال المحدد بالضبط مع وقته (كلمة أو جزء)، وإذا فيه جزء محذوف داخل التحديد ينضاف له، والدف يكمل"), onclick: () => addWord(a, b) },
      svgIcon("trash"), h("span", {}, ED.busy ? t("يجهّز القص…") : t("احذف المحدد"))),
    h("button", { type: "button", class: "btn small", title: t("الصوت كله يسكت هنا (مثلًا مكان مزمار باقي في الصوت)، والدف يكمل والوقت يبقى"), onclick: () => { addMute("all", a, b); done(); } }, t("🤫 سكّت الصوت هنا")),
    ED.two ? h("button", { type: "button", class: "btn small", title: t("صوت المنشد يختفي هنا، والفرقة والدف يكملون والوقت يبقى"), onclick: () => { addMute("lead", a, b); done(); } }, t("🎤 شيل المنشد بس")) : null,
    ED.two ? h("button", { type: "button", class: "btn small", title: t("صوت الفرقة يختفي هنا، والمنشد والدف يكملون والوقت يبقى"), onclick: () => { addMute("back", a, b); done(); } }, t("👥 شيل الفرقة بس")) : null,
    h("span", { class: "ed-sep" }),
    h("button", { type: "button", class: "btn small", title: t("يتقرّب لأقرب مازورة"), onclick: barAct("silent") }, t("🔇 سكّت الدف هنا")),
    anyCut ? h("button", { type: "button", class: "btn small", onclick: barAct("keep") }, t("↩ رجّع المقصوص")) : null,
    mine ? h("button", { type: "button", class: "btn small ghost", onclick: () => { clearEditsIn(a, b); done(); } }, t("شيل تعديلاتي هنا")) : null,
    h("button", { type: "button", class: "btn small ghost", onclick: done }, t("إلغاء"))].filter(Boolean));
}

// ---------------------------------------------------------------- removed words
const wordItem = (w) => ({ t0: w.t0, t1: w.t1, mode: w.mode, soft: w.soft || "auto", fade: w.fade, raw: w.raw || [w.t0, w.t1] });
async function addWord(a, b) {
  const job = state.job; if (!job || ED.busy) return;
  ED.busy = true; paintSelbar();
  // a selection over parts already removed adds to them: one removed part from the first edge to the last
  const over = state.words.filter((o) => o.t1 >= a - 1e-3 && o.t0 <= b + 1e-3);
  const x = Math.min(a, ...over.map((o) => o.t0)), y = Math.max(b, ...over.map((o) => o.t1));
  try {
    const w = wordItem(await api.post(`/api/jobs/${job.id}/word`, { t0: +x.toFixed(3), t1: +y.toFixed(3), soft: "auto" }));
    if (state.job !== job) return;
    edPush();
    state.words = state.words.filter((o) => !over.includes(o)).concat([w]).sort((p, q) => p.t0 - q.t0);
    ED.sel = null;
    editsChanged();
  } catch (e) { toast(e.message, true); }
  finally { ED.busy = false; paintSelbar(); }
}
async function setWordSoft(w, soft) {
  const job = state.job; if (!job) return;
  try {
    const r = wordItem(await api.post(`/api/jobs/${job.id}/word`, { t0: w.raw[0], t1: w.raw[1], soft }));
    const i = state.words.indexOf(w); if (i < 0) return;
    edPush();
    ED.open[r.raw.join(",")] = true;
    state.words = state.words.filter((o, k) => k === i || o.t1 <= r.t0 || o.t0 >= r.t1);
    state.words[state.words.indexOf(w)] = r;
    editsChanged();
  } catch (e) { toast(e.message, true); }
}
function removeWord(w) { const i = state.words.indexOf(w); if (i < 0) return; edPush(); state.words.splice(i, 1); editsChanged(); }

// ---------------------------------------------------------------- one voice silenced (the time stays)
function addMute(voice, a, b) {
  edPush();
  let m = { t0: +a.toFixed(3), t1: +b.toFixed(3), voice, fade: 0.03 };
  const rest = [];
  for (const o of state.mutes) { // the same voice silenced next to it: one part
    if (o.voice === voice && o.t1 >= m.t0 && o.t0 <= m.t1) m = Object.assign({}, m, { t0: Math.min(m.t0, o.t0), t1: Math.max(m.t1, o.t1) });
    else rest.push(o);
  }
  state.mutes = rest.concat([m]).sort((p, q) => p.t0 - q.t0 || (p.voice < q.voice ? -1 : 1));
  editsChanged();
}
function removeMute(m) { const i = state.mutes.indexOf(m); if (i < 0) return; edPush(); state.mutes.splice(i, 1); editsChanged(); }
// places where a mizmar seems left in the voice (the site's suggestions, silenced only by the user)
async function loadMizmar(job) {
  ED.miz = null;
  try { const r = await api.post(`/api/jobs/${job.id}/mizmar`, {}); if (state.job !== job) return; ED.miz = r.places || []; }
  catch { ED.miz = []; }
  ED.ver++; renderMizmar();
}
// the suggestions not silenced yet
function mizOpen() {
  const all = state.mutes.filter((m) => m.voice === "all");
  return (ED.miz || []).filter(([a, b]) => !all.some((m) => m.t0 <= a + 0.05 && m.t1 >= b - 0.05));
}
function renderMizmar() {
  const box = $("#miz-list"); if (!box || ED.miz === null || ED.miz === undefined) return;
  const open = mizOpen(), n = $("#miz-n"), allBox = $("#miz-all");
  if (n) n.textContent = open.length ? `(${open.length})` : "";
  box.innerHTML = ""; if (allBox) allBox.innerHTML = "";
  if (!ED.miz.length) { box.append(h("div", { class: "muted mini" }, t("ما لقى الموقع أماكن مزمار باقية في الصوت. لو تسمع شي، حدّده واضغط «سكّت الصوت هنا»."))); return; }
  if (!open.length) { box.append(h("div", { class: "muted mini" }, t("سكّتّ كل الأماكن اللي اقترحها الموقع."))); return; }
  if (allBox && open.length > 1) allBox.append(h("button", { type: "button", class: "btn small", onclick: () => {
    edPush();
    for (const [a, b] of open) state.mutes.push({ t0: a, t1: b, voice: "all", fade: 0.03 });
    state.mutes.sort((p, q) => p.t0 - q.t0 || (p.voice < q.voice ? -1 : 1));
    editsChanged();
  } }, t("🤫 سكّت الكل")));
  box.append(h("div", { class: "muted mini" }, t("اقتراحات من الموقع، اسمعها أول. لو المنشد يغني مع المزمار في نفس اللحظة، بيسكت معه.")));
  for (const [a, b] of open) {
    const row = h("div", { class: "mark-item word-item", style: `--c:${MUTE_COL.all}` },
      h("span", { class: "sw" }),
      h("span", { class: "word-main" }, h("b", { dir: "ltr" }, `${fmtS(a)} – ${fmtS(b)}`), " ", h("span", { class: "muted" }, secs(b - a))),
      h("button", { type: "button", class: "icon-btn", title: t("اسمع"), "aria-label": t("اسمع"), onclick: () => state.voice && state.voice.playRange(a - 1, b + 1) }, svgIcon("play")),
      h("button", { type: "button", class: "btn small", onclick: () => addMute("all", a, b) }, t("سكّت")));
    row.addEventListener("click", (e) => { if (!e.target.closest("button")) { ED.sel = [a, b]; paintSelbar(); edShow(a, b); } });
    box.append(row);
  }
}
function renderMutesList() {
  renderMizmar();
  const box = $("#mutes-list"); if (!box) return;
  const n = $("#mutes-n"); if (n) n.textContent = state.mutes.length ? `(${state.mutes.length})` : "";
  box.innerHTML = "";
  if (!state.mutes.length) {
    box.append(h("div", { class: "muted mini" }, ED.two
      ? t("حدّد جزء على الموجة واضغط «سكّت الصوت هنا»، أو «شيل المنشد بس» أو «شيل الفرقة بس».")
      : t("حدّد جزء على الموجة واضغط «سكّت الصوت هنا».")));
    return;
  }
  for (const m of state.mutes) {
    const row = h("div", { class: "mark-item word-item", style: `--c:${MUTE_COL[m.voice]}` },
      h("span", { class: "sw" }),
      h("span", { class: "word-main" },
        h("b", { dir: "ltr" }, `${fmtS(m.t0)} – ${fmtS(m.t1)}`), " ", h("span", { class: "muted" }, secs(m.t1 - m.t0)), " ",
        h("span", { class: "wbadge good" }, MUTE_NAME()[m.voice])),
      h("button", { type: "button", class: "icon-btn", title: t("اسمع"), "aria-label": t("اسمع"), onclick: () => state.voice && state.voice.playRange(m.t0 - 1.5, m.t1 + 1.5) }, svgIcon("play")),
      h("button", { type: "button", class: "btn small ghost", onclick: () => removeMute(m) }, t("رجّعه")));
    row.addEventListener("click", (e) => { if (!e.target.closest("button")) edShow(m.t0, m.t1); });
    box.append(row);
  }
}
function renderWordsList() {
  const box = $("#words-list"); if (!box) return;
  const n = $("#words-n"); if (n) n.textContent = state.words.length ? `(${state.words.length})` : "";
  box.innerHTML = "";
  if (!state.words.length) {
    box.append(h("div", { class: "muted mini" }, t("ما فيه شي محذوف. حدّد الكلمة أو الجزء على الموجة (كبّر عشان تشوفها واضحة) واضغط «احذف المحدد».")));
    return;
  }
  for (const w of state.words) {
    const key = w.raw.join(",");
    const more = h("div", { class: "word-more" + (ED.open[key] ? "" : " hidden") },
      h("span", { class: "muted mini" }, t("نعومة الدمج")),
      segControl([["short", t("أقصر")], ["auto", t("تلقائي")], ["long", t("أطول")]], w.soft || "auto", (v) => setWordSoft(w, v)),
      h("span", { class: "muted mini" }, t`التداخل ${Math.round(w.fade * 1000)} ملي ثانية`));
    const moreBtn = h("button", { type: "button", class: "link-btn" }, t("خيارات أكثر"));
    moreBtn.addEventListener("click", () => { ED.open[key] = !ED.open[key]; more.classList.toggle("hidden", !ED.open[key]); });
    const row = h("div", { class: "mark-item word-item", style: `--c:${WORD_COL}` },
      h("span", { class: "sw" }),
      h("span", { class: "word-main" },
        h("b", { dir: "ltr" }, `${fmtS(w.t0)} – ${fmtS(w.t1)}`), " ", h("span", { class: "muted" }, secs(w.t1 - w.t0)), " ",
        h("span", { class: "wbadge " + (w.mode === "beat" ? "good" : "warn"), title: w.mode === "beat"
          ? t("الجزء المحذوف صار نبضات كاملة، فالدف يكمل بدون ما يتعثر")
          : t("انحذف المحدد بالضبط. الدف يكمل، وضرباته تبقى على مكانها من الأغنية") },
        w.mode === "beat" ? t("على النبض · الدف يكمل") : t("قص دقيق · الدف يكمل")),
        " ", moreBtn),
      h("button", { type: "button", class: "icon-btn", title: t("اسمع الدمج"), "aria-label": t("اسمع الدمج"), onclick: () => state.voice && state.voice.previewJoin(w.t0, w.t1, w.fade) }, svgIcon("play")),
      h("button", { type: "button", class: "btn small ghost", onclick: () => removeWord(w) }, t("رجّعها")));
    row.addEventListener("click", (e) => { if (!e.target.closest("button")) edShow(w.t0, w.t1); });
    box.append(h("div", { class: "word-wrap" }, row, more));
  }
}

// ---------------------------------------------------------------- undo / redo
const edSnap = () => JSON.stringify({ marks: state.marks, words: state.words, mutes: state.mutes });
function edPush() { ED.hist.push(edSnap()); if (ED.hist.length > 200) ED.hist.shift(); ED.redo = []; paintUndo(); }
function edRestore(s) { const o = JSON.parse(s); state.marks = o.marks || []; state.words = o.words || []; state.mutes = o.mutes || []; ED.sel = null; paintSelbar(); editsChanged(); }
function edUndo() { if (!ED.hist.length) return; ED.redo.push(edSnap()); edRestore(ED.hist.pop()); }
function edRedo() { if (!ED.redo.length) return; ED.hist.push(edSnap()); edRestore(ED.redo.pop()); }
function paintUndo() { const u = $("#ed-undo"), r = $("#ed-redo"); if (u) u.disabled = !ED.hist.length; if (r) r.disabled = !ED.redo.length; }
// the voice in the editor plays with the silenced parts taken out (again from where it is, when playing)
function edVoiceMutes() { const v = state.voice; if (!v) return; v.mutes = state.mutes; if (v.playing) v.seek(v.time()); }
function editsChanged() { renderMarksList(); renderWordsList(); renderMutesList(); edVoiceMutes(); ED.ver++; paintUndo(); updateMarksPending(); schedulePlan(); paintEditsSummary(); }

// ---------------------------------------------------------------- drawing
function edMipmap(buf) {
  const c0 = buf.getChannelData(0), c1 = buf.numberOfChannels > 1 ? buf.getChannelData(1) : c0;
  const B = 256, n = Math.ceil(c0.length / B), mn = new Float32Array(n), mx = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    let lo = 0, hi = 0; const e = Math.min(c0.length, (i + 1) * B);
    for (let j = i * B; j < e; j++) { const v = (c0[j] + c1[j]) * 0.5; if (v < lo) lo = v; else if (v > hi) hi = v; }
    mn[i] = lo; mx[i] = hi;
  }
  return { B, mn, mx, c0, c1, sr: buf.sampleRate, n: c0.length };
}
// the voice between ED.v0 and ED.v0 + ED.span, from the sound itself (as close as the view goes)
function edWave(g, w, y0, hh, color) {
  const m = ED.mip, mid = y0 + hh / 2, amp = hh * 0.5;
  g.fillStyle = color;
  if (!m) { // until the voice is loaded: the rough outline of the whole song
    const pk = state.srcPeaks && state.srcPeaks.voc, d = edDur(); if (!pk || !d) return;
    for (let i = 0; i < w; i++) {
      const p = pk[Math.min(pk.length - 1, Math.floor(((ED.v0 + (i / w) * ED.span) / d) * pk.length))];
      const a = Math.max(1, p * amp * 0.92); g.fillRect(i, mid - a, 1, 2 * a);
    }
    return;
  }
  const spp = (ED.span * m.sr) / w;
  for (let i = 0; i < w; i++) {
    const s0 = Math.floor((ED.v0 + (i / w) * ED.span) * m.sr);
    const s1 = Math.max(s0 + 1, Math.floor((ED.v0 + ((i + 1) / w) * ED.span) * m.sr));
    let lo = 0, hi = 0;
    if (spp >= m.B * 2) {
      const b1 = Math.min(m.mn.length, Math.ceil(s1 / m.B));
      for (let b = Math.floor(s0 / m.B); b < b1; b++) { if (m.mn[b] < lo) lo = m.mn[b]; if (m.mx[b] > hi) hi = m.mx[b]; }
    } else {
      const e = Math.min(m.n, s1);
      for (let j = Math.max(0, s0); j < e; j++) { const v = (m.c0[j] + m.c1[j]) * 0.5; if (v < lo) lo = v; if (v > hi) hi = v; }
    }
    const top = mid - hi * amp, bot = mid - lo * amp;
    g.fillRect(i, top, 1, Math.max(1, bot - top));
  }
}
function edLayer(w, hgt, dpr) {
  const key = [ED.v0.toFixed(4), ED.span.toFixed(4), w, hgt, ED.ver, !!ED.mip].join("|");
  if (ED.layer && ED.layerKey === key) return ED.layer;
  const c = ED.layer || document.createElement("canvas");
  c.width = w; c.height = hgt;
  const g = c.getContext("2d"); g.clearRect(0, 0, w, hgt);
  const X = (tt) => Math.max(-20, Math.min(w + 20, ((tt - ED.v0) / ED.span) * w));
  const vis = (a, b) => b > ED.v0 && a < ED.v0 + ED.span;
  const top = 10 * dpr, bot = hgt - 16 * dpr, d = edDur();
  const bars = (state.plan && state.plan.bars) || [];
  for (const [a, b, keep, lv] of bars) { // the daf in every bar, along the top
    if (!keep || !vis(a, b)) continue;
    g.fillStyle = LEVEL_HEX[lv] || LEVEL_HEX[0]; g.fillRect(X(a), 0, Math.max(1, X(b) - X(a) - dpr), 6 * dpr);
  }
  if (ED.span <= 40) { // the beats, and the bar starts stronger
    const downs = new Set(bars.map((r) => r[0].toFixed(2)));
    for (const bt of ED.beats) {
      if (bt < ED.v0 || bt > ED.v0 + ED.span) continue;
      g.fillStyle = downs.has(bt.toFixed(2)) ? "rgba(150,150,150,.55)" : "rgba(150,150,150,.22)";
      g.fillRect(X(bt), top, dpr, bot - top);
    }
  }
  edWave(g, w, top, bot - top, pal().voice);
  const userCut = (a, b) => state.marks.some((m) => m.kind === "cut" && Math.min(b, m.t1) - Math.max(a, m.t0) >= 0.5 * (b - a));
  for (const [a, b] of cutRanges(d)) if (vis(a, b)) hatch(g, X(a), X(b), hgt, dpr, userCut(a, b) ? null : t("مقصوص"));
  g.font = `${10.5 * dpr}px "IBM Plex Sans Arabic", Tahoma`; g.textAlign = "center";
  for (const m of state.marks) {
    const k = MARK_KINDS[m.kind]; if (!k || !vis(m.t0, m.t1)) continue;
    const x0 = X(m.t0), x1 = X(m.t1);
    g.fillStyle = k.color; g.fillRect(x0, hgt - 11 * dpr, Math.max(2, x1 - x0), 6 * dpr);
    g.fillStyle = k.color + "1f"; g.fillRect(x0, top, Math.max(2, x1 - x0), bot - top);
    if (x1 - x0 > 58 * dpr) { g.fillStyle = k.color; g.fillText(`${k.icon} ${k.label}`, (x0 + x1) / 2, bot - 4 * dpr); }
  }
  for (const wd of state.words) { // the words taken out
    if (!vis(wd.t0, wd.t1)) continue;
    const x0 = X(wd.t0), x1 = X(wd.t1), ww = Math.max(2, x1 - x0);
    g.fillStyle = WORD_COL + "38"; g.fillRect(x0, top, ww, bot - top);
    g.fillStyle = WORD_COL;
    g.fillRect(x0, hgt - 11 * dpr, ww, 6 * dpr);
    g.fillRect(x0, top, 1.5 * dpr, bot - top); g.fillRect(x0 + ww - 1.5 * dpr, top, 1.5 * dpr, bot - top);
    if (ww > 70 * dpr) g.fillText(t("🗑 محذوفة"), x0 + ww / 2, top + 14 * dpr);
  }
  for (const m of state.mutes) { // one voice silenced
    if (!vis(m.t0, m.t1)) continue;
    const x0 = X(m.t0), ww = Math.max(2, X(m.t1) - x0), col = MUTE_COL[m.voice];
    g.fillStyle = col + "2a"; g.fillRect(x0, top, ww, bot - top);
    g.fillStyle = col; g.fillRect(x0, hgt - 11 * dpr, ww, 6 * dpr);
    if (ww > 90 * dpr) g.fillText(MUTE_NAME()[m.voice], x0 + ww / 2, bot - 4 * dpr);
  }
  for (const [a, b] of mizOpen()) { // a mizmar the site thinks is left in the voice (a suggestion)
    if (!vis(a, b)) continue;
    const x0 = X(a), ww = Math.max(2, X(b) - x0);
    g.save(); g.setLineDash([5 * dpr, 4 * dpr]); g.strokeStyle = MUTE_COL.all; g.lineWidth = 1.5 * dpr;
    g.strokeRect(x0, top + 2 * dpr, ww, bot - top - 4 * dpr); g.restore();
    if (ww > 60 * dpr) { g.fillStyle = MUTE_COL.all; g.fillText(t("مزمار؟"), x0 + ww / 2, top + 14 * dpr); }
  }
  const perc = ED.mode === "after" && state.job && state.job.analysis && state.job.analysis.perc_runs;
  for (const [a, b, st] of perc || []) {
    if (!st || !vis(a, b)) continue;
    g.fillStyle = st === 2 ? "rgba(120,200,130,.9)" : "rgba(120,200,130,.4)";
    g.fillRect(X(a), hgt - 3 * dpr, Math.max(1, X(b) - X(a)), 3 * dpr);
  }
  ED.layer = c; ED.layerKey = key;
  return c;
}
function edOverview(dpr, now) {
  const wrap = $("#ed-ov"); if (!wrap) return;
  const c = $("canvas", wrap), W = Math.max(300, Math.round(wrap.clientWidth * dpr)), H = Math.round(44 * dpr);
  if (c.width !== W || c.height !== H) { c.width = W; c.height = H; c.style.height = "44px"; }
  const d = edDur(); if (!d) return;
  const skey = [W, H, ED.ver].join("|");
  if (ED.ovKey !== skey || !ED.ovLayer) {
    const l = ED.ovLayer || document.createElement("canvas"); l.width = W; l.height = H;
    const g = l.getContext("2d"); g.clearRect(0, 0, W, H);
    const X = (tt) => (tt / d) * W, pk = state.srcPeaks;
    if (pk) drawPeaks(g, pk.voc || pk.src, 0, W, 4 * dpr, H - 10 * dpr, pal().voice);
    for (const [a, b] of cutRanges(d)) { g.fillStyle = "rgba(230,107,88,.3)"; g.fillRect(X(a), 0, Math.max(1, X(b) - X(a)), H); }
    for (const m of state.marks) { const k = MARK_KINDS[m.kind]; if (k) { g.fillStyle = k.color; g.fillRect(X(m.t0), H - 4 * dpr, Math.max(2, X(m.t1) - X(m.t0)), 3 * dpr); } }
    g.fillStyle = WORD_COL;
    for (const wd of state.words) g.fillRect(X(wd.t0) - dpr, 0, Math.max(3 * dpr, X(wd.t1) - X(wd.t0)), H);
    for (const m of state.mutes) { g.fillStyle = MUTE_COL[m.voice]; g.fillRect(X(m.t0), 0, Math.max(2 * dpr, X(m.t1) - X(m.t0)), 4 * dpr); }
    ED.ovLayer = l; ED.ovKey = skey;
  }
  const g = c.getContext("2d");
  g.clearRect(0, 0, W, H); g.drawImage(ED.ovLayer, 0, 0);
  const x0 = (ED.v0 / d) * W, x1 = ((ED.v0 + ED.span) / d) * W;
  g.fillStyle = "rgba(128,128,128,.22)"; g.fillRect(0, 0, x0, H); g.fillRect(x1, 0, W - x1, H);
  g.strokeStyle = pal().accent; g.lineWidth = 1.5 * dpr; g.strokeRect(x0 + dpr, dpr, Math.max(3 * dpr, x1 - x0 - 2 * dpr), H - 2 * dpr);
  if (now !== null) { g.fillStyle = pal().accent; g.fillRect((now / d) * W - dpr / 2, 0, dpr, H); }
}
// every frame: the view (made again only when something in it changed), the selection, the playhead
function edFrame(p, now) {
  const wrap = $("#ed-main"); if (!wrap || !ED.span) return;
  const c = $("canvas", wrap), dpr = window.devicePixelRatio || 1, H = 210;
  const W = Math.max(300, Math.round(wrap.clientWidth * dpr));
  if (c.width !== W || c.height !== Math.round(H * dpr)) { c.width = W; c.height = Math.round(H * dpr); c.style.height = H + "px"; ED.key = ""; }
  const playing = !!(p && p.playing);
  // the page follows the playhead while the voice plays
  if (playing && !ED.drag && (now < ED.v0 || now > ED.v0 + ED.span * 0.97)) edSetView(now - ED.span * 0.05, ED.span);
  const key = [ED.v0, ED.span, W, ED.ver, !!ED.mip, ED.sel ? ED.sel.join(",") : "", ED.hover ?? "", now.toFixed(3), playing].join("|");
  if (key !== ED.key) {
    ED.key = key;
    const g = c.getContext("2d"), w = c.width, hgt = c.height;
    g.clearRect(0, 0, w, hgt); g.drawImage(edLayer(w, hgt, dpr), 0, 0);
    const X = (tt) => ((tt - ED.v0) / ED.span) * w;
    g.font = `${10.5 * dpr}px "IBM Plex Sans Arabic", Tahoma`; g.direction = "ltr";
    if (ED.sel) {
      const x0 = X(ED.sel[0]), x1 = X(ED.sel[1]);
      g.fillStyle = pal().sel; g.fillRect(x0, 0, x1 - x0, hgt);
      g.fillStyle = pal().accent;
      g.fillRect(x0 - dpr, 0, 2 * dpr, hgt); g.fillRect(x1 - dpr, 0, 2 * dpr, hgt);
      g.fillRect(x0 - 4 * dpr, hgt / 2 - 12 * dpr, 8 * dpr, 24 * dpr); g.fillRect(x1 - 4 * dpr, hgt / 2 - 12 * dpr, 8 * dpr, 24 * dpr);
      g.textAlign = "center"; g.fillText(`${fmtS(ED.sel[0])} – ${fmtS(ED.sel[1])} · ${(ED.sel[1] - ED.sel[0]).toFixed(2)}s`, Math.max(80 * dpr, Math.min(w - 80 * dpr, (x0 + x1) / 2)), 22 * dpr);
    } else if (ED.hover !== null && ED.hover !== undefined) {
      const x = X(ED.hover), right = x > w - 56 * dpr;
      g.fillStyle = pal().line; g.fillRect(x, 0, dpr, hgt);
      g.fillStyle = pal().fg; g.textAlign = right ? "right" : "left"; g.fillText(fmtS(ED.hover), x + (right ? -5 : 5) * dpr, 22 * dpr);
    }
    if (p && p.dur) { const x = X(now); if (x >= -2 && x <= w + 2) { g.fillStyle = pal().accent; g.fillRect(x - dpr, 0, 2 * dpr, hgt); } }
  }
  edOverview(dpr, p && p.dur ? now : null);
}

// ---------------------------------------------------------------- the summary on the result page
function editsCard() {
  const open = h("button", { type: "button", class: "btn primary", onclick: openEditor }, svgIcon("edit"), h("span", {}, t("افتح المحرر")));
  return h("div", { class: "card ed-sum" },
    h("div", { class: "card-head" }, h("h2", {}, t("التعديل")), h("span", { class: "muted" }, t("حذف كلمات، وشيل المنشد أو الفرقة، وقص أجزاء، وتسكيت الدف"))),
    h("div", { class: "ed-sum-row" },
      h("div", { class: "ed-sum-txt" }, h("span", { id: "ed-sum-txt" }, ""), h("span", { class: "pending hidden", id: "ed-sum-pend" }, t("فيه تعديلات ما تطبّقت"))),
      open));
}
function editsPending() {
  const st = (state.job && state.job.result && state.job.result.settings) || {};
  return JSON.stringify(st.marks || []) !== JSON.stringify(state.marks || []) || JSON.stringify(st.words || []) !== JSON.stringify(state.words || [])
    || JSON.stringify(st.mutes || []) !== JSON.stringify(state.mutes || []);
}
function paintEditsSummary() {
  const el = $("#ed-sum-txt"); if (!el) return;
  const sum = (k) => state.marks.filter((m) => m.kind === k).reduce((s, m) => s + m.t1 - m.t0, 0);
  const nW = state.words.length, cut = sum("cut"), sil = sum("silent"), keep = sum("keep");
  const parts = [];
  if (nW) parts.push(nW === 1 ? t("جزء محذوف") : nW === 2 ? t("جزئين محذوفين") : nW <= 10 ? t`${nW} أجزاء محذوفة` : t`${nW} جزء محذوف`);
  if (cut >= 0.05) parts.push(t`قص ${Math.max(1, Math.round(cut))} ث`);
  if (sil >= 0.05) parts.push(t`تسكيت دف ${Math.max(1, Math.round(sil))} ث`);
  if (keep >= 0.05) parts.push(t`رجّعت ${Math.max(1, Math.round(keep))} ث`);
  const mu = (v) => state.mutes.filter((m) => m.voice === v).reduce((s, m) => s + m.t1 - m.t0, 0);
  if (mu("lead") >= 0.05) parts.push(t`المنشد مشال ${Math.max(1, Math.round(mu("lead")))} ث`);
  if (mu("back") >= 0.05) parts.push(t`الفرقة مشالة ${Math.max(1, Math.round(mu("back")))} ث`);
  if (mu("all") >= 0.05) parts.push(t`الصوت مسكّت ${Math.max(1, Math.round(mu("all")))} ث`);
  el.textContent = parts.length ? parts.join(" · ") : t("ما فيه تعديلات للحين.");
  const p = $("#ed-sum-pend"); if (p) p.classList.toggle("hidden", !editsPending());
}

/* ====================================================================== result view */
const clampGain = (v) => Math.max(-24, Math.min(6, Math.round(v * 2) / 2));
// one volume for the whole voice becomes one each for the lead singer and the group (the sound stays the same)
function foldVoiceGain(job) {
  if (!twoVoices(job)) return;
  const v = state.gains.vocals || 0;
  if (v) { state.gains.lead = clampGain((state.gains.lead || 0) + v); state.gains.back = clampGain((state.gains.back || 0) + v); state.gains.vocals = 0; }
  if (state.muted.vocals) { state.muted.lead = state.muted.back = true; delete state.muted.vocals; }
}
// the volumes of a song as it opens: one for the voice, or one each for the lead singer and the group
function setGainsFor(job) {
  state.gains = Object.assign({ vocals: 0, lead: 0, back: 0, daf: 0, claps: 0 }, job.gains || {});
  if (twoVoices(job)) foldVoiceGain(job);
  else { state.gains.lead = 0; state.gains.back = 0; }
}
async function openResult(job) {
  state.job = job;
  state.overrides = Object.assign({}, (job.result && job.result.settings && job.result.settings.overrides) || {});
  state.marks = ((job.result && job.result.settings && job.result.settings.marks) || []).map((m) => Object.assign({}, m));
  state.words = ((job.result && job.result.settings && job.result.settings.words) || []).map((w) => Object.assign({}, w));
  state.mutes = ((job.result && job.result.settings && job.result.settings.mutes) || []).map((m) => Object.assign({}, m));
  state.plan = null; state.planError = null; state.outPeaks = null;
  state.voiceCheck = null; state.voicesNew = false;
  state.muted = {};
  setGainsFor(job);
  showView("result-view");
  buildResult(job);
  state.mediaLoading = loadResultMedia(job);
  autoVoices(job);
  await state.mediaLoading;
}

async function loadResultMedia(job, keepTime = false) {
  const base = `/api/jobs/${job.id}/file/`;
  try {
    const [peaks, src] = await Promise.all([api.get(base + "render/peaks.json"), api.get(base + "peaks_src.json")]);
    state.srcPeaks = src; state.outPeaks = peaks;
    drawOutLane(job, peaks); redrawSourceLanes();
    window.onresize = redrawLanes;
  } catch (e) { toast("تعذّر رسم الموجة: " + e.message, true); }
  refreshPlan();
  const at = keepTime && state.player ? state.player.time() : 0;
  state.player = state.player || new Player();
  const ld = $("#tb-loading"); ld.textContent = t("يحمّل الصوت…"); ld.classList.remove("hidden");
  try {
    await state.player.load(job);
    $("#tb-dur").textContent = fmt(state.player.duration());
    if (keepTime) state.player.seek(Math.min(at, state.player.duration() - 1));
    const note = $("#mixer-note"); if (note && state.player.simple) note.classList.remove("hidden");
  } catch (e) { toast(e.message, true); }
  ld.classList.add("hidden");
}

function chip(label, value, cls = "") { return h("span", { class: "chip " + cls }, label, " ", h("b", {}, value)); }

function newSong() {
  stopPoll();
  if (state.player) state.player.pause();
  if (state.voice) state.voice.stop();
  showTab("studio"); showView("upload-view"); setHash("studio");
}
function newSongBtn() { return h("button", { type: "button", class: "btn", onclick: newSong }, svgIcon("plus"), h("span", {}, t("أغنية جديدة"))); }
// the top of a song's page: back to my songs, its name, a line under it, and its buttons
function resTop(title, sub, actions) {
  return h("div", { class: "res-top" },
    h("div", { class: "res-title" },
      h("button", { type: "button", class: "crumb", onclick: () => { showTab("history"); setHash("history"); } }, svgIcon("back"), h("span", {}, t("أعمالي"))),
      h("h1", {}, title), sub),
    h("div", { class: "res-actions" }, ...actions));
}

function buildResult(job) {
  const an = job.analysis || {}, res = job.result || {}, sum = res.plan_summary || {};
  const root = $("#result-view"); root.innerHTML = "";
  const mv = $("#mark-view"); if (mv) mv.innerHTML = "";
  const leak = an.leak_db;
  const leakTxt = leak === null || leak === undefined ? "—" : leak < -45 ? t("ممتاز") : leak < -30 ? t("جيد") : t("فيه بقايا");
  const durTxt = an.duration && Math.abs(an.duration - (res.duration_out || 0)) >= 1
    ? (LANG === "en" ? `${fmt(an.duration)} → ${fmt(res.duration_out)}` : `${fmt(an.duration)} ← ${fmt(res.duration_out)}`) : fmt(res.duration_out);
  // everything the site measured, under «تفاصيل التحليل»
  const chips = h("div", { class: "chips res-chips hidden", id: "res-chips" },
    chip(t("السرعة"), `${Math.round(an.bpm || 0)} BPM`),
    chip(t("الإيقاع"), FEEL_NAMES[an.feel] || "—"),
    chip(t("طابع الأغنية"), CHAR_NAMES[an.character] || "—"),
    (res.settings || {}).mood === "sad" ? chip(t("الإحساس"), t("حزينة")) : (res.settings || {}).mood === "happy" ? chip(t("الإحساس"), t("سعيدة")) : null,
    chip(t("سرعة الكلام"), t`${(an.syllable_rate || 0).toFixed(1)} مقطع/ث`),
    chip(t("نقاء الصوت"), leakTxt, leak < -45 ? "good" : ""),
    chip(t("السكتات"), t`${sum.gaps_filled || 0} معبّأة · ${sum.gaps_trimmed || 0} مقصوصة`),
    chip(t("المدة"), durTxt),
    chip(t("الإيقاع المختار"), tName(res.family_name || res.family || "—")),
    chip(t("روح الدف"), (res.engine || 0) >= 6 && (res.settings || {}).variation !== "steady" ? t("فيه روح") : t("ثابت")),
    (sum.edge_trimmed_seconds || 0) >= 1 ? chip(t("زوائد الكليب المقصوصة"), t`${Math.round(sum.edge_trimmed_seconds)} ث`, "good") : null,
    (sum.user_cut_seconds || 0) >= 1 ? chip(t("قصّيته بنفسك"), t`${Math.round(sum.user_cut_seconds)} ث`) : null,
    (sum.user_silent_seconds || 0) >= 1 ? chip(t("سكوت الدف بتحديدك"), t`${Math.round(sum.user_silent_seconds)} ث`) : null,
    res.groove_match !== null && res.groove_match !== undefined
      ? chip(t("قريب من إيقاع الأغنية الأصلية"), `${Math.round(Math.max(0, res.groove_match) * 100)}%`, res.groove_match > 0.5 ? "good" : "") : null);
  const more = h("button", { type: "button", class: "link-btn", "aria-expanded": "false", "aria-controls": "res-chips" }, h("span", {}, t("تفاصيل التحليل")), svgIcon("chev"));
  more.addEventListener("click", () => { const open = !chips.classList.toggle("hidden"); more.classList.toggle("on", open); more.setAttribute("aria-expanded", open ? "true" : "false"); });
  const meta = h("div", { class: "meta" },
    h("span", {}, `${Math.round(an.bpm || 0)} BPM`),
    h("span", {}, FEEL_NAMES[an.feel] || "—"),
    h("span", {}, durTxt),
    h("span", { id: "meta-voices", class: "hidden" }),
    more);
  const dl = h("button", { type: "button", class: "btn primary", onclick: () => openInspector("dl", true) }, svgIcon("download"), h("span", {}, t("تحميل")));
  root.append(resTop(job.name || t("النتيجة"), meta, [newSongBtn(), dl]), chips);
  if ((res.engine || 1) < 5) {
    const upd = h("button", { type: "button", class: "btn primary small" }, t("حدّث النتيجة"));
    upd.addEventListener("click", async () => {
      upd.disabled = true;
      try {
        await api.post(`/api/jobs/${job.id}/reanalyze`);
        state.player && state.player.stop();
        showProgress(Object.assign({}, job, { status: "queued", step: "analyze", progress: 0.55, url: null }));
        watchJob(job.id);
      } catch (e) { upd.disabled = false; toast(e.message, true); }
    });
    root.append(h("div", { class: "notice" },
      h("span", {}, t("هذي النتيجة من نسخة أقدم. المحرك الجديد يتبع إيقاع الأغنية الأصلية (يسكت وقت الموال)، ويعطي الأغاني الهادية دف أخف، ويقص زوائد الكليبات، وفيه خيارات للمقدمة.")), upd));
  }
  if (an.acapella && (res.engine || 1) >= 5) {
    root.append(h("div", { class: "notice soft" },
      h("span", {}, t("هذي نسخة بدون موسيقى، فالإيقاع انحسب من الصوت فقط. لأدق نتيجة الأفضل رفع النسخة الأصلية بالموسيقى: الموقع يشيل الموسيقى بنفسه، ويتبع متى يشتغل إيقاعها ومتى يوقف. ولو الدف طلع مو راكب، يمكن وزن الأغنية سداسي: الخيار «وزن الإيقاع ← سداسي» في «التوزيع»."))));
  }

  // ---------------- the song: the result, and the original where parts are cut or the daf rests
  const nSec = res.sections ? res.sections.length : 0;
  const stage = h("div", { class: "card" },
    h("div", { class: "card-head" }, h("h2", {}, t("النتيجة")), h("span", { class: "muted" }, t("الضغط على الشكل ينقل التشغيل، والدبل كلك على أي مقطع يفتح تعديله"))),
    h("div", { class: "canvas-wrap", id: "cv-out" }, h("canvas")),
    h("div", { class: "legend" },
      ...[0, 1, 2, 3].map((l) => h("span", { style: `--c:${LEVEL_HEX[l]}` }, LEVELS[l])),
      h("span", { style: "--c:#c98ef0" }, t("نقاط بنفسجية = تصفيق"))),
    h("div", { class: "card-head sub" }, h("h3", {}, t("المقاطع"), " ", h("span", { class: "muted" }, `(${nSec})`)), h("span", { class: "muted" }, t("الضغط على أي مقطع يغيّر الدف فيه"))),
    h("div", { class: "sections-list", id: "sections-list" }));
  root.append(h("div", { class: "editor" }, h("div", { class: "editor-main" }, stage, lyricsCard(job, "result"), editsCard()), inspector(job)));
  renderSectionsList(job);

  const timeAt = (wrap, e) => { const r = wrap.getBoundingClientRect(); return ((e.clientX - r.left) / r.width) * wrap._dur; };
  $("#cv-out").addEventListener("click", (e) => { const p = state.player; if (p && p.dur) p.seek(timeAt($("#cv-out"), e)); });
  paintEditsSummary();
  $("#cv-out").addEventListener("dblclick", (e) => {
    const at = timeAt($("#cv-out"), e);
    const s = res.sections.find((x) => x.out_t0 !== null && at >= x.out_t0 && at < x.out_t1);
    if (s) editSection(s, e.clientX, e.clientY);
  });
  tbarSong(job.name || t("النتيجة"), t("النسخة بالدف"));
  $("#tb-dur").textContent = fmt(res.duration_out || 0);
  paintVoices();
  paintPending();
  requestAnimationFrame(fitInspector);
}

// the panel beside the song: the mixer, the arrangement and the downloads, one tab each
const INSP_TABS = [["mix", t("المكساج"), "sliders"], ["arr", t("التوزيع"), "wand"], ["dl", t("التحميل"), "download"]];
function inspector(job) {
  const arr = arrangePane(job);
  const panes = { mix: h("div", { id: "pane-mix" }), arr: arr.body, dl: downloadPane(job) };
  fillMixer(panes.mix, job);
  const tabs = h("div", { class: "insp-tabs", role: "tablist" });
  for (const [k, label, ic] of INSP_TABS) {
    tabs.append(h("button", { type: "button", role: "tab", "data-k": k, onclick: () => openInspector(k) },
      svgIcon(ic), h("span", {}, label), k === "arr" ? h("span", { class: "dot hidden", id: "arr-dot" }) : null));
  }
  const body = h("div", { class: "insp-body" });
  for (const [k] of INSP_TABS) { panes[k].dataset.k = k; panes[k].classList.add("insp-pane"); body.append(panes[k]); }
  const aside = h("aside", { class: "card inspector", id: "inspector" }, tabs, body, arr.foot);
  paintInspector(aside);
  return aside;
}
function paintInspector(root = $("#inspector")) {
  if (!root) return;
  const k = state.inspTab;
  $$(".insp-tabs button", root).forEach((b) => { const on = b.dataset.k === k; b.classList.toggle("on", on); b.setAttribute("aria-selected", on ? "true" : "false"); });
  $$(".insp-pane", root).forEach((p) => p.classList.toggle("hidden", p.dataset.k !== k));
  const foot = $(".insp-foot", root); if (foot) foot.classList.toggle("hidden", k !== "arr");
}
// the panel stays beside the song as the page scrolls, and always ends above the player bar
function fitInspector() {
  const el = $("#inspector"), main = $(".editor-main"); if (!el || !main) return;
  if (window.innerWidth <= 1080) { el.style.maxHeight = ""; return; }
  // between the top bar (or where the song's page starts) and the player bar, and never past the song's column
  const m = main.getBoundingClientRect(), top = Math.max(80, m.top);
  const below = document.body.classList.contains("has-tbar") ? 92 : 16;
  el.style.maxHeight = Math.max(360, Math.round(Math.min(window.innerHeight - top - below, m.bottom - top))) + "px";
}
window.addEventListener("scroll", fitInspector, { passive: true });
window.addEventListener("resize", fitInspector);
function openInspector(k, scroll = false) {
  state.inspTab = k; paintInspector();
  const el = $("#inspector"); if (!el) return;
  const body = $(".insp-body", el); if (body) body.scrollTop = 0;
  if (scroll && window.innerWidth <= 1080) el.scrollIntoView({ behavior: "smooth", block: "start" });
}
function paintVoices() {
  const job = state.job, el = $("#meta-voices");
  if (!el || !job || !job.result) return;
  const txt = twoVoices(job) ? t("منشد وفرقة") : job.result.voices ? t("صوت واحد") : "";
  el.textContent = txt; el.classList.toggle("hidden", !txt);
}

// a song made before the lead singer and the group were apart: the site looks for them by itself (in the
// background: the song stays ready and playable), and a song with both gets a slot for each in the mixer
let _vcSeq = 0;
function needsVoiceCheck(job) {
  return !!(job && job.status === "done" && job.result && job.voices_check !== "done"
    && (!job.result.voices || !(job.analysis && job.analysis.voices)));
}
async function autoVoices(job) {
  const seq = ++_vcSeq;
  if (!needsVoiceCheck(job)) return;
  const still = () => seq === _vcSeq && state.job && state.job.id === job.id && !$("#result-view").classList.contains("hidden");
  const busy = (j) => !!j && (j.voices_check === "queued" || j.voices_check === "running");
  let j = job;
  if (!busy(j)) { try { j = await api.post(`/api/jobs/${job.id}/voices`); } catch { return; } }
  if (!still() || !busy(j)) return; // nothing to look for, or it failed a moment ago (it tries again later)
  const paintVEta = (x) => {
    state.vEta = x && x.voices_eta ? "· " + etaLeft(etaSmooth("voices", x.voices_eta)) : "";
    const el = $("#v-eta"); if (el) el.textContent = state.vEta;
  };
  state.etaS = {}; state.vEta = ""; paintVEta(j);
  state.voiceCheck = "running"; fillMixer(null, state.job);
  for (;;) {
    await new Promise((ok) => setTimeout(ok, 2500));
    if (!still()) return;
    let r; try { r = await api.get(`/api/jobs/${job.id}`); } catch { continue; }
    if (!still()) return;
    paintVEta(r);
    if (r.status === "error") { state.voiceCheck = null; fillMixer(null, state.job); return; }
    if (busy(r) || r.status !== "done") continue; // still looking, or a new arrangement is being made
    state.voiceCheck = null;
    if (r.voices_check === "done" && r.result) await voicesFound(r);
    else { fillMixer(null, state.job); paintVoices(); }
    return;
  }
}
async function voicesFound(r) {
  const job = state.job, had = twoVoices(job);
  Object.assign(job, { result: r.result, analysis: r.analysis, version: r.version, voices_check: r.voices_check, voices_two: r.voices_two });
  const two = twoVoices(job);
  foldVoiceGain(job);
  fillMixer(null, job); paintVoices();
  if (!two || had) return;
  const v = job.analysis && job.analysis.voices;
  if (v && v.split !== null && v.split !== undefined) { state.voicesNew = true; const n = $("#voices-note"); if (n) n.classList.remove("hidden"); }
  try { await state.mediaLoading; } catch { }
  if (state.job === job && state.player && !state.player.simple) { try { await state.player.swap(job); } catch (e) { toast(e.message, true); } }
  toast(t("في الأغنية صوتين: المنشد والفرقة، ولكل واحد خانة في المكساج"));
}

function renderSectionsList(job) {
  const list = $("#sections-list"); if (!list) return;
  list.innerHTML = "";
  for (const s of job.result.sections) {
    const ov = state.overrides[s.id];
    const lv = ov && ov.level !== undefined ? ov.level : s.level;
    const claps = ov && ov.claps !== undefined ? ov.claps : s.claps;
    const tm = s.out_t0 !== null && s.out_t0 !== undefined ? `${fmt(s.out_t0)}–${fmt(s.out_t1)}` : t("مقصوص بالكامل");
    let extra = "";
    if (s.trimmed_bars) extra = t` · قُص ${s.trimmed_seconds ? Math.round(s.trimmed_seconds) + t("ث") : s.trimmed_bars + t(" مازورة")}`;
    if (s.user_cut_seconds >= 1) extra += t` · ✂ قصّيت ${Math.round(s.user_cut_seconds)}ث`;
    if (s.user_silent_seconds >= 1) extra += t` · 🔇 بدون دف ${Math.round(s.user_silent_seconds)}ث`;
    const item = h("div", { class: "sec-item" + (ov ? " edited" : ""), style: `--c:${LEVEL_HEX[lv]}` },
      h("span", { class: "sw" }),
      h("span", {}, h("b", {}, tMsg(s.name)), " · ", LEVELS[lv], claps ? " · " + t("تصفيق") : "", extra),
      h("span", { class: "tm" }, tm));
    item.addEventListener("click", (e) => {
      if (s.out_t0 !== null && state.player && state.player.dur) state.player.seek(s.out_t0);
      if (!s.added) editSection(s, e.clientX, e.clientY);
    });
    list.append(item);
  }
}

function editSection(s, x, y) {
  if (s.added) return;
  const pop = $("#popover");
  const ov = Object.assign({}, state.overrides[s.id] || {});
  const cur = { level: ov.level !== undefined ? ov.level : s.level, claps: ov.claps !== undefined ? ov.claps : s.claps, gap: ov.gap || s.mode || "auto" };
  const touched = { level: "level" in ov, claps: "claps" in ov, gap: "gap" in ov };
  pop.innerHTML = "";
  pop.append(
    h("h4", {}, tMsg(s.name)),
    h("div", { class: "muted" }, s.t0 !== null && s.t0 !== undefined ? t`${fmt(s.t0)}–${fmt(s.t1)} من الأغنية الأصلية` : ""),
    h("div", { class: "lbl muted", style: { marginTop: "10px" } }, t`شدة الدف (التلقائي: ${LEVELS[s.auto_level !== undefined ? s.auto_level : s.level]})`),
    segControl([["0", t("بدون")], ["1", t("هادي")], ["2", t("متوسط")], ["3", t("حماسي")]], String(cur.level), (v) => { cur.level = +v; touched.level = true; }),
    h("label", { class: "check" }, h("input", { type: "checkbox", checked: cur.claps, onchange: (e) => { cur.claps = e.target.checked; touched.claps = true; } }), t("تصفيق في هذا المقطع")),
    s.gap ? h("div", {}, h("div", { class: "lbl muted", style: { marginTop: "8px" } }, t`السكتة${s.trimmed_bars ? t` (انقص منها ${Math.round(s.trimmed_seconds || 0)} ث)` : ""}`),
      segControl([["auto", t("تلقائي")], ["fill", t("يكمّلها الدف")], ["trim", t("تنقص")]], cur.gap, (v) => { cur.gap = v; touched.gap = true; })) : "",
    h("div", { class: "row" },
      state.overrides[s.id] ? h("button", { class: "btn small ghost", onclick: () => { delete state.overrides[s.id]; closePop(); afterOverride(); } }, t("رجّع التلقائي")) : "",
      h("button", { class: "btn small ghost", onclick: closePop }, t("إلغاء")),
      h("button", { class: "btn small primary", onclick: () => {
        const o = {};
        if (touched.level) o.level = cur.level;
        if (touched.claps) o.claps = cur.claps;
        if (touched.gap && s.gap && cur.gap !== "auto") o.gap = cur.gap;
        if (Object.keys(o).length) state.overrides[s.id] = o; else delete state.overrides[s.id];
        closePop(); afterOverride();
      } }, t("حفظ"))));
  pop.classList.remove("hidden");
  const r = pop.getBoundingClientRect();
  pop.style.left = Math.max(10, Math.min(window.innerWidth - r.width - 10, x - r.width / 2)) + "px";
  pop.style.top = Math.max(80, Math.min(window.innerHeight - r.height - 10, y + 12)) + "px";
}
function closePop() { $("#popover").classList.add("hidden"); $$(".markable").forEach((w) => { w._sel = null; }); }
document.addEventListener("keydown", (e) => {
  if (edKey(e)) return;
  if (e.key === "Escape") closePop();
  if (e.code === "Space" && $("#tab-studio").classList.contains("active") && !e.target.matches("input, select, textarea, button")) {
    const p = markViewOn() ? state.voice : !$("#result-view").classList.contains("hidden") ? state.player : null;
    if (p) { e.preventDefault(); if (p.dur) p.playing ? p.pause() : p.play(); }
  }
});
document.addEventListener("mousedown", (e) => { const pop = $("#popover"); if (!pop.classList.contains("hidden") && !pop.contains(e.target) && !e.target.closest(".sec-item") && !e.target.closest("#cv-out")) closePop(); });
function afterOverride() {
  renderSectionsList(state.job);
  if (state.job && state.outPeaks) drawOutLane(state.job, state.outPeaks);
  paintPending();
}
// changes waiting for «طبّق التوزيع»: a line above the button, and a dot on its tab
function paintPending() {
  const job = state.job;
  const n = Object.keys(state.overrides || {}).length;
  const applied = (job && job.result && job.result.settings && job.result.settings.marks) || [];
  const appliedWords = (job && job.result && job.result.settings && job.result.settings.words) || [];
  const appliedMutes = (job && job.result && job.result.settings && job.result.settings.mutes) || [];
  const any = n > 0 || JSON.stringify(applied) !== JSON.stringify(state.marks || []) || JSON.stringify(appliedWords) !== JSON.stringify(state.words || [])
    || JSON.stringify(appliedMutes) !== JSON.stringify(state.mutes || [])
    || (!!state.cur && !!state.curBase && JSON.stringify(state.cur) !== state.curBase);
  const p = $("#pending");
  if (p) { p.textContent = n ? t`${n} تعديل على المقاطع ينتظر «طبّق التوزيع»` : t("فيه تغييرات تنتظر «طبّق التوزيع»"); p.classList.toggle("hidden", !any); }
  const dot = $("#arr-dot"); if (dot) dot.classList.toggle("hidden", !any);
}

// the volumes: the voice (or the lead singer and the group, when the song has both), the daf and the claps.
// Volume only: no sound is changed.
function fillMixer(box, job) {
  box = box || $("#pane-mix"); if (!box || !job) return;
  box.innerHTML = "";
  const two = twoVoices(job);
  box.append(h("p", { class: "pane-intro" }, t("التغيير يُسمع فوراً، ويطلع كذا في التحميل. دبل كلك على المؤشر يرجّعه للصفر.")));
  if (state.voiceCheck === "running") {
    box.append(h("div", { class: "v-check", role: "status" }, h("span", { class: "spin" }),
      h("span", {}, t("يفحص الموقع إذا في الأغنية منشد وفرقة…"), " ", h("span", { id: "v-eta", class: "v-eta" }, state.vEta || ""))));
  }
  const rows = two ? [["lead", t("المنشد"), "mic"], ["back", t("الفرقة"), "group"], ["daf", t("الدف"), "daf"], ["claps", t("التصفيق"), "clap"]]
    : [["vocals", t("الصوت"), "mic"], ["daf", t("الدف"), "daf"], ["claps", t("التصفيق"), "clap"]];
  const shown = (v) => `${v > 0 ? "+" : ""}${v} dB`;
  for (const [n, label, ic] of rows) {
    const val = h("span", { class: "val" }, shown(state.gains[n] || 0));
    const input = h("input", { type: "range", min: -24, max: 6, step: 0.5, value: state.gains[n] || 0, "aria-label": label });
    const off = h("button", { type: "button", class: "mute" });
    const row = h("div", { class: "fader" }, h("span", { class: "f-ic" }, svgIcon(ic)), h("span", { class: "nm" }, label), val, off, input);
    const paint = () => {
      const m = !!state.muted[n];
      off.textContent = m ? t("إرجاع") : t("إزالة");
      off.setAttribute("aria-pressed", m ? "true" : "false");
      off.classList.toggle("on", m); row.classList.toggle("off", m); input.disabled = m;
    };
    input.addEventListener("input", () => { state.gains[n] = +input.value; val.textContent = shown(+input.value); state.player && state.player.applyGains(); });
    input.addEventListener("dblclick", () => { input.value = 0; input.dispatchEvent(new Event("input")); });
    off.addEventListener("click", () => { state.muted[n] = !state.muted[n]; paint(); state.player && state.player.applyGains(); });
    paint();
    box.append(row);
  }
  box.append(h("div", { class: "muted mini" + (state.player && state.player.simple ? "" : " hidden"), id: "mixer-note" },
    t("الأغنية طويلة: المعاينة للنسخة الجاهزة، والمكساج يُطبّق عند التحميل.")));
}

// try another daf on the finished song (its sound and/or its rhythm) and compare it with the current
// one while the song plays; the current version stays until the trial is chosen
function trialBox(job, cur, famSel, kitSel) {
  const kit = h("select", { "aria-label": t("صوت الدف") }); kitOptions(kit, "auto", t("نفس صوت الدف الحالي"));
  const fam = h("select", { "aria-label": t("الإيقاع") }); familyOptions(fam, "auto");
  fam.options[0].textContent = t("نفس الإيقاع الحالي");
  const kitName = (id) => { const k = state.lib && state.lib.kits.find((x) => x.id === id); return k ? tName(k.name) : "—"; };
  const famName = (id, name) => tName(name || id || "—");
  const msg = h("div", { class: "muted mini", id: "trial-msg" }, "");
  const go = h("button", { type: "button", class: "btn primary small" }, svgIcon("play"), h("span", {}, t("جهّز التجربة")));
  const dice = h("button", { type: "button", class: "btn small", title: t("الموقع يقترح دف ثاني يناسب الأغنية (إيقاع وصوت)، وكل ضغطة تعطي الاقتراح اللي بعده") }, t("💡 اقترح لي"));
  const why = h("div", { class: "muted mini trial-why hidden" });
  const ab = h("div", { class: "trial-ab hidden" });
  const unsupported = state.player && state.player.simple;
  if (state.player && state.player.trial) state.player.dropTrial(); // a box made again: no trial without its switch
  // a daf the site suggests for this song: the next best rhythm (with its own real daf), and why
  const tried = (state.triedDaf && state.triedDaf.job === job.id) ? state.triedDaf.list : [];
  state.triedDaf = { job: job.id, list: tried };
  dice.addEventListener("click", async () => {
    dice.disabled = true;
    try {
      let r = await api.post(`/api/jobs/${job.id}/suggest`, { tried });
      if (!r.suggestion && tried.length) { tried.length = 0; r = await api.post(`/api/jobs/${job.id}/suggest`, { tried }); }
      const sg = r.suggestion;
      if (!sg) { why.textContent = t("ما فيه إيقاع ثاني يناسب هذي الأغنية."); why.classList.remove("hidden"); return; }
      tried.push(sg.family);
      fam.value = sg.family; if (fam.selectedIndex < 0) fam.value = "auto";
      kit.value = sg.kit || "auto"; if (kit.selectedIndex < 0) kit.value = "auto";
      const CH = { calm: t("هادي"), medium: t("متوسط"), energetic: t("حماسي") };
      const WHY = { groove: t("نقشته تمشي مع إيقاع موسيقى الأغنية الأصلية"), tempo: t("سرعته قريبة من سرعة الأغنية"),
        steady: t("يبدأ كل مازورة بضربة دُم واضحة، فيبان موزون"), simpler: t("ضربه أبسط وأثبت من الحالي"), richer: t("ضربه أغنى من الحالي") };
      const lines = sg.why.map((c) => (c.startsWith("character:") ? t`طابعه ${CH[c.split(":")[1]] || ""} مثل الأغنية` : WHY[c])).filter(Boolean);
      why.innerHTML = "";
      why.append(h("b", {}, t`اقتراح ${sg.rank} من ${sg.total}: ${tName(sg.family_name)}`), h("ul", {}, ...lines.map((l) => h("li", {}, l))));
      why.classList.remove("hidden");
      go.click(); // prepared at once, to compare
    } catch (e) { msg.textContent = e.message; }
    finally { dice.disabled = false; }
  });
  const paintAB = (info) => {
    ab.innerHTML = "";
    if (!info) { ab.classList.add("hidden"); return; }
    const p = state.player;
    const seg = segControl([["cur", t("الحالي")], ["try", t("التجربة")]], p.ab, (v) => { p.setAB(v); });
    ab.append(
      h("div", { class: "trial-names" },
        h("div", {}, h("span", { class: "muted" }, t("الحالي: ")), kitName(job.result.kit), " · ", famName(job.result.family, job.result.family_name)),
        h("div", {}, h("span", { class: "muted" }, t("التجربة: ")), h("b", {}, kitName(info.kit), " · ", famName(info.family, info.family_name)))),
      seg,
      h("div", { class: "muted mini" }, t("بدّل بينهم والأغنية شغّالة: يتبدّل الدف على نفس اللحظة.")),
      h("div", { class: "row" },
        h("button", { type: "button", class: "btn small primary", onclick: () => {
          cur.kit = info.kit; cur.family = info.family; kitSel.value = info.kit; famSel.value = info.family;
          if (kitSel.selectedIndex < 0) kitSel.value = "auto";
          $("#re-apply").click();
        } }, t("اعتمد التجربة")),
        h("button", { type: "button", class: "btn small ghost", onclick: () => { p.dropTrial(); paintAB(null); msg.textContent = ""; } }, t("خلّ الحالي"))));
    ab.classList.remove("hidden");
  };
  go.addEventListener("click", async () => {
    if (kit.value === "auto" && fam.value === "auto") { msg.textContent = t("اختار صوت دف أو إيقاع غير الحالي."); return; }
    if (kit.value === job.result.kit && (fam.value === "auto" || fam.value === job.result.family)) { msg.textContent = t("هذا نفس الدف الحالي."); return; }
    go.disabled = true; msg.textContent = t("يجهّز الدف الثاني… (ثواني)");
    try {
      const info = await api.post(`/api/jobs/${job.id}/trial`, { kit: kit.value === "auto" ? "" : kit.value, family: fam.value === "auto" ? "" : fam.value });
      if (state.job !== job) return;
      await state.player.loadTrial(job);
      msg.textContent = "";
      paintAB(info);
      if (!state.player.playing) state.player.play();
    } catch (e) { msg.textContent = e.message; }
    finally { go.disabled = false; }
  });
  return h("div", { class: "trial-box" },
    h("div", { class: "trial-head" }, h("b", {}, t("جرّب دف ثاني")), h("span", { class: "muted mini" }, t("يجهز جنب الحالي، وتقارن بينهم قبل ما تعتمد"))),
    unsupported ? h("div", { class: "muted mini" }, t("الأغنية طويلة: التجربة تشتغل في الأغاني اللي أقصر من ١٠ دقايق. يمديك تغيّر الدف من «الدف» تحت."))
      : h("div", { class: "trial-pick" },
        h("label", { class: "lbl muted" }, t("صوت الدف")), h("div", { class: "trial-kit" }, kit, dice),
        h("label", { class: "lbl muted" }, t("الإيقاع")), fam,
        why, h("div", { class: "row" }, go), msg, ab));
}
function arrangePane(job) {
  const st = Object.assign({}, job.result.settings || job.settings || {});
  const cur = Object.assign({ mood: "auto", meter: "auto", style: "auto", claps: "auto", silence: "auto", family: "auto", kit: "auto", clap_sound: "auto", intro: "auto", intro_bars: 2, mawwal: "silent", follow: "auto", edges: "trim" }, st, { beat_shift: st.beat_shift || 0 });
  delete cur.overrides; delete cur.marks;
  // made before the daf had soul: it played the same bar all song long; the next apply adds the soul
  const beforeSoul = (job.result.engine || 0) < 6;
  cur.variation = st.variation === "steady" && !beforeSoul ? "steady" : "soul";
  state.cur = cur;
  const fam = h("select", { onchange: (e) => (cur.family = e.target.value) }); familyOptions(fam, cur.family);
  const kit = h("select", { onchange: (e) => (cur.kit = e.target.value) }); kitOptions(kit, cur.kit); cur.kit = kit.value;
  const kitNow = () => (cur.kit !== "auto" ? cur.kit : job.result.kit);
  const an = job.analysis || {};
  const barSec = an.bpm ? (60 * (an.meter || 4)) / an.bpm : null;
  const firstSung = (job.result.sections || []).find((x) => !["intro", "gap", "outro"].includes(x.kind));
  const opensFree = !!firstSung && (firstSung.kind === "free" || firstSung.kind === "quiet");
  const sv = h("b", {}, String(cur.beat_shift));
  const shift = h("div", { class: "setting" }, h("label", { class: "lbl muted" }, t("لو الدف طالع متقدّم أو متأخر عن الإيقاع: تحريك بداية المازورة")),
    h("div", { class: "shift" },
      h("button", { type: "button", class: "btn small", onclick: () => { cur.beat_shift = Math.max(-3, cur.beat_shift - 1); sv.textContent = cur.beat_shift; } }, t("− ضربة")),
      sv,
      h("button", { type: "button", class: "btn small", onclick: () => { cur.beat_shift = Math.min(3, cur.beat_shift + 1); sv.textContent = cur.beat_shift; } }, t("+ ضربة"))));
  const fold = (title, open, ...items) => h("details", { class: "fold", open: open || null },
    h("summary", {}, h("span", {}, title), svgIcon("chev")), h("div", { class: "fold-body" }, ...items));
  const body = h("div", { id: "pane-arr" },
    trialBox(job, cur, fam, kit),
    h("p", { class: "pane-intro" }, t("أي تغيير يبان على طول في شريط الأغنية الأصلية (وين ينقص ووين يشتغل الدف)، وينسمع بعد «طبّق التوزيع».")),
    h("div", { class: "dl-note" + (state.voicesNew ? "" : " hidden"), id: "voices-note", style: "margin:0 0 12px" },
      t("الدف الحالي ما تغيّر. «طبّق التوزيع» يخلي الدف يخف وقت المنشد لحاله ويقوى مع الفرقة.")),
    fold(t("الأغنية"), true,
      choice("mood", cur, "muted"),
      setting(t("المقدمة"), introControl(cur, barSec, opensFree), "muted"),
      an.orig_perc ? choice("follow", cur, "muted") : null,
      (an.edge_lead || 0) + (an.edge_tail || 0) > 1 ? choice("edges", cur, "muted") : null),
    fold(t("الدف"), false,
      choice("style", cur, "muted"),
      choice("variation", cur, "muted"),
      beforeSoul ? h("div", { class: "muted mini soul-note" }, t("هذي النسخة انعملت قبل «فيه روح» (الدف فيها نفس المازورة). الضغط على «طبّق التوزيع» تحت يعطيها روح.")) : null,
      setting(t`وزن الإيقاع (الحالي: ${an.compound ? t("سداسي") : t("رباعي")})`,
        hinted(SETTINGS_UI.meter.options.map((o) => [o[0], o[1], o[0] === (st.meter || "auto") ? o[2]
          : o[2] + t(". التغيير يعيد حساب الإيقاع من جديد (ياخذ دقيقة تقريباً)")]), cur.meter, (v) => (cur.meter = v)), "muted"),
      setting(t`الإيقاع (الحالي: ${tName(job.result.family_name || job.result.family)})`, fam, "muted"),
      setting(t("صوت الدف"), kit, "muted"),
      shift),
    fold(t("التصفيق"), false,
      choice("claps", cur, "muted"),
      setting(t`صوت التصفيق${job.result.clap_name ? t` (الحالي: ${tName(job.result.clap_name)})` : ""}`, clapPicker(cur, kitNow), "muted")),
    fold(t("السكتات"), false, choice("silence", cur, "muted")));
  const pend = h("div", { class: "pending hidden", id: "pending" });
  const bar = h("div", { class: "bar hidden", id: "re-bar" }, h("div"));
  const btn = h("button", { type: "button", class: "btn primary big", id: "re-apply" }, svgIcon("wand"), h("span", {}, t("طبّق التوزيع")));
  btn.addEventListener("click", async () => {
    btn.disabled = true;
    if ((cur.meter || "auto") !== (st.meter || "auto")) {
      // a new meter needs the beat found again: the analysis runs again, then the daf is made
      try {
        const settings = Object.assign({}, cur); delete settings.beat_shift;
        await api.post(`/api/jobs/${job.id}/reanalyze`, { settings });
        state.player && state.player.stop();
        showProgress(Object.assign({}, job, { status: "queued", step: "analyze", progress: 0.55, url: null }));
        watchJob(job.id);
      } catch (e) { btn.disabled = false; toast(e.message, true); }
      return;
    }
    bar.classList.remove("hidden");
    try {
      const settings = Object.assign({}, cur, { overrides: state.overrides, marks: state.marks, words: state.words, mutes: state.mutes });
      await api.post(`/api/jobs/${job.id}/render`, { settings, gains: state.gains });
      state.onRerenderTick = (j) => { $("div", bar).style.width = Math.round(((j.progress - 0.75) / 0.25) * 100) + "%"; };
      watchJob(job.id, async (j, err) => {
        btn.disabled = false; bar.classList.add("hidden"); state.onRerenderTick = null;
        if (err) return;
        const keepPlaying = state.player && state.player.playing;
        state.player && state.player.pause();
        state.job = j;
        state.overrides = Object.assign({}, (j.result.settings && j.result.settings.overrides) || {});
        state.marks = ((j.result.settings && j.result.settings.marks) || []).map((m) => Object.assign({}, m));
        state.words = ((j.result.settings && j.result.settings.words) || []).map((w) => Object.assign({}, w));
        state.mutes = ((j.result.settings && j.result.settings.mutes) || []).map((m) => Object.assign({}, m));
        state.plan = null; state.planError = null; state.voicesNew = false;
        foldVoiceGain(j);
        const keep = state.player ? state.player.time() : 0;
        buildResult(j);
        state.mediaLoading = loadResultMedia(j, false);
        await state.mediaLoading;
        if (state.player && state.player.dur) { state.player.seek(Math.min(keep, state.player.duration() - 1)); if (keepPlaying) state.player.play(); }
        toast("تم تطبيق التوزيع الجديد ✓");
      });
    } catch (e) { btn.disabled = false; bar.classList.add("hidden"); toast(e.message, true); }
  });
  // a changed setting shows at once on the original-song lane (what will be cut, where the daf plays)
  body.addEventListener("click", (e) => { if (e.target.closest("button")) schedulePlan(); });
  body.addEventListener("change", () => schedulePlan());
  state.curBase = JSON.stringify(cur);
  return { body, foot: h("div", { class: "insp-foot" }, pend, bar, btn) };
}

function safeName(s) { return (s || t("اغنية")).replace(/[\\/:*?"<>|]+/g, " ").trim().slice(0, 80); }
async function downloadMix(job, gains, fmtName, suffix, btn) {
  const lab = $(".dl-txt", btn) || btn, old = lab.textContent;
  btn.disabled = true; lab.textContent = t("يجهّز الملف…");
  try {
    const r = await api.post(`/api/jobs/${job.id}/mix`, { gains, format: fmtName });
    const a = h("a", { href: `/api/jobs/${job.id}/file/${r.file}?download=${encodeURIComponent(safeName(job.name) + " - " + suffix + "." + fmtName)}` });
    document.body.append(a); a.click(); a.remove();
  } catch (e) { toast(e.message, true); }
  btn.disabled = false; lab.textContent = old;
}
function downloadPane(job) {
  const dl = h("div", { class: "dl" });
  const cur = () => { const g = {}; for (const n of ["vocals", "lead", "back", "daf", "claps"]) g[n] = state.muted[n] ? -100 : (state.gains[n] || 0); return g; };
  const mk = (ic, label, sub, fn, main = false) => {
    const b = h("button", { type: "button", class: "dl-row" + (main ? " main" : "") },
      h("span", { class: "dl-ic" }, svgIcon(ic)), h("span", { class: "dl-txt" }, label), h("small", {}, sub));
    b.addEventListener("click", () => fn(b)); return b;
  };
  dl.append(
    mk("download", t("النسخة النهائية بالدف"), "MP3 320", (b) => downloadMix(job, cur(), "mp3", t("بالدف"), b), true),
    mk("music", t("النسخة النهائية بجودة عالية"), "WAV", (b) => downloadMix(job, cur(), "wav", t("بالدف"), b)),
    mk("mic", t("الصوت فقط — بدون موسيقى وبدون دف"), "MP3", (b) => downloadMix(job, Object.assign(cur(), { vocals: 0, daf: -100, claps: -100 }), "mp3", t("بدون موسيقى"), b)),
    mk("daf", t("الدف والتصفيق فقط"), "MP3", (b) => downloadMix(job, Object.assign(cur(), { vocals: -100 }), "mp3", t("دف فقط"), b)));
  if (job.has_video) {
    dl.append(mk("film", t("فيديو بالصوت الجديد"), "MP4", async (b) => {
      const lab = $(".dl-txt", b), old = lab.textContent;
      b.disabled = true; lab.textContent = t("يجهّز الفيديو…");
      try {
        await api.post(`/api/jobs/${job.id}/video`);
        watchJob(job.id, (j, err) => {
          b.disabled = false; lab.textContent = old;
          if (err) return;
          const a = h("a", { href: `/api/jobs/${job.id}/file/render/video.mp4?download=${encodeURIComponent(safeName(job.name) + t(" - بالدف.mp4"))}` });
          document.body.append(a); a.click(); a.remove();
        });
      } catch (e) { b.disabled = false; lab.textContent = old; toast(e.message, true); }
    }));
  }
  return h("div", { id: "pane-dl" },
    h("p", { class: "pane-intro" }, t("التحميل بقيم المكساج الحالية: أي صوت انشال من المكساج ما يكون في الملف. والعلو مضبوط على ‎-14 LUFS.")),
    dl,
    h("div", { class: "dl-note" }, t("للاستخدام الشخصي فقط، ونشر أي أغنية صادرة من الموقع ممنوع. "),
      h("a", { href: "#notice", onclick: (e) => { e.preventDefault(); showNotice(); } }, t("التنبيه"))));
}

/* ====================================================================== history */
let _histSeq = 0;
async function renderHistory() {
  const seq = ++_histSeq;
  const box = $("#history-list");
  let jobs = [];
  try { jobs = await api.get("/api/jobs"); } catch (e) { if (seq === _histSeq) { box.innerHTML = ""; box.append(h("div", { class: "empty" }, e.message)); } return; }
  if (seq !== _histSeq) return;
  box.innerHTML = "";
  if (!jobs.length) {
    box.append(h("div", { class: "empty" }, h("span", { class: "ic" }, svgIcon("music")),
      h("div", {}, t("ما فيه أعمال للحين. أول أغنية تنرفع من الاستوديو.")),
      h("button", { type: "button", class: "btn primary", onclick: newSong }, svgIcon("plus"), h("span", {}, t("أغنية جديدة")))));
    return;
  }
  const stName = { done: t("جاهز"), error: t("خطأ"), running: t("قيد المعالجة"), queued: t("في الانتظار"), marking: t("بانتظار تحديدك") };
  for (const j of jobs) {
    const d = new Date(j.created * 1000);
    const del = h("button", { type: "button", class: "icon-btn danger", title: t("حذف"), "aria-label": t("حذف") }, svgIcon("trash"));
    del.addEventListener("click", async (e) => {
      e.stopPropagation();
      if (!confirm(t("حذف هذا العمل وملفاته من الجهاز؟"))) return;
      try { await api.del(`/api/jobs/${j.id}`); renderHistory(); } catch (err) { toast(err.message, true); }
    });
    const row = h("div", { class: "h-item", role: "button", tabindex: "0" },
      h("span", { class: "h-ic" }, svgIcon("music")),
      h("div", { class: "h-main" }, h("b", {}, j.name === "من الرابط" ? t("من الرابط") : j.name || j.id),
        h("span", { class: "muted" }, `${d.toLocaleDateString(LOCALE)} ${d.toLocaleTimeString(LOCALE, { hour: "2-digit", minute: "2-digit" })}${j.duration ? " · " + fmt(j.duration) : ""}${j.elapsed ? t(" · استغرق ") + Math.round(j.elapsed) + t(" ث") : ""}`)),
      h("span", { class: "badge " + j.status }, stName[j.status] || j.status),
      del,
      h("span", { class: "h-go" }, svgIcon("next")));
    row.addEventListener("click", () => openJob(j.id));
    row.addEventListener("keydown", (e) => { if (e.target === row && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); openJob(j.id); } });
    box.append(row);
  }
}
$("#hist-new").addEventListener("click", newSong);
async function openJob(id) {
  showTab("studio");
  setHash("job/" + id);
  try {
    const job = await api.get(`/api/jobs/${id}`);
    if (job.status === "done") openResult(job);
    else if (job.status === "marking") openMarking(job);
    else { showProgress(job); if (job.status === "error") showError(job.message); else watchJob(id); }
  } catch (e) { toast(e.message, true); showView("upload-view"); }
}

/* ====================================================================== library */
const lp = { ctx: null, master: null, timer: null, btn: null, kitCache: {}, loop: null, bus: null, cur: null };
function lctx() {
  if (!lp.ctx) { lp.ctx = new (window.AudioContext || window.webkitAudioContext)(); lp.master = lp.ctx.createGain(); lp.master.gain.value = 0.9; lp.master.connect(lp.ctx.destination); }
  if (lp.ctx.state === "suspended") lp.ctx.resume();
  return lp.ctx;
}
// one play (a rhythm, the original loop, a run of claps) has its own volume, so a stop silences it at once,
// even the strokes already lined up for the rest of the bar. Only the volume changes: the daf itself is untouched.
function lpSession() {
  const g = lp.ctx.createGain(); g.connect(lp.master);
  return (lp.bus = { g, srcs: new Set() });
}
function lpCut() {
  const bus = lp.bus; lp.bus = null;
  if (!bus) return;
  const now = lp.ctx.currentTime;
  bus.g.gain.cancelScheduledValues(now);
  bus.g.gain.setValueAtTime(bus.g.gain.value, now);
  bus.g.gain.linearRampToValueAtTime(0, now + 0.015);
  for (const src of bus.srcs) { try { src.stop(now + 0.02); } catch { } }
  setTimeout(() => { try { bus.g.disconnect(); } catch { } }, 150);
}
function inSession(bus, fn) { lp.cur = bus; try { fn(); } finally { lp.cur = null; } }
async function kitBuffers(kitId, clapId) {
  clapId = clapId || clapFor(kitId);
  const key = kitId + "|" + (clapId || "");
  if (lp.kitCache[key]) return lp.kitCache[key];
  const kits = state.lib.kits;
  const meta = kits.find((k) => k.id === kitId) || kits.find((k) => k.id === state.lib.default_kit) || kits[0];
  const lenders = [kits.find((k) => k.id === state.lib.default_kit), ...kits].filter(Boolean);
  const cset = (state.lib.claps || []).find((c) => c.id === clapId);
  const load = (list) => Promise.all(list.map(async (s) => ({ buf: await fetchDecode(lctx(), "/library/" + s.file), gain: s.gain || 0 })));
  const out = {};
  for (const cls of ["dum", "tak", "clap"]) {
    let list = cls === "clap" && cset ? cset.samples : (meta.samples && meta.samples[cls]) || [];
    for (const l of lenders) { if (list.length) break; list = (l.samples && l.samples[cls]) || []; }
    out[cls] = await load(list);
  }
  lp.kitCache[key] = out;
  return out;
}
function playBuf(s, when, amp, pan = 0) {
  const src = lp.ctx.createBufferSource(); src.buffer = s.buf;
  const g = lp.ctx.createGain(); g.gain.value = amp;
  let node = src.connect(g);
  if (pan && lp.ctx.createStereoPanner) { const p = lp.ctx.createStereoPanner(); p.pan.value = pan; node = node.connect(p); }
  const bus = lp.cur;
  node.connect(bus ? bus.g : lp.master); src.start(when);
  if (bus) { bus.srcs.add(src); src.onended = () => bus.srcs.delete(src); }
}
function clapHit(kit, when, vel, i) {
  // like the song: one take, and other hands a moment later (never the same take twice)
  const list = kit.clap; if (!list || !list.length) return;
  const k = i === undefined ? Math.floor(Math.random() * list.length) : i % list.length;
  const s = list[k], amp = Math.pow(vel, 1.3) * Math.pow(10, (s.gain * 0.5) / 20);
  playBuf(s, when, amp * 0.85, -0.25);
  if (list.length > 1) playBuf(list[(k + 1) % list.length], when + 0.011, amp * 0.55, 0.3);
}
function hitSample(kit, cls, when, vel) {
  if (cls === "clap") return clapHit(kit, when, vel);
  const list = kit[cls]; if (!list || !list.length) return;
  const s = list[Math.floor(Math.random() * list.length)];
  playBuf(s, when, Math.pow(vel, 1.3) * Math.pow(10, (s.gain * 0.5) / 20));
}
function stopPattern() {
  if (lp.timer) { clearInterval(lp.timer); clearTimeout(lp.timer); } lp.timer = null;
  lpCut(); lp.loop = null;
  if (lp.btn) lp.btn.classList.remove("on"), (lp.btn.innerHTML = lp.btn._icon || ICON_PLAY);
  lp.btn = null;
}
function realKit(fam) { return fam && fam.kit && state.lib.kits.some((k) => k.id === fam.kit) ? fam.kit : state.lib.default_kit; }
function libKitFor(fam) { const v = $("#lib-kit").value; return v === "auto" ? realKit(fam) : v; }
function libClap(kitId) { return clapFor(kitId, $("#lib-clap").value); }
function tempoMul() { return +$("#lib-tempo").value; }
async function playPattern(btn, pattern, bpm, kitId) {
  if (lp.btn === btn) { stopPattern(); return; }
  stopPattern();
  lp.btn = btn; btn._icon = btn.innerHTML; btn.classList.add("on"); btn.innerHTML = ICON_PAUSE;
  const ctx = lctx();
  const kit = await kitBuffers(kitId, libClap(kitId));
  if (lp.btn !== btn) return;
  const bus = lpSession();
  let next = ctx.currentTime + 0.08;
  const sched = () => {
    if (lp.bus !== bus) return;
    const bar = 240 / (bpm * tempoMul());
    const step = bar / pattern.steps;
    inSession(bus, () => {
      while (next < ctx.currentTime + 0.25) {
        for (const [s, cls, v, off] of pattern.hits) hitSample(kit, cls, next + (s + (off || 0) * 0.8) * step, v);
        next += bar;
      }
    });
  };
  sched(); lp.timer = setInterval(sched, 60);
}
async function playLoop(btn, file, bpm) {
  if (lp.btn === btn) { stopPattern(); return; }
  stopPattern();
  lp.btn = btn; btn._icon = btn.innerHTML; btn.classList.add("on"); btn.innerHTML = ICON_PAUSE;
  const ctx = lctx();
  try {
    const buf = await fetchDecode(ctx, "/library/" + file);
    if (lp.btn !== btn) return;
    // the original recording always plays as it is: changing its speed would also change the daf's pitch
    const bus = lpSession();
    const src = ctx.createBufferSource(); src.buffer = buf; src.loop = true;
    src.connect(bus.g); src.start(); bus.srcs.add(src); lp.loop = src;
  } catch (e) { toast(e.message, true); stopPattern(); }
}
function patternGrid(p) {
  const grid = h("div", { class: "grid16" });
  const spb = p.steps / 4;
  for (const [cls, lab] of [["clap", t("تصفيق")], ["tak", t("تك")], ["dum", t("دم")]]) {
    const row = h("div", { class: "row" });
    for (let s = 0; s < p.steps; s++) {
      const hit = p.hits.find((x) => x[0] === s && x[1] === cls);
      const cell = h("span", { class: "cell" + (s % spb === 0 ? " beat" : "") + (hit ? " " + cls : "") });
      if (hit) cell.style.setProperty("--a", (0.25 + 0.75 * hit[2]).toFixed(2));
      row.append(cell);
    }
    grid.append(h("div", { class: "rowwrap" }, row, h("span", { class: "lab" }, lab)));
  }
  return grid;
}
const ICON_LOOP = '<svg viewBox="0 0 24 24"><path d="M4 12a6 6 0 0 1 10-4.5L16 9V4m4 8a6 6 0 0 1-10 4.5L8 15v5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>';

function famCard(f, builtin = false) {
  const bpm = f.bpm || 100;
  const card = h("div", { class: "card fam" });
  const strokes = f.strokes ? f.strokes.dum + f.strokes.tak + f.strokes.clap : 0;
  card.append(h("div", { class: "fam-top" },
    h("div", {}, h("h3", {}, tName(f.name)), builtin ? h("div", { class: "desc" }, tName(f.desc)) : h("div", { class: "desc" }, t`دف حقيقي · ${Math.round(f.bpm)} نبضة بالدقيقة${f.has_claps ? t(" · مع تصفيق") : ""}`)),
    h("div", { style: { display: "flex", gap: "6px" } },
      ...["dum", "tak", "clap"].map((cls) => h("button", { class: "playbtn", title: { dum: t("دم"), tak: t("تك"), clap: t("تصفيق") }[cls], onclick: async () => { lctx(); const kid = libKitFor(f); const kit = await kitBuffers(kid, libClap(kid)); hitSample(kit, cls, lp.ctx.currentTime + 0.01, 1); } }, cls === "clap" ? svgIcon("clap") : { dum: t("د"), tak: t("ت") }[cls])))));
  const chips = h("div", { class: "chips" });
  if (!builtin) chips.append(chip("", `${Math.round(bpm)} BPM`), chip("", FEEL_NAMES[f.feel] || ""), chip(t("طابع"), CHAR_NAMES[f.character] || ""), chip("", f.has_claps ? t("فيه تصفيق") : t("بدون تصفيق")), chip(t("ضربات"), strokes.toLocaleString("en")));
  else chips.append(chip("", FEEL_NAMES[f.feel] || ""), chip("", t("يُعزف بدف حقيقي")));
  card.append(chips);
  for (const lv of ["1", "2", "3"]) {
    const list = (f.patterns[lv] || []).slice(0, builtin ? 1 : 2);
    list.forEach((p, i) => {
      const playPat = h("button", { class: "playbtn", title: t("شغّل الإيقاع بالطقم"), html: ICON_PLAY });
      playPat.addEventListener("click", () => playPattern(playPat, p, bpm, libKitFor(f)));
      const head = h("div", { class: "pat-head" },
        h("span", { class: "lv", style: `--c:${LEVEL_HEX[+lv]}` }, LEVELS[+lv]),
        h("span", { class: "muted mini" }, lv === "2" && !builtin ? t`النمط الأساسي · يتكرر ${p.count} مرة` : p.derived ? t("نسخة من النمط الأساسي") : p.count ? t`من الأغنية · يتكرر ${p.count} مرة` : ""),
        h("span", { class: "sp" }), playPat);
      // a version built from the main pattern has no recording of its own: its loop file is the main
      // pattern's, which would not match this grid, so only patterns heard in the song get the button
      if (p.loop && !p.derived) {
        const playOrig = h("button", { class: "playbtn", title: t("اسمع الدف الأصلي من الأغنية"), html: ICON_LOOP });
        playOrig.addEventListener("click", () => playLoop(playOrig, p.loop, bpm));
        head.append(playOrig);
      }
      card.append(h("div", { class: "pat" }, head, patternGrid(p)));
    });
  }
  return card;
}
function clapCard(c) {
  const once = h("button", { class: "playbtn", title: t("تصفيقة وحدة") }, svgIcon("clap"));
  once.addEventListener("click", async () => { lctx(); const kit = await kitBuffers(state.lib.default_kit, c.id); clapHit(kit, lp.ctx.currentTime + 0.01, 1); });
  const row = h("button", { class: "playbtn", title: t("اسمع تصفيق متواصل"), html: ICON_PLAY });
  row.addEventListener("click", () => previewClaps(row, state.lib.default_kit, c.id));
  const isDef = c.id === state.lib.default_clap;
  return h("div", { class: "card fam clap-card" },
    h("div", { class: "fam-top" },
      h("div", {}, h("h3", {}, tName(c.name)), h("div", { class: "desc" }, tName(c.desc || ""))),
      h("div", { style: { display: "flex", gap: "6px" } }, once, row)),
    h("div", { class: "chips" }, chip("", t`${c.samples.length} تصفيقات مسجّلة`), isDef ? chip("", t("الأساسي")) : null));
}
function renderLibrary() {
  if (!state.lib) return;
  if (!$("#lib-kit").options.length) kitOptions($("#lib-kit"), "auto", t("دف كل إيقاع (حقيقي)"));
  if (!$("#lib-clap").options.length) clapOptions($("#lib-clap"), "auto", t("تصفيق كل طقم"));
  const cg = $("#clap-grid"); cg.innerHTML = "";
  for (const c of state.lib.claps || []) cg.append(clapCard(c));
  const fg = $("#fam-grid"); fg.innerHTML = "";
  for (const f of state.lib.families) fg.append(famCard(f));
  const bg = $("#builtin-grid"); bg.innerHTML = "";
  for (const f of state.lib.builtin) bg.append(famCard(f, true));
  $("#fam-count").textContent = `(${state.lib.families.length})`;
  paintLibTab();
}
// one part of the library at a time: its rhythms, the basic Arabic rhythms, or the clap sounds
function paintLibTab() {
  const k = state.libTab, lib = state.lib;
  $$("#lib-seg button").forEach((b) => b.classList.toggle("on", b.dataset.lib === k));
  $$(".lib-pane").forEach((p) => p.classList.toggle("hidden", p.dataset.lib !== k));
  let note = "";
  if (lib && k === "fam") {
    const nPat = lib.families.reduce((a, f) => a + ["1", "2", "3"].reduce((b, l) => b + (f.patterns[l] || []).length, 0), 0);
    const nStrokes = lib.families.reduce((a, f) => a + (f.strokes ? f.strokes.dum + f.strokes.tak + f.strokes.clap : 0), 0);
    note = t`${lib.families.length} أغنية · ${nPat} إيقاع · ${nStrokes.toLocaleString("en")} ضربة محللة`;
  } else if (k === "builtin") note = t("الإيقاعات العربية المعروفة، تنعزف بنفس الدف الحقيقي");
  else if (k === "clap") note = t("تصفيق أيادي حقيقي، بدون دف تحته وبدون أي تعديل");
  $("#lib-note").textContent = note;
}
$$("#lib-seg button").forEach((b) => b.addEventListener("click", () => { state.libTab = b.dataset.lib; stopPattern(); paintLibTab(); }));
$("#lib-tempo").addEventListener("input", (e) => {
  const v = +e.target.value; $("#lib-tempo-val").textContent = v === 1 ? t("الأصلية") : `×${v.toFixed(2)}`;
});
$("#lib-kit").addEventListener("change", () => stopPattern());
$("#lib-clap").addEventListener("change", () => stopPattern());
$$(".pad").forEach((p) => p.addEventListener("pointerdown", () => padHit(p.dataset.cls)));
async function padHit(cls) {
  lctx();
  const v = $("#lib-kit").value;
  const kid = v === "auto" ? state.lib.default_kit : v;
  const kit = await kitBuffers(kid, libClap(kid));
  hitSample(kit, cls, lp.ctx.currentTime + 0.005, 1);
  const el = $(`.pad.${cls}`); el.classList.add("hit"); setTimeout(() => el.classList.remove("hit"), 90);
}
document.addEventListener("keydown", (e) => {
  if (!$("#tab-library").classList.contains("active") || e.repeat || e.target.matches("input, select, textarea")) return;
  const m = { j: "dum", k: "tak", l: "clap", "ت": "dum", "ن": "tak", "م": "clap" }[e.key.toLowerCase()];
  if (m) padHit(m);
});

/* ====================================================================== theme, language, notice */
function setTheme(th) {
  document.documentElement.setAttribute("data-theme", th);
  try { localStorage.setItem("daf-theme", th); } catch { }
  _pal = null;
  paintThemeBtn();
  redrawLanes();
}
function paintThemeBtn() {
  const light = document.documentElement.getAttribute("data-theme") === "light";
  const b = $("#theme-btn"), lbl = light ? t("الوضع الداكن") : t("الوضع الفاتح");
  b.title = lbl; b.setAttribute("aria-label", lbl);
}
$("#theme-btn").addEventListener("click", () => setTheme(document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light"));
(function langButton() {
  const b = $("#lang-btn");
  b.textContent = LANG === "en" ? t("عربي") : "EN"; b.lang = LANG === "en" ? "ar" : "en";
  b.title = LANG === "en" ? t("العربية") : "English";
  b.addEventListener("click", () => {
    if (state.uploading && !confirm(t("الأغنية لسه تنرفع. تغيير اللغة يوقف الرفع. أكمّل؟"))) return;
    try { localStorage.setItem("daf-lang", LANG === "en" ? "ar" : "en"); } catch { }
    location.reload(); // the page opens again where it was (its address keeps the song)
  });
})();
const NOTICE_KEY = "daf-notice-1";
const noticeAgreed = () => { try { return !!localStorage.getItem(NOTICE_KEY); } catch { return false; } };
function noticeDoc() { return $("#notice-tpl").content.firstElementChild.cloneNode(true); }
function showNotice() {
  const body = $("#notice-modal-body");
  body.innerHTML = ""; body.append(noticeDoc());
  $("#notice-agree").checked = noticeAgreed(); $("#notice-ok").disabled = !noticeAgreed();
  $("#notice-modal").classList.remove("hidden");
  body.scrollTop = 0;
}
$("#notice-agree").addEventListener("change", (e) => ($("#notice-ok").disabled = !e.target.checked));
$("#notice-ok").addEventListener("click", () => {
  try { localStorage.setItem(NOTICE_KEY, String(Date.now())); } catch { }
  $("#notice-modal").classList.add("hidden");
});
$$(".notice-link").forEach((a) => a.addEventListener("click", (e) => { e.preventDefault(); showNotice(); }));

/* ====================================================================== init */
async function init() {
  paintIcons();
  paintThemeBtn();
  $("#notice-about").append(noticeDoc());
  if (!noticeAgreed()) showNotice(); // the first visit: the notice, and an OK, before anything
  buildUploadSettings();
  pollStatus();
  try {
    state.lib = await api.get("/api/library");
    buildUploadSettings();
    $("#lib-sub").textContent = t`ضربات دف وتصفيق حقيقية مستخرجة من ${state.lib.families.length} أغنية، مع ${state.lib.builtin.length} إيقاعات عربية أساسية تُعزف بنفس الدف الحقيقي — بدون أي مؤثرات.`;
  } catch (e) { toast("تعذّر تحميل موسوعة الدف: " + e.message, true); }
  route();
}
function setHash(hsh) {
  if (location.hash === "#" + hsh) return;
  state.skipHash = true;
  location.hash = hsh;
}
function route() {
  const hsh = location.hash.replace("#", "");
  if (hsh.startsWith("job/")) {
    const id = hsh.slice(4);
    // the same song is still open under the studio tab: just go back to it
    if (state.job && state.job.id === id && (!$("#result-view").classList.contains("hidden") || markViewOn())) showTab("studio");
    else openJob(id);
  } else if (["library", "history", "about", "studio"].includes(hsh)) showTab(hsh);
  else if (!hsh) showTab("studio");
}
window.addEventListener("hashchange", () => { if (state.skipHash) { state.skipHash = false; return; } route(); });
init();
