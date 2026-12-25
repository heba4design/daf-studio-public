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
  const t = $("#toast");
  t.textContent = msg; t.className = "toast" + (err ? " err" : "");
  clearTimeout(t._tm); t._tm = setTimeout(() => t.classList.add("hidden"), 4200);
}
const fmt = (s) => { if (!isFinite(s) || s < 0) s = 0; const m = Math.floor(s / 60); return `${m}:${String(Math.floor(s % 60)).padStart(2, "0")}`; };
const dbToLin = (db) => (db <= -40 ? 0 : Math.pow(10, db / 20));

const LEVELS = { 0: "بدون دف", 1: "هادي", 2: "متوسط", 3: "حماسي" };
const LEVEL_HEX = { 0: "#5a5249", 1: "#4fb3b0", 2: "#e0a93f", 3: "#ec6b3a" };
const CHAR_NAMES = { calm: "هادئة", medium: "متوسطة", energetic: "حماسية" };
const FEEL_NAMES = { straight: "مستقيم 4/4", triplet: "ثلاثي 6/8" };
const STEP_LABELS = {
  download: "تنزيل من الرابط", decode: "قراءة الملف", separate: "فصل الصوت عن الموسيقى", clean: "تنظيف مضاعف للصوت",
  analyze: "تحليل الإيقاع والسكتات وسرعة الكلام", arrange: "اختيار الإيقاع وتوزيع الدف", render: "عزف الدف والتصفيق",
  export: "المكساج والتصدير", video: "تجهيز الفيديو", marks: "تحديدك للسكتات والقص",
};
// every choice: [value, button, what it does (shown under the buttons)]
const SETTINGS_UI = {
  mood: { label: "إحساس الأغنية", options: [
    ["auto", "تلقائي", "الموقع يقرّر من سرعة الأغنية وكلامها"],
    ["sad", "حزينة", "دف أخف وأهدى وثابت، صوته تحت صوت المنشد، بدون تصفيق ولا لفّات، ويدخل بهدوء بعد الموال"],
    ["happy", "سعيدة", "دف أنشط وأوضح، وتصفيق في القفلات"]] },
  style: { label: "قوة الدف", options: [
    ["auto", "تلقائي", "حسب إحساس الأغنية: المقاطع العادية أخف والقفلات أقوى"],
    ["calm", "هادي", "ضربات قليلة وخفيفة طول الأغنية"],
    ["medium", "متوسط", "ضربات متوسطة طول الأغنية"],
    ["energetic", "حماسي", "ضربات أكثر وأقوى طول الأغنية"]] },
  variation: { label: "روح الدف", options: [
    ["soul", "فيه روح", "نفس الإيقاع ونفس السرعة طول الأغنية، بس مثل العازف: لمسة خفيفة كل كم مازورة، ولفّة آخر الجملة"],
    ["steady", "ثابت", "نفس المازورة تتكرر بالضبط طول الأغنية"]] },
  claps: { label: "التصفيق", options: [
    ["auto", "تلقائي", "في القفلات والمقاطع الحماسية بس (والأغنية الحزينة بدون تصفيق)"],
    ["on", "مع تصفيق", "تصفيق مع الدف وين ما يشتغل"],
    ["off", "بدون", "دف بس، بدون تصفيق"]] },
  silence: { label: "السكتات الطويلة", options: [
    ["auto", "تلقائي", "القصيرة يكمّلها الدف، والطويلة تنقص"],
    ["fill", "يكمّلها الدف", "ما ينقص شي من الأغنية"],
    ["trim", "تنقص", "كل سكتة طويلة تنقص، والإيقاع يبقى موزون"]] },
  follow: { label: "متى يشتغل الدف", options: [
    ["auto", "مثل الأصلية", "الدف يشتغل وين ما الأغنية الأصلية فيها إيقاع، ويسكت وين ما يسكت (مثل الموال)"],
    ["off", "طول الأغنية", "الدف يشتغل من أول الغناء لآخره"]] },
  meter: { label: "وزن الإيقاع", options: [
    ["auto", "تلقائي", "الموقع يعرف الوزن من إيقاع الأغنية"],
    ["4", "رباعي", "العدّ على أربع (١-٢-٣-٤)، وهو وزن أغلب الأغاني"],
    ["68", "سداسي", "إيقاع متمايل، كل عدّة فيها ثلاث نقرات (٦/٨). يفيد لو الدف طلع مو راكب، خصوصاً مع الأغاني اللي بدون موسيقى"]] },
  edges: { label: "بداية ونهاية الكليب", options: [
    ["trim", "قص الزوائد", "الكلام والمؤثرات والصورة بدون صوت قبل الأغنية وبعدها تنقص من الصوت والفيديو"],
    ["keep", "خلّها مثل ما هي", "ما ينقص شي من البداية ولا النهاية"]] },
};
const MARK_OPTS = [
  ["auto", "الموقع يحددها", "الموقع يحدد السكتات والقص، والتعديل متاح بعد ما تجهز النتيجة"],
  ["me", "أحددها بنفسي قبل الدف", "يطلع صوت المنشد بس، والتحديد بالسحب: وين ينقص ووين يسكت الدف، وبعدها ينضاف الدف"]];

const state = {
  lib: null,
  settings: { mood: "auto", meter: "auto", style: "auto", claps: "auto", silence: "auto", variation: "soul", family: "auto", kit: "auto", clap_sound: "auto", intro: "auto", intro_bars: 2, mawwal: "silent", follow: "auto", edges: "trim", max_gap_seconds: 8, gate: true },
  quality: "hq", doublePass: false, file: null,
  job: null, poll: null, overrides: {}, gains: { vocals: 0, daf: 0, claps: 0 }, muted: {},
  player: null,
  // the user's own marks (song seconds) and what the daf would do with them (instant preview)
  markFirst: false, marks: [], plan: null, planError: null, srcPeaks: null, voice: null, cur: null,
};

/* ====================================================================== tabs */
function showTab(name) {
  window.scrollTo(0, 0);
  $$(".tabs button").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  $$(".tab").forEach((t) => t.classList.toggle("active", t.id === "tab-" + name));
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
    $(".txt", el).textContent = s.models === "ready" ? `جاهز${s.gpu ? " • " + s.gpu.replace("NVIDIA GeForce ", "") : ""}` :
      s.models.startsWith("error") ? "خطأ في تحميل النماذج" : "يجهّز نماذج الذكاء…";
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
const INTRO_OPTS = [["auto", "تلقائي", "دف قصير قبل الغناء إذا الأصلية تبدأ بإيقاع، وبدونه إذا تبدأ بموال"],
  ["none", "تبدأ الأغنية فوراً", "بدون دف قبل الغناء"], ["daf", "دف قصير قبلها", "الدف يبدأ قبل الغناء بالمدة اللي تختارها"]];
function introControl(cur, barSec, showMawwal = true) {
  // cur: settings object (intro, intro_bars, mawwal) changed in place; barSec: length of one bar, if known
  const secs = (n) => (barSec ? `${(n * barSec).toFixed(1)}ث` : `~${n * 2}ث`);
  const lenBox = h("div", { class: "seg-sub" + (cur.intro === "daf" ? "" : " hidden") },
    h("span", { class: "muted" }, "مدة الدف:"),
    segControl([["1", `مازورة · ${secs(1)}`], ["2", `مازورتين · ${secs(2)}`], ["4", `4 موازير · ${secs(4)}`]],
      String(cur.intro_bars || 2), (v) => (cur.intro_bars = +v)));
  const seg = hinted(INTRO_OPTS, cur.intro || "auto", (v) => { cur.intro = v; lenBox.classList.toggle("hidden", v !== "daf"); });
  const mw = showMawwal ? h("div", { class: "seg-sub" }, h("span", { class: "muted" }, "إذا بدأت بموال:"),
    segControl([["silent", "سكوت بدون دف"], ["daf", "دف هادي معه"]], cur.mawwal || "silent", (v) => (cur.mawwal = v))) : null;
  return h("div", {}, seg, lenBox, mw);
}
function familyOptions(sel, value) {
  sel.innerHTML = "";
  sel.append(h("option", { value: "auto" }, "تلقائي — الأنسب لسرعة الأغنية"));
  if (!state.lib) return;
  const g1 = h("optgroup", { label: "إيقاعات من الموسوعة" });
  for (const f of state.lib.families) g1.append(h("option", { value: f.id }, `${f.name} — ${Math.round(f.bpm)} BPM${f.has_claps ? " · تصفيق" : ""}`));
  const g2 = h("optgroup", { label: "إيقاعات عربية أساسية" });
  for (const f of state.lib.builtin) g2.append(h("option", { value: f.id }, `${f.name} — ${f.desc}`));
  sel.append(g1, g2);
  sel.value = value || "auto";
}
function kitOptions(sel, value, autoLabel = "تلقائي — دف حقيقي من نفس الإيقاع") {
  sel.innerHTML = "";
  sel.append(h("option", { value: "auto" }, autoLabel));
  if (state.lib) {
    const g = h("optgroup", { label: "دف حقيقي من الموسوعة" });
    for (const k of state.lib.kits) g.append(h("option", { value: k.id }, k.name));
    sel.append(g);
  }
  sel.value = value || "auto";
  if (sel.selectedIndex < 0) sel.value = "auto"; // a choice that no longer exists
}
function clapOptions(sel, value, autoLabel = "تلقائي — الأنسب لصوت الدف") {
  sel.innerHTML = "";
  sel.append(h("option", { value: "auto" }, autoLabel));
  if (state.lib && (state.lib.claps || []).length) {
    const g = h("optgroup", { label: "تصفيق حقيقي من الموسوعة" });
    for (const c of state.lib.claps) g.append(h("option", { value: c.id, title: c.desc || "" }, c.name));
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
  [0, 1, 2, 2.5, 3, 4, 5, 6, 6.5, 7].forEach((b, i) => clapHit(kit, t0 + b * beat, i % 4 === 0 ? 1 : 0.85, i));
  lp.timer = setTimeout(() => { if (lp.btn === btn) stopPattern(); }, (8 * beat + 0.5) * 1000);
}
function clapPicker(obj, kitOf) {
  // obj.clap_sound is changed in place; kitOf() gives the daf kit (for «تلقائي»)
  const sel = h("select", { onchange: (e) => (obj.clap_sound = e.target.value) });
  clapOptions(sel, obj.clap_sound); obj.clap_sound = sel.value;
  const play = h("button", { type: "button", class: "playbtn", title: "اسمع صوت التصفيق", html: ICON_PLAY });
  play.addEventListener("click", () => previewClaps(play, kitOf(), sel.value));
  return h("div", { class: "sel-row" }, sel, play);
}

function buildUploadSettings() {
  const box = $("#settings"); box.innerHTML = "";
  const S = state.settings;
  const fam = h("select", { onchange: (e) => (S.family = e.target.value) });
  familyOptions(fam, S.family);
  const kit = h("select", { onchange: (e) => (S.kit = e.target.value) });
  kitOptions(kit, S.kit); S.kit = kit.value;
  const kitNow = () => (!state.lib ? null : S.kit !== "auto" ? S.kit : realKit(state.lib.families.find((f) => f.id === S.family)));
  box.append(
    group("الأغنية",
      choice("mood", S),
      setting("المقدمة", introControl(S)),
      choice("follow", S),
      choice("edges", S)),
    group("الدف",
      choice("style", S),
      choice("variation", S),
      choice("meter", S),
      setting("الإيقاع", fam),
      setting("صوت الدف", kit)),
    group("التصفيق",
      choice("claps", S),
      setting("صوت التصفيق", clapPicker(S, kitNow))),
    group("السكتات والقص",
      choice("silence", S),
      setting("مين يحدد السكتات والقص", hinted(MARK_OPTS, state.markFirst ? "me" : "auto", (v) => (state.markFirst = v === "me")))));

  const adv = $("#advanced"); adv.innerHTML = "";
  adv.append(h("div", { class: "setting" }, h("label", { class: "lbl" }, "جودة فصل الصوت"),
    segControl([["hq", "عالية (Roformer)"], ["fast", "سريعة (Demucs)"]], state.quality, (v) => (state.quality = v))));
  const val = h("b", {}, `${state.settings.max_gap_seconds} ث`);
  adv.append(h("div", { class: "setting" }, h("label", { class: "lbl" }, "أطول سكتة نخليها (الباقي ينقص)"),
    h("div", { class: "range-row" }, h("input", { type: "range", min: 4, max: 20, step: 1, value: state.settings.max_gap_seconds,
      oninput: (e) => { state.settings.max_gap_seconds = +e.target.value; val.textContent = `${e.target.value} ث`; } }), val)));
  adv.append(h("label", { class: "check" }, h("input", { type: "checkbox", checked: state.doublePass, onchange: (e) => (state.doublePass = e.target.checked) }),
    "تنظيف مضاعف (يمرّر الصوت مرتين لإزالة أي بقايا موسيقى)"));
  adv.append(h("label", { class: "check" }, h("input", { type: "checkbox", checked: state.settings.gate, onchange: (e) => (state.settings.gate = e.target.checked) }),
    "تصفية السكتات من أي بقايا موسيقى"));
}

/* ====================================================================== upload */
function updateStart() {
  const ok = !!state.file || $("#url").value.trim().length > 8;
  $("#start").disabled = !ok;
  $("#start-hint").textContent = ok ? (state.file ? "جاهز للمعالجة" : "بنزّل الصوت من الرابط") : "اختر ملف أو حط رابط";
}
function setFile(f) {
  state.file = f || null;
  $("#file-name").textContent = f ? `${f.name} — ${(f.size / 1048576).toFixed(1)} MB` : "";
  if (f) $("#url").value = "";
  updateStart();
}
$("#file").addEventListener("change", (e) => setFile(e.target.files[0]));
$("#url").addEventListener("input", () => { if ($("#url").value.trim()) { state.file = null; $("#file-name").textContent = ""; } updateStart(); });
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
  showProgress({ name: state.file ? state.file.name : "من الرابط", progress: 0, step: state.file ? "upload" : "download", status: "queued", url: !state.file, mark_first: state.markFirst });
  const xhr = new XMLHttpRequest();
  xhr.open("POST", "/api/jobs");
  xhr.upload.onprogress = (e) => { if (e.lengthComputable) setProgressUpload(e.loaded / e.total); };
  xhr.onload = () => {
    if (xhr.status >= 200 && xhr.status < 300) { const job = JSON.parse(xhr.responseText); setHash("job/" + job.id); watchJob(job.id); }
    else { let m = xhr.statusText; try { m = JSON.parse(xhr.responseText).detail; } catch { } showError(m); }
  };
  xhr.onerror = () => showError("تعذّر الاتصال بالخادم");
  xhr.send(fd);
});

/* ====================================================================== progress */
function showView(id) {
  ["upload-view", "progress-view", "result-view", "mark-view"].forEach((v) => { const el = $("#" + v); if (el) el.classList.toggle("hidden", v !== id); });
  if (id !== "mark-view" && state.voice) state.voice.stop();
  if (id !== "result-view" && state.player) state.player.pause();
  closePop();
}
const markViewOn = () => { const el = $("#mark-view"); return !!el && !el.classList.contains("hidden"); };
function stepsFor(job) {
  const s = [];
  if (job.url) s.push("download");
  s.push("decode", "separate");
  if (job.double_pass) s.push("clean");
  s.push("analyze");
  if (job.mark_first) s.push("marks");
  s.push("arrange", "render", "export");
  return s;
}
function showProgress(job) {
  showView("progress-view");
  $("#prog-err").classList.add("hidden");
  $("#prog-title").textContent = job.name || "جارٍ المعالجة…";
  renderProgress(job);
}
function setProgressUpload(f) {
  $("#prog-sub").textContent = `رفع الملف… ${Math.round(f * 100)}%`;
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
  if (job.status === "queued" && job.queue_position > 1) sub = `في الطابور — قبلك ${job.queue_position - 1}`;
  else if (job.step_name) sub = job.step_name;
  $("#prog-sub").textContent = sub;
}
function showError(msg) {
  $("#prog-err").textContent = "صار خطأ: " + msg;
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
        if (onDone) { toast(job.message || "خطأ", true); onDone(job, true); }
        else { renderProgress(job); showError(job.message || "خطأ غير معروف"); }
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
  if (!r.ok) throw new Error("تعذّر تحميل الصوت");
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

// the player plays only the result: the singing voice + real daf + claps (never the original music)
const PARTS = ["vocals", "daf", "claps"];
class Player {
  constructor() { this.ctx = null; this.buf = {}; this.nodes = {}; this.srcs = []; this.playing = false; this.offset = 0; this.dur = 0; this.simple = false; }
  async load(job) {
    this.stop(); this.buf = {}; this.dur = 0;
    const base = `/api/jobs/${job.id}/file/`, v = `?v=${job.version}-${Date.now()}`;
    this.simple = (job.result.duration_out || 0) > 600; // very long: stream the mix instead of live stems
    if (this.simple) {
      this.el = this.el || new Audio();
      this.el.src = base + "render/mix.mp3" + v;
      this.dur = job.result.duration_out;
      return;
    }
    if (!this.ctx) {
      this.ctx = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 44100 });
      this.master = this.ctx.createGain(); this.master.connect(this.ctx.destination);
      for (const n of PARTS) { this.nodes[n] = this.ctx.createGain(); this.nodes[n].connect(this.master); }
    }
    const bufs = await Promise.all(PARTS.map((n) => fetchDecode(this.ctx, base + `render/${n}.flac` + v)));
    PARTS.forEach((n, i) => (this.buf[n] = bufs[i]));
    this.dur = this.buf.vocals.duration;
    this.applyGains();
  }
  duration() { return this.dur || 0; }
  time() {
    if (this.simple) return this.el ? this.el.currentTime : 0;
    return this.playing ? Math.min(this.duration(), this.ctx.currentTime - this.t0) : this.offset;
  }
  play() {
    if (this.simple) { this.el.play(); this.playing = true; return; }
    if (this.ctx.state === "suspended") this.ctx.resume();
    this.stopSources();
    const when = this.ctx.currentTime + 0.03;
    for (const n of PARTS) {
      const s = this.ctx.createBufferSource(); s.buffer = this.buf[n]; s.connect(this.nodes[n]);
      s.start(when, Math.min(this.offset, this.buf[n].duration - 0.01)); this.srcs.push(s);
    }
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
    for (const n of PARTS) {
      const g = state.muted[n] ? 0 : dbToLin(state.gains[n]);
      this.nodes[n].gain.setTargetAtTime(g, this.ctx.currentTime, 0.02);
    }
  }
}

// the marking page plays the singing voice alone (the music removed), in the song's own time
class VoicePlayer {
  constructor() { this.ctx = null; this.buf = null; this.src = null; this.playing = false; this.offset = 0; this.dur = 0; this.t0 = 0; }
  async load(url) {
    this.stop(); this.buf = null; this.dur = 0;
    if (!this.ctx) this.ctx = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 44100 });
    this.buf = await fetchDecode(this.ctx, url);
    this.dur = this.buf.duration;
  }
  duration() { return this.dur || 0; }
  time() { return this.playing ? Math.min(this.duration(), this.ctx.currentTime - this.t0) : this.offset; }
  play() {
    if (!this.buf) return;
    if (this.ctx.state === "suspended") this.ctx.resume();
    this.stopSource();
    const when = this.ctx.currentTime + 0.03;
    const s = this.ctx.createBufferSource(); s.buffer = this.buf; s.connect(this.ctx.destination);
    s.start(when, Math.min(this.offset, this.dur - 0.01)); this.src = s;
    this.t0 = when - this.offset; this.playing = true;
  }
  pause() { if (!this.playing) return; this.offset = this.time(); this.stopSource(); this.playing = false; }
  stopSource() { if (this.src) { try { this.src.stop(); } catch { } this.src = null; } }
  stop() { this.stopSource(); this.playing = false; this.offset = 0; }
  seek(t) {
    t = Math.max(0, Math.min(this.duration() - 0.05, t));
    const was = this.playing; this.offset = t; this.playing = false; if (was) this.play();
  }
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
    if (s.claps) { g.fillStyle = "#c98ef0"; for (let x = x0 + 3 * dpr; x < x1 - 2 * dpr; x += 7 * dpr) g.fillRect(x, 8 * dpr, 3 * dpr, 3 * dpr); }
    if (state.overrides[s.id]) { g.strokeStyle = "#f3c76b"; g.lineWidth = 2 * dpr; g.strokeRect(x0 + dpr, dpr, x1 - x0 - 2 * dpr, hgt - 2 * dpr); }
    g.fillStyle = "#00000055"; g.fillRect(x1 - dpr, 0, dpr, hgt);
    if (x1 - x0 > 60 * dpr) { g.fillStyle = "#f4ede3cc"; g.font = `${11 * dpr}px "IBM Plex Sans Arabic", Tahoma`; g.textAlign = "right"; g.fillText(`${s.name} · ${LEVELS[s.level]}`, x1 - 5 * dpr, 24 * dpr); }
  }
  // bars where the daf rests inside a section (a silence the user marked, or the original resting)
  for (const b of job.result.bars_out || []) {
    if (b.level > 0) continue;
    const x0 = X(b.t0), x1 = X(b.t0 + b.L);
    g.fillStyle = "#0000002e"; g.fillRect(x0, 6 * dpr, x1 - x0, hgt - 6 * dpr);
    g.fillStyle = LEVEL_HEX[0]; g.fillRect(x0, 0, x1 - x0, 6 * dpr);
  }
  drawPeaks(g, peaks.daf, 0, w, 30 * dpr, hgt - 34 * dpr, "rgba(224,169,63,.55)");
  drawPeaks(g, peaks.vocals, 0, w, 30 * dpr, hgt - 34 * dpr, "rgba(244,237,227,.78)");
  wrap._static = g.getImageData(0, 0, w, hgt);
  wrap._dur = dur;
  wrap._ver = (wrap._ver || 0) + 1;
  _lastHead = "";
}
// the user's marks: cut = take the part out · silent = the daf rests · keep = bring back a part the site cut
const MARK_KINDS = {
  cut: { label: "قص", color: "#e66b58", icon: "✂" },
  silent: { label: "بدون دف", color: "#9aa7bd", icon: "🔇" },
  keep: { label: "رجّعته", color: "#6fc3df", icon: "↩" },
};
function hatch(g, x0, x1, hgt, dpr, label) {
  g.fillStyle = "rgba(230,107,88,.22)"; g.fillRect(x0, 0, x1 - x0, hgt);
  g.strokeStyle = "rgba(230,107,88,.55)"; g.lineWidth = dpr;
  for (let x = x0 - hgt; x < x1; x += 8 * dpr) { g.beginPath(); g.moveTo(Math.max(x, x0), x < x0 ? hgt - (x0 - x) : hgt); g.lineTo(Math.min(x + hgt, x1), x + hgt > x1 ? hgt - (x1 - x) : 0); g.stroke(); }
  if (label && x1 - x0 > 46 * dpr) { g.fillStyle = "#ffb4a8"; g.font = `${11 * dpr}px "IBM Plex Sans Arabic", Tahoma`; g.textAlign = "center"; g.fillText(label, (x0 + x1) / 2, hgt / 2 + 4 * dpr); }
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
// a lane in the song's own time: the voice (and faintly the original song), the daf level of every bar on
// top, the parts left out, the user's marks along the bottom (and the original's percussion, if given)
function drawSourceLane(wrap, src, perc, height) {
  if (!wrap || !src) return;
  const { g, dpr, w, hgt } = setupCanvas(wrap, height);
  const dur = src.duration;
  const X = (t) => (Math.max(0, Math.min(dur, t)) / dur) * w;
  g.clearRect(0, 0, w, hgt);
  const top = 8 * dpr, bot = hgt - 15 * dpr;
  drawPeaks(g, src.src, 0, w, top, bot - top, src.voc ? "rgba(169,153,138,.26)" : "rgba(169,153,138,.55)");
  if (src.voc) drawPeaks(g, src.voc, 0, w, top, bot - top, "rgba(244,237,227,.75)");
  if (state.plan && state.plan.bars) {
    for (const [a, b, keep, lv] of state.plan.bars) {
      if (!keep) continue;
      g.fillStyle = LEVEL_HEX[lv] || LEVEL_HEX[0]; g.fillRect(X(a), 0, Math.max(1, X(b) - X(a)), 5 * dpr);
    }
  }
  // a part the user cut already carries its own label along the bottom
  const userCut = (a, b) => state.marks.some((m) => m.kind === "cut" && Math.min(b, m.t1) - Math.max(a, m.t0) >= 0.5 * (b - a));
  for (const [a, b] of cutRanges(dur)) hatch(g, X(a), X(b), hgt, dpr, userCut(a, b) ? null : "مقصوص");
  g.font = `${10.5 * dpr}px "IBM Plex Sans Arabic", Tahoma`; g.textAlign = "center";
  for (const m of state.marks) {
    const k = MARK_KINDS[m.kind]; if (!k) continue;
    const x0 = X(m.t0), x1 = X(m.t1);
    g.fillStyle = k.color; g.fillRect(x0, hgt - 11 * dpr, Math.max(2, x1 - x0), 6 * dpr);
    g.fillStyle = k.color + "1f"; g.fillRect(x0, top, Math.max(2, x1 - x0), bot - top);
    if (x1 - x0 > 58 * dpr) { g.fillStyle = k.color; g.fillText(`${k.icon} ${k.label}`, (x0 + x1) / 2, bot - 4 * dpr); }
  }
  if (perc) {
    for (const [a, b, st] of perc) {
      if (!st) continue;
      g.fillStyle = st === 2 ? "rgba(120,200,130,.9)" : "rgba(120,200,130,.4)";
      g.fillRect(X(a), hgt - 3 * dpr, Math.max(1, X(b) - X(a)), 3 * dpr);
    }
  }
  wrap._static = g.getImageData(0, 0, w, hgt);
  wrap._dur = dur;
  wrap._ver = (wrap._ver || 0) + 1;
  _lastHead = "";
}
function redrawSourceLanes() {
  if (!state.srcPeaks) return;
  if (markViewOn()) drawSourceLane($("#cv-mark"), state.srcPeaks, null, 132);
  else if (state.job && state.job.result) drawSourceLane($("#cv-src"), state.srcPeaks, (state.job.analysis && state.job.analysis.perc_runs) || null, 96);
}
// what moves on a lane: the part being selected, the time under the mouse, the playhead
function laneOverlay(wrap, t) {
  const c = $("canvas", wrap), g = c.getContext("2d"), dpr = window.devicePixelRatio || 1;
  g.putImageData(wrap._static, 0, 0);
  const X = (s) => (s / wrap._dur) * c.width;
  g.font = `${10.5 * dpr}px "IBM Plex Sans Arabic", Tahoma`;
  g.direction = "ltr"; // times read left to right, like the lane
  if (wrap._sel) {
    const x0 = X(wrap._sel[0]), x1 = X(wrap._sel[1]);
    g.fillStyle = "rgba(243,199,107,.16)"; g.fillRect(x0, 0, x1 - x0, c.height);
    g.strokeStyle = "rgba(243,199,107,.95)"; g.lineWidth = 1.5 * dpr; g.strokeRect(x0, dpr, Math.max(1, x1 - x0), c.height - 2 * dpr);
    g.fillStyle = "#f3c76b"; g.textAlign = "center"; g.fillText(`${fmt(wrap._sel[0])} – ${fmt(wrap._sel[1])}`, (x0 + x1) / 2, 20 * dpr);
  } else if (wrap._hover !== null && wrap._hover !== undefined) {
    const x = X(wrap._hover), right = x > c.width - 48 * dpr;
    g.fillStyle = "rgba(244,237,227,.35)"; g.fillRect(x, 0, dpr, c.height);
    g.fillStyle = "#f4ede3"; g.textAlign = right ? "right" : "left"; g.fillText(fmt(wrap._hover), x + (right ? -5 : 5) * dpr, 20 * dpr);
  }
  if (t !== null && t !== undefined) { const x = X(t); g.fillStyle = "#f3c76b"; g.fillRect(x - 1, 0, 2 * dpr, c.height); }
}
let _lastHead = "";
function drawPlayheads() {
  const markOn = markViewOn();
  const p = markOn ? state.voice : state.player;
  const lanes = markOn ? ["#cv-mark"] : ["#cv-out", "#cv-src"];
  const t = p && p.dur ? p.time() : 0;
  const parts = [markOn, t.toFixed(3), p ? p.playing : 0];
  for (const id of lanes) { const w = $(id); parts.push(w ? `${w._ver || 0}:${w._static ? w._static.width : 0}:${w._sel ? w._sel.join(",") : ""}:${w._hover ?? ""}` : "-"); }
  const key = parts.join("|");
  if (key === _lastHead) return;
  _lastHead = key;
  if (markOn) {
    const w = $("#cv-mark"); if (w && w._static) laneOverlay(w, p && p.dur ? t : null);
    const cur = $("#mk-cur"); if (cur) cur.textContent = fmt(t);
    const play = $("#mk-play");
    if (play && p && play._playing !== p.playing) { play._playing = p.playing; play.innerHTML = p.playing ? ICON_PAUSE : ICON_PLAY; }
    if (p && p.playing && t >= p.duration() - 0.05) p.pause();
    return;
  }
  if (!p) return;
  const runs = state.job && state.job.result ? state.job.result.runs : [];
  for (const [id, tt] of [["#cv-out", t], ["#cv-src", outToSrc(t, runs)]]) {
    const w = $(id); if (w && w._static) laneOverlay(w, tt);
  }
  const cur = $("#t-cur"); if (cur) cur.textContent = fmt(t);
  const play = $("#btn-play");
  if (play && play._playing !== p.playing) { play._playing = p.playing; play.innerHTML = p.playing ? ICON_PAUSE : ICON_PLAY; }
  if (p.playing && t >= p.duration() - 0.05) p.pause();
}
const ICON_PLAY = '<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z" fill="currentColor"/></svg>';
const ICON_PAUSE = '<svg viewBox="0 0 24 24"><path d="M7 5h4v14H7zM13 5h4v14h-4z" fill="currentColor"/></svg>';
(function loop() { drawPlayheads(); requestAnimationFrame(loop); })();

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
function addMark(kind, a, b) { state.marks = paintMark(state.marks, { t0: +a.toFixed(3), t1: +b.toFixed(3), kind }); marksChanged(); }
function removeMarkAt(i) { state.marks.splice(i, 1); marksChanged(); }
function clearMarksIn(a, b) {
  const out = [];
  for (const o of state.marks) {
    if (o.t1 <= a || o.t0 >= b) { out.push(o); continue; }
    if (o.t0 < a) out.push(Object.assign({}, o, { t1: a }));
    if (o.t1 > b) out.push(Object.assign({}, o, { t0: b }));
  }
  state.marks = out.filter((x) => x.t1 - x.t0 >= 0.05);
  marksChanged();
}
function marksChanged() { renderMarksList(); redrawSourceLanes(); updateMarksPending(); schedulePlan(); }

let _planTimer = null, _planSeq = 0;
function schedulePlan() { clearTimeout(_planTimer); _planTimer = setTimeout(refreshPlan, 150); }
// what the daf would do with the current settings and marks (instant: no sound is made)
async function refreshPlan() {
  const job = state.job; if (!job) return;
  const seq = ++_planSeq;
  const settings = Object.assign({}, state.cur || {}, { overrides: state.overrides || {}, marks: state.marks });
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
  if (hb && plan) hb.textContent = `كل مازورة ≈ ${plan.bar_seconds.toFixed(1)} ث — التحديد يتقرّب لأقرب مازورة عشان يبقى إيقاع الدف موزون`;
  if (markViewOn()) {
    const hint = $("#mk-go-hint"), go = $("#mk-go");
    if (hint) {
      const intro = plan && plan.intro_bars ? ` ومعها مقدمة دف (${barsWord(plan.intro_bars)})` : "";
      hint.textContent = state.planError ? state.planError : plan
        ? `المدة بعد الدف تقريباً ${fmt(plan.duration_out)}، والأصلية ${fmt(plan.duration)}${intro}${state.marks.length ? "" : " · بدون تحديد: الموقع يقرر كل شي"}` : "";
      hint.classList.toggle("err-text", !!state.planError);
    }
    if (go) go.disabled = !!state.planError;
    return;
  }
  const box = $("#marks-pending");
  if (!box || !state.job || !state.job.result) return;
  const applied = (state.job.result.settings && state.job.result.settings.marks) || [];
  const pending = JSON.stringify(applied) !== JSON.stringify(state.marks);
  box.classList.toggle("hidden", !pending && !state.planError);
  const msg = $("span", box);
  msg.textContent = state.planError ? state.planError : `فيه تحديدات ما تطبّقت${plan ? ` — المدة بعدها ${fmt(plan.duration_out)}` : ""}`;
  msg.classList.toggle("err-text", !!state.planError);
  $("button", box).disabled = !!state.planError;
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
function barsWord(n) { return n === 1 ? "مازورة وحدة" : n === 2 ? "مازورتين" : n <= 10 ? `${n} موازير` : `${n} مازورة`; }
function markMenu(a, b, x, y) {
  const pop = $("#popover"); pop.innerHTML = "";
  const bars = state.plan && state.plan.bars ? state.plan.bars.filter((r) => r[1] > a + 1e-3 && r[0] < b - 1e-3) : [];
  const anyCut = bars.some((r) => !r[2]), anyKept = !bars.length || bars.some((r) => r[2]);
  const mine = state.marks.some((m) => m.t1 > a + 1e-3 && m.t0 < b - 1e-3);
  const act = (fn) => () => { fn(); closePop(); };
  pop.append(
    h("h4", {}, h("span", { dir: "ltr" }, `${fmt(a)} – ${fmt(b)}`)),
    h("div", { class: "muted" }, `${(b - a).toFixed(1)} ث${bars.length ? " · " + barsWord(bars.length) : ""}`),
    h("div", { class: "mark-actions" },
      anyKept ? h("button", { class: "btn small", onclick: act(() => addMark("cut", a, b)) }, "✂ قص الجزء") : null,
      anyKept ? h("button", { class: "btn small", onclick: act(() => addMark("silent", a, b)) }, "🔇 سكّت الدف هنا") : null,
      anyCut ? h("button", { class: "btn small", onclick: act(() => addMark("keep", a, b)) }, "↩ رجّع المقصوص") : null,
      mine ? h("button", { class: "btn small ghost", onclick: act(() => clearMarksIn(a, b)) }, "شيل تحديداتي هنا") : null),
    h("div", { class: "row" }, h("button", { class: "btn small ghost", onclick: closePop }, "إلغاء")));
  pop.classList.remove("hidden");
  const r = pop.getBoundingClientRect();
  pop.style.left = Math.max(10, Math.min(window.innerWidth - r.width - 10, x - r.width / 2)) + "px";
  pop.style.top = Math.max(80, Math.min(window.innerHeight - r.height - 10, y + 12)) + "px";
}
// a lane in the song's own time: a click moves the playhead, a drag selects a part to mark
function makeMarkable(wrap, seek) {
  if (!wrap) return;
  let down = null;
  const tAt = (e) => { const r = wrap.getBoundingClientRect(); return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * (wrap._dur || 0); };
  wrap.addEventListener("pointerdown", (e) => {
    if (e.button !== 0 || !wrap._dur) return;
    closePop();
    down = { x: e.clientX, t: tAt(e) };
    try { wrap.setPointerCapture(e.pointerId); } catch { }
  });
  wrap.addEventListener("pointermove", (e) => {
    if (!wrap._dur) return;
    if (down) { if (Math.abs(e.clientX - down.x) > 5) { const t = tAt(e); wrap._sel = [Math.min(down.t, t), Math.max(down.t, t)]; } }
    else if (e.pointerType === "mouse") wrap._hover = tAt(e);
  });
  wrap.addEventListener("pointerleave", () => { wrap._hover = null; });
  const end = (e, cancel) => {
    if (!down) return;
    const d = down; down = null;
    if (cancel) { wrap._sel = null; return; }
    if (Math.abs(e.clientX - d.x) <= 5) { wrap._sel = null; seek(tAt(e)); return; }
    const t = tAt(e);
    const [a, b] = snapToBars(Math.min(d.t, t), Math.max(d.t, t));
    wrap._sel = [a, b];
    markMenu(a, b, e.clientX, e.clientY);
  };
  wrap.addEventListener("pointerup", (e) => end(e, false));
  wrap.addEventListener("pointercancel", (e) => end(e, true));
}
function laneLegend(withPerc) {
  return h("div", { class: "legend" },
    h("span", { style: `--c:${LEVEL_HEX[2]}` }, "الشريط فوق = شدّة الدف"),
    h("span", { style: "--c:rgba(230,107,88,.6)" }, "مخطط بالأحمر = مقصوص"),
    ...Object.values(MARK_KINDS).map((k) => h("span", { style: `--c:${k.color}` }, `تحديدك: ${k.label}`)),
    withPerc ? h("span", { style: "--c:rgba(120,200,130,.9)" }, "الخط الأخضر = إيقاع الأصلية") : null);
}
function marksPanel(withApply) {
  return h("div", { class: "marks-panel" },
    h("div", { class: "lane-title" }, h("span", {}, "تحديداتك"), h("span", { class: "mini", id: "mk-bar" }, "التحديد يتقرّب لأقرب مازورة عشان يبقى إيقاع الدف موزون")),
    h("div", { class: "marks-list", id: "marks-list" }),
    withApply ? h("div", { class: "pending marks-pending hidden", id: "marks-pending" }, h("span", {}, ""),
      h("button", { class: "btn small primary", onclick: () => { const b = $("#re-apply"); if (b && !b.disabled) b.click(); } }, "طبّق")) : null);
}
function renderMarksList() {
  const box = $("#marks-list"); if (!box) return;
  box.innerHTML = "";
  if (!state.marks.length) {
    box.append(h("div", { class: "muted mini" }, "ما حددت شي. اسحب على الشكل فوق: تقدر تقص جزء، أو تسكّت الدف فيه، أو ترجّع جزء قصّه الموقع."));
    return;
  }
  const rows = state.marks.map((m, i) => [m, i]).sort((p, q) => p[0].t0 - q[0].t0);
  for (const [m, i] of rows) {
    const k = MARK_KINDS[m.kind] || MARK_KINDS.cut;
    box.append(h("div", { class: "mark-item", style: `--c:${k.color}` },
      h("span", { class: "sw" }),
      h("span", {}, h("b", {}, `${k.icon} ${k.label}`), " ", h("span", { class: "tm" }, `${fmt(m.t0)} – ${fmt(m.t1)}`),
        h("span", { class: "muted" }, ` · ${(m.t1 - m.t0).toFixed(1)} ث`)),
      h("button", { class: "btn small ghost", title: "اسمع من قبله بشوي", onclick: () => playMark(m) }, "▶"),
      h("button", { class: "btn small ghost", title: "شيل هذا التحديد", onclick: () => removeMarkAt(i) }, "✕")));
  }
}
function playMark(m) {
  const markOn = markViewOn();
  const p = markOn ? state.voice : state.player; if (!p || !p.dur) return;
  const t = Math.max(0, m.t0 - 1.5);
  p.seek(markOn ? t : srcToOut(t, (state.job.result || {}).runs));
  if (!p.playing) p.play();
}

// the marking page: after the voice is separated and before any daf, the user marks cuts and silences
async function openMarking(job) {
  stopPoll();
  if (state.player) state.player.stop();
  state.job = job; state.cur = null; state.overrides = {};
  state.marks = ((job.settings && job.settings.marks) || []).map((m) => Object.assign({}, m));
  state.plan = null; state.planError = null; state.srcPeaks = null;
  state.gains = Object.assign({ vocals: 0, daf: 0, claps: 0 }, job.gains || {});
  $("#result-view").innerHTML = "";
  showView("mark-view"); window.scrollTo(0, 0);
  buildMarking(job);
  renderMarksList();
  const base = `/api/jobs/${job.id}/file/`;
  try { state.srcPeaks = await api.get(base + "peaks_src.json"); } catch (e) { toast("تعذّر رسم الموجة: " + e.message, true); }
  if (state.job !== job) return;
  redrawSourceLanes();
  window.onresize = () => redrawSourceLanes();
  await refreshPlan();
  state.voice = state.voice || new VoicePlayer();
  try {
    await state.voice.load(base + "voice.flac");
    const d = $("#mk-dur"); if (d && state.job === job) d.textContent = fmt(state.voice.duration());
  } catch (e) { toast(e.message, true); }
  const ld = $("#mk-loading"); if (ld) ld.classList.add("hidden");
}
function buildMarking(job) {
  const root = $("#mark-view"); root.innerHTML = "";
  const go = h("button", { class: "btn primary big", id: "mk-go" }, "كمّل وأضف الدف");
  go.addEventListener("click", () => continueAfterMarks(job, go));
  root.append(
    h("div", { class: "res-head" },
      h("div", {}, h("h1", {}, job.name || "الأغنية"),
        h("p", { class: "muted", style: { margin: "6px 0 0" } }, "انفصل الصوت عن الموسيقى. قبل ما ينضاف الدف: اسحب على أي جزء وحدّد إذا تبي تقصه أو تبي الدف يسكت فيه، أو كمّل على طول والموقع يقرر.")),
      h("div", { class: "actions", style: { marginTop: 0 } },
        h("button", { class: "btn", onclick: () => { showView("upload-view"); setHash("studio"); } }, "＋ أغنية جديدة"))),
    h("div", { class: "card player" },
      h("div", { class: "transport" },
        h("button", { class: "play", id: "mk-play", html: ICON_PLAY, onclick: () => { const v = state.voice; if (!v || !v.dur) return; v.playing ? v.pause() : v.play(); } }),
        h("div", { class: "time" }, h("span", { id: "mk-cur" }, "0:00"), " / ", h("span", { id: "mk-dur" }, fmt(job.duration || 0))),
        h("span", { id: "mk-loading", class: "muted" }, "يحمّل صوت المنشد…"),
        h("span", { class: "muted mini", style: { marginInlineStart: "auto" } }, "تسمع هنا صوت المنشد بس، بدون موسيقى")),
      h("div", { class: "lane-title" }, h("span", {}, "صوت المنشد — اسحب لتحديد جزء، واضغط للتنقّل"), h("span", {}, "المخطط بالأحمر = الموقع بيقصه")),
      h("div", { class: "canvas-wrap markable", id: "cv-mark" }, h("canvas")),
      laneLegend(false),
      marksPanel(false),
      h("div", { class: "actions" }, go, h("span", { class: "muted", id: "mk-go-hint" }, ""))));
  makeMarkable($("#cv-mark"), (t) => { const v = state.voice; if (v && v.dur) v.seek(t); });
}
async function continueAfterMarks(job, btn) {
  btn.disabled = true;
  try {
    const j = await api.post(`/api/jobs/${job.id}/render`, { settings: { marks: state.marks }, gains: state.gains });
    showProgress(Object.assign({}, job, j, { step: "arrange", mark_first: true }));
    watchJob(job.id);
  } catch (e) { btn.disabled = false; toast(e.message, true); }
}

/* ====================================================================== result view */
async function openResult(job) {
  state.job = job;
  state.overrides = Object.assign({}, (job.result && job.result.settings && job.result.settings.overrides) || {});
  state.marks = ((job.result && job.result.settings && job.result.settings.marks) || []).map((m) => Object.assign({}, m));
  state.plan = null; state.planError = null;
  state.gains = Object.assign({ vocals: 0, daf: 0, claps: 0 }, job.gains || {});
  state.muted = {};
  showView("result-view");
  buildResult(job);
  await loadResultMedia(job);
}

async function loadResultMedia(job, keepTime = false) {
  const base = `/api/jobs/${job.id}/file/`;
  try {
    const [peaks, src] = await Promise.all([api.get(base + "render/peaks.json"), api.get(base + "peaks_src.json")]);
    state.srcPeaks = src;
    drawOutLane(job, peaks); redrawSourceLanes();
    window.onresize = () => { drawOutLane(job, peaks); redrawSourceLanes(); };
  } catch (e) { toast("تعذّر رسم الموجة: " + e.message, true); }
  refreshPlan();
  const t = keepTime && state.player ? state.player.time() : 0;
  state.player = state.player || new Player();
  $("#player-loading").classList.remove("hidden");
  try {
    await state.player.load(job);
    $("#t-dur").textContent = fmt(state.player.duration());
    if (keepTime) state.player.seek(Math.min(t, state.player.duration() - 1));
    if (state.player.simple) $("#mixer-note").classList.remove("hidden");
  } catch (e) { toast(e.message, true); }
  $("#player-loading").classList.add("hidden");
}

function chip(label, value, cls = "") { return h("span", { class: "chip " + cls }, label, " ", h("b", {}, value)); }

function buildResult(job) {
  const an = job.analysis || {}, res = job.result || {}, sum = res.plan_summary || {};
  const root = $("#result-view"); root.innerHTML = "";
  const mv = $("#mark-view"); if (mv) mv.innerHTML = "";
  const leak = an.leak_db;
  const leakTxt = leak === null || leak === undefined ? "—" : leak < -45 ? "ممتاز" : leak < -30 ? "جيد" : "فيه بقايا";
  const head = h("div", { class: "res-head" },
    h("div", {},
      h("h1", {}, job.name || "النتيجة"),
      h("div", { class: "chips" },
        chip("السرعة", `${Math.round(an.bpm || 0)} BPM`),
        chip("الإيقاع", FEEL_NAMES[an.feel] || "—"),
        chip("طابع الأغنية", CHAR_NAMES[an.character] || "—"),
        (res.settings || {}).mood === "sad" ? chip("الإحساس", "حزينة") : (res.settings || {}).mood === "happy" ? chip("الإحساس", "سعيدة") : null,
        chip("سرعة الكلام", `${(an.syllable_rate || 0).toFixed(1)} مقطع/ث`),
        chip("نقاء الصوت", leakTxt, leak < -45 ? "good" : ""),
        chip("السكتات", `${sum.gaps_filled || 0} معبّأة · ${sum.gaps_trimmed || 0} مقصوصة`),
        chip("المدة", `${fmt(an.duration)} ← ${fmt(res.duration_out)}`),
        chip("الإيقاع المختار", res.family_name || res.family || "—"),
        chip("روح الدف", (res.engine || 0) >= 6 && (res.settings || {}).variation !== "steady" ? "فيه روح" : "ثابت"),
        (sum.edge_trimmed_seconds || 0) >= 1 ? chip("زوائد الكليب المقصوصة", `${Math.round(sum.edge_trimmed_seconds)} ث`, "good") : null,
        (sum.user_cut_seconds || 0) >= 1 ? chip("قصّيته بنفسك", `${Math.round(sum.user_cut_seconds)} ث`) : null,
        (sum.user_silent_seconds || 0) >= 1 ? chip("سكوت الدف بتحديدك", `${Math.round(sum.user_silent_seconds)} ث`) : null,
        res.groove_match !== null && res.groove_match !== undefined
          ? chip("قريب من إيقاع الأغنية الأصلية", `${Math.round(Math.max(0, res.groove_match) * 100)}%`, res.groove_match > 0.5 ? "good" : "") : null,
      )),
    h("div", { class: "actions", style: { marginTop: 0 } },
      h("button", { class: "btn", onclick: () => { stopPoll(); state.player && state.player.stop(); showView("upload-view"); setHash("studio"); } }, "＋ أغنية جديدة")));
  root.append(head);
  if ((res.engine || 1) < 5) {
    const upd = h("button", { class: "btn primary small" }, "حدّث النتيجة");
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
      h("span", {}, "هذي النتيجة من نسخة أقدم. المحرك الجديد يتبع إيقاع الأغنية الأصلية (يسكت وقت الموال)، ويعطي الأغاني الهادية دف أخف، ويقص زوائد الكليبات، وفيه خيارات للمقدمة."), upd));
  }

  const an0 = job.analysis || {};
  if (an0.acapella && (res.engine || 1) >= 5) {
    root.append(h("div", { class: "notice soft" },
      h("span", {}, "هذي نسخة بدون موسيقى، فالإيقاع انحسب من الصوت فقط. لأدق نتيجة الأفضل رفع النسخة الأصلية بالموسيقى: الموقع يشيل الموسيقى بنفسه، ويتبع متى يشتغل إيقاعها ومتى يوقف. ولو الدف طلع مو راكب، يمكن وزن الأغنية سداسي: الخيار «وزن الإيقاع ← سداسي» في «تعديل التوزيع» تحت.")));
  }

  // ---------------- player card
  const player = h("div", { class: "card player" },
    h("div", { class: "transport" },
      h("button", { class: "play", id: "btn-play", html: ICON_PLAY, onclick: () => { const p = state.player; if (!p || !p.dur) return; p.playing ? p.pause() : p.play(); } }),
      h("div", { class: "time" }, h("span", { id: "t-cur" }, "0:00"), " / ", h("span", { id: "t-dur" }, "0:00")),
      h("span", { id: "player-loading", class: "muted hidden" }, "يحمّل الصوت…")),
    h("div", { class: "lane-title" }, h("span", {}, "النتيجة — اضغط للتنقّل، ودبل كلك على أي مقطع لتعديله"), h("span", {}, fmt(res.duration_out))),
    h("div", { class: "canvas-wrap", id: "cv-out" }, h("canvas")),
    h("div", { class: "legend" },
      ...[0, 1, 2, 3].map((l) => h("span", { style: `--c:${LEVEL_HEX[l]}` }, LEVELS[l])),
      h("span", { style: "--c:#c98ef0" }, "نقاط بنفسجية = تصفيق")),
    h("div", { class: "lane-title" }, h("span", {}, "الأغنية الأصلية — اسحب على أي جزء عشان تقصه أو تسكّت فيه الدف"),
      h("span", {}, "المخطط بالأحمر = مقصوص")),
    h("div", { class: "canvas-wrap markable", id: "cv-src" }, h("canvas")),
    laneLegend(!!(job.analysis && job.analysis.perc_runs)),
    marksPanel(true),
    h("div", { class: "lane-title" }, h("span", {}, "المقاطع — اضغط على أي مقطع لتغيير الدف فيه"), h("span", {}, `${res.sections ? res.sections.length : 0} مقطع`)),
    h("div", { class: "sections-list", id: "sections-list" }));
  const side = h("div", { class: "side" }, mixerCard(), rearrangeCard(job), downloadCard(job));
  root.append(h("div", { class: "grid-res" }, player, side));
  renderSectionsList(job);

  const seekFrom = (wrap, e, lane) => {
    const r = wrap.getBoundingClientRect();
    const t = ((e.clientX - r.left) / r.width) * wrap._dur;
    const p = state.player; if (!p || !p.dur) return;
    p.seek(lane === "result" ? t : srcToOut(t, res.runs));
  };
  $("#cv-out").addEventListener("click", (e) => seekFrom($("#cv-out"), e, "result"));
  makeMarkable($("#cv-src"), (t) => { const p = state.player; if (p && p.dur) p.seek(srcToOut(t, res.runs)); });
  renderMarksList();
  $("#cv-out").addEventListener("dblclick", (e) => {
    const wrap = $("#cv-out"), r = wrap.getBoundingClientRect();
    const t = ((e.clientX - r.left) / r.width) * wrap._dur;
    const s = res.sections.find((s) => s.out_t0 !== null && t >= s.out_t0 && t < s.out_t1);
    if (s) editSection(s, e.clientX, e.clientY);
  });
}

function renderSectionsList(job) {
  const list = $("#sections-list"); if (!list) return;
  list.innerHTML = "";
  for (const s of job.result.sections) {
    const ov = state.overrides[s.id];
    const lv = ov && ov.level !== undefined ? ov.level : s.level;
    const claps = ov && ov.claps !== undefined ? ov.claps : s.claps;
    const tm = s.out_t0 !== null && s.out_t0 !== undefined ? `${fmt(s.out_t0)}–${fmt(s.out_t1)}` : "مقصوص بالكامل";
    let extra = "";
    if (s.trimmed_bars) extra = ` · قُص ${s.trimmed_seconds ? Math.round(s.trimmed_seconds) + "ث" : s.trimmed_bars + " مازورة"}`;
    if (s.user_cut_seconds >= 1) extra += ` · ✂ قصّيت ${Math.round(s.user_cut_seconds)}ث`;
    if (s.user_silent_seconds >= 1) extra += ` · 🔇 بدون دف ${Math.round(s.user_silent_seconds)}ث`;
    const item = h("div", { class: "sec-item" + (ov ? " edited" : ""), style: `--c:${LEVEL_HEX[lv]}` },
      h("span", { class: "sw" }),
      h("span", {}, h("b", {}, s.name), " · ", LEVELS[lv], claps ? " · 👏" : "", extra),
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
    h("h4", {}, s.name),
    h("div", { class: "muted" }, s.t0 !== null && s.t0 !== undefined ? `${fmt(s.t0)}–${fmt(s.t1)} من الأغنية الأصلية` : ""),
    h("div", { class: "lbl muted", style: { marginTop: "10px" } }, `شدة الدف (التلقائي: ${LEVELS[s.auto_level !== undefined ? s.auto_level : s.level]})`),
    segControl([["0", "بدون"], ["1", "هادي"], ["2", "متوسط"], ["3", "حماسي"]], String(cur.level), (v) => { cur.level = +v; touched.level = true; }),
    h("label", { class: "check" }, h("input", { type: "checkbox", checked: cur.claps, onchange: (e) => { cur.claps = e.target.checked; touched.claps = true; } }), "تصفيق في هذا المقطع"),
    s.gap ? h("div", {}, h("div", { class: "lbl muted", style: { marginTop: "8px" } }, `السكتة${s.trimmed_bars ? ` (انقص منها ${Math.round(s.trimmed_seconds || 0)} ث)` : ""}`),
      segControl([["auto", "تلقائي"], ["fill", "يكمّلها الدف"], ["trim", "تنقص"]], cur.gap, (v) => { cur.gap = v; touched.gap = true; })) : "",
    h("div", { class: "row" },
      state.overrides[s.id] ? h("button", { class: "btn small ghost", onclick: () => { delete state.overrides[s.id]; closePop(); afterOverride(); } }, "رجّع التلقائي") : "",
      h("button", { class: "btn small ghost", onclick: closePop }, "إلغاء"),
      h("button", { class: "btn small primary", onclick: () => {
        const o = {};
        if (touched.level) o.level = cur.level;
        if (touched.claps) o.claps = cur.claps;
        if (touched.gap && s.gap && cur.gap !== "auto") o.gap = cur.gap;
        if (Object.keys(o).length) state.overrides[s.id] = o; else delete state.overrides[s.id];
        closePop(); afterOverride();
      } }, "حفظ")));
  pop.classList.remove("hidden");
  const r = pop.getBoundingClientRect();
  pop.style.left = Math.max(10, Math.min(window.innerWidth - r.width - 10, x - r.width / 2)) + "px";
  pop.style.top = Math.max(80, Math.min(window.innerHeight - r.height - 10, y + 12)) + "px";
}
function closePop() { $("#popover").classList.add("hidden"); $$(".markable").forEach((w) => { w._sel = null; }); }
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closePop();
  if (e.code === "Space" && $("#tab-studio").classList.contains("active") && !e.target.matches("input, select, textarea, button")) {
    const p = markViewOn() ? state.voice : !$("#result-view").classList.contains("hidden") ? state.player : null;
    if (p) { e.preventDefault(); if (p.dur) p.playing ? p.pause() : p.play(); }
  }
});
document.addEventListener("mousedown", (e) => { const pop = $("#popover"); if (!pop.classList.contains("hidden") && !pop.contains(e.target) && !e.target.closest(".sec-item") && !e.target.closest("#cv-out")) closePop(); });
function afterOverride() {
  renderSectionsList(state.job);
  const n = Object.keys(state.overrides).length;
  const p = $("#pending"); if (p) { p.textContent = n ? `عندك ${n} تعديل على المقاطع — اضغط "طبّق التوزيع"` : ""; p.classList.toggle("hidden", !n); }
}

function mixerCard() {
  const card = h("div", { class: "card" }, h("h3", {}, "المكساج المباشر"));
  for (const [n, label] of [["vocals", "الصوت"], ["daf", "الدف"], ["claps", "التصفيق"]]) {
    const val = h("span", { class: "val" }, `${state.gains[n] > 0 ? "+" : ""}${state.gains[n]} dB`);
    const mute = h("button", { class: "mute", title: "كتم" }, "M");
    const input = h("input", { type: "range", min: -24, max: 6, step: 0.5, value: state.gains[n] });
    input.addEventListener("input", () => { state.gains[n] = +input.value; val.textContent = `${input.value > 0 ? "+" : ""}${input.value} dB`; state.player && state.player.applyGains(); });
    input.addEventListener("dblclick", () => { input.value = 0; input.dispatchEvent(new Event("input")); });
    mute.addEventListener("click", () => { state.muted[n] = !state.muted[n]; mute.classList.toggle("on", state.muted[n]); state.player && state.player.applyGains(); });
    card.append(h("div", { class: "fader" }, h("span", {}, label), input, val, mute));
  }
  card.append(h("div", { class: "muted mini" }, "التغيير يُسمع فوراً، ويُطبّق على التحميل. (دبل كلك يرجّع الصفر)"));
  card.append(h("div", { class: "muted mini hidden", id: "mixer-note" }, "الأغنية طويلة: المعاينة للنسخة الجاهزة، والمكساج يُطبّق عند التحميل."));
  return card;
}

function rearrangeCard(job) {
  const st = Object.assign({}, job.result.settings || job.settings || {});
  const cur = Object.assign({ mood: "auto", meter: "auto", style: "auto", claps: "auto", silence: "auto", family: "auto", kit: "auto", clap_sound: "auto", intro: "auto", intro_bars: 2, mawwal: "silent", follow: "auto", edges: "trim" }, st, { beat_shift: st.beat_shift || 0 });
  delete cur.overrides; delete cur.marks;
  // made before the daf had soul: it played the same bar all song long; the next apply adds the soul
  const beforeSoul = (job.result.engine || 0) < 6;
  cur.variation = st.variation === "steady" && !beforeSoul ? "steady" : "soul";
  state.cur = cur;
  const card = h("div", { class: "card re-settings" }, h("h3", {}, "تعديل التوزيع"));
  const fam = h("select", { onchange: (e) => (cur.family = e.target.value) }); familyOptions(fam, cur.family);
  const kit = h("select", { onchange: (e) => (cur.kit = e.target.value) }); kitOptions(kit, cur.kit); cur.kit = kit.value;
  const kitNow = () => (cur.kit !== "auto" ? cur.kit : job.result.kit);
  const an = job.analysis || {};
  const barSec = an.bpm ? (60 * (an.meter || 4)) / an.bpm : null;
  const firstSung = (job.result.sections || []).find((x) => !["intro", "gap", "outro"].includes(x.kind));
  const opensFree = !!firstSung && (firstSung.kind === "free" || firstSung.kind === "quiet");
  card.append(
    group("الأغنية",
      choice("mood", cur, "muted"),
      setting("المقدمة", introControl(cur, barSec, opensFree), "muted"),
      an.orig_perc ? choice("follow", cur, "muted") : null,
      (an.edge_lead || 0) + (an.edge_tail || 0) > 1 ? choice("edges", cur, "muted") : null),
    group("الدف",
      choice("style", cur, "muted"),
      choice("variation", cur, "muted"),
      beforeSoul ? h("div", { class: "muted mini soul-note" }, "هذي النسخة انعملت قبل «فيه روح» (الدف فيها نفس المازورة). الضغط على «طبّق التوزيع» تحت يعطيها روح.") : null,
      setting(`وزن الإيقاع (الحالي: ${an.compound ? "سداسي" : "رباعي"})`,
        hinted(SETTINGS_UI.meter.options.map((o) => [o[0], o[1], o[0] === (st.meter || "auto") ? o[2]
          : o[2] + ". التغيير يعيد حساب الإيقاع من جديد (ياخذ دقيقة تقريباً)"]), cur.meter, (v) => (cur.meter = v)), "muted"),
      setting(`الإيقاع (الحالي: ${job.result.family_name || job.result.family})`, fam, "muted"),
      setting("صوت الدف", kit, "muted")),
    group("التصفيق",
      choice("claps", cur, "muted"),
      setting(`صوت التصفيق${job.result.clap_name ? ` (الحالي: ${job.result.clap_name})` : ""}`, clapPicker(cur, kitNow), "muted")),
    group("السكتات", choice("silence", cur, "muted")));
  const sv = h("b", {}, String(cur.beat_shift));
  card.append(h("div", { class: "setting" }, h("label", { class: "lbl muted" }, "لو الدف طالع متقدّم أو متأخر عن الإيقاع: تحريك بداية المازورة"),
    h("div", { class: "shift" },
      h("button", { class: "btn small", onclick: () => { cur.beat_shift = Math.max(-3, cur.beat_shift - 1); sv.textContent = cur.beat_shift; } }, "− ضربة"),
      sv,
      h("button", { class: "btn small", onclick: () => { cur.beat_shift = Math.min(3, cur.beat_shift + 1); sv.textContent = cur.beat_shift; } }, "+ ضربة"))));
  const n = Object.keys(state.overrides).length;
  card.append(h("div", { class: "pending" + (n ? "" : " hidden"), id: "pending" }, n ? `عندك ${n} تعديل على المقاطع` : ""));
  const bar = h("div", { class: "bar hidden", id: "re-bar" }, h("div"));
  const btn = h("button", { class: "btn primary", id: "re-apply", style: { width: "100%", justifyContent: "center" } }, "طبّق التوزيع");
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
      const settings = Object.assign({}, cur, { overrides: state.overrides, marks: state.marks });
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
        state.plan = null; state.planError = null;
        const keep = state.player ? state.player.time() : 0;
        buildResult(j);
        await loadResultMedia(j, false);
        if (state.player && state.player.dur) { state.player.seek(Math.min(keep, state.player.duration() - 1)); if (keepPlaying) state.player.play(); }
        toast("تم تطبيق التوزيع الجديد ✓");
      });
    } catch (e) { btn.disabled = false; bar.classList.add("hidden"); toast(e.message, true); }
  });
  // a changed setting shows at once on the original-song lane (what will be cut, where the daf plays)
  card.addEventListener("click", (e) => { if (e.target.closest("button") && e.target.closest("button") !== btn) schedulePlan(); });
  card.addEventListener("change", () => schedulePlan());
  card.append(bar, btn);
  return card;
}

function safeName(s) { return (s || "اغنية").replace(/[\\/:*?"<>|]+/g, " ").trim().slice(0, 80); }
async function downloadMix(job, gains, fmtName, suffix, btn) {
  const old = btn.innerHTML; btn.disabled = true; btn.innerHTML = "<span>يجهّز الملف…</span>";
  try {
    const r = await api.post(`/api/jobs/${job.id}/mix`, { gains, format: fmtName });
    const a = h("a", { href: `/api/jobs/${job.id}/file/${r.file}?download=${encodeURIComponent(safeName(job.name) + " - " + suffix + "." + fmtName)}` });
    document.body.append(a); a.click(); a.remove();
  } catch (e) { toast(e.message, true); }
  btn.disabled = false; btn.innerHTML = old;
}
function downloadCard(job) {
  const card = h("div", { class: "card" }, h("h3", {}, "التحميل"));
  const dl = h("div", { class: "dl" });
  const cur = () => { const g = {}; for (const n of ["vocals", "daf", "claps"]) g[n] = state.muted[n] ? -100 : state.gains[n]; return g; };
  const mk = (label, sub, fn) => { const b = h("button", { class: "btn" }, h("span", {}, label), h("small", {}, sub)); b.addEventListener("click", () => fn(b)); return b; };
  dl.append(
    mk("النسخة النهائية بالدف", "MP3 320", (b) => downloadMix(job, cur(), "mp3", "بالدف", b)),
    mk("النسخة النهائية بجودة عالية", "WAV", (b) => downloadMix(job, cur(), "wav", "بالدف", b)),
    mk("الصوت فقط — بدون موسيقى وبدون دف", "MP3", (b) => downloadMix(job, { vocals: 0, daf: -100, claps: -100 }, "mp3", "بدون موسيقى", b)),
    mk("الدف والتصفيق فقط", "MP3", (b) => downloadMix(job, { vocals: -100, daf: state.gains.daf, claps: state.gains.claps }, "mp3", "دف فقط", b)));
  if (job.has_video) {
    dl.append(mk("فيديو بالصوت الجديد", "MP4", async (b) => {
      b.disabled = true; const old = b.innerHTML; b.innerHTML = "<span>يجهّز الفيديو…</span>";
      try {
        await api.post(`/api/jobs/${job.id}/video`);
        watchJob(job.id, (j, err) => {
          b.disabled = false; b.innerHTML = old;
          if (err) return;
          const a = h("a", { href: `/api/jobs/${job.id}/file/render/video.mp4?download=${encodeURIComponent(safeName(job.name) + " - بالدف.mp4")}` });
          document.body.append(a); a.click(); a.remove();
        });
      } catch (e) { b.disabled = false; b.innerHTML = old; toast(e.message, true); }
    }));
  }
  card.append(dl, h("div", { class: "muted mini", style: { marginTop: "8px" } }, "التحميل يستخدم قيم المكساج الحالية، والعلو مضبوط على ‎-14 LUFS."));
  return card;
}

/* ====================================================================== history */
async function renderHistory() {
  const box = $("#history-list"); box.innerHTML = "";
  let jobs = [];
  try { jobs = await api.get("/api/jobs"); } catch (e) { box.append(h("div", { class: "empty" }, e.message)); return; }
  if (!jobs.length) { box.append(h("div", { class: "empty" }, "ما فيه أعمال للحين. ارفع أول أغنية من الاستوديو 🎵")); return; }
  const stName = { done: "جاهز", error: "خطأ", running: "قيد المعالجة", queued: "في الانتظار", marking: "بانتظار تحديدك" };
  for (const j of jobs) {
    const d = new Date(j.created * 1000);
    box.append(h("div", { class: "h-item" },
      h("div", {}, h("b", {}, j.name || j.id), h("span", { class: "muted" }, `${d.toLocaleDateString("ar-SA-u-nu-latn")} ${d.toLocaleTimeString("ar-SA-u-nu-latn", { hour: "2-digit", minute: "2-digit" })}${j.duration ? " · " + fmt(j.duration) : ""}${j.elapsed ? " · استغرق " + Math.round(j.elapsed) + " ث" : ""}`)),
      h("span", { class: "badge " + j.status }, stName[j.status] || j.status),
      h("div", { style: { display: "flex", gap: "6px" } },
        h("button", { class: "btn small", onclick: () => openJob(j.id) }, "فتح"),
        h("button", { class: "btn small ghost", onclick: async () => { if (!confirm("تحذف هذا العمل وملفاته من جهازك؟")) return; try { await api.del(`/api/jobs/${j.id}`); renderHistory(); } catch (e) { toast(e.message, true); } } }, "حذف"))));
  }
}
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
const lp = { ctx: null, master: null, timer: null, btn: null, kitCache: {}, loop: null };
function lctx() {
  if (!lp.ctx) { lp.ctx = new (window.AudioContext || window.webkitAudioContext)(); lp.master = lp.ctx.createGain(); lp.master.gain.value = 0.9; lp.master.connect(lp.ctx.destination); }
  if (lp.ctx.state === "suspended") lp.ctx.resume();
  return lp.ctx;
}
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
  node.connect(lp.master); src.start(when);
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
  if (lp.loop) { try { lp.loop.stop(); } catch { } lp.loop = null; }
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
  let next = ctx.currentTime + 0.08;
  const sched = () => {
    const bar = 240 / (bpm * tempoMul());
    const step = bar / pattern.steps;
    while (next < ctx.currentTime + 0.25) {
      for (const [s, cls, v, off] of pattern.hits) hitSample(kit, cls, next + (s + (off || 0) * 0.8) * step, v);
      next += bar;
    }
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
    const src = ctx.createBufferSource(); src.buffer = buf; src.loop = true;
    src.connect(lp.master); src.start(); lp.loop = src;
  } catch (e) { toast(e.message, true); stopPattern(); }
}
function patternGrid(p) {
  const grid = h("div", { class: "grid16" });
  const spb = p.steps / 4;
  for (const [cls, lab] of [["clap", "تصفيق"], ["tak", "تك"], ["dum", "دم"]]) {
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
    h("div", {}, h("h3", {}, f.name), builtin ? h("div", { class: "desc" }, f.desc) : h("div", { class: "desc" }, `دف حقيقي · ${Math.round(f.bpm)} نبضة بالدقيقة${f.has_claps ? " · مع تصفيق" : ""}`)),
    h("div", { style: { display: "flex", gap: "6px" } },
      ...["dum", "tak", "clap"].map((cls) => h("button", { class: "playbtn", title: { dum: "دم", tak: "تك", clap: "تصفيق" }[cls], onclick: async () => { lctx(); const kid = libKitFor(f); const kit = await kitBuffers(kid, libClap(kid)); hitSample(kit, cls, lp.ctx.currentTime + 0.01, 1); } }, { dum: "د", tak: "ت", clap: "👏" }[cls])))));
  const chips = h("div", { class: "chips" });
  if (!builtin) chips.append(chip("", `${Math.round(bpm)} BPM`), chip("", FEEL_NAMES[f.feel] || ""), chip("طابع", CHAR_NAMES[f.character] || ""), chip("", f.has_claps ? "فيه تصفيق" : "بدون تصفيق"), chip("ضربات", strokes.toLocaleString("en")));
  else chips.append(chip("", FEEL_NAMES[f.feel] || ""), chip("", "يُعزف بدف حقيقي"));
  card.append(chips);
  for (const lv of ["1", "2", "3"]) {
    const list = (f.patterns[lv] || []).slice(0, builtin ? 1 : 2);
    list.forEach((p, i) => {
      const playPat = h("button", { class: "playbtn", title: "شغّل الإيقاع بالطقم", html: ICON_PLAY });
      playPat.addEventListener("click", () => playPattern(playPat, p, bpm, libKitFor(f)));
      const head = h("div", { class: "pat-head" },
        h("span", { class: "lv", style: `--c:${LEVEL_HEX[+lv]}` }, LEVELS[+lv]),
        h("span", { class: "muted mini" }, lv === "2" && !builtin ? `النمط الأساسي · يتكرر ${p.count} مرة` : p.derived ? "نسخة من النمط الأساسي" : p.count ? `من الأغنية · يتكرر ${p.count} مرة` : ""),
        h("span", { class: "sp" }), playPat);
      if (p.loop) {
        const playOrig = h("button", { class: "playbtn", title: "اسمع الدف الأصلي من الأغنية", html: ICON_LOOP });
        playOrig.addEventListener("click", () => playLoop(playOrig, p.loop, bpm));
        head.append(playOrig);
      }
      card.append(h("div", { class: "pat" }, head, patternGrid(p)));
    });
  }
  return card;
}
function clapCard(c) {
  const once = h("button", { class: "playbtn", title: "تصفيقة وحدة", html: "👏" });
  once.addEventListener("click", async () => { lctx(); const kit = await kitBuffers(state.lib.default_kit, c.id); clapHit(kit, lp.ctx.currentTime + 0.01, 1); });
  const row = h("button", { class: "playbtn", title: "اسمع تصفيق متواصل", html: ICON_PLAY });
  row.addEventListener("click", () => previewClaps(row, state.lib.default_kit, c.id));
  const isDef = c.id === state.lib.default_clap;
  return h("div", { class: "card fam clap-card" },
    h("div", { class: "fam-top" },
      h("div", {}, h("h3", {}, c.name), h("div", { class: "desc" }, c.desc || "")),
      h("div", { style: { display: "flex", gap: "6px" } }, once, row)),
    h("div", { class: "chips" }, chip("", `${c.samples.length} تصفيقات مسجّلة`), isDef ? chip("", "الأساسي") : null));
}
function renderLibrary() {
  if (!state.lib) return;
  if (!$("#lib-kit").options.length) kitOptions($("#lib-kit"), "auto", "دف كل إيقاع (حقيقي)");
  if (!$("#lib-clap").options.length) clapOptions($("#lib-clap"), "auto", "تصفيق كل طقم");
  const cg = $("#clap-grid"); cg.innerHTML = "";
  for (const c of state.lib.claps || []) cg.append(clapCard(c));
  const fg = $("#fam-grid"); fg.innerHTML = "";
  for (const f of state.lib.families) fg.append(famCard(f));
  const bg = $("#builtin-grid"); bg.innerHTML = "";
  for (const f of state.lib.builtin) bg.append(famCard(f, true));
  const nPat = state.lib.families.reduce((a, f) => a + ["1", "2", "3"].reduce((b, l) => b + (f.patterns[l] || []).length, 0), 0);
  const nStrokes = state.lib.families.reduce((a, f) => a + (f.strokes ? f.strokes.dum + f.strokes.tak + f.strokes.clap : 0), 0);
  $("#fam-count").textContent = `(${state.lib.families.length} أغنية · ${nPat} إيقاع · ${nStrokes.toLocaleString("en")} ضربة محللة)`;
}
$("#lib-tempo").addEventListener("input", (e) => {
  const v = +e.target.value; $("#lib-tempo-val").textContent = v === 1 ? "الأصلية" : `×${v.toFixed(2)}`;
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

/* ====================================================================== init */
async function init() {
  buildUploadSettings();
  pollStatus();
  try {
    state.lib = await api.get("/api/library");
    buildUploadSettings();
    $("#lib-sub").textContent = `ضربات دف وتصفيق حقيقية مستخرجة من ${state.lib.families.length} أغنية، مع ${state.lib.builtin.length} إيقاعات عربية أساسية تُعزف بنفس الدف الحقيقي — بدون أي مؤثرات.`;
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
