/* Rolekeel desktop interface: a thin layer over the local API (server.py, service.py).
 *
 * Everything from the API is untrusted text. It reaches the page only through el() / textContent, and a URL
 * becomes a link only through safeLink().
 *
 * To add a screen: write `async function myScreen(ctx)` that returns an array of nodes, and add one entry to
 * SCREENS. ctx.arg is the part of the address after the screen id, ctx.overview is /api/overview, and
 * ctx.onDirty(fn) registers an "has unsaved input" check.
 * ctx.keep(name, take) and ctx.kept(name) carry typed input over a redraw of the same screen: take() returns what to
 * put back (undefined when nothing was typed), and ctx.saved(...names) forgets it once it has been saved. */
"use strict";

/* ------------------------------------------------------------------------------------------------ token */
const TOKEN_KEY = "rolekeel-token";
let token = "";

/* The secret arrives as the address's fragment. Routes look like "#/today", so the two cannot be confused. */
function takeToken() {
  const fragment = location.hash.slice(1);
  if (fragment && !fragment.startsWith("/")) {
    sessionStorage.setItem(TOKEN_KEY, fragment);
    history.replaceState(null, "", location.pathname);
  }
  token = sessionStorage.getItem(TOKEN_KEY) || "";
}

/* ------------------------------------------------------------------------------------------------ DOM */
function el(tag, props, ...children) {
  const node = document.createElement(tag);
  let value;
  for (const [key, given] of Object.entries(props || {})) {
    if (given === undefined || given === null || given === false) continue;
    if (key === "class") node.className = given;
    else if (key === "text") node.textContent = given;
    else if (key === "value") value = given;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), given);
    else node.setAttribute(key, given === true ? "" : given);
  }
  add(node, children);
  if (value !== undefined) node.value = value; // after type and children are in place
  return node;
}

function add(node, children) {
  for (const child of children.flat(Infinity)) {
    if (child === undefined || child === null || child === false || child === "") continue;
    node.append(child instanceof Node ? child : String(child));
  }
  return node;
}

const $ = (id) => document.getElementById(id);
const card = (title, ...body) => el("section", { class: "card" }, title && el("h2", { text: title }), body);
const muted = (text) => el("p", { class: "muted", text });
const empty = (...body) => el("div", { class: "empty" }, body);
const list = (items) => el("ul", null, items.map((item) => el("li", { class: "wrap" }, item)));
const link = (route, text) => el("a", { href: "#/" + route, text });
const vacancyRoute = (id) => "vacancy/" + encodeURIComponent(id);
const vacancyLink = (id, text) => link(vacancyRoute(id), text);

function safeLink(url, text) {
  const value = String(url || "");
  if (!/^https?:\/\//i.test(value)) return value ? el("span", { class: "wrap", text: value }) : null;
  return el("a", { href: value, target: "_blank", rel: "noopener noreferrer", class: "wrap", text: text || value });
}

const TONES = new Map(Object.entries({
  ELIGIBLE: "good", REVIEW: "warn", BLOCKED: "bad",
  "verified open": "good", "open when last checked": "warn", closed: "bad", inaccessible: "warn",
  NEW: "good", ALREADY_APPLIED: "bad", PREVIOUSLY_REJECTED: "bad", NEEDS_REVIEW: "warn",
  offer: "good", interview: "good", assessment: "good", rejected: "bad",
}));
const badge = (value, text, tone) => value
  ? el("span", { class: "badge " + (tone ?? TONES.get(value) ?? ""), text: text || String(value).replace(/_/g, " ") })
  : null;

/* While the stored postings are still being read (first start, or after a change of profile or rules) a list shows what is
   read, says how far the reading is, and draws itself again until it is done. */
function readingNote(reading) {
  return reading && reading.active ? el("p", { class: "muted", role: "status", id: "reading", text: reading.line }) : null;
}
let readingTimer;
function watchReading(reading, screen) {
  clearTimeout(readingTimer);
  if (reading && reading.active) {
    readingTimer = setTimeout(() => { if (route().screen.id === screen && !unsaved()) refresh(); }, 2000);
  }
}

function table(columns, rows) {
  return el("div", { class: "table-box" }, el("table", null,
    el("thead", null, el("tr", null, columns.map((name) => el("th", { scope: "col", text: name })))),
    el("tbody", null, rows.map((cells) =>
      el("tr", null, cells.map((cell, i) => el("td", { "data-label": columns[i] }, el("div", null, cell))))))));
}

function facts(pairs) {
  return el("dl", { class: "facts" }, pairs.filter(([, value]) => value !== null && value !== undefined && value !== "")
    .map(([name, value]) => [el("dt", null, name), el("dd", null, value)]));
}

let fieldNumber = 0;
function field(label, control, help, extraClass) {
  control.id = control.id || "f" + (++fieldNumber);
  const note = help ? el("small", { id: control.id + "-help", text: help }) : null;
  if (note) control.setAttribute("aria-describedby", note.id);
  return el("div", { class: "field " + (extraClass || "") }, el("label", { for: control.id, text: label }), control, note);
}
const input = (props) => el("input", { type: "text", ...props });
const select = (options, value, props) => el("select", { ...props, value },
  options.map((o) => {
    const [val, text] = Array.isArray(o) ? o : [o, o];
    return el("option", { value: val, text });
  }));

/* ------------------------------------------------------------------------------------------------ messages */
function message(text, kind) {
  const box = el("div", { class: "message " + (kind || "ok"), role: kind === "error" ? "alert" : "status" },
    el("span", { text }),
    el("button", { type: "button", class: "quiet", text: "Close", "aria-label": "Close message", onclick: () => box.remove() }));
  const area = $("messages");
  for (const old of [...area.children]) if (old.textContent === box.textContent) old.remove();
  while (area.children.length > 2) area.firstChild.remove();
  area.append(box);
  box.scrollIntoView({ block: "nearest" });
}
/* The data folder refuses reading or writing: one message with the real folder, and the way out. */
function otherDataFolderButton(then) {
  return actionButton("Choose another data folder", async () => {
    const r = await api("/api/storage/choose", { purpose: "data" });
    if (!r.chosen) return;
    message("Answer the question Rolekeel has opened on your screen.");
    const done = await api("/api/storage/move", {});
    $("messages").replaceChildren();
    message("Rolekeel now uses " + done.data + ". The old folder was kept. " + (done.schedule || ""));
    if (then) await then();
    else await refresh();
  }, { class: "primary" }, "Choosing");
}

/* A message that tells you to open a screen gets the button for it. */
const WAYS = [[/\bOpen CV\b/, "cv", "Open CV"], [/\bopen the profile\b|\bOpen Profile\b/i, "profile", "Open Profile"]];

function fail(error) {
  const way = error && !error.folder && WAYS.find(([pattern]) => pattern.test(error.message || ""));
  if (way) {
    const box = el("div", { class: "message error", role: "alert" },
      el("span", { text: error.message }),
      el("button", { type: "button", class: "primary", text: way[2], onclick: () => { box.remove(); go(way[1]); } }),
      el("button", { type: "button", class: "quiet", text: "Close", "aria-label": "Close message", onclick: () => box.remove() }));
    const area = $("messages");
    for (const old of [...area.children]) if (old.textContent === box.textContent) old.remove();
    area.append(box);
    box.scrollIntoView({ block: "nearest" });
    return;
  }
  if (!error || !error.folder) return message((error && error.message) || String(error), "error");
  const box = el("div", { class: "message error", role: "alert" },
    el("span", { text: error.message }), otherDataFolderButton(),
    el("button", { type: "button", class: "quiet", text: "Close", "aria-label": "Close message", onclick: () => box.remove() }));
  const area = $("messages");
  for (const old of [...area.children]) if (old.textContent === box.textContent) old.remove();
  area.append(box);
  box.scrollIntoView({ block: "nearest" });
}

/* A yes/no question in the app's own box, "Cancel" preselected -> Promise of true or false. */
function ask(text, yes, ...extra) {
  return new Promise((resolve) => {
    const done = (answer) => { box.close(); box.remove(); resolve(answer); };
    const no = el("button", { type: "button", text: "Cancel", onclick: () => done(false) });
    const box = el("dialog", { class: "ask", "aria-label": "Please confirm", oncancel: (event) => { event.preventDefault(); done(false); } },
      el("p", { class: "wrap", text }), extra,
      el("div", { class: "row" }, no, el("button", { type: "button", class: "primary", text: yes || "OK", onclick: () => done(true) })));
    document.body.append(box);
    box.showModal();
    no.focus();
  });
}

/* ------------------------------------------------------------------------------------------------ wording */
/* Some messages from the program are worded for its command line or name its files. Say them for this window.
   Used for the program's own messages only, never for a posting, a document or anything you typed. */
const WORDING = [
  [/profile\.toml still describes/g, "Your profile still describes"],
  [/profile\.toml has not been filled in yet/g, "Your profile has not been filled in yet"],
  [/No documents in documents\/[^/]+\/ \(add at least your CV\)\./g, "No documents yet. Add at least your CV."],
  [/documents\/[^/\s:]+\//g, ""],
  [/was not read: PDF checks need the optional reader \(pip install "rolekeel\[pdf\]"\)/g, "was not read: this copy of Rolekeel cannot read PDF files. Read it yourself"],
  [/\s*\(pip install [^)]*\)/g, ""],
  [/facts\.toml records as/g, "your facts record as"],
  [/your profile lists under never_claim/g, "your profile says never to claim"],
  [/\s*See: rolekeel list/g, ""],
  [/Use --replace to overwrite\./g, "Use \"Replace the draft\"."],
  [/\s*See docs\/CONFIGURATION\.md, or run: rolekeel facts --start/g, " Open CV and press \"Start from my profile\", or fill in from a CV you already have."],
  [/No sources\.toml in your workspace\.[\s\S]*/g, "No job sources yet. Add one under Sources."],
  [/open the posting yourself and use --seen open\|closed/g, "open the posting yourself, then use \"I saw it open\" or \"I saw it closed\""],
  [/Open Rolekeel from the address it printed\./g, "This window is no longer connected. Close it and start Rolekeel again."],
  [/The terminal shows the detail\./g, "If this repeats, close Rolekeel and start it again."],
  [/correct it in the text editor first/g, "correct it under Advanced first"],
  [/Install Rolekeel first[\s\S]*/g, "Daily runs need the installed version of Rolekeel."],
  [/Settle first: /g, "Settle first: "],
  [/\[\[(\w+)\]\]/g, "$1"],
  [/(?:profile\.toml: |Profile: )?language level for (\w+) must be one of: .*/g,
    (all, name) => "Choose a level for " + name[0].toUpperCase() + name.slice(1) + "."],
  [/profile\.toml: /g, "Profile: "],
  [/profile\.toml(?!\.bak)/g, "your profile"],
  [/sources\.toml/g, "your sources file"],
  [/facts\.toml/g, "your facts file"],
  [/tracker\.json/g, "your application records file"],
  [/discovery\.json/g, "the search records file (discovery.json)"],
];
const plain = (text) => WORDING.reduce((t, [from, to]) => t.replace(from, to), String(text ?? ""));
const plainAll = (items) => items.map(plain);

/* ------------------------------------------------------------------------------------------------ API */
async function api(path, body) {
  const options = { headers: { "X-Rolekeel-Token": token } };
  if (body !== undefined) {
    options.method = "POST";
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  let response, data;
  try {
    response = await fetch(path, options);
    data = await response.json();
  } catch (error) {
    throw new Error("Rolekeel did not answer. If it was closed, close this window and start Rolekeel again.");
  }
  if (!response.ok) {
    const failure = new Error(data.folder ? data.error : plain(data.error || "The request failed (" + response.status + ")."));
    if (data.folder) failure.folder = data.folder; // the real path must reach the person as it is, never reworded
    throw failure;
  }
  return data;
}

/* Run an action with its button disabled, showing any error. */
async function busy(button, label, action) {
  if (button.disabled) return;
  const before = button.textContent;
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  if (label) button.textContent = label;
  $("messages").replaceChildren();
  working++;
  try {
    await action();
  } catch (error) {
    fail(error);
  } finally {
    working--;
    sync(); // a refusal often means that the screen is out of date
    button.disabled = false;
    button.removeAttribute("aria-busy");
    button.textContent = before;
  }
}

/* A button that does something with the API. */
function actionButton(text, action, props, working) {
  const node = el("button", { type: "button", text, ...props });
  node.addEventListener("click", () => busy(node, working || "Working", action));
  return node;
}

function form(submitText, onSubmit, children, props) {
  const button = el("button", { type: "submit", class: "primary", text: submitText, ...props });
  return el("form", {
    onsubmit: (event) => { event.preventDefault(); busy(button, "Working", onSubmit); },
  }, children, el("div", { class: "row" }, button));
}

function readBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1] || "");
    reader.onerror = () => reject(new Error("The file could not be read."));
    reader.readAsDataURL(file);
  });
}

async function readUtf8(file) {
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer());
  } catch (error) {
    throw new Error("The file could not be read as UTF-8 text. Save it as UTF-8 (in a spreadsheet: \"CSV UTF-8\").");
  }
}

const today = () => {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
};
const plural = (n, word, many) => n + " " + (n === 1 ? word : many || word + "s");

/* ------------------------------------------------------------------------------------------------ router */
const SCREENS = [
  { id: "today", title: "Today", render: todayScreen },
  { id: "welcome", title: "Guided setup", render: welcomeScreen, parent: "profile" }, // no entry in the sidebar
  { id: "vacancies", title: "Vacancies", render: vacanciesScreen },
  { id: "vacancy", title: "Vacancy", render: vacancyScreen, parent: "vacancies" }, // no entry in the sidebar
  { id: "review", title: "Review and approve", render: reviewScreen, parent: "vacancies" },
  { id: "applications", title: "Applications", render: applicationsScreen },
  { id: "insights", title: "Insights", render: insightsScreen },
  { id: "skills", title: "Skills", render: skillsScreen },
  { id: "cv", title: "CV", render: cvScreen },
  { id: "profile", title: "Profile", render: profileScreen },
  { id: "sources", title: "Sources", render: sourcesScreen },
  { id: "data", title: "Your data", render: dataScreen },
  { id: "about", title: "About", render: aboutScreen },
];

/* ------------------------------------------------------------------------------------------------ About */
/* The licence texts, as text only. Nothing here asks for acceptance or restricts the program. */
async function aboutScreen(ctx) {
  const about = await api("/api/about");
  return [heading("About"), card("Rolekeel " + ctx.overview.version,
    el("p", { class: "wrap", text: "Copyright (c) 2026 Bilal Ahmed Khanzada, for the parts in which copyright exists and is held by him." }),
    el("p", { class: "wrap", text: about.status })),
  ...about.documents.map((doc) => card(null, el("details", {}, el("summary", { text: doc.title }),
    el("pre", { class: "wrap", text: doc.text }))))];
}

const state = {
  lane: "", skillLane: "", template: "classic", paper: "", language: "", region: "", profession: "", limit: 25, rows: 200,
  query: { text: "", decision: "", status: "", relevance: "", freshness: "", arrangement: "", sort: "" }, started: false, drafts: new Map(),
  job: null, hideSearch: false, // the background search
  approving: "", kept: null, // an approval that is waiting, and answers kept after "No"
  flash: "", closed: false,
  mail: null, // suggestions from the last look at your e-mail, held in memory only
};
let generation = 0;
let drawn = 0; // the generation that is on screen
let shownStamp = null; // what the data looked like when the screen was drawn
let bannerStamp = null; // and when the banner alone was last brought up to date
let working = 0, syncing = false;
let shownHash = "";
let dirtyChecks = [];
let keepers = new Map(); // name -> take(), for the screen that is shown
let carried = new Map(); // what a redraw is putting back
const saved = (...names) => names.forEach((name) => { keepers.delete(name); carried.delete(name); });
const takeTyped = () => new Map([...carried, ...[...keepers].map(([name, take]) => [name, take()])]
  .filter(([, value]) => value !== undefined));

/* Plain fields: what differs from what the screen drew them with. */
function keepFields(ctx, name, fields) {
  const drawn = Object.fromEntries(Object.entries(fields).map(([key, node]) => [key, node.value]));
  const typed = ctx.kept(name) || {};
  for (const [key, value] of Object.entries(typed)) if (fields[key]) fields[key].value = value;
  ctx.keep(name, () => {
    const now = Object.entries(fields).filter(([key, node]) => node.value !== drawn[key]).map(([key, node]) => [key, node.value]);
    return now.length ? Object.fromEntries(now) : undefined;
  });
}
const unsaved = () => dirtyChecks.some((check) => check());

function route() {
  const [id, ...rest] = location.hash.replace(/^#\/?/, "").split("/");
  const screen = SCREENS.find((s) => s.id === id) || SCREENS[0];
  let arg = rest.join("/");
  try { arg = decodeURIComponent(arg); } catch (error) { /* keep it as written */ }
  return { screen, arg };
}

function go(path) {
  if (location.hash === "#/" + path) refresh();
  else location.hash = "#/" + path;
}

/* navigated: the person moved to another screen (clear messages, focus the heading). Otherwise redraw in place. */
async function render(navigated) {
  if (state.closed) return;
  const mine = ++generation;
  const { screen, arg } = route();
  shownHash = location.hash;
  for (const a of $("nav").children) {
    if (a.dataset.id === (screen.parent || screen.id)) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  document.title = screen.title + " - Rolekeel";
  if (navigated) {
    $("messages").replaceChildren();
    if (state.flash) message(state.flash);
    state.flash = "";
    dirtyChecks = [];
    keepers = new Map();
    carried = new Map();
    $("screen").replaceChildren(muted("Loading."));
  }
  let nodes;
  const checks = [];
  const next = new Map();
  try {
    const overview = await api("/api/overview");
    if (mine !== generation) return;
    chrome(overview);
    // taken before the screen reads its data, so that a change in between is still noticed
    const { stamp } = await api(stampPath());
    if (mine !== generation) return;
    shownStamp = stamp;
    if (!state.started) { // first run: begin with the guided setup
      state.started = true;
      if (!overview.profile_filled && !overview.demo && screen.id === "today" && !overview.problems.length) {
        go("welcome");
        return;
      }
    }
    // read as late as possible: you may go on typing while the program is asked
    let typed = null;
    const kept = (name) => (typed = typed || takeTyped()).get(name);
    nodes = await screen.render({ arg, overview, onDirty: (check) => checks.push(check), kept,
      keep: (name, take) => next.set(name, take), saved });
  } catch (error) {
    if (mine !== generation) return;
    if (error && error.folder) { // nothing can be read from the folder: say so once, and offer the way out
      $("banner").replaceChildren();
      $("screen").replaceChildren(heading(screen.title),
        empty(el("p", { class: "wrap", text: error.message }),
          el("div", { class: "row" }, otherDataFolderButton(), el("button", { type: "button", text: "Try again", onclick: () => render(true) }))));
      drawn = mine;
      return;
    }
    $("screen").replaceChildren(heading(screen.title),
      empty(el("p", { text: "This screen could not be loaded." }),
        el("button", { type: "button", text: "Try again", onclick: () => render(true) })));
    fail(error);
    drawn = mine;
    return;
  }
  if (mine !== generation) return;
  drawn = mine;
  dirtyChecks = checks;
  keepers = next;
  carried = new Map();
  const scroll = window.scrollY;
  const box = el("div", { class: "stack" }, nodes);
  $("screen").replaceChildren(box);
  if (navigated) {
    window.scrollTo(0, 0);
    const h1 = box.querySelector("h1");
    if (h1) h1.focus();
  } else {
    window.scrollTo(0, scroll);
  }
}
const refresh = () => render(false);

/* ---- what is on screen must not outlive what it was drawn from ----------------------------------------------------
 * Checked after every action, failed ones too, when the window comes to the front and every few seconds: another
 * window, a terminal or an editor may have changed a document, which ends an approval. */
const onVacancy = () => ["vacancy", "review"].includes(route().screen.id);
const stampPath = () => "/api/stamp" + (onVacancy() && route().arg ? "?id=" + encodeURIComponent(route().arg) : "");
const dropSuccess = () => { for (const box of $("messages").querySelectorAll(".message.ok")) box.remove(); };

/* A vacancy keeps what you typed over a redraw. Lists are left alone while something on them is unsaved. */
function mayRedraw() {
  if (onVacancy()) return true;
  if (!["today", "vacancies", "applications"].includes(route().screen.id) || searching() || unsaved()) return false;
  return ![...$("screen").querySelectorAll("input[type=file]")].some((node) => node.files.length);
}

async function sync() {
  if (state.closed || !token || working || syncing || state.approving || drawn !== generation || shownStamp === null) return;
  syncing = true;
  try {
    const mine = generation;
    const { stamp } = await api(stampPath());
    if (mine !== generation || working || state.approving || stamp === shownStamp) return;
    if (!mayRedraw()) {
      if (stamp === bannerStamp) return;
      bannerStamp = stamp;
      dropSuccess();
      chrome(await api("/api/overview"));
      return; // the screen's stamp stays old: it is redrawn as soon as it may be
    }
    dropSuccess(); // "Approved." and the like may no longer be true
    if (onVacancy()) forgetDrafts(route().arg);
    const fields = () => [...$("screen").querySelectorAll("input, textarea, select")];
    const at = fields().indexOf(document.activeElement);
    await refresh();
    if (at >= 0) fields()[at]?.focus({ preventScroll: true });
  } catch (error) {
    /* not connected: ping says so */
  } finally {
    syncing = false;
  }
}

/* After a change: say what happened and redraw. */
async function changed(text) {
  message(text);
  await refresh();
}

/* For actions that take a while: do not redraw or report onto another screen the person has since opened. */
function stayingHere() {
  const here = location.hash;
  return () => location.hash === here;
}

function heading(title, ...extra) {
  return el("div", { class: "page-head" }, el("h1", { tabindex: "-1", text: title }), el("div", { class: "row" }, extra));
}

function chrome(overview) {
  $("who").textContent = (overview.profile_filled ? overview.name : "Profile not filled in") + " · version " + overview.version;
  const notes = [...(overview.notices || [])]; // what happened to data of an earlier version
  if (overview.demo) notes.push("Demo workspace: the person and the vacancies are fictional.");
  if (overview.fictional) notes.push("The profile still describes the fictional demo person. Replace it with your own facts.");
  const damaged = overview.damaged || [];
  const named = new Set(damaged.map((d) => d.message));
  notes.push(...plainAll(overview.problems.filter((text) => !named.has(text))));
  const refused = overview.folder_problem
    ? [el("div", { class: "banner wrap" }, el("p", { class: "wrap", text: overview.folder_problem }),
        el("p", { class: "wrap muted", text: "What can be read is shown; nothing can be saved until this is solved." }),
        otherDataFolderButton())]
    : [];
  $("banner").replaceChildren(...refused, ...notes.map((text) => el("div", { class: "banner wrap", text })), ...damaged.map(damagedBanner));
}

/* A record of the data folder that cannot be read: say what recovering costs, and offer it. */
function damagedBanner(item) {
  return el("div", { class: "banner wrap" }, el("p", { class: "wrap", text: item.message }),
    item.can_recover ? actionButton("Recover this file", async () => {
      message("Answer the question Rolekeel has opened on your screen.");
      const done = await api("/api/storage/recover", { name: item.name });
      await changed(done.message);
    }, null, "Waiting") : null);
}

/* ------------------------------------------------------------------------------------------------ Today */
/* The shortlist's next step is written for the command line; say it for this window. */
function nextStep(item) {
  const text = String(item.next || "");
  if (/^(Check it is still open|Find the posting)/.test(text)) {
    if (!item.checkable) return "Check that it is still open: look at the posting, then record what you saw on the vacancy page.";
    return "Check that it is still open: open the vacancy and use \"Check now\", or record what you saw on the posting.";
  }
  if (/^Put your CV/.test(text)) return "Open the vacancy and add your CV.";
  if (/^rolekeel /.test(text)) return "Open the vacancy, then review and approve your documents.";
  return plain(text);
}

/* ---- the background search: it keeps running while you use the window, and is picked up again after a reload */
let polling = 0;

function sourceName(key) {
  const [kind, ...rest] = String(key).split(":");
  let board = rest.join(":");
  if (kind === "file") board = board.split(/[\\/]/).pop();
  return board ? board + " (" + kind + ")" : kind;
}

function renderJob() {
  const job = state.job;
  if (!job || !job.running) {
    $("job").replaceChildren();
    return;
  }
  let box = $("job").firstElementChild;
  if (!box) {
    box = el("section", { class: "card hint job" }, el("p", { role: "status" }),
      el("progress", { "aria-label": "Sources read" }),
      el("div", { class: "row" }, el("button", { type: "button", class: "quiet", text: "Stop the search", onclick: stopSearch }),
        el("span", { class: "muted", text: "What was read so far is kept; the next search goes on from there." })));
    $("job").replaceChildren(box);
  }
  const [text, bar_, stop] = box.children;
  const judging = job.phase === "judging";
  const counting = job.count ? ", " + plural(job.count, "posting") + (judging ? " read, now being compared with your titles and profile (a long list can take a minute or two)" : " read so far") : "";
  text.textContent = job.cancelling
    ? (judging ? "Finishing the postings already read" : "Stopping the search after the page being read") + (job.current ? " from " + sourceName(job.current) : "") + ". Nothing already read is lost."
    : "Finding new jobs: " + (job.current ? "reading " + sourceName(job.current) + " " : "")
      + "(" + Math.min(job.done + 1, job.total) + " of " + job.total + ")" + counting + ". A large source is read page by page and slowly, "
      + "which can take a minute or two. You can keep using the window.";
  stop.querySelector("button").disabled = !!job.cancelling;
  bar_.max = Math.max(1, job.total);
  bar_.value = job.done;
}

async function stopSearch() {
  try {
    state.job = await api("/api/discovery/cancel", {});
    renderJob();
  } catch (error) { fail(error); }
}

/* Redraw a screen that shows search results, unless you are typing on it. */
function refreshResults() {
  const here = route().screen.id;
  if (["today", "vacancies", "sources"].includes(here) && !unsaved()) refresh();
}

function searchFinished(job) {
  const found = job.sources.reduce((n, s) => n + (s.added ? s.added.length : 0), 0);
  const failed = job.sources.filter((s) => s.error).length;
  if (job.error) {
    const failure = new Error(job.folder ? job.error : plain(job.error));
    if (job.folder) failure.folder = job.folder;
    fail(failure);
  }
  else if (job.stopped) {
    const waiting = job.sources.reduce((n, s) => n + (s.waiting || 0), 0);
    message("Stopped: kept " + plural(job.kept, "posting") + " read so far"
      + (found ? ", " + plural(found, "new vacancy", "new vacancies") + " added" : "")
      + (waiting ? ", " + waiting + " waiting for the next search" : "")
      + ". You can start a new search at once.");
  } else {
    message("Finished reading your sources: " + plural(found, "new vacancy", "new vacancies")
      + (failed ? ", " + plural(failed, "source") + " with an error (see Today)" : "") + ".");
  }
  refreshResults();
}

async function pollJob() {
  clearTimeout(polling);
  if (state.closed) return;
  try {
    const job = await api("/api/discovery/status");
    const was = state.job && state.job.running;
    state.job = job;
    renderJob();
    if (job.running) polling = setTimeout(pollJob, 700);
    else if (was) searchFinished(job);
  } catch (error) {
    polling = setTimeout(pollJob, 5000);
  }
}

async function startSearch(everything) {
  state.hideSearch = false;
  const job = await api("/api/discovery/start", { all: everything });
  state.job = job;
  renderJob();
  if (job.running) {
    if (route().screen.id === "today") await refresh();
    polling = setTimeout(pollJob, 500);
  } else {
    searchFinished(job);
  }
}

const searching = () => !!(state.job && state.job.running);

/* A list that was not read to its end, said with numbers. */
function cutLine(cut) {
  if (!cut) return "";
  const n = (x) => x.toLocaleString("en-US");
  if (cut.continues) return "Not all read: this search read " + n(cut.read) + (cut.total ? " of " + n(cut.total) : "")
    + " entries, newest first. The next search goes on from where it stopped.";
  return cut.total ? "List cut off: " + n(cut.read) + " of " + n(cut.total) + " were read, newest first, "
    + n(cut.total - cut.read) + " were not."
    : "List cut off: only the newest " + n(cut.read) + " were read; the source may have more and does not say how many.";
}

/* A source that is off until its terms were shown and you said yes. */
const termsLinks = (terms) => el("p", null, terms.links.map(([text, url]) => [safeLink(url, text), " "]));
const confirmTerms = (terms) => ask(terms.text + " Switch " + terms.name + " on?", "I have read this, switch it on", termsLinks(terms));

/* Some sources ask to be named and linked wherever their vacancies are shown. */
function creditLine(credit) {
  return credit ? el("div", { class: "muted" }, "Vacancy listed by ", safeLink(credit.url, credit.name)) : null;
}

function sourceResult(r) {
  const name = el("strong", { text: sourceName(r.source) });
  if (r.resting_until !== undefined) return [name, ": resting until " + r.resting_until + ", not read." + (r.why ? " (" + r.why + ")" : ""),
    r.added?.length || r.waiting ? " Without a new download: " + (r.added?.length || 0) + " waiting taken in, " + (r.waiting || 0) + " still waiting." : ""];
  if (r.error) return [name, " ", badge("error", "error", "bad"), " " + plain(r.error),
    r.added?.length ? [" Taken in from what was waiting:", list(r.added.map((id) => vacancyLink(id, r.titles?.[id] || id.replace(/-/g, " "))))] : null];
  const parts = [plural(r.listed, "listing"), r.matching + " matching", r.added.length + " new"];
  if (r.duplicate) parts.push(plural(r.duplicate, "duplicate") + " skipped");
  if (r.elsewhere) parts.push(r.elsewhere + " outside the countries you search, skipped");
  if (r.out_of_area) parts.push(r.out_of_area + " too far from your places");
  if (r.by_field) parts.push(r.by_field + " of the new ones not named by your job titles but read as your field");
  if (r.off_target) parts.push(r.off_target + " not the kind of job you asked for");
  if (r.left_out) parts.push(r.left_out + " held back (see Sources)");
  if (r.expired) parts.push(r.expired + " past their closing date");
  if (r.waiting) parts.push(r.waiting + " waiting for a later search (limit)");
  if (r.closed) parts.push(r.closed + " now closed");
  return [name, ": " + parts.join(", ") + ".",
    r.cut ? el("div", { class: "banner", text: cutLine(r.cut) }) : null,
    r.shrunk ? " The board lists far fewer openings than before." : "",
    r.skipped.length ? list(plainAll(r.skipped)) : null,
    r.added.length ? list(r.added.map((id) => vacancyLink(id, r.titles?.[id] || id.replace(/-/g, " ")))) : null];
}

/* ---- first run: the way from nothing to a first application */
const STEPS_KEY = "rolekeel-steps-hidden";

function stepsCard(overview) {
  if (overview.applications || overview.demo || localStorage.getItem(STEPS_KEY)) return null;
  // "found" means a source was read; jobs added by hand or a read that failed do not make it so
  const done = [overview.profile_filled, overview.has_sources || overview.vacancies > 0, Boolean(overview.last_discovery), false, false];
  const current = done.indexOf(false);
  const goButton = (text, path) => el("button", { type: "button", class: "primary", text, onclick: () => go(path) });
  const actions = [
    () => goButton("Start the guided setup", "welcome"),
    () => goButton("Add a job source", "sources"),
    () => overview.has_sources
      ? actionButton("Find new jobs", () => startSearch(false), { class: "primary", disabled: searching() }, "Starting")
      : goButton("Add a job by hand", "vacancies"),
    () => goButton("Open my vacancies", "vacancies"),
  ];
  const steps = [
    ["Set up your profile", "Your facts, which every vacancy is compared with."],
    ["Add job sources", "Guided setup lists public job sources that fit you. You can also paste an employer's careers page, or add single jobs by hand."],
    ["Find your first jobs", "Rolekeel reads your sources and builds a shortlist."],
    ["Add your documents", "Open a job and add your CV, or draft one from your recorded facts."],
    ["Review, approve, send", "Check the package, approve it, then send the application yourself and record it."],
  ];
  const card = el("section", { class: "card hint" }, el("h2", { text: "Getting started" }),
    el("ol", { class: "steps" }, steps.map(([title, help], i) => el("li", { class: i === current ? "current" : "" },
      el("div", null, el("strong", { text: title }), " ", done[i] ? badge("done", "done", "good") : null),
      el("div", { class: "muted", text: help }),
      i === current && actions[i] ? el("div", { class: "row" }, actions[i]()) : null))),
    el("button", { type: "button", class: "quiet", text: "Hide this", onclick: () => { localStorage.setItem(STEPS_KEY, "1"); refresh(); } }));
  card.findInside = current === 2 && overview.has_sources; // the one search button is then in the card, not also above it
  return card;
}

async function todayScreen(ctx) {
  const { overview } = ctx;
  const steps = stepsCard(overview);
  const find = !overview.has_sources
    ? el("button", { type: "button", class: "primary", text: "Add job sources", onclick: () => go("sources") })
    : steps?.findInside ? null // "Find new jobs" is then the button of the step below
    : actionButton("Find new jobs", () => startSearch(false), { class: "primary", disabled: searching() }, "Starting");
  const out = [heading("Today", find), steps];

  if (!overview.profile_filled && overview.demo) {
    out.push(el("p", null, link("profile", "Fill in the profile"), "."));
  }
  out.push(el("p", { class: "muted" },
    plural(overview.vacancies, "vacancy", "vacancies") + " stored · " + plural(overview.applications, "application")
    + " · " + overview.waiting + " waiting for a response · ",
    overview.follow_up ? link("insights/follow-up", overview.follow_up + " to follow up") : "0 to follow up",
    " · sources last read: " + (overview.last_discovery || (overview.last_search && overview.last_search.failed
      ? "never (the search on " + overview.last_search.at.slice(0, 10) + " could not read " + plural(overview.last_search.failed, "source") + ")" : "never"))));
  const lastJob = state.job;
  const cardShown = lastJob && !lastJob.running && !state.hideSearch && (lastJob.sources.length || lastJob.error);
  if (overview.last_search && !cardShown) {
    const n = overview.last_search;
    out.push(el("p", { class: "muted", role: "status" }, el("strong", { text: "Last search" }), " (" + n.at + (n.stopped ? ", stopped by you" : "") + "): read " + plural(n.read, "posting")
      + ", " + n.new + " new, " + n.matched + " matched your titles"
      + (n.failed ? ", " + plural(n.failed, "source") + " could not be read" : "") + (n.resting ? ", " + plural(n.resting, "source") + " resting" : "") + "."));
  }

  const job = state.job;
  if (job && !job.running && !state.hideSearch && (job.sources.length || job.error)) {
    const resting = job.sources.some((r) => r.resting_until !== undefined && !r.why); // one with a "why" stays unread
    out.push(card("Last search",
      job.error ? el("p", { text: plain(job.error) }) : null,
      job.stopped ? el("p", { text: "Stopped by you: " + plural(job.kept, "posting") + " read so far were kept. The next search compares the rest." }) : null,
      job.sources.length ? list(job.sources.map(sourceResult)) : null,
      el("div", { class: "row" },
        resting && actionButton("Read resting sources too", () => startSearch(true), null, "Starting"),
        el("button", { type: "button", class: "quiet", text: "Hide", onclick: () => { state.hideSearch = true; refresh(); } }))));
  }

  const query = () => api("/api/shortlist?limit=" + state.limit + "&lane=" + encodeURIComponent(state.lane));
  let data;
  try {
    data = await query();
    if (state.lane && !data.lanes.includes(state.lane)) { // the search direction was removed
      state.lane = "";
      data = await query();
    }
  } catch (error) {
    out.push(empty("The shortlist could not be built: " + error.message));
    return out;
  }

  const head = el("div", { class: "row spread" }, el("h2", { text: "Shortlist (" + data.total + ")" }));
  if (data.lanes.length) {
    const lanes = select([["", "All directions"], ...data.lanes.map((n) => [n, n])], state.lane, {
      id: "lane",
      onchange: (e) => { state.lane = e.target.value; refresh().then(() => $("lane") && $("lane").focus()); },
    });
    head.append(el("div", { class: "row" }, el("label", { for: "lane", text: "Direction" }), lanes));
  }
  out.push(head);
  out.push(readingNote(data.reading));
  watchReading(data.reading, "today");
  if (data.to_paste && data.to_paste.length) {
    out.push(el("details", { open: !data.items.length },
      el("summary", { text: "Waiting for you to paste (" + data.to_paste.length + "): saved addresses of postings that are not read, not judged and not recommendations" }),
      list(data.to_paste.map((u) => [(u.title || "Posting") + " ", el("span", { class: "muted", text: u.source + ": open it, copy the posting, paste it under Vacancies, Add vacancies. " }), safeLink(u.url, "Open the page")]))));
  }
  if (data.unread && data.unread.length) {
    out.push(el("details", { open: !data.items.length },
      el("summary", { text: "Not read yet (" + data.unread_total + "): these postings are not judged yet and are not recommendations" }),
      list(data.unread.map((u) => [vacancyLink(u.id, u.title), " ", el("span", { class: "muted", text: u.company + (u.location ? ", " + u.location : "") + " - not read yet" })]))));
  }

  if (!data.items.length && !(data.reading && data.reading.active)) {
    out.push(empty(el("p", { text: overview.vacancies ? "Every stored vacancy is handled or left out." : "No jobs yet." }),
      el("div", { class: "row center" },
        el("button", { type: "button", text: "Add a job by hand", onclick: () => go("vacancies") }),
        el("button", { type: "button", text: "Manage sources", onclick: () => go("sources") }))));
  }
  const group = (g) => {
    const answer = (value) => async () => { await api("/api/shortlist/answer", { group: g.id, answer: value }); await refresh(); };
    const employment = g.kind === "employment";
    return el("li", { class: "wrap" },
      el("strong", { text: g.question }), " ",
      el("span", { class: "muted", text: "Settles " + plural(g.count, "posting") + (g.examples.length ? ": " + g.examples.join("; ") : "") }),
      el("div", { class: "row" },
        actionButton(employment ? "Yes, add it to my profile" : "Yes", answer("yes"), null, "Saving"),
        !employment && actionButton("Partly", answer("partly"), null, "Saving"),
        actionButton(employment ? "No, set these aside" : "No", answer("no"), null, "Saving")));
  };
  if (data.confirmations && data.confirmations.length) {
    out.push(card("Answer once, settle many",
      el("p", { class: "muted", text: "One answer is remembered for these postings and for later ones that ask the same." }),
      el("ul", null, data.confirmations.map(group))));
  }
  if (data.noisy_sources && data.noisy_sources.length) {
    out.push(el("p", { class: "muted", text: "Most of what " + data.noisy_sources.join(", ")
      + " gave does not fit you; only its best are shown above the line. The sources, not your profile, are the limit here." }));
  }
  const reasons = (item) => {
    const why = item.reasons_plain || { for: [], against: [] };
    return [["For it", why.for.length ? list(plainAll(why.for)) : null],
            ["To weigh", why.against.length ? list(plainAll(why.against)) : null]];
  };
  let lastBucket = "";
  const asideRows = [], incomeRows = [];
  for (const item of data.items) {
    const card_ = el("article", { class: "card" },
      el("div", { class: "row spread" },
        el("div", null, el("h2", null, vacancyLink(item.id, item.title)), el("div", { class: "muted wrap", text: item.company }), creditLine(item.credit)),
        el("div", { class: "row" }, el("span", { class: "muted", text: RELEVANCE[item.relevance?.level] || "" }), badge(item.decision), badge(item.verification))),
      facts([
        ...reasons(item),
        ["Confirmed", item.meets.length ? list(item.meets) : null],
        ["Only you can settle", item.questions_by_kind?.answer?.length ? list(plainAll(item.questions_by_kind.answer)) : null],
        ["Notes about the posting", item.questions_by_kind && (item.questions_by_kind.check.length || item.questions_by_kind.verify.length)
          ? list(plainAll([...item.questions_by_kind.check, ...item.questions_by_kind.verify])) : null],
        ["Also listed at", item.also_listed && item.also_listed.length ? list(item.also_listed.map((x) => x.source || x.id)) : null],
        ["Next step", nextStep(item)],
      ]),
      el("div", { class: "row" },
        el("button", {
          type: "button", text: "Open vacancy", "aria-label": "Open vacancy: " + item.title + ", " + item.company,
          onclick: () => go(vacancyRoute(item.id)),
        }),
        safeLink(item.url, "Open posting")));
    if (item.track === "income") { incomeRows.push(card_); continue; }
    if (item.bucket === "set aside") { asideRows.push(card_); continue; }
    if (item.bucket !== lastBucket) {
      lastBucket = item.bucket;
      out.push(el("h3", { text: item.bucket[0].toUpperCase() + item.bucket.slice(1) + " (" + (data.buckets[item.bucket] ?? "") + ")" }));
    }
    out.push(card_);
  }
  if (incomeRows.length) {
    out.push(el("details", { open: incomeRows.length <= 12 },
      el("summary", { text: "Immediate-income jobs (" + incomeRows.length + "): your income lane, kept apart from your career roles" }),
      incomeRows));
  }
  if (asideRows.length) {
    out.push(el("details", null,
      el("summary", { text: "Set aside (" + asideRows.length + "): another field, far above or below you, or from a source that mostly misses" }),
      asideRows));
  }
  if (data.total > data.items.length && state.limit < 500) {
    const more = (to) => () => { state.firstNew = data.items.length; state.limit = to; refresh(); };
    out.push(el("div", { class: "row" },
      el("button", {
        type: "button", text: "Show more (" + (data.total - data.items.length) + " not shown)",
        onclick: more(Math.min(500, state.limit + 50)),
      }),
      data.total - data.items.length > 50 && data.total <= 500 && el("button", {
        type: "button", class: "quiet", text: "Show all " + data.total, onclick: more(500),
      })));
  }
  if (state.firstNew !== undefined) { // the next posting after those you had seen gets the focus, so the list does not jump back
    const at = state.firstNew;
    state.firstNew = undefined;
    setTimeout(() => { const cards = $("screen").querySelectorAll("article.card"); const node = cards[Math.min(at, cards.length - 1)];
      if (node) { node.setAttribute("tabindex", "-1"); node.focus({ preventScroll: false }); } }, 0);
  }
  const left = Object.entries(data.left_out);
  if (left.length) {
    out.push(card("Left out of the shortlist", list(left.map(([reason, n]) => n + " " + reason)),
      el("p", null, "All stored vacancies are listed under ", link("vacancies", "Vacancies"), ".")));
  }
  return out;
}

/* ------------------------------------------------------------------------------------------------ Vacancies */
function addJobForm(open) {
  const f = {
    company: input({ required: true }), title: input({ required: true }),
    url: input({ type: "url", placeholder: "https://" }), location: input({}),
    country: input({ placeholder: "for example Canada, or CA" }),
    arrangement: select([["", "Not said"], ["onsite", "On site"], ["hybrid", "Hybrid"], ["remote", "Remote"]], ""),
    description: el("textarea", { rows: "9", required: true }),
  };
  let carried = {}; // salary, kind of employment and reference number read from a posting's data
  const pasted = el("textarea", { rows: "5", "aria-label": "Posting text or page source", placeholder: "Paste the posting's text, or the page's source" });
  const pageFile = el("input", { type: "file", accept: ".html,.htm,.txt,.md", "aria-label": "A saved page or text file" });
  const pageAddress = input({ type: "url", placeholder: "https://", "aria-label": "Address of the posting" });
  const readNote = muted("");
  const readIt = actionButton("Read it", async () => {
    let text = pasted.value;
    if (!text.trim() && pageFile.files[0]) text = await readUtf8(pageFile.files[0]);
    const url = pageAddress.value.trim();
    if (!text.trim() && url && !await ask("Rolekeel will open that one page, once, and only if the site's robots.txt allows it. Opening it yourself and pasting the text needs no request. Open it now?", "Open the page")) return;
    const found = await api("/api/vacancy/read", { text, url });
    for (const key of Object.keys(f)) if (found.fields[key]) f[key].value = found.fields[key];
    carried = Object.fromEntries(["salary", "employment_type", "requisition_id"].filter((k) => found.fields[k]).map((k) => [k, found.fields[k]]));
    readNote.textContent = (found.source === "json-ld" ? "Read from the page's structured job data. " : "Read as plain text; check every field. ")
      + (found.suggested?.fields?.length ? "Suggested from the line \"" + found.suggested.line + "\": " + found.suggested.fields.join(" and ") + ". Check "
        + (found.suggested.fields.length > 1 ? "them" : "it") + " and change what is wrong. " : "")
      + (found.missing.length ? "Still to fill in: " + found.missing.join(", ") + ". " : "")
      + (found.several.length ? "The page holds " + plural(found.several.length, "more posting") + ": " + found.several.slice(0, 3).join("; ") + ". " : "")
      + (found.duplicate ? "It looks like a job you already have: " + found.duplicate.title + ", " + found.duplicate.company + "." : "");
  }, null, "Reading");
  const importer = el("details", { open: true }, el("summary", { text: "Import a posting from text, a saved page or an address" }),
    muted("Rolekeel looks for the job data many employers publish in the page (schema.org JobPosting). Without it, it takes the text. You check and complete the form below, then add the job."),
    el("div", { class: "fields" }, field("Pasted text or page source", pasted, "", "full"),
      field("Or a saved page or text file", pageFile), field("Or an address you have open in your browser", pageAddress, "Optional, and the least private way: pasting needs no request.")),
    el("div", { class: "row" }, readIt), readNote);
  const dirty = () => [f.company, f.title, f.description].some((n) => n.value.trim());
  const body = form("Add job", async () => {
    const values = { ...Object.fromEntries(Object.entries(f).map(([k, node]) => [k, node.value.trim()])), ...carried };
    let result = await api("/api/vacancy/add", values);
    if (result.duplicate) {
      const d = result.duplicate;
      if (!await ask("This looks like a job you already have: " + d.title + ", " + d.company + ". Add a second entry anyway?", "Add anyway")) {
        message("Nothing was added. The job is already listed under Vacancies.");
        return;
      }
      result = await api("/api/vacancy/add", { ...values, confirm: true });
    }
    dirtyChecks = [];
    go(vacancyRoute(result.id));
  }, [importer, el("div", { class: "fields" },
    field("Company", f.company), field("Job title", f.title),
    field("Posting address", f.url, "Used to find the posting again and to detect duplicates."),
    field("Location", f.location, "City or free text, as the posting says it."),
    field("Country", f.country, "Name or two-letter code. Leave empty if unknown."),
    field("Arrangement", f.arrangement),
    field("Description", f.description, "Paste the whole posting. Requirements are read from this text.", "full"))]);
  return { node: el("details", { class: "card", open }, el("summary", { text: "Add a job" }), body), dirty };
}

/* Vacancies copied from sites that do not allow automated reading: pasted text, and addresses to open yourself. */
function pastedVacanciesCard(waiting, open) {
  const pasted = el("textarea", { rows: "8", "aria-label": "Pasted postings", placeholder: "Paste one posting, or several divided by a line of ---" });
  const address = input({ type: "url", placeholder: "https://", "aria-label": "Address of the page you copied from" });
  const addresses = el("textarea", { rows: "4", "aria-label": "Web addresses, one per line", placeholder: "One web address per line" });
  const result = el("div", { "aria-live": "polite" });
  const waitingBox = el("div");
  let current = waiting || [];
  const drawWaiting = () => waitingBox.replaceChildren(current.length ? el("section", null,
    el("h3", { text: "Waiting for you to open and paste (" + current.length + ")" }),
    muted("These are not read, not judged and not recommendations. Open each one in your own browser, copy the posting and paste it above."),
    list(current.map((u) => [
      u.title ? u.title + " " : "", el("span", { class: "muted", text: (u.title ? "(title taken from the address) " : "") + u.source + " " }),
      safeLink(u.url, "Open the page"), " ",
      el("button", { type: "button", class: "quiet", text: "Remove", "aria-label": "Remove the address from " + u.source + (u.title ? ": " + u.title : ""),
        onclick: async () => { current = (await api("/api/import/links/remove", { url: u.url })).links; drawWaiting(); } })]))) : "");
  drawWaiting();
  const check = actionButton("Check the pasted text", async () => {
    if (!pasted.value.trim()) throw new Error("Paste a posting first.");
    const found = await api("/api/import/preview", { text: pasted.value, address: address.value.trim() });
    if (!found.rows.length && !found.links.length) throw new Error("Nothing readable in that text.");
    showPreview(found);
  }, null, "Reading");
  const showPreview = (found) => {
    const rows = found.rows.map((r) => ({ r, add: el("input", { type: "checkbox", "aria-label": "Add number " + r.number }),
      title: input({ value: r.fields.title || "", "aria-label": "Job title, number " + r.number }),
      company: input({ value: r.fields.company || "", "aria-label": "Company, number " + r.number }),
      location: input({ value: r.fields.location || "", "aria-label": "Location, number " + r.number }) }));
    for (const x of rows) x.add.checked = x.r.suggest === "add";
    const chosen = () => rows.filter((x) => x.add.checked);
    const addButton = actionButton("Add the ticked vacancies", async () => {
      const picked = chosen();
      if (!picked.length && !found.links.length) throw new Error("Tick at least one vacancy.");
      const urls = found.links.map((l) => l.url);
      const body = picked.map((x) => {
        const row = { ...x.r.fields, title: x.title.value.trim(), company: x.company.value.trim(), location: x.location.value.trim() };
        delete row.salary_text;
        if (!row.location) delete row.location;
        return row;
      });
      const done = picked.length ? await api("/api/import/add", { rows: body, links: urls }) : { added: [], problems: [], links_saved: (await api("/api/import/links", { text: urls.join("\n") })).saved };
      pasted.value = "";
      result.replaceChildren(done.problems.length ? list(done.problems.map((p) => "Number " + p.number + " was not added: " + p.error)) : "");
      await changed(plural(done.added.length, "vacancy", "vacancies") + " added." + (found.links.length ? " Addresses kept as reminders; they are not opened." : ""));
    }, { class: "primary" }, "Adding");
    result.replaceChildren(
      el("p", { class: "muted", role: "status", text: "Found " + plural(found.rows.length, "vacancy", "vacancies") + (found.links.length ? " and " + plural(found.links.length, "address", "addresses") : "")
        + ". Check each row, change what is wrong, and tick what you want. Nothing has been added yet." }),
      found.rows.length ? table(["Add", "Job title", "Company", "Location", "Type", "Source", "Not found", "Notes"], rows.map((x) => [
        x.add, x.title, x.company, x.location,
        [x.r.fields.employment_type || "", x.r.fields.arrangement ? " " + x.r.fields.arrangement : ""],
        x.r.source.name ? x.r.source.name + (x.r.source.restricted ? " (opened by you)" : "") : "not given",
        x.r.missing.length ? x.r.missing.join(", ") : "nothing",
        x.r.notes.length ? list(x.r.notes.map((n) => n.text)) : (x.r.removed ? "Removed " + plural(x.r.removed, "line") + " of page furniture." : "")])) : "",
      found.links.length ? el("div", null, el("p", { text: found.links.length + " address(es) found. They are kept as reminders and never requested:" }),
        list(found.links.map((l) => [l.source + ": " + (l.title || l.url) + " - " + l.instruction]))) : "",
      el("div", { class: "row" }, addButton));
  };
  const saveLinks = actionButton("Save the addresses", async () => {
    if (!addresses.value.trim()) throw new Error("Paste at least one web address first.");
    const done = await api("/api/import/links", { text: addresses.value });
    current = done.links;
    addresses.value = "";
    drawWaiting();
    message(plural(done.saved, "address") + " saved" + (done.already_saved ? ", " + done.already_saved + " already in your vacancies" : "") + (done.ignored ? ", " + plural(done.ignored, "line") + " without an address ignored" : "") + ". Rolekeel does not open them.");
  }, null, "Saving");
  return el("details", { class: "card", open: open || current.length ? "open" : null },
    el("summary", { text: "Add vacancies from LinkedIn, Indeed, StepStone and other sites" }),
    muted("Open the posting yourself in your browser, select everything on the page, copy it, and paste it here. Rolekeel never opens these sites for you, and nothing you paste is followed or sent anywhere. Put a line of --- between postings to paste several at once."),
    el("div", { class: "fields" },
      field("Pasted postings", pasted, "Page furniture such as Easy Apply, Save and the applicant count is removed; you see what was found before anything is added.", "full"),
      field("Address of the page (optional)", address, "Only used to name the source and to spot a vacancy you already have. It is not opened.")),
    el("div", { class: "row" }, check), result,
    el("h3", { text: "Or start with links" }),
    muted("Paste web addresses from a job alert or your browser, one per line. They are kept as a to-do list and never opened by Rolekeel."),
    el("div", { class: "fields" }, field("Web addresses", addresses, "", "full")),
    el("div", { class: "row" }, saveLinks), waitingBox);
}

const NO_QUERY = { text: "", decision: "", status: "", relevance: "", freshness: "", arrangement: "", sort: "" };
const RELEVANCE = { on: "your field", adjacent: "related field", unrelated: "other field", unknown: "field unclear" };
const SORTS = [["", "Best match first"], ["newest", "Newest first"], ["company", "Company A to Z"], ["title", "Job title A to Z"]];
const DECISION_RANK = { ELIGIBLE: 0, REVIEW: 1, BLOCKED: 2 };

function matches(v, q) {
  const words = q.text.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const hay = [v.id, v.company, v.title, v.location, v.country, v.decision, v.history, v.verification, v.status, v.lane,
    v.dismissed ? "dismissed" : "", v.error].join(" ").toLowerCase();
  if (!words.every((w) => hay.includes(w))) return false;
  if (q.decision === "open" ? v.decision === "BLOCKED" || v.dismissed : q.decision && v.decision !== q.decision) return false;
  if (q.status === "new" ? !!v.status && v.status !== "seen" : q.status === "applied" && !(v.status && v.status !== "seen")) return false;
  if (q.relevance && (q.relevance === "mine" ? v.relevance === "unrelated" : v.relevance !== q.relevance)) return false;
  if (q.freshness && !(v.age_days != null && v.age_days <= Number(q.freshness))) return false;
  if (q.arrangement && String(v.arrangement || "").toLowerCase() !== q.arrangement) return false;
  return true;
}

function sorted(items, how) {
  const text = (key) => (a, b) => String(a[key] || "").localeCompare(String(b[key] || ""));
  const best = (a, b) => (a.dismissed - b.dismissed) || ((DECISION_RANK[a.decision] ?? 3) - (DECISION_RANK[b.decision] ?? 3))
    || ((b.score || 0) - (a.score || 0)) || ((a.age_days ?? 9999) - (b.age_days ?? 9999));
  const by = { newest: (a, b) => (a.age_days ?? 9999) - (b.age_days ?? 9999), company: text("company"), title: text("title") }[how] || best;
  return [...items].sort(by);
}

/* Profile entries that would settle open requirements, in the words the Profile screen uses. */
const FACTS = { "background.student": "whether you are a student", "background.degree_level": "your highest degree",
  "background.study_fields": "your field of study", "background.experience": "your years of experience by area",
  "background.licences": "your licences", qualifications: "your qualifications", years_experience: "your years of experience",
  languages: "your languages", skills: "your skills", work_authorisation: "where you may work", location: "where you live",
  "location.city": "the city you live in", "location.country": "the country you live in", "location.relocate": "whether you would relocate",
  search: "your search wishes", graduation: "your graduation date" };
const factName = (key) => FACTS[key] || key.replace(/^background\./, "").replaceAll("_", " ");

/* The facts a single box can settle. Everything else is on the Profile screen. */
function factAnswer(key) {
  const box = key === "background.student" ? select([["", "Choose"], ["no", "No, I am not a student"], ["yes", "Yes, I am a student"]], "")
    : key === "background.degree_level" ? select(DEGREES, "")
    : key === "background.licences" ? input({ type: "text", placeholder: "driving licence, or none" })
    : key === "years_experience" ? input({ type: "number", min: "0", max: "99", step: "0.5" })
    : key === "work_authorisation" ? input({ type: "text", placeholder: "countries you may work in" }) : null;
  if (!box) return null;
  box.setAttribute("aria-label", factName(key));
  return el("span", { class: "row" }, box, actionButton("Save", async () => {
    await api("/api/profile/fact", { fact: key, value: box.value });
    await changed("Saved to your profile. The jobs that waited on it have been looked at again.");
  }, null, "Saving"));
}

function waitingCard(waiting) {
  if (!waiting?.length) return null;
  return el("section", { class: "card hint" }, el("h2", { text: "Facts that would settle open questions" }),
    list(waiting.slice(0, 5).map(([key, count]) => el("div", { class: "stack" },
      plural(count, "job waits", "jobs wait") + " on " + factName(key), factAnswer(key)))),
    muted("Rolekeel never assumes what you have not said. Say \"none\" or 0 where that is the truth: it settles a question too."),
    el("p", null, el("a", { href: "#/profile", text: "Complete your profile" })));
}

async function vacanciesScreen({ onDirty }) {
  const data = await api("/api/vacancies");
  const { items } = data;
  let searches = data.searches || [];
  const adding = addJobForm(!items.length);
  const importing = pastedVacanciesCard(data.to_paste, false);
  onDirty(adding.dirty);
  const results = el("div");
  const count = el("p", { class: "muted", role: "status" });
  const q = state.query;
  const draw = () => {
    const shown = sorted(items.filter((v) => matches(v, q)), q.sort);
    count.textContent = shown.length + " of " + plural(items.length, "vacancy", "vacancies");
    if (!shown.length) {
      results.replaceChildren(empty(items.length ? "No vacancy matches. Clear a filter to see more." : "No vacancies yet. Add a job above, or read your sources from Today."));
      return;
    }
    results.replaceChildren(table(["Job", "Company", "Location", "Decision", "Posted", "Still open", "History", "Status"], shown.slice(0, state.rows).map((v) =>
      v.error
        ? [v.id, "Unreadable file: " + v.error, "", "", "", "", "", ""]
        : [[vacancyLink(v.id, v.title), el("div", { class: "muted", text: [RELEVANCE[v.relevance], v.lane ? "direction " + v.lane : "", v.found_by ? "beyond your job titles" : ""].filter(Boolean).join(" · ") })],
          [v.company, creditLine(v.credit)], v.location, badge(v.decision), v.age_label || "", badge(v.verification), badge(v.history),
          [badge(v.status), v.dismissed ? [" ", badge("dismissed")] : null]])),
    shown.length > state.rows ? el("button", { type: "button", text: "Show more (" + (shown.length - state.rows) + " not shown)",
      onclick: () => { state.rows += 200; draw(); } }) : "");
  };
  const controls = {};
  const choice = (key, label, options) => {
    controls[key] = select(options, q[key], { id: "q-" + key, onchange: (e) => { q[key] = e.target.value; draw(); } });
    return field(label, controls[key]);
  };
  controls.text = input({
    type: "search", id: "filter", value: q.text, placeholder: "Company, title, place, status",
    oninput: (e) => { q.text = e.target.value; draw(); },
  });
  const apply = (query) => {
    Object.assign(q, NO_QUERY, query);
    for (const [key, node] of Object.entries(controls)) node.value = q[key];
    draw();
  };
  const saved = el("div", { class: "row" });
  const drawSaved = () => saved.replaceChildren(...searches.flatMap((s) => [
    el("button", { type: "button", text: s.name, "aria-label": "Apply saved search " + s.name, onclick: () => apply(s.query) }),
    el("button", { type: "button", class: "quiet", text: "×", "aria-label": "Delete saved search " + s.name, onclick: async () => {
      if (!await ask("Delete the saved search \"" + s.name + "\"?", "Delete")) return;
      searches = (await api("/api/searches/remove", { name: s.name })).searches;
      drawSaved();
    } })]));
  const name = input({ maxlength: "60", placeholder: "Name for this search", "aria-label": "Name for this search" });
  const save = actionButton("Save search", async () => {
    if (!name.value.trim()) throw new Error("Give the search a name first.");
    searches = (await api("/api/searches/save", { name: name.value.trim(), query: q })).searches;
    name.value = "";
    drawSaved();
    message("Search saved.");
  });
  drawSaved();
  draw();
  watchReading(data.reading, "vacancies");
  return [heading("Vacancies"), readingNote(data.reading), importing, adding.node, waitingCard(data.waiting),
    el("section", { class: "card" },
      el("div", { class: "fields" },
        field("Search", controls.text),
        choice("decision", "Decision", [["", "All"], ["open", "Not blocked"], ["ELIGIBLE", "Eligible"], ["REVIEW", "Review"], ["BLOCKED", "Blocked"]]),
        choice("relevance", "Relevance", [["", "All"], ["on", "Your field"], ["mine", "Not another field"], ["unrelated", "Other fields only"]]),
        choice("freshness", "Posted", [["", "Any time"], ["3", "Last 3 days"], ["7", "Last week"], ["30", "Last 30 days"]]),
        choice("arrangement", "Work place", [["", "Any"], ["remote", "Remote"], ["hybrid", "Hybrid"], ["onsite", "On site"]]),
        choice("status", "Application", [["", "Any"], ["new", "Not applied"], ["applied", "Applied"]]),
        choice("sort", "Order", SORTS)),
      el("div", { class: "row" }, el("button", { type: "button", class: "quiet", text: "Clear filters", onclick: () => apply({}) }), name, save),
      searches.length ? muted("Saved searches:") : null, saved),
    count, results];
}

/* ------------------------------------------------------------------------------------------------ Vacancy detail */
const OUTCOMES = ["assessment", "interview", "offer", "rejected", "withdrawn"];

function outcomeForm(id, suggested, recorded, ctx, closed) {
  const status = select(OUTCOMES, suggested ? suggested.suggested : "assessment");
  const date = input({ type: "date", value: suggested ? suggested.date : today(), max: today(), required: true });
  const note = input({ maxlength: "2000" });
  const reopened = el("input", { type: "checkbox" });
  if (ctx) keepFields(ctx, "outcome", { status, date, note });
  return form("Record outcome", async () => {
    await api("/api/vacancy/status", { id, status: status.value, date: date.value, note: note.value, reopened: reopened.checked });
    if (recorded) recorded();
    await changed("Outcome recorded.");
  }, [el("div", { class: "fields" }, field("What happened", status), field("On which day", date), field("Note", note, "Optional, for yourself.")),
    closed ? el("label", { class: "check" }, reopened, "It was reopened, or the rejection or withdrawal was recorded by mistake") : null]);
}
const isClosed = (status) => status === "rejected" || status === "withdrawn";

/* Any stored value, as readable nodes. */
function show(v) {
  if (Array.isArray(v)) return v.length ? list(v.map(show)) : "none";
  if (v && typeof v === "object") return facts(Object.entries(v).map(([k, x]) => [k.replace(/_/g, " "), show(x)]));
  return String(v);
}

async function vacancyScreen(ctx) {
  const { arg: id, onDirty } = ctx;
  if (!id) return [heading("Vacancy"), empty("No vacancy chosen. ", link("vacancies", "Go to the list"), ".")];
  const d = await api("/api/vacancy?id=" + encodeURIComponent(id));
  const v = d.vacancy;
  const out = [el("div", null, link("vacancies", "Back to vacancies")),
    heading(v.title, badge(d.decision), badge(d.verification), badge(d.status)),
    el("div", { class: "muted wrap", text: [v.company, v.location, v.country, v.arrangement, v.employment_type].filter(Boolean).join(" · ") })];
  if (v.url) out.push(el("div", null, safeLink(v.url)));
  if (d.credit) out.push(creditLine(d.credit));
  if (d.dismissed) {
    out.push(el("section", { class: "card caution" },
      el("p", { class: "wrap", text: "Dismissed" + (d.dismissed === "dismissed" ? "" : " (" + d.dismissed + ")") + ". It is kept but not shortlisted." }),
      el("div", { class: "row" }, actionButton("Show it again", async () => {
        await api("/api/vacancy/restore", { id });
        await changed("The vacancy is shortlisted again.");
      }))));
  }

  const SEVERITY = { block: "BLOCKED", review: "REVIEW" };
  const reason = ([severity, text]) => [badge(SEVERITY[severity] || severity, severity), " " + plain(text)];
  const evidence = d.duplicate_evidence.map((e) => e.join(" - "));
  const verify = !d.checkable ? null : actionButton("Check now", async () => {
    const here = stayingHere();
    const r = await api("/api/vacancy/verify", { id });
    if (here()) await changed("Check result: " + r.status + ". " + plain(r.detail));
  }, null, "Checking");
  const seen = (what) => actionButton("I saw it " + what, async () => {
    await api("/api/vacancy/seen", { id, seen: what });
    await changed("Recorded that you saw it " + what + ".");
  });

  const STATES = { met: ["you have it", "good"], unmet: ["not met", "bad"], unknown: ["not known", "warn"], transferable: ["close to yours", "warn"] };
  const lines = [...new Set((d.requirements || []).map((r) => r.quote))];
  const rows = lines.flatMap((line) => d.requirements.filter((r) => r.quote === line));
  const line = (r, i) => {
    if (!r.quote) return r.type.replaceAll("_", " ");
    // the tag in brackets names which demand of the line this is; "duty" is a code word, so say what it means
    const part = r.ask ? r.ask.slice(r.quote.length).trim().replace("[duty]", "(shifts, weekends or fixed times)") : "";
    if (i && rows[i - 1].quote === r.quote) return "Same line, " + (part || "also read as " + r.type.replaceAll("_", " "));
    return plain(r.quote) + (part ? " " + part : "");
  };
  const asked = (d.requirements || []).length ? card("What the posting asks",
    muted("Read from the posting by fixed rules, which can miss or misread a line. Check the posting itself."),
    table(["Asked", "Needed?", "You", "Why", "Do you meet it?"], rows.map((r, i) => {
      const [text, kind] = STATES[r.status] || [r.status, ""];
      const answer = (value, label) => actionButton(label, async () => {
        await api("/api/vacancy/answer", { id, type: r.type, sentence: r.ask || r.quote, answer: value });
        await changed(value ? "Kept your answer." : "Answer removed.");
      });
      const legalNo = r.answered === "no" && ["residence", "authorisation"].includes(r.type);
      const choice = r.answered ? [answer("", "Undo"), legalNo ? el("p", { class: "muted wrap",
        text: "A No to a legal requirement may exclude you. You can still go on: the review page asks you to tick \"I understand this may exclude me.\"" }) : null]
        : !(r.answerable && r.mandatory && r.quote) ? ""
        // hours, shifts and routine checks: you can or you cannot, nothing is "related"
        : r.type === "hours" || r.routine ? el("div", { class: "row" }, answer("yes", "Yes, I can"), answer("no", "No"))
        // a right to work or residence is held or not: nothing is "related"
        : ["authorisation", "residence"].includes(r.type) ? el("div", { class: "row" }, answer("yes", "Yes, I have it"), answer("no", "No"))
        // a test score or certificate is held or not; the result itself belongs in the Profile, under Languages
        : r.fact === "test_scores" ? el("div", { class: "row" }, answer("yes", "Yes, I have it"), answer("no", "No"),
          el("button", { type: "button", text: "Enter my result in Profile", onclick: () => go("profile") }))
        : el("div", { class: "row" }, answer("yes", "Yes"), answer("partly", "Only related"), answer("no", "No, nothing like it"));
      return [el("div", { class: "wrap", text: line(r, i) }),
        r.mandatory ? "required" : "preferred", badge(text, text, kind), el("div", { class: "wrap muted", text: plain(r.why) }), choice];
    }))) : null;
  const strength = d.competitiveness;
  const standing = strength && strength.level !== "unknown" ? card("How strong an application would be",
    el("p", null, badge(strength.level, strength.level, { strong: "good", fair: "warn", weak: "bad" }[strength.level] || ""),
      " ", el("span", { class: "muted", text: "Separate from whether you may apply; it never excludes a job." })),
    [["In your favour", strength.strengths], ["Gaps", strength.gaps], ["Not known", strength.unknown]].map(([title_, items]) =>
      items.length ? [el("h3", { text: title_ }), list(plainAll(items))] : null)) : null;

  out.push(el("div", { class: "grid" },
    card("Decision", el("p", null, badge(d.decision), " ", el("span", { class: "muted", text: RELEVANCE[d.relevance.level] || "" })),
      d.reasons.length ? list(d.reasons.map(reason)) : muted("No rule raised anything."),
      el("h3", { text: "Confirmed by your profile" }), d.meets.length ? list(d.meets) : muted("Nothing positively confirmed."),
      d.skills_mentioned.length ? el("p", { class: "wrap", text: "Your skills the posting mentions: " + d.skills_mentioned.join(", ") }) : null,
      d.model_notes.length ? [el("h3", { text: "Notes from a model" }), list(plainAll(d.model_notes))] : null,
      d.advice ? el("details", null, el("summary", { text: "Model advice (does not change the decision)" }), show(d.advice)) : null,
      d.relevance.reasons.length ? el("details", null, el("summary", { text: "How close this is to your field" }), list(plainAll(d.relevance.reasons))) : null,
      muted("ELIGIBLE means no rule stops this, not that you qualify. Relevance only orders the list.")),
    el("div", { class: "stack" },
      card("Applied before?", el("p", null, badge(d.duplicate)),
        evidence.length ? list(evidence) : muted(d.history.length ? "No other vacancy matches this one. Your own record of it is below." : "No earlier record matches."),
        el("h3", { text: "Your history for this vacancy" }),
        d.history.length
          ? list(d.history.map((h) => [h.date || "date unknown", h.status, h.note].filter(Boolean).join(" - ")))
          : muted("Nothing recorded.")),
      card("Is it still open?", el("p", null, badge(d.verification), d.checked_on ? " last checked " + d.checked_on : ""),
        d.checkable ? null : muted("No source can be asked about this job. Open the posting and record what you see."),
        el("div", { class: "row" }, verify, seen("open"), seen("closed"))))), standing, asked);

  out.push(card("Description",
    el("div", { class: "pre", tabindex: "0", text: v.description || "" }),
    el("details", null, el("summary", { text: "All stored fields" }),
      show(Object.fromEntries(Object.entries(v).filter(([k]) => k !== "description"))))));

  const edit = editForm(ctx, id, v);
  onDirty(edit.dirty);
  out.push(edit.node);

  const file = el("input", { type: "file", accept: ".md,.txt,.docx,.pdf", required: true });
  const checks = d.documents;
  const document_ = (path) => {
    const name = path.slice(("documents/" + id + "/").length);
    const mark = (d.sent && d.sent.marks[name]) || "";
    return [name, " ", mark ? badge(SENT[mark][0], SENT[mark][0], SENT[mark][1]) : null, " ",
      d.submitted && mark !== "added" ? null : actionButton("Remove", async () => {
      if (!await ask("Remove " + name + " from this application? It is moved to removed/" + id + "/ in your data folder, "
        + "not deleted. " + (d.submitted ? "It was added after your approval, so what you sent stays as it is."
          : "An approval of this package no longer counts."), "Remove")) return;
      const r = await api("/api/vacancy/document/remove", { id, name });
      forgetDrafts(id);
      await changed("Removed from this application. It is kept as " + r.moved_to + ".");
    }, { class: "quiet", "aria-label": "Remove " + name })];
  };
  out.push(card("Documents",
    d.files.length ? list(d.files.map(document_)) : muted("No documents yet. Add at least your CV, or draft one below."),
    d.sent ? sentNote(d.sent) : null,
    checks.problems.length && d.files.length ? [el("h3", { text: "Problems" }), list(plainAll(checks.problems))] : null,
    checks.unchecked.length ? [el("h3", { text: "Not checked (you confirm these when approving)" }), list(plainAll(checks.unchecked))] : null,
    checks.warnings.length ? [el("h3", { text: "Warnings" }), list(plainAll(checks.warnings))] : null,
    d.files.length && !checks.problems.length && !checks.unchecked.length ? muted("The document checks found no problem.") : null,
    form("Add document", async () => {
      const chosen = file.files[0];
      if (chosen.size > 8000000) throw new Error("That file is larger than 8 MB.");
      const r = await api("/api/vacancy/document", { id, name: chosen.name, content: await readBase64(chosen) });
      const n = r.check.problems.filter((p) => p.startsWith(r.saved + ":")).length;
      const others = r.check.problems.length - n;
      await changed("Saved " + chosen.name + ". " + (n ? plural(n, "problem") + " found in it; see Documents." : "No problem found in it.")
        + (others ? " Documents also lists " + plural(others, "other problem") + "." : ""));
    }, el("div", { class: "fields" }, field("File (.md, .txt, .docx or .pdf, up to 8 MB)", file))),
    el("div", { class: "row" }, folderButton(id),
      el("button", { type: "button", class: "quiet", text: "Check the documents again",
        onclick: () => { forgetDrafts(id); refresh(); } })), // a draft preview shows the file as it was written
    saveCopies(id, d.files)));

  out.push(draftCard(id, d.files, checks.problems));

  const recorded = d.submitted || (d.status && d.status !== "seen");
  if (!recorded) {
    out.push(card("Blockers and open questions",
      d.blockers.length ? [el("h3", { text: "Blockers (resolve before approval)" }), list(plainAll(d.blockers))] : muted("No blockers."),
      d.questions.length ? [el("h3", { text: "Open questions (you answer each one when approving)" }), list(plainAll(d.questions))] : muted("No open questions.")));
    out.push(card("Approval",
      el("p", null, d.approved ? badge("approved", "approved", "good") : badge("not approved", "not approved", "warn")),
      el("p", {
        text: d.approved
          ? "This exact package is approved. Now send the application yourself on the employer's site, then record it below. If a document, the vacancy or your profile changes, the approval no longer counts."
          : "Before you send an application, read the whole package once and approve it. Rolekeel sends nothing.",
      }),
      el("div", { class: "row" },
        el("button", {
          type: "button", class: d.approved ? "" : "primary", text: d.approved ? "View the approved package" : "Review and approve",
          onclick: () => go("review/" + encodeURIComponent(id)),
        }),
        d.approved ? safeLink(v.url, "Open posting") : null)));
  }

  const canSubmit = d.approved && !d.submitted;
  const note = input({ maxlength: "2000", disabled: !canSubmit });
  const cv = input({ maxlength: "200", disabled: !canSubmit });
  const sentOn = input({ type: "date", value: today(), max: today(), required: true, disabled: !canSubmit });
  keepFields(ctx, "submission", { sentOn, note, cv });
  out.push(card("Submission",
    d.submitted ? [el("p", { text: "A submission is recorded for this vacancy." }),
      el("div", { class: "row" }, el("button", { type: "button", text: "View the application package",
        onclick: () => go("review/" + encodeURIComponent(id)) }))]
      : [el("p", { text: "Rolekeel sends nothing. Submit the application yourself on the employer's site, then record it here." }),
        form("I submitted it", async () => {
          if (!await ask("Record that you have submitted this application yourself? This is recorded once.")) return;
          await api("/api/vacancy/submitted", { id, note: note.value, cv: cv.value, date: sentOn.value });
          ctx.saved("submission");
          await changed("Submission recorded.");
        }, el("div", { class: "fields" }, field("Day you sent it", sentOn, "Change it if you sent it earlier."), field("Note", note, "Optional."), field("CV variant", cv, "Optional name, to compare CV versions later.")),
        { disabled: !canSubmit }),
        canSubmit ? null : muted("Available after you have approved this package.")]));

  out.push(card("Record a later outcome",
    recorded ? outcomeForm(id, null, () => ctx.saved("outcome"), ctx, isClosed(d.status))
      : muted("Available once an application is recorded. If you applied before using Rolekeel, import it under Applications.")));

  if (d.status && d.status !== "seen") out.push(appliedDateCard(ctx, id, d));

  if (!d.dismissed) {
    const why = input({ maxlength: "500" });
    keepFields(ctx, "dismiss", { why });
    out.push(card("Dismiss",
      el("p", { text: "Keep the vacancy but stop shortlisting it. You can show it again later." }),
      form("Dismiss vacancy", async () => {
      await api("/api/vacancy/dismiss", { id, reason: why.value });
      ctx.saved("dismiss");
        await changed("Dismissed.");
      }, el("div", { class: "fields" }, field("Reason", why, "Optional.")), { class: "" })));
  }
  return out;
}

/* The day an application was sent, corrected later. The earlier value stays on record. */
function appliedDateForm(id, current, done, ctx) {
  const date = input({ type: "date", value: current || "", max: today(), required: true });
  if (ctx) keepFields(ctx, "applied-date", { date });
  return form("Correct the date", async () => {
    await api("/api/vacancy/applied-date", { id, date: date.value });
    if (done) done();
    await changed("Application date corrected.");
  }, el("div", { class: "fields" }, field("Day you sent it", date)));
}
function appliedDateCard(ctx, id, d) {
  return card("Date you applied",
    el("p", { text: d.applied_on ? "Recorded as sent on " + d.applied_on + "." : "No date is recorded." }),
    d.corrections.length ? list(d.corrections.map((c) => "Corrected on " + c.date + ": " + (c.from || "no date") + " to " + c.to)) : null,
    appliedDateForm(id, d.applied_on, () => ctx.saved("applied-date"), ctx));
}

function folderButton(id) {
  return actionButton("Open documents folder", async () => {
    await api("/api/vacancy/open", { id });
    message("The folder is open. It may be behind this window.");
  }, null, "Opening");
}

/* Correct what the posting says. Only changed fields are sent; an empty optional field is cleared. */
function editForm(ctx, id, v) {
  const remote = [v.remote_countries || []].flat().join(", ");
  const before = {
    company: v.company || "", title: v.title || "", location: v.location || "", country: v.country || "", url: v.url || "",
    arrangement: String(v.arrangement || "").toLowerCase(), sponsorship: String(v.sponsorship || "").toLowerCase(),
    remote_countries: remote, description: v.description || "",
  };
  const f = {
    company: input({ value: before.company, required: true }),
    title: input({ value: before.title, required: true }),
    location: input({ value: before.location }),
    country: input({ value: before.country }),
    url: input({ value: before.url }),
    arrangement: select([["", "Not said"], ["onsite", "On site"], ["hybrid", "Hybrid"], ["remote", "Remote"]], before.arrangement),
    sponsorship: select([["", "Not said"], ["offered", "Offered"], ["not_offered", "Not offered"]], before.sponsorship),
    remote_countries: input({ value: before.remote_countries }),
    description: el("textarea", { rows: "10", value: before.description, required: true }),
  };
  const changes = () => Object.fromEntries(Object.entries(f)
    .filter(([k, node]) => node.value !== (k === "description" ? before[k].replace(/\r\n?/g, "\n") : before[k]))
    .map(([k, node]) => [k, node.value.trim()]));
  keepFields(ctx, "edit", f);
  const body = form("Save changes", async () => {
    const values = changes();
    if (!Object.keys(values).length) throw new Error("Nothing was changed.");
    if (values.remote_countries !== undefined) values.remote_countries = values.remote_countries.split(/[,;]+/).map((x) => x.trim()).filter(Boolean);
    await api("/api/vacancy/edit", { id, ...values });
    ctx.saved("edit");
    await changed("Saved.");
  }, [muted("Fill in what the posting really says; missing facts lead to REVIEW. Saving a change cancels an earlier approval."),
    el("div", { class: "fields" },
      field("Company", f.company), field("Job title", f.title), field("Location", f.location),
      field("Country", f.country, "Name or two-letter code."), field("Posting address", f.url),
      field("Arrangement", f.arrangement), field("Visa sponsorship", f.sponsorship),
      field("Remote work allowed from", f.remote_countries, "Country codes or \"worldwide\", separated by commas."),
      field("Description", f.description, "", "full"))]);
  return {
    node: el("details", { class: "card", open: Object.keys(changes()).length > 0 },
      el("summary", { text: "Correct vacancy details" }), body),
    dirty: () => Object.keys(changes()).length > 0,
  };
}

/* ------------------------------------------------------------------------------------------------ Review and approve */
const SENT = { approved: ["approved and sent", "good"], changed: ["changed since approval", "bad"], added: ["added after approval", "warn"] };

function sentNote(sent) {
  if (!sent.known) return el("p", { class: "banner", text: "This approval recorded the package as a whole, and it has changed since. "
    + "Which of these documents you approved cannot be told; some may have been added or changed afterwards." });
  return sent.missing.length ? el("p", { class: "banner", text: "Approved and sent, but no longer here: " + sent.missing.join(", ") }) : null;
}

/* One deliberate screen. The button is not part of a form, so Enter in a field approves nothing. */
async function reviewScreen(ctx) {
  const { arg: id, onDirty } = ctx;
  if (!id) return [heading("Review and approve"), empty("No vacancy chosen. ", link("vacancies", "Go to the list"), ".")];
  const [r, d] = await Promise.all([
    api("/api/vacancy/review?id=" + encodeURIComponent(id)), api("/api/vacancy?id=" + encodeURIComponent(id))]);
  const v = d.vacancy;
  const waiting = state.approving === id;
  // answers survive a re-read of the same package only; the typed word never does
  const typed = ctx.kept("review");
  const kept = { ...(state.kept && state.kept.id === id && state.kept.digest === r.digest ? state.kept.answers : {}),
    ...(typed && typed.digest === r.digest ? typed.answers : {}) };
  const changedSince = !!typed && typed.digest !== r.digest;
  const locked = r.approved || r.submitted || r.blockers.length > 0;

  // a requirement of the posting is answered Yes / Only related / No (free text only adds to it); the other points are words
  const areas = r.questions.map((q) => {
    if (!q.choices) return { key: q.key, text: q.text, area: el("textarea", { rows: "2", value: kept[q.key] || "", disabled: waiting }) };
    let before = {};
    try { before = JSON.parse(kept[q.key] || "{}") || {}; } catch (error) { before = {}; }
    const name = "q" + q.key;
    const radios = q.choices.map(([value, label]) => {
      const radio = el("input", { type: "radio", name, value, disabled: waiting });
      radio.checked = before.c === value;
      return { value, radio, node: el("label", { class: "check" }, radio, " " + label.replace(/\.$/, "")) };
    });
    const understood = el("input", { type: "checkbox", disabled: waiting });
    understood.checked = !!before.u;
    const note = el("label", { class: "check caution-text" }, understood, " " + q.understood.replace(/\.$/, "") + " (this is a legal requirement)");
    const extra = el("textarea", { rows: "2", value: before.t || "", disabled: waiting, "aria-label": "Add words of your own (optional)", placeholder: "Add words of your own (optional)" });
    const chosen = () => (radios.find((x) => x.radio.checked) || {}).value || "";
    const sync = () => { note.hidden = !(q.legal && chosen() === "no"); };
    for (const x of radios) x.radio.addEventListener("change", sync);
    sync();
    const group = el("fieldset", { class: "choice" }, el("legend", { text: plain(q.text) }),
      el("div", { class: "row" }, radios.map((x) => x.node)), note, extra);
    const label = (value) => (q.choices.find(([v]) => v === value) || ["", ""])[1];
    return { key: q.key, text: q.text, node: group, inputs: [...radios.map((x) => x.radio), understood, extra],
      value: () => chosen() ? [label(chosen()), q.legal && chosen() === "no" && understood.checked ? q.understood : "", extra.value.trim()].filter(Boolean).join(" ") : "",
      ready: () => !!chosen() && (!(q.legal && chosen() === "no") || understood.checked),
      keep: () => (chosen() || extra.value.trim()) ? JSON.stringify({ c: chosen(), u: understood.checked, t: extra.value }) : "" };
  });
  const word = input({ autocomplete: "off", spellcheck: "false", disabled: waiting });
  const button = el("button", { type: "button", class: "primary", text: "Approve this package" });
  const need = el("p", { class: "muted", role: "status" });
  const answered = (a) => a.ready ? a.ready() : [...a.area.value.trim()].length >= r.minimum_answer;
  const check = () => {
    const open = areas.filter((a) => !answered(a)).length;
    const wordOk = word.value.trim() === r.confirm_word;
    button.disabled = waiting || open > 0 || !wordOk;
    need.textContent = waiting ? "" : open ? plural(open, "question") + " still to answer (choose an answer; other points need at least " + r.minimum_answer + " characters)."
      : wordOk ? "" : "Type " + r.confirm_word + " to enable the button.";
  };
  ctx.keep("review", () => {
    const answers = Object.fromEntries(areas.map((a) => [a.key, a.keep ? a.keep() : a.area.value]).filter(([, v]) => v));
    return Object.keys(answers).length ? { digest: r.digest, answers } : undefined;
  });
  for (const node of [...areas.flatMap((a) => a.inputs || [a.area]), word]) {
    node.addEventListener("input", check);
    node.addEventListener("change", check);
  }
  check();
  onDirty(() => !locked && !waiting && state.approving !== id && areas.some((a) => a.keep ? a.keep() : a.area.value.trim()));

  button.addEventListener("click", async () => {
    if (button.disabled) return;
    const answers = Object.fromEntries(areas.map((a) => [a.key, a.value ? a.value() : a.area.value]));
    const kept_ = Object.fromEntries(areas.map((a) => [a.key, a.keep ? a.keep() : a.area.value]));
    const body = { id, digest: r.digest, answers, word: word.value };
    state.approving = id;
    state.kept = { id, digest: r.digest, answers: kept_ };
    $("messages").replaceChildren();
    await refresh(); // shows the waiting notice
    let problem = "";
    try {
      await api("/api/vacancy/approve", body);
      state.kept = null;
    } catch (error) {
      problem = error.message;
    }
    state.approving = "";
    const here = route().screen.id === "review" && route().arg === id;
    if (problem) {
      if (here) await refresh();
      message(problem, "error");
    } else {
      const text = "Approved. Send the application yourself on the employer's site, then record it under Submission.";
      dirtyChecks = [];
      if (here) {
        state.flash = text;
        go(vacancyRoute(id));
      } else message(text);
    }
  });

  const unread = (doc) => {
    const why = plain(doc.note).replace(/^it /, "").replace(/\.$/, "");
    return (doc.text && doc.text.length ? "Part of this file could not be read here: " : "This file could not be read here: it ")
      + why + "." + (/read it yourself/i.test(why) ? "" : " Open the folder and read it yourself.");
  };
  const documentView = (doc) => {
    const pair = Array.isArray(doc.text) ? doc.text : [doc.text, []];
    const text = String(pair[0] || "");
    const mark = (r.sent && r.sent.marks[doc.name]) || "";
    return el("details", { class: "doc", open: true }, el("summary", { class: "wrap" }, doc.name, " ",
      mark ? badge(SENT[mark][0], SENT[mark][0], SENT[mark][1]) : null),
      mark === "changed" ? el("p", { text: "This is the file as it is now, not the text you approved." }) : null,
      doc.note ? el("p", { text: unread(doc) }) : null,
      (pair[1] || []).length ? list(pair[1].map((gap) => plain(gap) + " (open the file to read that part)")) : null,
      text ? el("div", { class: "pre command", tabindex: "0", text }) : null,
      doc.cut ? muted("Only the beginning is shown. Open the folder to read the rest.") : null);
  };

  const later = (doc) => !!r.sent && r.sent.marks[doc.name] === "added";
  const out = [el("div", null, link(vacancyRoute(id), "Back to the vacancy")),
    heading(r.submitted ? "Application package" : "Review and approve", badge(r.decision)),
    r.submitted ? muted("The posting as it is stored now. Each document says whether it is the one you approved.") : el("section", { class: "card hint" },
      el("p", null, el("strong", { text: "Rolekeel sends nothing." }),
        " Approving records that you have checked exactly this package. You then send the application yourself on the employer's site.")),
    card("The vacancy",
      facts([["Job", r.title], ["Company", r.company], ["Location", [v.location, v.country].filter(Boolean).join(", ")],
        ["Arrangement", v.arrangement], ["Posting", safeLink(r.url)],
        ["Notes", d.reasons.length ? list(d.reasons.map(([, text]) => plain(text))) : null]]),
      el("details", null, el("summary", { text: "Description" }), el("div", { class: "pre", tabindex: "0", text: v.description || "" }))),
    card("Documents in this package",
      r.sent ? sentNote(r.sent) : null,
      r.documents.filter((doc) => !later(doc)).length ? r.documents.filter((doc) => !later(doc)).map(documentView) : muted("No documents yet."),
      r.documents.some(later) ? [el("h3", { text: "Added after approval (not part of what you sent)" }), r.documents.filter(later).map(documentView)] : null,
      el("div", { class: "row" }, folderButton(id),
        el("button", { type: "button", class: "quiet", text: "Read the documents again", onclick: refresh, disabled: waiting })))];

  if (r.submitted) out.push(card("Already submitted", el("p", { text: "A submission is recorded for this vacancy." })));
  else if (r.approved) {
    out.push(card("Approved", el("p", null, badge("approved", "approved", "good")),
      el("p", { text: "This exact package is approved. Send the application yourself, then record it on the vacancy page." }),
      el("div", { class: "row" }, el("button", { type: "button", class: "primary", text: "Go to Submission", onclick: () => go(vacancyRoute(id)) }), safeLink(r.url, "Open posting"))));
  } else if (r.blockers.length) {
    out.push(el("section", { class: "card caution" }, el("h2", { text: "This package cannot be approved yet" }),
      list(plainAll(r.blockers)),
      r.blockers.some(OWN_WORDS_PROBLEM) ? letterPlaces(id, onDirty) : null,
      el("div", { class: "row" },
        el("button", { type: "button", class: "primary", text: "Back to the vacancy", onclick: () => go(vacancyRoute(id)) }),
        r.blockers.some((b) => /profile/i.test(b)) ? el("button", { type: "button", text: "Open Profile", onclick: () => go("profile") }) : null)));
  } else {
    out.push(card("Your confirmation",
      changedSince ? el("p", { class: "banner", text: "The package changed since you wrote your answers, so they were cleared. Read it again and answer afresh." }) : null,
      areas.length ? [el("p", { text: "Answer each open point: choose Yes, Only related or No for a requirement of the posting, and write what you checked for the others." }),
        areas.map((a) => a.node || field(plain(a.text), a.area, "", "question"))] : muted("There are no open questions for this package."),
      field("Type " + r.confirm_word + " to confirm that you have read the documents", word),
      need,
      waiting ? el("div", { class: "banner", role: "alert" },
        el("strong", { text: "Waiting for your confirmation. " }),
        "A Windows box asking yes or no has opened on top of your screen. Choose Yes to approve, or No to cancel. If you do not see it, look in the taskbar.") : null,
      el("div", { class: "row" }, button)));
  }
  return out;
}

/* A CV draft built from your facts: it selects and orders what you recorded, and writes nothing new. */
const REQUIREMENT_STATUS = { in_cv: "in the CV", profile_only: "only in your profile: add it to your facts", no_evidence: "nothing recorded" };

const SUPPORT = { shown: "backed by", related: "possibly related, you judge", none: "nothing recorded backs this", short: "recorded, but it does not cover what is asked", outside: "not something a CV entry settles" };

function forgetDrafts(id) {
  for (const kind of ["cv", "letter"]) state.drafts.delete(kind + ":" + id);
}

/* Paragraphs you wrote yourself about why you want a kind of job. A letter offers the best fit as a suggestion in its
   marked place; it stays marked until you delete the mark for that application. Nothing here is written for you. */
function motivationPanel() {
  const host = el("div");
  const draw = (rows) => {
    state.motivation = rows;
    const name = input({ "aria-label": "Name of the paragraph", placeholder: "Name, for example: Hospital work", maxlength: "80" });
    const tags = input({ "aria-label": "Tags", placeholder: "Tags: profession, country, kind of employer (hospital, school, startup, public sector ...)" });
    const language = select(DOCUMENT_LANGUAGES, "en", { "aria-label": "Language of the paragraph" });
    const text = el("textarea", { rows: "4", maxlength: "3000", required: true, "aria-label": "Your paragraph",
      placeholder: "Why this kind of job and employer, in your own words and your own language" });
    host.replaceChildren(
      rows.length ? list(rows.map((r) => el("span", null, el("strong", { text: r.name }),
        " (" + (DOCUMENT_LANGUAGES.find((l) => l[0] === r.language)?.[1] || "any language") + (r.tags.length ? "; " + r.tags.join(", ") : "; no tags: a general one") + "): "
        + (r.text.length > 140 ? r.text.slice(0, 140) + "..." : r.text) + " ",
        actionButton("Remove", async () => {
          if (!await ask("Remove the paragraph \"" + r.name + "\"? It cannot be brought back.")) return;
          draw((await api("/api/motivation", { action: "remove", paragraph: r.id })).paragraphs);
        }, { "aria-label": "Remove the paragraph " + r.name }, "Removing")))) : muted("Nothing saved yet."),
      form("Save the paragraph", async () => {
        draw((await api("/api/motivation", { action: "save", name: name.value, tags: text.value ? tags.value : "", language: language.value, text: text.value })).paragraphs);
        message("Saved. A letter offers it when its tags fit the job.");
      }, el("div", { class: "fields" }, field("Name", name), field("Tags", tags, "Separate with commas. A paragraph with no tags is offered only as a general one."),
        field("Language", language, "A letter offers only paragraphs in its own language."), field("Paragraph", text))));
  };
  const box = el("details", null, el("summary", { text: "Your saved motivation paragraphs" }),
    muted("A letter cannot say why you want this job: only you can. Save paragraphs once; the best fit is offered, unchanged, in the marked place of a letter, and the letter still needs your decision for each application."), host);
  box.addEventListener("toggle", async () => { if (box.open && !host.childElementCount) draw(state.motivation || (await api("/api/motivation", { action: "list" })).paragraphs); });
  return box;
}

/* The marked places of a drafted cover letter, written here instead of in Word. Your words go into the letter exactly as you
   type them; the mark goes only when you press the button that says they are yours. A saved paragraph is offered, editable. */
const OWN_WORDS_PROBLEM = (p) => p.includes("cover-letter-draft.docx") && p.includes("[Your own words");

function letterPlaces(id, onDirty) {
  const host = el("div", { class: "stack" });
  const fields = [];
  const draw = (r) => {
    fields.length = 0;
    host.replaceChildren(...(r.places.length ? [el("h3", { text: "Your own words in the cover letter" }),
      muted("Only you can say why you want this job. Write it here; it goes into the letter exactly as you type it. Nothing is written for you.")] : []),
      ...r.places.map((p) => {
        const text = el("textarea", { rows: "6", maxlength: "3000", value: p.suggested, "aria-label": p.mark });
        fields.push({ text, start: p.suggested });
        return el("div", { class: "stack" },
          el("p", { class: "wrap caution-text", text: p.mark }),
          p.suggested ? muted("Your saved paragraph is shown below. Change it for this employer if you like.") : null,
          text,
          actionButton(p.suggested ? "These are my words: remove the mark" : "Put my words in the letter", async () => {
            const done = await api("/api/vacancy/letter-place", { id, index: p.index, text: text.value });
            fields.length = 0;
            message(done.places.length ? "Saved in the letter. " + plural(done.places.length, "place") + " still marked." : "Saved in the letter. The mark is gone.");
            await refresh();
          }, { class: "primary" }, "Saving"));
      }));
  };
  api("/api/vacancy/letter-places?id=" + encodeURIComponent(id)).then(draw).catch(() => {});
  if (onDirty) onDirty(() => fields.some((f) => f.text.value.trim() && f.text.value !== f.start));
  return host;
}

function draftCard(id, files, problems) {
  const has = (name) => files.includes("documents/" + id + "/" + name);
  const key = (kind) => kind + ":" + id;
  const template = select([["classic", "Classic"], ["modern", "Modern"]], state.template, {
    onchange: (e) => { state.template = e.target.value; },
  });
  const paper = select([["", "From the country conventions"], ["a4", "A4"], ["letter", "US Letter"]], state.paper, {
    onchange: (e) => { state.paper = e.target.value; },
  });
  const options = state.documentOptions?.id === id ? state.documentOptions : null;
  const language = select([["", "From the posting"], ...DOCUMENT_LANGUAGES], state.language, {
    onchange: (e) => { state.language = e.target.value; },
  });
  const region = select([["", "From the vacancy's country" + (options ? " (" + (options.regions.find((r) => r[0] === options.default_region)?.[1] || "none set") + ")" : "")],
    ...(options?.regions || [])], state.region, { onchange: (e) => { state.region = e.target.value; } });
  const profession = select(options?.professions || [["", "General"]], state.profession, {
    onchange: (e) => { state.profession = e.target.value; },
  });
  if (!options) api("/api/documents/options?id=" + encodeURIComponent(id)).then((o) => {
    if (!state.documentOptions || state.documentOptions.id !== id) { state.region = ""; state.profession = ""; state.documentOptions = { ...o, id }; render(); }
  }).catch(() => {});
  const make = (kind, noun, name, route) => actionButton(has(name) ? "Replace the " + noun.replace(/^a /, "") : "Draft " + noun, async () => {
    if (has(name) && !await ask("Overwrite " + name + "? Any edits you made in that file are lost.")) return;
    const here = stayingHere();
    const r = await api(route, { id, replace: has(name), template: state.template, paper: state.paper, language: state.language,
      region: state.region, profession: state.profession });
    state.drafts.set(key(kind), r);
    if (here()) await changed("Draft saved as " + plain(r.file) + ".");
  }, null, "Drafting");
  const shown = (draft) => draft ? [
    el("h3", { text: "Preview of " + plain(draft.file) + " as drafted" }),
    el("div", { class: "pre command", tabindex: "0", text: draft.preview }),
    draft.to_complete?.length ? [el("h3", { text: "To complete yourself" }), list(draft.to_complete)] : null,
    draft.translate?.length ? [el("h3", { text: "Lines to write yourself in " + (DOCUMENT_LANGUAGES.find((l) => l[0] === draft.language)?.[1] || draft.language) }),
      muted("These lines are in another language than the document. Rolekeel does not translate them for you. Open the entry under CV, add your own wording under \"Wording in other languages\", save, and draft again; or choose the language you wrote them in."),
      list(draft.translate.map((t) => t.entry + ": \"" + t.line + "\" (written in " + (DOCUMENT_LANGUAGES.find((l) => l[0] === t.written_in)?.[1] || "another language") + ")"))] : null,
    draft.convention ? [el("h3", { text: "Conventions: " + draft.convention.label }),
      muted("Chosen from " + draft.convention.chosen_from + ". Paper " + draft.convention.paper.toUpperCase() + ", spelling " + draft.convention.spelling + ". Items marked \"customary, check\" are general knowledge, not read on an official page: look at a current local guide."),
      list(draft.convention.notes)] : null,
    draft.plain ? el("details", null, el("summary", { text: "Plain text for an application form" }),
      el("div", { class: "pre command", tabindex: "0", text: draft.plain }),
      el("div", { class: "row" }, actionButton("Copy the plain text", async () => {
        await navigator.clipboard.writeText(draft.plain); message("Copied.");
      }))) : null,
    draft.notes?.length ? [el("h3", { text: "Worth knowing" }), list(draft.notes)] : null,
    draft.coverage?.asked ? el("p", { text: "The posting names " + plural(draft.coverage.asked, "skill") + ": " + draft.coverage.in_cv
      + " in the draft, " + draft.coverage.profile_only + " only in your profile, " + draft.coverage.no_evidence + " with nothing recorded." }) : null,
    draft.requirements?.length ? [el("h3", { text: "What the posting asks, and what backs it" }),
      table(["Asked", "Backed by"], draft.requirements.map((r) => [r.requirement + (r.preferred ? " (nice to have)" : ""),
        REQUIREMENT_STATUS[r.status] + (r.where === "listed" ? ", listed only: no job or project shows it" : "")
        + (r.evidence?.length ? ": " + r.evidence.join("; ") : r.facts.length ? " (" + r.facts.join(", ") + ")" : "")]))] : null,
    draft.conditions?.length ? [el("h3", { text: "What else it asks, set against your facts" }),
      table(["Asked", "Your facts"], draft.conditions.map((r) => [r.requirement + (r.mandatory ? "" : " (nice to have)"),
        SUPPORT[r.support] + (r.evidence.length ? ": " + r.evidence.join("; ") : "")]))] : null,
    draft.order_why?.length ? el("details", null, el("summary", { text: "Why the sections are in this order" }), list(draft.order_why)) : null,
    draft.why?.length ? el("details", null, el("summary", { text: "Why each item was chosen" }),
      list(draft.why.map((w) => w.item + ": " + w.why))) : null,
    draft.left_out?.length ? el("details", null, el("summary", { text: "Left out, and why" }),
      list(draft.left_out.map((w) => w.item + ": " + w.why))) : null,
    draft.excluded?.length ? [el("h3", { text: "Left out because they are not verified or confirmed" }), list(draft.excluded)] : null,
    draft.check.problems.length ? [el("h3", { text: "Document check problems" }), list(plainAll(draft.check.problems))] : null,
  ] : null;
  return card("Tailored CV and cover letter",
    el("p", null, "Word files built from your recorded facts only, with what this posting names first. Edit your facts under ",
      link("cv", "CV"), "."),
    el("div", { class: "fields" }, field("Design", template), field("Paper", paper, "Empty follows the country below."), field("Language", language),
      field("Country conventions", region, "Date form, section order, salutation, what is customary."), field("Profession", profession, "Changes the sections of the CV (English headings).")),
    options?.salary ? muted("Your salary minimum, written as it is in " + (options.regions.find((r) => r[0] === options.default_region)?.[1] || "that country") + ": " + options.salary + ". Nothing is added to a document.") : null,
    el("div", { class: "row" }, make("cv", "a CV", "cv-draft.docx", "/api/vacancy/cv"),
      make("letter", "a cover letter", "cover-letter-draft.docx", "/api/vacancy/letter"),
      has("cv-draft.docx") || has("cover-letter-draft.docx") ? folderButton(id) : null),
    problems.some(OWN_WORDS_PROBLEM) ? [muted("The cover letter has marked places for your own words. Write them below, or in Word and then press \"Check the documents again\". A suggestion from your saved paragraphs stays marked until you confirm it."),
      letterPlaces(id)] : null,
    motivationPanel(),
    has("cv-draft.docx") ? shown(state.drafts.get(key("cv"))) : null,
    has("cover-letter-draft.docx") ? shown(state.drafts.get(key("letter"))) : null);
}

/* Suggestions from your e-mail. Reading changes nothing; you record what you agree with. */
function mailCard(ctx, panel, items) {
  const result = el("div", { "aria-live": "polite" });
  const showSuggestions = (r) => {
    state.mail = r;
    const c = r.counts;
    // what has been recorded meanwhile, here or elsewhere, is no longer suggested
    const status = new Map(items.map((a) => [a.id, a.status]));
    const open = r.suggestions.filter((m) => !m.recorded && status.has(m.id) && status.get(m.id) !== m.suggested);
    result.replaceChildren(el("div", null,
      el("p", { text: plural(c.read, "message") + " read, " + c["with news"] + " with news, " + c.ambiguous + " not matched to one application." }),
      open.length ? table(["Application", "Now", "Suggested", "Date", "Subject", "Action"], open.map((m) => [
        [el("div", { text: m.company }), el("div", { class: "muted", text: m.title })],
        badge(status.get(m.id)), badge(m.suggested), m.date || "unknown", m.subject,
        el("button", {
          type: "button", text: "Review and record", "aria-label": "Review and record: " + m.company + ", " + m.title,
          onclick: () => showOutcomePanel(panel, m, m, () => { m.recorded = true; }),
        }),
      ])) : muted(r.suggestions.length ? "Every suggestion has been recorded."
        : "No suggestion. This does not mean there is no news.")));
  };

  const host = input({ placeholder: "imap.example.com", autocomplete: "off", spellcheck: "false", required: true });
  const user = input({ type: "email", autocomplete: "off", required: true });
  const password = input({ type: "password", autocomplete: "off", required: true });
  const days = input({ type: "number", min: "1", max: "180", value: "30" });
  const inbox = form("Check my inbox", async () => {
    const body = { host: host.value.trim(), user: user.value.trim(), password: password.value, days: days.value };
    password.value = ""; // used for this one request and kept nowhere
    state.mail = null;
    result.replaceChildren(muted("Reading your inbox. This can take a minute."));
    try {
      showSuggestions(await api("/api/mail/check", body));
    } catch (error) {
      result.replaceChildren();
      throw error;
    } finally {
      body.password = "";
    }
  }, [
    el("p", { text: "Your inbox is opened read-only: nothing is sent, moved, deleted or marked as read. The password is used for this one check and is not saved." }),
    el("p", { class: "muted", text: "Most providers need an \"app password\" here, not your normal password: a separate password you create in your mail account's security settings and can delete there at any time. IMAP access may also need to be switched on." }),
    el("div", { class: "fields" },
      field("Mail server (IMAP)", host, "For example imap.gmail.com or outlook.office365.com."),
      field("E-mail address", user), field("App password", password), field("Look back (days)", days)),
  ]);

  const file = el("input", { type: "file", accept: ".eml,.mbox" });
  const read = actionButton("Look in this file", async () => {
    const f = file.files[0];
    if (!f) throw new Error("Choose an .eml or .mbox file first.");
    if (f.size > 8000000) throw new Error("That file is larger than 8 MB.");
    state.mail = null;
    showSuggestions(await api("/api/mail/suggest", { name: f.name, content: await readBase64(f) }));
  }, null, "Reading");

  keepFields(ctx, "mail", { host, user, days }); // never the password
  if (state.mail) showSuggestions(state.mail);

  return el("details", { class: "card", open: !!state.mail }, el("summary", { text: "Suggest outcomes from e-mail" }),
    muted("Suggestions only: your records change only when you record an outcome. Check each one against the message."),
    el("h3", { text: "From a saved message" }),
    el("div", { class: "row end" }, field("Mail file (.eml or .mbox, up to 8 MB)", file), read),
    el("h3", { text: "From your inbox" }), inbox,
    result);
}

function showOutcomePanel(panel, application, suggestion, recorded) {
  panel.replaceChildren(card("Record outcome: " + application.company + ", " + application.title,
    outcomeForm(application.id, suggestion, recorded, null, isClosed(application.status || application.now)),
    el("div", { class: "row" }, el("button", { type: "button", class: "quiet", text: "Cancel", onclick: () => panel.replaceChildren() }))));
  panel.scrollIntoView({ block: "nearest" });
  panel.querySelector("select").focus();
}

/* ------------------------------------------------------------------------------------------------ Applications */
const COLUMN_HELP = [
  ["company", "required"], ["title", "required: the job title"],
  ["status", "seen, applied, assessment, interview, offer, rejected or withdrawn; may be left out where applied_on is given"],
  ["applied_on", "day you applied, 2026-09-03 or 03.09.2026"], ["status_on", "day of the current status, written the same way"],
  ["furthest_stage", "applied, assessment, interview or offer"], ["url", "posting address"],
  ["requisition_id", "the employer's job number"], ["location", "city or free text"], ["country", "name or two-letter code"],
  ["source", "where you found it"], ["category", "your own role group"], ["cv_variant", "which CV you sent"], ["note", "free text"],
];

function importResult(r) {
  const rows = (items) => list(items.map(([row, why]) => "Row " + row + ": " + why));
  return [
    el("p", {
      role: "status",
      text: "Preview: " + plural(r.added.length, "record") + " would be added, " + r.skipped.length + " skipped as already recorded"
        + (r.errors.length ? ", " + plural(r.errors.length, "row") + " invalid and left out. Correct them first, or import only the good rows." : "."),
    }),
    r.assumed ? el("p", { class: "banner", text: plural(r.assumed, "row") + " with a date applied and no status will be recorded as applied. "
      + "Notes are not read for a status: if one was rejected or went further, add a status column first." }) : null,
    r.errors.length ? [el("h3", { text: "Errors" }), rows(r.errors)] : null,
    r.skipped.length ? [el("h3", { text: "Skipped" }), rows(r.skipped)] : null,
    r.added.length ? table(["Company", "Title", "Status", "Applied on"], r.added.slice(0, 200).map((a) => [a.company, a.title, badge(a.status), a.applied_on])) : null,
    r.added.length > 200 ? muted("Only the first 200 are shown.") : null,
  ];
}

function historyImportCard() {
  const file = el("input", { type: "file", accept: ".csv,.json" });
  const result = el("div");
  const showResult = (r) => result.replaceChildren(el("div", null, importResult(r)));
  let chosen = null;
  const importButton = actionButton("Import", async () => {
    const r = await api("/api/history/import", chosen);
    if (!r.added.length) {
      showResult(r);
      return;
    }
    await changed("Imported " + plural(r.added.length, "record")
      + (r.errors.length ? ", left out " + plural(r.errors.length, "invalid row") : "") + ". The previous tracker is saved as " + r.backup + ".");
  }, { class: "primary" }, "Importing");
  importButton.hidden = true;
  file.addEventListener("change", () => { chosen = null; importButton.hidden = true; result.replaceChildren(); });
  const preview = actionButton("Preview", async () => {
    const f = file.files[0];
    if (!f) throw new Error("Choose a .csv or .json file first.");
    const body = { name: f.name, content: await readUtf8(f) };
    const r = await api("/api/history/preview", body);
    if (file.files[0] !== f) return;
    chosen = { ...body, skip_invalid: r.errors.length > 0, expected: { added: r.added.length, errors: r.errors.length } };
    importButton.hidden = !r.added.length;
    importButton.textContent = r.errors.length
      ? "Import " + plural(r.added.length, "good row") + ", leave out " + r.errors.length : "Import";
    showResult(r);
  }, null, "Reading");
  const undo = actionButton("Undo last import", async () => {
    if (!await ask("Take back the latest import? Records you changed afterwards stay.")) return;
    const r = await api("/api/history/undo", {});
    await changed("Removed " + plural(r.removed, "record") + ", kept " + r.kept + " you had changed. Backup: " + r.backup + ".");
  });
  return el("details", { class: "card" }, el("summary", { text: "Import past applications" }),
    el("p", { text: "A CSV file (comma or semicolon) with a header row, or a JSON list of objects. Leave unknown values empty. The preview shows every row that would be left out. Dates: 2026-09-03 or 03.09.2026. Imported records are history, not approvals." }),
    el("details", null, el("summary", { text: "Column names" }), facts(COLUMN_HELP.map(([name, help]) => [el("code", { text: name }), help]))),
    el("div", { class: "row end" }, field("File", file), preview, importButton, undo),
    result);
}

async function applicationsScreen(ctx) {
  const [{ items }, vacancies] = await Promise.all([api("/api/applications"), api("/api/vacancies").catch(() => ({ items: [] }))]);
  const stored = new Set(vacancies.items.map((v) => v.id));
  items.sort((a, b) => String(b.applied_on || "").localeCompare(String(a.applied_on || "")));
  const panel = el("div");
  const record = (a) => el("button", {
    type: "button", text: "Record outcome", "aria-label": "Record outcome: " + a.title + ", " + a.company,
    onclick: () => showOutcomePanel(panel, a),
  });
  // imported applications have no vacancy page, so their date is corrected here
  const redate = (a) => stored.has(a.id) ? null : el("button", {
    type: "button", text: "Change date", "aria-label": "Change application date: " + a.title + ", " + a.company,
    onclick: () => {
      panel.replaceChildren(card("Date you applied: " + a.company + ", " + a.title,
        appliedDateForm(a.id, a.applied_on, () => panel.replaceChildren())));
      panel.scrollIntoView({ block: "nearest" });
    },
  });
  return [heading("Applications"), historyImportCard(), mailCard(ctx, panel, items), panel,
    items.length ? table(["Job", "Company", "Status", "Applied on", "Source", "Action"], items.map((a) => [
      [stored.has(a.id) ? vacancyLink(a.id, a.title) : el("span", { text: a.title }),
        a.imported ? el("div", { class: "muted", text: "imported" }) : null,
        a.url ? el("div", null, safeLink(a.url, "posting")) : null],
      a.company, badge(a.status), a.applied_on || "not recorded", a.source, a.status === "seen" ? null : [record(a), " ", redate(a)]]))
      : empty("No applications recorded yet. Import your history above, or record one from a vacancy after you submit it.")];
}

/* ------------------------------------------------------------------------------------------------ Insights */
const ENOUGH = 10; // below this many applications a percentage says little
const share = (part, whole) => part + " of " + whole + (whole >= ENOUGH ? " (" + Math.round(100 * part / whole) + "%)" : "");
const bar = (label, part, whole) => el("div", { class: "bar-row" },
  el("span", { class: "wrap", text: label }),
  el("progress", { max: String(Math.max(1, whole)), value: String(part), "aria-label": label + ": " + share(part, whole) }),
  el("span", { text: share(part, whole) }));
const MEASURES = [["responses", "Any response"], ["assessments_or_beyond", "Assessment or beyond"],
  ["interviews_or_beyond", "Interview or beyond"], ["offers", "Offers"], ["rejections", "Rejections"]];
const measures = (group) => [MEASURES.map(([key, label]) => bar(label, group[key], group.applications)),
  group.response_range ? muted("With " + group.applications + " applications the response share could plausibly be anywhere from "
    + Math.round(100 * group.response_range[0]) + "% to " + Math.round(100 * group.response_range[1]) + "%.") : null];

function breakdown(title, groups, onlyRepeated) {
  const all = Object.entries(groups);
  const shown = onlyRepeated ? all.filter(([, g]) => g.applications > 1) : all;
  const single = all.length - shown.length;
  return card(title,
    single ? muted(plural(single, "variant") + " used once each, which compares nothing.") : null,
    shown.length ? table(["Group", "Applications", "Responses", "Interview or beyond", "Offers"], shown.slice(0, 20).map(([name, g]) => [
      [name, g.applications < ENOUGH ? el("div", { class: "muted", text: "too few to compare" }) : null],
      String(g.applications), share(g.responses, g.applications), share(g.interviews_or_beyond, g.applications), share(g.offers, g.applications)])) : null,
    shown.length > 20 ? muted("The 20 largest groups are shown.") : null);
}

function followUpButton(p, action, text) {
  return actionButton(text, async () => { await api("/api/follow-up", { id: p.id, action }); await refresh(); },
    { "aria-label": text + ": " + p.company + ", " + p.title }, "Saving");
}

async function insightsScreen({ arg }) {
  const s = await api("/api/stats");
  const n = s.overall.applications;
  if (!n) return [heading("Insights"), empty("Nothing to analyse yet. ", link("applications", "Import your past applications"), " or record new ones.")];
  const figure = (number, label) => el("div", { class: "figure" }, el("strong", { text: String(number) }), label);
  const statuses = Object.entries(s.status_now).sort((a, b) => b[1] - a[1]);
  const missing = Object.entries(s.missing).filter(([, count]) => count);
  if (arg === "follow-up") setTimeout(() => $("follow-up")?.scrollIntoView(), 0);
  return [heading("Insights"),
    el("p", { text: "Counts from your own records as of " + s.as_of + ". They do not show causes: a rejection or silence does not say why. Percentages appear only where a group has " + ENOUGH + " or more applications." }),
    el("div", { class: "figures" }, figure(n, "applications"), figure(s.imported, "of them imported"),
      figure(s.pending.length, "waiting for a response"), figure(s.follow_up.length, "waiting " + s.follow_up_days + "+ days")),
    el("div", { class: "grid" },
      card("All applications", measures(s.overall)),
      card("Sent " + s.mature.days + " or more days ago", s.mature.applications ? measures(s.mature) : muted("None that old yet.")),
      card("Status now", statuses.map(([name, count]) => bar(name, count, n)))),
    s.recommendations?.length ? card("What the numbers suggest", list(s.recommendations)) : null,
    s.stalled?.length ? card("Interviews and assessments with no news",
      table(["Days", "Company", "Job", "Stage"], s.stalled.map((p) => [String(p.days), p.company, p.title, p.status]))) : null,
    s.caveats?.length ? card("Read these figures with care", list(s.caveats)) : null,
    s.response_times?.counted ? card("Time to a response", el("p", null, plural(s.response_times.counted, "dated response") + ": between " +
      s.response_times.shortest + " and " + s.response_times.longest + " days" +
      (s.response_times.median_days !== null ? ", half within " + s.response_times.median_days + " days." : "."))) : null,
    el("section", { class: "card", id: "follow-up" }, el("h2", { text: "Follow-up list" }),
      muted("A reminder to look, not a reason by itself to contact anyone. Nothing is ever sent for you."),
      s.follow_up.length
        ? table(["Days waiting", "Company", "Job", "Your choice"], s.follow_up.map((p) => [String(p.days), p.company, p.title,
          el("div", { class: "row" }, followUpButton(p, "done", "I followed up"), followUpButton(p, "stop", "Do not follow up"))]))
        : muted("Nothing has been waiting " + s.follow_up_days + " days or more."),
      s.follow_up_held?.length ? el("details", null, el("summary", { text: "Left off the list: " + s.follow_up_held.length }),
        el("ul", null, s.follow_up_held.map((p) => el("li", null, p.company + ", " + p.title + ": " + p.why + " ",
          p.why.startsWith("you followed up") ? null : followUpButton(p, "resume", "Remind me again"))))) : null),
    breakdown("By role category", s.by_category),
    breakdown("By source", s.by_source),
    breakdown("By CV variant", s.by_cv_variant, true),
    card("Missing data", missing.length
      ? list(missing.map(([name, count]) => name.replace(/_/g, " ") + ": not recorded for " + count + " of " + n))
      : muted("Nothing is missing."))];
}

/* ------------------------------------------------------------------------------------------------ Skills */
async function skillsScreen() {
  const { lanes } = await api("/api/shortlist?limit=1").catch(() => ({ lanes: [] }));
  if (!lanes.includes(state.skillLane)) state.skillLane = "";
  const [data, advice] = await Promise.all([api("/api/skills?lane=" + encodeURIComponent(state.skillLane)),
    api("/api/careers").catch(() => null)]);
  const n = data.postings;
  watchReading(data.reading, "skills");
  const picker = lanes.length ? select([["", "All directions"], ...lanes.map((name) => [name, name])], state.skillLane, {
    id: "skill-lane",
    onchange: (e) => { state.skillLane = e.target.value; refresh().then(() => $("skill-lane") && $("skill-lane").focus()); },
  }) : null;
  const head = heading("Skills", picker && [el("label", { for: "skill-lane", text: "Direction" }), picker]);
  if (!n) return [head, readingNote(data.reading), empty(data.reading && data.reading.active ? "Postings are being read." : "No postings to read yet. Add vacancies, or read your sources from Today.")];
  const rows = (items) => items.map((row) => [
    bar(row.skill, row.postings, n),
    row.required ? el("div", { class: "muted", text: "stated as a requirement in " + row.required }) : null,
    row.as_preferred ? el("div", { class: "muted", text: "also nice-to-have in " + row.as_preferred }) : null,
  ]);
  return [head,
    readingNote(data.reading),
    el("p", { text: "Across " + plural(n, "posting") + " you could still consider (not blocked, not dismissed). This comes from reading the postings' wording, which can miss or misread things." }),
    n < 20 ? muted("Few postings so far: treat this as a hint, not a trend.") : null,
    el("div", { class: "grid" },
      card("Asked for and not in your records", data.missing.length ? rows(data.missing) : muted("Nothing from the skill list.")),
      card("Asked for and already yours", data.yours.length ? rows(data.yours) : muted("None."))),
    data.recommendations?.length ? card("What to do about it", list(data.recommendations)) : null,
    careerCards(advice),
    data.fit?.closest?.length ? card("Postings closest to your skills",
      table(["Job", "Company", "You have", "Missing"], data.fit.closest.map((c) =>
        [vacancyLink(c.id, c.title), c.company, c.held + " of " + c.asked, c.missing.join(", ") || "-"]))) : null,
    card("Yours that no posting names", data.unused.length ? list(data.unused) : muted("None."))];
}

/* Directions and next steps, counted from your facts and the stored postings; nothing is guessed by a model. */
function careerCards(advice) {
  if (!advice?.directions?.length) return null;
  return [
    advice.steps?.length ? card("Next steps", list(advice.steps.map((s) => s.text))) : null,
    card("Directions in your stored postings",
      advice.enough ? null : muted("Few postings so far: read these as hints."),
      table(["Direction", "Postings", "Skills asked that you have", "Often missing"], advice.directions.map((d) => [
        d.direction, String(d.postings), d.asked_mentions ? d.held_mentions + " of " + d.asked_mentions : "-",
        d.missing.slice(0, 5).map((m) => m.skill).join(", ") || "-"]))),
    advice.unlock?.length ? card("Skills that would open the most postings",
      table(["Skill", "Postings naming it", "Requiring it", "Would complete"], advice.unlock.slice(0, 8).map((u) => [u.skill, String(u.postings), String(u.required), String(u.completes)]))) : null,
  ];
}

/* ------------------------------------------------------------------------------------------------ CV */
const KIND_LABELS = {
  summary: "Summary", education: "Education", employment: "Job", skill: "Skill", project: "Project",
  qualification: "Certificate or licence", language: "Language", other: "Other",
  personal: "Personal detail (only if you want it on a CV)",
};
const DOCUMENT_LANGUAGES = [["en", "English"], ["de", "German"], ["fr", "French"], ["es", "Spanish"], ["pt", "Portuguese"], ["it", "Italian"], ["nl", "Dutch"]];
const STATUS_LABELS = {
  verified: "Verified: a file shows it", confirmed: "Confirmed: I state it myself",
  inferred: "Inferred: not confirmed, do not claim", unsupported: "Unsupported: never claim",
};
const joined = (items) => (items || []).join("\n");

function factEntry(item, data, open) {
  const evidence = [...new Set([...data.evidence_files, item.evidence].filter(Boolean))];
  const f = {
    kind: select(data.kinds.map((k) => [k, KIND_LABELS[k] || k]), item.kind || "skill"),
    name: input({ value: item.name || "" }),
    status: select(data.statuses.map((k) => [k, STATUS_LABELS[k] || k]), item.status || "confirmed"),
    organisation: input({ value: item.organisation || "" }),
    start: input({ value: item.start || "", placeholder: "2024-03" }),
    end: input({ value: item.end || "", placeholder: "2025-02" }),
    details: el("textarea", { rows: "4", value: joined(item.details) }),
    also: el("textarea", { rows: "2", value: joined(item.also) }),
    evidence: select([["", "None"], ...evidence], item.evidence || ""),
    note: input({ value: item.note || "" }),
  };
  const wordings = DOCUMENT_LANGUAGES.map(([code, label]) => ({
    code,
    label,
    name: input({ value: item["name_" + code] || "" }),
    organisation: input({ value: item["organisation_" + code] || "" }),
    details: el("textarea", { rows: "3", value: joined(item["details_" + code]) }),
  }));
  const upload = el("input", { type: "file", accept: ".pdf,.docx,.txt,.md,.png,.jpg,.jpeg" });
  upload.addEventListener("change", async () => {
    const file = upload.files[0];
    if (!file) return;
    try {
      if (file.size > 8000000) throw new Error("That file is larger than 8 MB.");
      const saved = await api("/api/facts/evidence", { name: file.name, content: await readBase64(file) });
      f.evidence.append(el("option", { value: saved.evidence, text: saved.evidence }));
      f.evidence.value = saved.evidence;
      f.evidence.dispatchEvent(new Event("input", { bubbles: true }));
      message("File kept. Save your facts to use it.");
    } catch (error) {
      fail(error);
    }
    upload.value = "";
  });
  const title = el("summary", { class: "wrap" });
  const retitle = () => {
    title.textContent = (KIND_LABELS[f.kind.value] || f.kind.value) + ": " + (f.name.value.trim() || "(new entry)")
      + (f.status.value === "confirmed" ? "" : " [" + f.status.value + "]");
  };
  for (const node of [f.kind, f.name, f.status]) node.addEventListener("input", retitle);
  retitle();
  const node = el("details", { class: "entry", open }, title,
    el("div", { class: "fields" },
      field("Kind", f.kind),
      field("Name", f.name, "Job title, degree, skill, certificate or project name."),
      field("How sure is this?", f.status, "Only verified and confirmed facts go into a CV."),
      field("Employer or school", f.organisation, "Optional."),
      field("From", f.start, "Optional, for example 2024-03."),
      field("To", f.end, "Leave empty if it is still going on."),
      field("What you did or can show", f.details, "One line each, in your own words. Used exactly as written.", "full"),
      field("Other names for it", f.also, "Optional, one per line, for example another spelling."),
      field("Evidence file", f.evidence, "Needed for \"Verified\"."),
      field("Add an evidence file", upload, "A certificate or reference. A copy is kept on this computer."),
      field("Private note", f.note, "Never put into a CV.")),
    el("details", null, el("summary", { text: "Wording in other languages (optional)" }),
      muted("Nothing is translated for you, ever. A document in a language uses your wording in that language; fill in only the languages you write in, and only what you wrote yourself."),
      wordings.map((w) => el("details", null, el("summary", { text: w.label }), el("div", { class: "fields" },
        field("Name in " + w.label, w.name),
        field("Employer or school in " + w.label, w.organisation),
        field("What you did, in " + w.label, w.details, "One line each.", "full"))))),
    el("div", { class: "row" }, el("button", { type: "button", class: "quiet", text: "Remove this entry", onclick: () => node.remove() })));
  node.read = () => ({
    kind: f.kind.value, name: f.name.value.trim(), status: f.status.value, organisation: f.organisation.value.trim(),
    start: f.start.value.trim(), end: f.end.value.trim(), evidence: f.evidence.value, note: f.note.value.trim(),
    details: lines(f.details.value), also: lines(f.also.value),
    ...Object.fromEntries(wordings.flatMap((w) => [["name_" + w.code, w.name.value.trim()],
      ["organisation_" + w.code, w.organisation.value.trim()], ["details_" + w.code, lines(w.details.value)]])),
  });
  return node;
}

/* Facts proposed from a CV the person already has. Each is read, corrected if need be and added on its own. */
function importCard(unsaved) {
  const file = el("input", { type: "file", accept: ".docx,.pdf,.txt,.md" });
  file.addEventListener("change", async () => {
    const chosen = file.files[0];
    if (!chosen) return;
    try {
      if (unsaved()) throw new Error("Save your facts first.");
      if (chosen.size > 8000000) throw new Error("That file is larger than 8 MB.");
      state.cvImport = await api("/api/facts/import", { name: chosen.name, content: await readBase64(chosen) });
      await changed("Read " + chosen.name + ". Nothing is saved yet: check each entry and add the ones that are right.");
    } catch (error) {
      fail(error);
    }
    file.value = "";
  });
  const found = state.cvImport;
  const proposal = (item) => {
    const f = {
      kind: select(Object.entries(KIND_LABELS), item.fact.kind),
      name: input({ value: item.fact.name }),
      organisation: input({ value: item.fact.organisation || "" }),
      start: input({ value: item.fact.start || "" }),
      end: input({ value: item.fact.end || "" }),
      details: el("textarea", { rows: "3", value: joined(item.fact.details) }),
    };
    const drop = () => { found.proposals.splice(found.proposals.indexOf(item), 1); };
    const post = async () => {
      await api("/api/facts/import/add", { fact: {
        kind: f.kind.value, name: f.name.value.trim(), organisation: f.organisation.value.trim(),
        start: f.start.value.trim(), end: f.end.value.trim(), details: lines(f.details.value) } });
      drop();
    };
    const add = actionButton("Correct: add to my facts", async () => {
      if (unsaved()) throw new Error("Save your facts first.");
      await post();
      await changed("Added: " + f.name.value.trim());
    }, null, "Adding");
    const short = item.fact.kind === "skill" || item.fact.kind === "language"; // a name is all they have
    const node = el("div", { class: "entry" },
      el("div", { class: "fields" }, field("Kind", f.kind), field("Name", f.name),
        short ? null : [field("Employer or school", f.organisation),
          field("From", f.start), field("To", f.end, "Empty means still going on."),
          field("What you did", f.details, "One line each.", "full")]),
      short ? null : muted("Read from: " + item.source.join(" / ")), // a skill or language is its own source
      item.doubts.length ? muted("Please check: " + item.doubts.join("; ")) : null,
      item.known ? muted("Your facts already hold this.") : null,
      el("div", { class: "row" }, item.known ? null : add,
        el("button", { type: "button", class: "quiet", text: "Skip", onclick: () => { drop(); node.remove(); } })));
    node.post = item.known ? null : post; // used by "Add all": the values as they stand in the form now
    node.nameText = () => f.name.value.trim();
    return node;
  };
  const nodes = found ? found.proposals.map(proposal) : [];
  const addAll = nodes.filter((n) => n.post).length > 1 ? actionButton("Add all " + nodes.filter((n) => n.post).length + " entries as shown", async () => {
    if (unsaved()) throw new Error("Save your facts first.");
    if (nodes.some((n) => n.post && !n.nameText())) throw new Error("Give every entry a name, or skip the empty one.");
    let added = 0;
    try {
      for (const n of nodes.filter((n) => n.post)) { await n.post(); added += 1; }
    } finally {
      if (added) await changed("Added " + plural(added, "entry", "entries") + " to your facts. Open any entry below to correct it.");
    }
  }, { class: "primary" }, "Adding") : null;
  return card("Fill in from a CV you already have",
    muted("Word, PDF or text, in English, German, French, Spanish, Portuguese, Italian or Dutch. Nothing is added until you confirm it, one entry at a time. Contact details are not taken over."),
    field("Your CV", file),
    found ? [found.warnings?.length ? [el("h3", { text: "Worth a look before you add anything" }), list(found.warnings)] : null,
      addAll, nodes,
      found.unplaced.length ? el("details", null, el("summary", { text: "Not used from the file: " + found.unplaced.length + " lines" }), list(found.unplaced)) : null] : null);
}

async function cvScreen({ onDirty }) {
  const [data, raw] = await Promise.all([api("/api/facts/form"), api("/api/facts").catch(() => ({ text: "" }))]);
  const entries = el("div", null, data.facts.map((item) => factEntry(item, data, false)));
  const collect = () => [...entries.children].map((node) => node.read());
  const before = JSON.stringify(collect());
  const formDirty = () => JSON.stringify(collect()) !== before;
  const text = editor("Facts file", raw.text, 18);
  onDirty(formDirty);
  onDirty(text.dirty);

  const newKind = select(data.kinds.map((k) => [k, KIND_LABELS[k] || k]), "employment", { "aria-label": "Kind of new entry" });
  const addEntry = el("button", {
    type: "button", text: "Add an entry", disabled: !!data.problem,
    onclick: () => {
      const node = factEntry({ kind: newKind.value }, data, true);
      entries.append(node);
      node.querySelector("input").focus();
    },
  });
  const save = actionButton("Save facts", async () => {
    if (text.dirty() && !await ask("The Advanced editor has unsaved changes. Saving this form discards them. Continue?")) return;
    const items = collect();
    const unnamed = items.findIndex((item) => !item.name);
    if (unnamed >= 0) {
      entries.children[unnamed].open = true;
      throw new Error("Give every entry a name, or remove the empty one.");
    }
    await api("/api/facts/form", { facts: items });
    dirtyChecks = [];
    await changed("Your facts are saved.");
  }, { class: "primary", disabled: !!data.problem }, "Saving");
  const begin = data.facts.length || data.problem ? null : actionButton("Start from my profile", async () => {
    if (formDirty() && !await ask("Discard what you typed and start from your profile?")) return;
    const r = await api("/api/facts/start", {});
    dirtyChecks = [];
    await changed("Added " + plural(r.items, "entry", "entries") + " from your profile. Now add your jobs, studies and projects.");
  });
  const saveText = actionButton("Save text", async () => {
    if (formDirty() && !await ask("The form has unsaved changes. Saving the text discards them. Continue?")) return;
    await api("/api/facts", { text: text.area.value });
    dirtyChecks = [];
    await changed("Saved. The previous version is kept as a backup.");
  }, null, "Saving");

  return [heading("CV"),
    el("p", null, "A CV draft is built only from the facts below: nothing is written for you. To draft one, open a job under ",
      link("vacancies", "Vacancies"), " and use \"Draft a CV\"."),
    data.problem ? el("section", { class: "card caution" }, el("h2", { text: "Your facts file has an error" }),
      el("p", { class: "wrap", text: data.problem }), muted("Correct it under Advanced. The form is off so that nothing gets overwritten.")) : null,
    data.problem ? null : importCard(formDirty),
    card("What you can claim",
      data.facts.length ? muted("Open an entry to change it.") : muted("Nothing recorded yet. Start from your profile, then add your jobs, studies and projects."),
      entries,
      el("div", { class: "row" }, newKind, addEntry, begin),
      el("div", { class: "row save-row" }, save)),
    el("details", { class: "card", open: !!data.problem }, el("summary", { text: "Advanced: edit the facts file as text" }),
      muted("Not needed for normal use. An invalid file is not saved."), text.area, el("div", { class: "row" }, saveText))];
}

/* ------------------------------------------------------------------------------------------------ Profile */
const LEVELS = [["none", "none"], ["a1", "A1"], ["a2", "A2"], ["b1", "B1"], ["b2", "B2"], ["c1", "C1"], ["c2", "C2"], ["native", "native"]];
// names such as "United Kingdom" hold spaces, so only commas, semicolons and lines separate; the program reads them
const codes = (text) => text.split(/[,;\n]+/).map((x) => x.trim()).filter(Boolean);
const lines = (text) => text.split("\n").map((s) => s.trim()).filter(Boolean);

function languageRow(name, level) {
  const language = input({ value: name, placeholder: "english", "aria-label": "Language", class: "grow" });
  const choice = select([["", "Not said"], ...LEVELS], level, { "aria-label": "Level" });
  const row = el("div", { class: "lang-row" }, language, choice,
    el("button", { type: "button", class: "quiet", text: "Remove", "aria-label": "Remove language", onclick: () => row.remove() }));
  row.read = () => [language.value.trim().toLowerCase(), choice.value];
  return row;
}

/* Facts about study, experience and licences. Empty always means "not said", never "none". */
const DEGREES = [["", "Not said"], ["none", "No completed degree or training"], ["school", "School certificate"],
  ["vocational", "Vocational training"], ["bachelor", "Bachelor"], ["master", "Master"], ["doctorate", "Doctorate"]];

function backgroundFields(known) {
  const areas = Object.entries(known.experience || {}).map(([area, years]) => area + ": " + years).join("\n");
  const f = {
    student: select([["", "Not said"], ["no", "No, I am not a student"], ["yes", "Yes, I am a student"]], known.student || ""),
    graduation: input({ type: "month", value: known.graduation || "" }),
    degree_level: select(DEGREES, known.degree_level || ""),
    study_fields: el("textarea", { rows: "3", value: joined(known.study_fields), placeholder: "business informatics" }),
    experience: el("textarea", { rows: "6", value: areas, placeholder: "data analysis: 2\nSQL: 2\nSAP: 0" }),
    experience_complete: el("input", { type: "checkbox" }),
    licences: el("textarea", { rows: "2", value: known.licences ? known.licences.join("\n") || "none" : "", placeholder: "driving licence" }),
  };
  f.experience_complete.checked = known.experience_complete === true;
  const collect = () => {
    const out = {};
    for (const key of ["student", "graduation", "degree_level"]) if (f[key].value) out[key] = f[key].value;
    const fields = lines(f.study_fields.value);
    if (fields.length) out.study_fields = fields;
    const experience = {};
    for (const line of lines(f.experience.value)) {
      const found = line.match(/^(.*?)\s*[:=]\s*([0-9]+(?:[.,][0-9]+)?)\s*(?:years?|yrs?|jahre?)?$/i);
      if (!found || !found[1]) throw new Error("Write each experience line as area: years, for example SQL: 2 (got \"" + line + "\").");
      experience[found[1].toLowerCase()] = Number(found[2].replace(",", "."));
    }
    if (Object.keys(experience).length) out.experience = experience;
    if (f.experience_complete.checked) out.experience_complete = true;
    const licences = lines(f.licences.value);
    if (licences.length) out.licences = licences.length === 1 && /^(none|keine?)$/i.test(licences[0]) ? [] : licences;
    return out;
  };
  const nodes = [
    muted("These decide the most: whether you are a student, your degree and field, and your experience by area change which jobs are excluded or left open. Leave empty what you do not want to say: it is then asked, never assumed."),
    el("div", { class: "fields" },
      field("Are you currently a student?", f.student),
      field("Graduation (done or expected)", f.graduation),
      field("Highest completed degree", f.degree_level),
      field("Field of study or training", f.study_fields, "One per line."),
      field("Years of experience by area or tool", f.experience, "One per line as area: years. Write 0 for something you have not done."),
      field("Licences", f.licences, "One per line, or the word none.")),
    el("label", { class: "check" }, f.experience_complete, " The experience list is complete: I have no professional experience in other areas"),
  ];
  return { nodes, collect };
}

/* A group of tick boxes. Values already in the profile that are not offered stay as their own box. */
function checks(options, selected) {
  const chosen = (selected || []).map((x) => String(x).toLowerCase());
  const all = [...options, ...chosen.filter((x) => !options.some(([v]) => v === x)).map((x) => [x, x])];
  const boxes = all.map(([value, label]) => {
    const box = el("input", { type: "checkbox", value });
    box.checked = chosen.includes(value);
    return { box, node: el("label", { class: "check" }, box, " " + label) };
  });
  return { node: el("div", { class: "checks" }, boxes.map((b) => b.node)), values: () => boxes.filter((b) => b.box.checked).map((b) => b.box.value) };
}
const ARRANGEMENTS = [["onsite", "On site"], ["hybrid", "Hybrid"], ["remote", "Remote (any)"],
  ["remote-worldwide", "Remote, open worldwide"], ["remote-regional", "Remote, limited to some countries"]];
const EMPLOYMENT = [["full-time", "Full-time"], ["part-time", "Part-time"], ["internship", "Internship"],
  ["working-student", "Working student"], ["temporary", "Temporary"]];


/* Countries, regions and towns are chosen by name, in any language; codes work too. The lists come from the program
   itself (no online lookup). */
let countryCache;
const loadCountries = () => countryCache || (countryCache = api("/api/places/countries").catch(() => ({ countries: [], regions: [] })));
let datalistNumber = 0;

/* A text box that suggests country names and says what it understood ("Deutschland" -> Germany). */
function countryBox(value, props) {
  const options = el("datalist", { id: "countries-" + (++datalistNumber) });
  const box = input({ ...props, value: value || "", list: options.id, autocomplete: "off" });
  const note = el("small", { class: "muted", role: "status" });
  loadCountries().then((d) => options.append(...d.countries.map((c) => el("option", { value: c.name, label: c.code }))));
  let wanted = 0;
  const check = async () => {
    const text = box.value.trim();
    const mine = ++wanted;
    note.textContent = "";
    if (!text) return;
    const found = await api("/api/places/country?q=" + encodeURIComponent(text)).catch(() => null);
    if (mine !== wanted || !found) return;
    note.textContent = found.status === "ok" ? found.name + " (" + found.code + ")"
      : found.message + (found.options.length && found.status === "unknown" ? "" : "");
  };
  box.addEventListener("change", check);
  if (value) check();
  return { node: el("div", { class: "pick" }, box, options, note), box, check };
}

/* A list of countries as removable chips; also accepts a region (EU, EMEA, GCC ...) and adds its countries. */
function countryChips(initial, { regions } = {}) {
  const chosen = [];
  const row = el("div", { class: "chips" });
  const picker = countryBox("", { placeholder: "Type a country, in any language" });
  const message = el("small", { class: "muted", role: "status" });
  const draw = () => {
    row.replaceChildren(...chosen.map((c, i) => el("span", { class: "chip" }, c.label, " ",
      el("button", { type: "button", class: "chip-x", "aria-label": "Remove " + c.label, text: "x",
        onclick: () => { chosen.splice(i, 1); draw(); } }))));
  };
  const addCode = (code, label) => { if (!chosen.some((c) => c.code === code)) chosen.push({ code, label: label || code }); };
  const addText = async (text) => {
    text = text.trim();
    if (!text) return;
    const found = await api("/api/places/country?q=" + encodeURIComponent(text)).catch(() => null);
    if (found && found.status === "ok") { addCode(found.code, found.name + " (" + found.code + ")"); message.textContent = ""; }
    else {
      const list = await loadCountries();
      const region = regions && list.regions.find((r) => r.label.toLowerCase() === text.toLowerCase() || r.key === text.toLowerCase());
      if (region) { region.members.forEach((c) => addCode(c, (list.countries.find((x) => x.code === c) || {}).name + " (" + c + ")")); message.textContent = region.label + " added: " + region.members.length + " countries. Remove any that do not apply."; }
      else if (found) { addCode(text, text); message.textContent = found.message; if (found.status === "unknown") chosen.pop(); }
    }
    draw();
  };
  const add_ = el("button", { type: "button", text: "Add", onclick: async () => { await addText(picker.box.value); picker.box.value = ""; picker.node.querySelector("small").textContent = ""; } });
  picker.box.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); add_.click(); } });
  const preset = regions ? el("select", { "aria-label": "Add a region" }, el("option", { value: "", text: "Add a region ..." })) : null;
  if (preset) {
    loadCountries().then((d) => preset.append(...d.regions.map((r) => el("option", { value: r.key, text: r.label }))));
    preset.addEventListener("change", async () => { if (preset.value) { await addText(preset.value); preset.value = ""; } });
  }
  (initial || []).forEach((c) => addCode(c, c));
  // codes shown as names once the list is known
  loadCountries().then((d) => { chosen.forEach((c) => { const f = d.countries.find((x) => x.code === c.code); if (f) c.label = f.name + " (" + f.code + ")"; }); draw(); });
  draw();
  return { node: el("div", null, row, el("div", { class: "lang-row" }, picker.node, add_, preset), message),
    values: () => chosen.map((c) => c.code), pending: () => picker.box.value.trim(), addText };
}

/* A town with its country: names a question when several countries share the town's name. */
function townBox(value, getCountry) {
  const options = el("datalist", { id: "towns-" + (++datalistNumber) });
  const box = input({ value: value || "", list: options.id, autocomplete: "off", "aria-label": "City" });
  const note = el("small", { class: "muted", role: "status" });
  let asked = 0;
  box.addEventListener("input", async () => {
    const mine = ++asked;
    const found = await api("/api/places/search?q=" + encodeURIComponent(box.value.trim()) + "&country=" + encodeURIComponent(getCountry())).catch(() => null);
    if (mine === asked && found) options.replaceChildren(...found.places.map((p) => el("option", { value: p.name, label: p.country_name })));
  });
  const check = async () => {
    const mine = ++asked;
    const found = await api("/api/places/check?city=" + encodeURIComponent(box.value.trim()) + "&country=" + encodeURIComponent(getCountry())).catch(() => null);
    if (mine === asked && found) note.textContent = ["ambiguous", "conflict", "check"].includes(found.status) ? found.message : "";
  };
  box.addEventListener("change", check);
  return { node: el("div", { class: "pick" }, box, options, note), box, check };
}

const PERMISSION = [["citizen", "I am a citizen"], ["permanent", "I am a permanent resident"], ["visa", "I hold a visa or permit"],
  ["sponsorship", "I would need the employer to sponsor me"]];

/* One row per country where you may work, or would need sponsorship, with the limits of the permission. */
function authorisationRows(start) {
  const rows = el("div", null);
  const addRow = (row = {}) => {
    const country = countryBox(row.country_name || row.country || "", { placeholder: "Country", "aria-label": "Country" });
    const status = select(PERMISSION, row.status || "visa", { "aria-label": "Your status there" });
    const hours = input({ type: "number", min: "0", step: "any", value: String(row.hours_per_week ?? ""), placeholder: "Hours a week", "aria-label": "Most hours a week", class: "narrow" });
    const until = input({ type: "date", value: row.expires || "", "aria-label": "Valid until" });
    const employer = input({ value: row.employer || "", placeholder: "Only for this employer", "aria-label": "Tied to one employer" });
    const sector = input({ value: row.sector || "", placeholder: "Only in this sector", "aria-label": "Tied to one sector" });
    const limits = el("div", { class: "lang-row" }, hours, until, employer, sector);
    const node = el("div", { class: "auth-row" }, el("div", { class: "lang-row" }, country.node, status,
      el("button", { type: "button", text: "Remove", onclick: () => node.remove() })), limits);
    const sync = () => { limits.hidden = status.value === "citizen" || status.value === "permanent" || status.value === "sponsorship"; };
    status.addEventListener("change", sync); sync();
    node.read = () => ({ country: country.box.value.trim(), status: status.value, hours_per_week: hours.value, expires: until.value,
      employer: employer.value.trim(), sector: sector.value.trim(), note: row.note || "" });
    rows.append(node);
  };
  (start || []).forEach(addRow);
  if (!rows.children.length) addRow();
  return { node: el("div", null, rows, el("button", { type: "button", text: "Add a country", onclick: () => addRow() })),
    values: () => [...rows.children].map((r) => r.read()).filter((r) => r.country) };
}

function guidedForm(values) {
  const f = {
    name: input({ value: values.name, required: true, autocomplete: "off" }),
    email: input({ type: "email", value: values.email, autocomplete: "off" }),
    phone: input({ value: values.phone, autocomplete: "off", placeholder: "+" }),
    country: countryBox(values.country, { placeholder: "Name in any language, or code (for example Canada, CA)", "aria-label": "Country you live in" }),
    city: null,
    relocate: select([["", "Not said"], ["yes", "Yes"], ["maybe", "Maybe"], ["no", "No"]], String(values.relocate || "").toLowerCase()),
    authorisations: authorisationRows(values.authorisations),
    years_experience: input({ type: "number", min: "0", step: "any", value: String(values.years_experience ?? "") }),
    skills: el("textarea", { rows: "7", value: values.skills.join("\n") }),
    qualifications: el("textarea", { rows: "4", value: values.qualifications.join("\n") }),
    test_scores: el("textarea", { rows: "2", placeholder: "IELTS 6.5", value: Object.entries(values.test_scores || {}).map(([k, v]) => k.toUpperCase() + " " + v).join("\n") }),
    search_countries: countryChips(values.search_countries, { regions: true }),
    exclude_employers: el("textarea", { rows: "3", value: (values.exclude_employers || []).join("\n") }),
    exclude_titles: el("textarea", { rows: "3", value: (values.exclude_titles || []).join("\n") }),
    screening_policy: select([["flexible", "Flexible: ask me about a missing degree or area"], ["balanced", "Balanced: exclude a missing degree or area (recommended)"],
      ["strict", "Strict: also exclude when the years are clearly short"]], values.screening_policy || "balanced"),
  };
  f.city = townBox(values.city, () => f.country.box.value.trim());
  f.country.box.addEventListener("change", () => f.city.check());
  const background = backgroundFields(values.background || {});
  const arrangements = checks(ARRANGEMENTS, values.arrangements);
  const employment = checks(EMPLOYMENT, values.employment_types);
  const languages = el("div", null, Object.entries(values.languages).map(([name, level]) => languageRow(name, String(level).toLowerCase())));
  // one row is offered; a row left at "Not said" is not saved
  // the program speaks English, so that row is offered; any other language is added by the person
  if (!languages.children.length) languages.append(languageRow("english", ""));
  const collect = () => ({
    name: f.name.value.trim(), email: f.email.value.trim(), phone: f.phone.value.trim(),
    country: f.country.box.value.trim(), city: f.city.box.value.trim(), relocate: f.relocate.value,
    authorisations: f.authorisations.values(),
    years_experience: f.years_experience.value, skills: lines(f.skills.value), qualifications: lines(f.qualifications.value),
    languages: Object.fromEntries([...languages.children].map((row) => row.read()).filter(([name, level]) => name && level)),
    test_scores: Object.fromEntries(lines(f.test_scores.value).map((line) => line.split(/\s+/)).filter((p) => p.length > 1).map((p) => [p.slice(0, -1).join(" "), p[p.length - 1].replace(",", ".")])),
    // region names defined under Advanced are kept as written
    search_countries: [...f.search_countries.values(), ...(f.search_countries.pending() ? [f.search_countries.pending()] : [])],
    arrangements: arrangements.values(), employment_types: employment.values(),
    exclude_employers: lines(f.exclude_employers.value), exclude_titles: lines(f.exclude_titles.value),
    screening_policy: f.screening_policy.value,
    background: background.collect(),
  });
  const group = (title, ...body) => el("fieldset", null, el("legend", { text: title }), body);
  const content = [
    group("About you", el("div", { class: "fields" },
      field("Name", f.name, "As it appears on your CV."),
      field("E-mail", f.email, "Used only to check your documents."),
      field("Phone", f.phone, "With + and the country code. Used only to check your documents."))),
    group("Where you are", el("div", { class: "fields" },
      field("Country you live in", f.country.node, "Type the name in any language, or the code. Pick from the list."),
      field("City", f.city.node, "Type the first letters. If several countries have a town of that name you are asked which."),
      field("Would you relocate?", f.relocate))),
    group("Right to work",
      muted("Write only what is true today, in any country. Rolekeel knows no immigration law and assumes none: it compares this list with each posting. Add the limits of a permit if it has any; a limit is only ever a question for you, never a refusal."),
      f.authorisations.node),
    group("Languages",
      muted("Your level in each language: none, A1 to C2, or native. Enter \"none\" for a language you do not speak but see in postings."),
      languages,
      el("button", { type: "button", text: "Add language", onclick: () => { const row = languageRow("", "none"); languages.append(row); row.querySelector("input").focus(); } }),
      field("Language test results", f.test_scores, "Only if you have taken one: IELTS, TOEFL, TOEIC, CELPIP, PTE or Duolingo, one per line with the overall score, for example IELTS 6.5. A level from a certificate such as Goethe, DELF or DELE goes in the language row above.")),
    group("Background", el("div", { class: "fields" },
      field("Years of experience", f.years_experience, "Relevant work experience. 0 is fine; leave empty if unsure."),
      field("Skills", f.skills, "One per line. Only skills you really have."),
      field("Qualifications", f.qualifications, "One per line: degrees, licences, certificates."))),
    group("Study, experience and licences", background.nodes),
    group("What you are looking for", muted("Tick or fill nothing where you have no preference. A job that does not fit these wishes is marked for review."),
      el("div", { class: "fields" },
        field("Countries you want to work in", f.search_countries.node, "Names in any language, codes, or a region (EU, GCC, Latin America ...) to add its countries. Searches skip postings that are clearly elsewhere. Empty means anywhere."))),
    group("Kind of work place", arrangements.node),
    group("Kind of employment", employment.node),
    group("Leave out", el("div", { class: "fields" },
      field("Employers", f.exclude_employers, "One per line. Their jobs are blocked."),
      field("Words in job titles", f.exclude_titles, "One per line, for example: sales. Matching jobs are blocked."))),
    group("How strictly to screen", el("div", { class: "fields" },
      field("When a job asks for more experience than you have", f.screening_policy,
        "Preferred requirements never change a result, and unknown facts are never treated as met. Flexible asks about a missing degree, study field or area of experience; Balanced excludes for those; Strict also excludes for too few years. In every setting a missing skill or only related experience is a question, and a language, enrolment, licence, certificate, residence or permit requirement you do not meet excludes."))),
  ];
  return { content, collect };
}

function editor(label, text, rows) {
  const area = el("textarea", { class: "code", spellcheck: "false", wrap: "off", rows: String(rows), "aria-label": label, value: text });
  let saved = area.value;
  return { area, dirty: () => area.value !== saved, mark: () => { saved = area.value; } };
}

/* The first start, one small step at a time. Each step is saved before the next, so closing loses nothing. */
async function welcomeScreen({ onDirty }) {
  const [values, storage, sources] = await Promise.all([api("/api/setup"), api("/api/storage").catch(() => null), api("/api/sources/form")]);
  const guided = guidedForm(values);
  let saved = JSON.stringify(guided.collect());
  const dirty = () => JSON.stringify(guided.collect()) !== saved;
  onDirty(dirty);
  const [aboutYou, whereYouAre, rightToWork, languages, background, studies, wishes, workPlace, employment, leaveOut, strictness] = guided.content;

  const titles = el("textarea", { rows: "4", placeholder: "data analyst\nbusiness analyst",
    value: joined(sources.lanes.length ? sources.lanes[0].titles : sources.target?.titles) });
  const address = input({ placeholder: "https://jobs.lever.co/companyname", spellcheck: "false" });
  const germany = el("input", { type: "checkbox" }); // off until you tick it yourself
  const arbeitnow = sources.terms.arbeitnow;
  // offered only to someone whose countries include the one it covers (known once the answers are saved)
  const arbeitnowBox = el("div", { class: "stack", hidden: true },
    el("label", { class: "check" }, germany, " Optional, off unless you tick it: also read Arbeitnow's public list of jobs in Germany. Ticking it says you have read the terms below."),
    muted(arbeitnow.text), termsLinks(arbeitnow));
  const sourcesDirty = () => !!address.value.trim();
  const guideBox = el("div", { class: "stack" });
  const offerBox = el("div", { class: "stack" });
  let offers = []; // [{kind, board, box}]: public sources that fit these answers, added when you finish
  const kindNames = new Map(sources.kinds.map((k) => [k.kind, k.label]));
  const loadOffers = async () => {
    const found = await api("/api/sources/suggested?titles=" + encodeURIComponent(titles.value));
    offers = found.suggested.filter((s) => s.kind !== "arbeitnow") // that one has its own box, off until you tick it
      .map((s) => {
        const box = el("input", { type: "checkbox" });
        box.checked = !sources.terms[s.kind] || offers.some((o) => o.kind === s.kind && o.box.checked); // terms: your tick
        return { kind: s.kind, board: s.board, box, because: s.because };
      });
    offerBox.replaceChildren(...(offers.length ? [el("h3", { text: "Job sources that fit your answers" }),
      muted("Each is a public list its provider publishes for other programs. The ticked ones are added and searched when you finish. A search sends the job title; Himalayas is also sent the countries you search, including where you live and may work."),
      ...offers.map((o) => el("div", { class: "stack" },
        el("label", { class: "check" }, o.box, " " + (kindNames.get(o.kind) || o.kind) + (o.board === "all" ? "" : ": " + o.board) + " (" + o.because + ")"),
        sources.terms[o.kind] ? muted("Ticking it says you have read this. " + sources.terms[o.kind].text) : null,
        sources.terms[o.kind] ? termsLinks(sources.terms[o.kind]) : null))] : []));
  };
  let guideLoaded = false;
  const loadGuide = async () => { // your answers so far decide the country and the profession
    if (guideLoaded) return;
    guideLoaded = true;
    try {
      await loadOffers();
      const found = await api("/api/sources/guide?titles=" + encodeURIComponent(titles.value));
      arbeitnowBox.hidden = !found.automatic.some((a) => a.kind === "arbeitnow");
      guideBox.replaceChildren(el("h3", { text: "Where to look by hand" }),
        muted("Public pages to open in your browser, for your country and kind of work. Paste a posting you like under Vacancies, Add a job, Import a posting."),
        ...guideNodes(found));
    } catch (error) { guideLoaded = false; }
  };
  onDirty(sourcesDirty);
  titles.addEventListener("change", () => { guideLoaded = false; loadGuide(); }); // the pages follow the titles typed here

  const steps = [
    ["Your data", [
      el("p", { text: "Rolekeel keeps everything on this computer, in one folder:" }),
      el("p", { class: "wrap" }, el("strong", { text: storage ? storage.data : "your workspace folder" })),
      el("p", null, "To keep it somewhere else, ", link("data", "choose another folder"), " first and then return here."),
      muted("Nothing is sent to anyone, and no AI service is needed.")]],
    ["About you", [aboutYou, whereYouAre]],
    ["Right to work and languages", [rightToWork, languages]],
    ["Your background", [background, studies]],
    ["What you are looking for", [wishes, workPlace, employment, leaveOut, strictness]],
    ["Where to find jobs", [
      el("div", { class: "fields" }, field("Job titles you want", titles, "One per line. These come first. Other titles that read as your field are taken too, and marked (Sources can limit this to your titles). Leave empty to take every title.", "full"),
        field("An employer's careers page", address, "Optional. Works for Greenhouse, Lever, Ashby, Personio, Recruitee, Workable, Teamtailor and RSS feeds.", "full")),
      offerBox,
      arbeitnowBox,
      guideBox,
      muted(sources.sources.length ? "You already have " + plural(sources.sources.length, "source") + "; they stay." : "You can add and remove sources later. Check a site's terms before you add it.")]],
  ];

  let at = 0;
  const title = el("h2", { tabindex: "-1" });
  const progress = el("progress", { max: String(steps.length), "aria-label": "Setup progress" });
  const panels = steps.map(([, body]) => el("div", { class: "stack" }, body));
  const back = el("button", { type: "button", text: "Back", onclick: () => show_(at - 1) });
  const next = actionButton("Next", async () => {
    const values_ = guided.collect();
    if (at === 1 && !values_.name) throw new Error("Enter your name to go on.");
    if (at >= 1 && dirty()) {
      await api("/api/setup", values_);
      saved = JSON.stringify(values_);
      guideLoaded = false; // the pages shown depend on these answers
    }
    if (at < steps.length - 1) return show_(at + 1);
    await saveSources();
  }, { class: "primary" }, "Saving");
  const saveSources = async () => {
    const list_ = sources.sources.slice();
    if (address.value.trim()) {
      const found = await detectAddress(address.value.trim());
      if (found.notice && !await ask(found.notice, "Add it")) return;
      list_.push(found);
    }
    if (germany.checked && !list_.some((s) => s.kind === "arbeitnow" && s.board === "germany")) list_.push({ kind: "arbeitnow", board: "germany" });
    for (const o of offers) {
      if (o.box.checked && !list_.some((s) => s.kind === o.kind && s.board === o.board)) list_.push({ kind: o.kind, board: o.board });
    }
    const lanes = sources.lanes.slice();
    const wanted = lines(titles.value);
    // without a source there can be no search direction: the titles are then the filter of what gets imported
    const asFilter = !list_.length || (!sources.lanes.length && !!sources.target?.titles);
    const target = { ...(sources.target || {}) };
    let write = list_.length > 0 || lanes.length > 0;
    if (asFilter) {
      write = write || wanted.length > 0 || !!target.titles;
      if (wanted.length) target.titles = wanted;
      else delete target.titles;
    } else if (wanted.length) {
      lanes[0] = { exclude_titles: [], ...lanes[0], name: lanes[0]?.name || "main", titles: wanted };
    } else if (lanes.length === 1 && lanes[0].name === "main" && !(lanes[0].exclude_titles || []).length) lanes.length = 0;
    const added = list_.some((s) => s.kind === "arbeitnow" && !sources.sources.some((x) => x.kind === "arbeitnow"));
    if (added && !germany.checked && !await confirmTerms(arbeitnow)) return; // pasted as an address
    const agreed = [...new Set([...(added ? ["arbeitnow"] : []), // a ticked box beside its terms is your yes
      ...offers.filter((o) => o.box.checked && sources.terms[o.kind]).map((o) => o.kind)])];
    if (write) await api("/api/sources/form", { sources: list_, lanes, ...(asFilter ? { target } : {}),
      ...(agreed.length ? { accept_terms: agreed } : {}) });
    dirtyChecks = [];
    saved = JSON.stringify(guided.collect());
    state.flash = "Setup saved. You can change any of it under Profile and Sources.";
    if (list_.length) await startSearch(false);
    go("today");
  };
  const show_ = (n) => {
    at = Math.max(0, Math.min(steps.length - 1, n));
    panels.forEach((panel, i) => { panel.hidden = i !== at; });
    title.textContent = "Step " + (at + 1) + " of " + steps.length + ": " + steps[at][0];
    progress.value = at + 1;
    if (at === steps.length - 1) loadGuide();
    back.disabled = at === 0;
    // after the button has put its own label back
    setTimeout(() => { next.textContent = at === steps.length - 1 ? "Finish and find jobs" : "Next"; }, 0);
    window.scrollTo(0, 0);
    title.focus();
  };
  const page = [heading("Guided setup", el("button", { type: "button", class: "quiet", text: "Skip for now", onclick: () => go("today") })),
    progress, el("section", { class: "card" }, title, panels, el("div", { class: "row spread" }, back, next))];
  setTimeout(() => show_(0), 0);
  return page;
}

async function profileScreen({ overview, onDirty }) {
  // a broken profile.toml must still be repairable in the text editor
  const [values, profile] = await Promise.all([api("/api/setup"), api("/api/profile")]);
  const guided = guidedForm(values);
  const before = JSON.stringify(guided.collect());
  const guidedDirty = () => JSON.stringify(guided.collect()) !== before;
  const text = editor("Profile file", profile.text, 24);
  onDirty(guidedDirty);
  onDirty(text.dirty);

  const saveGuided = form("Save profile", async () => {
    if (text.dirty() && !await ask("The text editor below has unsaved changes. Saving this form discards them. Continue?")) return;
    await api("/api/setup", guided.collect());
    dirtyChecks = [];
    await changed("Profile saved. The previous version is kept as a backup.");
  }, guided.content);

  const saveText = actionButton("Save text", async () => {
    if (guidedDirty() && !await ask("The form above has unsaved changes. Saving the text discards them. Continue?")) return;
    await api("/api/profile", { text: text.area.value });
    dirtyChecks = [];
    await changed("Saved. The previous version is kept as a backup.");
  }, null, "Saving");

  return [heading("Profile"),
    !overview.profile_filled && el("section", { class: "card hint" }, el("h2", { text: "Start here" }),
      el("p", { text: "Rolekeel compares each vacancy with the facts you write down. Everything stays in your workspace on this computer. Empty means \"not said\", and such points are marked for your review." }),
      el("p", { text: "After saving, the next step is to add job sources." })),
    overview.profile_filled && !overview.has_sources && !overview.vacancies && !overview.demo
      ? el("section", { class: "card hint" }, el("h2", { text: "Next step: add job sources" }),
        el("div", { class: "row" }, el("button", { type: "button", class: "primary", text: "Add job sources", onclick: () => go("sources") })))
      : null,
    el("section", { class: "card" }, el("h2", { text: "Your profile" }),
      muted("Settings that are not on this form stay as they are."),
      el("div", { class: "row" }, el("button", { type: "button", text: "Go through the guided setup", onclick: () => go("welcome") })),
      saveGuided),
    el("details", { class: "card", open: overview.problems.length > 0 }, el("summary", { text: "Advanced: edit the profile file as text" }),
      muted("Not needed for normal use. It holds further settings such as salary and your own rules. Comments in it are lost when the form above is saved. An invalid file is not saved."),
      text.area, el("div", { class: "row" }, saveText))];
}

/* ------------------------------------------------------------------------------------------------ Sources */
/* An address is first recognised offline. An employer's own website may be looked at once, after you say yes. */
async function detectAddress(address) {
  try {
    return await api("/api/sources/detect", { address });
  } catch (error) {
    if (/^http:/i.test(address) || !/not a careers page/.test(error.message)) throw error;
    if (!await ask("Rolekeel does not know that address. It can open that one page, once, and look for the hiring system the employer uses, only if the site's robots.txt allows it. Look at the page?", "Look at the page")) throw error;
    return await api("/api/sources/detect", { address, look: true });
  }
}

const WHOLE_BOARDS = { arbeitnow: "germany", "teaching-vacancies": "england", remotive: "all", remoteok: "all" }; // one list, whatever is typed
const COMPANY_BOARD = ["Company name in its careers address", "For example the last part of jobs.lever.co/companyname."];
const BOARD_LABELS = {
  rss: ["Feed address", "Starts with https://"],
  remotive: ["Board", "Leave it as all. Remote jobs, delayed by a day, read at most every 6 hours; filtered here by your titles."],
  remoteok: ["Board", "Leave it as all. Remote jobs, read at most hourly; filtered here by your titles."],
  jobicy: ["Search word", "For example: data. Remote jobs; up to 5 pages of 100 per search."],
  arbeitnow: ["Board", "Leave it as germany. Read slowly, at most 14 pages a search; a later search goes on where it stopped."],
  himalayas: ["Search words", "For example: data analyst. Remote jobs; the newest 20 per search."],
  "nhs-jobs": ["Search words", "No longer read automatically. Remove this source and add jobs by hand."],
  jobtech: ["Search words", "For example: sjuksk\u00f6terska. Sweden; newest first, up to 5 pages of 100 per search."],
  "teaching-vacancies": ["Board", "Leave it as england. Newest first; a later search goes on where it stopped."],
  file: ["File on this computer", "The full path of a list of jobs in JSON form."],
};
let laneNumber = 0;

function sourceRow(item, data, lanes) {
  const f = {
    kind: select(data.kinds.map((k) => [k.kind, k.label]), item.kind || data.kinds[0].kind),
    board: input({ value: item.board || "", spellcheck: "false" }),
    company: input({ value: item.company || "" }),
    match: input({ value: item.match || "" }),
    limit: input({ type: "number", min: "1", step: "1", value: item.limit ? String(item.limit) : "" }),
    lane: el("select"),
    anywhere: el("input", { type: "checkbox" }),
  };
  f.anywhere.checked = !!item.anywhere;
  const boardField = field(COMPANY_BOARD[0], f.board, COMPANY_BOARD[1]);
  const title = el("h3", { class: "wrap" });
  const health = el("p", { class: "muted wrap" });
  const note = el("div", { class: "muted wrap" });
  const describe = () => {
    const terms = data.terms[f.kind.value];
    note.replaceChildren(...(data.notices[f.kind.value] ? [el("p", { text: terms ? terms.text : data.notices[f.kind.value] })] : []),
      ...(terms ? [termsLinks(terms)] : []));
    const [label, help] = BOARD_LABELS[f.kind.value] || COMPANY_BOARD;
    boardField.querySelector("label").textContent = label;
    boardField.querySelector("small").textContent = help;
    const standard = WHOLE_BOARDS[f.kind.value];
    if (standard && !f.board.value) f.board.value = standard;
    const kind = data.kinds.find((k) => k.kind === f.kind.value);
    title.textContent = (kind ? kind.label : f.kind.value) + (f.board.value ? ": " + f.board.value : "");
    const h = data.health[f.kind.value + ":" + f.board.value.trim()];
    health.textContent = !h ? "Not read yet." : [
      "Last read " + (h.last_run || "never"), h.listed !== undefined ? h.listed + " listings" : "",
      h.added !== undefined ? h.added + " new last time" : "", h.last_error ? "Problem: " + plain(h.last_error) : "",
      h.empty_runs ? plural(h.empty_runs, "search", "searches") + " without anything new" : "",
      h.shrunk ? "lists far fewer openings than before" : "", cutLine(h.cut)].filter(Boolean).join(" · ");
  };
  let chosenKind = f.kind.value;
  f.kind.addEventListener("input", () => { // a board filled in for the previous type is not carried over
    if (f.board.value === WHOLE_BOARDS[chosenKind]) f.board.value = "";
    chosenKind = f.kind.value;
    describe();
  });
  f.board.addEventListener("input", describe);
  const node = el("div", { class: "entry" }, title, health, note,
    el("div", { class: "fields" },
      field("Type", f.kind), boardField,
      field("Employer name", f.company, "Optional. Needed for feeds that do not say."),
      field("Only titles containing", f.match, "Optional."),
      field("New jobs per search", f.limit, "Optional. If empty, the search budget below decides."),
      field("Search direction", f.lane, "Optional.")),
    el("label", { class: "check" }, f.anywhere, " Keep jobs from any country, not only the countries in my profile"),
    el("div", { class: "row" }, el("button", { type: "button", class: "quiet", text: "Remove this source", onclick: () => node.remove() })));

  node.lane = (item.lane && lanes().find((row) => row.read().name === item.lane)?.key) || "";
  node.options = () => { // directions can be added, renamed or removed while you edit
    f.lane.replaceChildren(el("option", { value: "", text: "Any" }),
      ...lanes().map((row) => el("option", { value: row.key, text: row.read().name || "(unnamed)" })));
    f.lane.value = lanes().some((row) => row.key === node.lane) ? node.lane : "";
  };
  f.lane.addEventListener("change", () => { node.lane = f.lane.value; });
  node.read = () => ({
    kind: f.kind.value, board: f.board.value.trim(), company: f.company.value.trim(), match: f.match.value.trim(),
    limit: f.limit.value.trim(), lane: lanes().find((row) => row.key === node.lane)?.read().name || "", anywhere: f.anywhere.checked,
  });
  node.focusFirst = () => f.board.focus();
  describe();
  return node;
}

function laneRow(item, changedLanes) {
  const name = input({ value: item.name || "", placeholder: "data", oninput: changedLanes });
  const titles = el("textarea", { rows: "3", value: joined(item.titles) });
  const exclude = el("textarea", { rows: "3", value: joined(item.exclude_titles) });
  const node = el("div", { class: "entry" },
    el("div", { class: "fields" },
      field("Name", name, "A short label of your own."),
      field("Job titles to take", titles, "One per line. These come first; other titles of your field are taken too. Empty takes every title."),
      field("Titles to skip", exclude, "One per line, for example: senior.")),
    el("div", { class: "row" },
      el("button", {
        type: "button", class: "quiet", text: "Move up",
        onclick: () => { const above = node.previousElementSibling; if (above) { above.before(node); changedLanes(); } },
      }),
      el("button", { type: "button", class: "quiet", text: "Remove this direction", onclick: () => { node.remove(); changedLanes(); } })));
  node.key = "lane" + (++laneNumber);
  node.read = () => ({ name: name.value.trim(), titles: lines(titles.value), exclude_titles: lines(exclude.value) });
  return node;
}

const HEALTH = { ok: ["working", "good"], failing: ["failing", "bad"], empty: ["nothing new lately", "warn"],
  resting: ["resting", "warn"], "never run": ["not read yet", ""] };

function healthCard(overview) {
  if (!overview?.sources?.length) return null;
  const state_ = (row) => { const [text, kind] = HEALTH[row.status] || [row.status, ""]; return badge(text, text, kind); };
  return card("Source health",
    overview.problem ? el("p", { text: plain(overview.problem) }) : null,
    table(["Source", "State", "Last read", "Last success", "Listed", "New"], overview.sources.map((r) => [
      [r.board + " (" + r.kind + ")", r.credit ? el("div", null, safeLink(r.credit.url, r.credit.name)) : null,
        r.error ? el("div", { class: "muted wrap", text: plain(r.error) }) : null,
        r.cut ? el("div", { class: "muted wrap", text: cutLine(r.cut) }) : null],
      [state_(r), r.failures ? el("div", { class: "muted", text: "failed on " + plural(r.failures, "day") }) : null,
        r.resting_until ? el("div", { class: "muted", text: "until " + r.resting_until }) : null],
      r.last_run || "-", r.last_success || "-", String(r.found ?? "-"), String(r.new ?? "-")])));
}

const ACTIVITY = { active: ["active", "good"], quiet: ["quiet", "warn"], unreachable: ["unreachable", "bad"],
  "not found": ["not found", "bad"], unproductive: ["unproductive", "warn"], "too early": ["too early to tell", ""],
  "not read yet": ["not read yet", ""] };

/* How each source has done over time. Advice only: nothing is paused or removed from here. */
function activityCard(found) {
  if (!found?.sources?.length) return null;
  return card("Source activity",
    found.notice ? el("p", { class: "banner", text: plain(found.notice) }) : null,
    muted("Active: a new job in the last 30 days. Quiet: reads fine, nothing new for 30 days. A suggestion to pause is only a suggestion: nothing is paused or removed for you."),
    table(["Source", "Status", "Last read", "Listed", "Matching", "Last new job"], found.sources.map((r) => {
      const [text, kind] = ACTIVITY[r.status] || [r.status, ""];
      return [[r.board + " (" + r.kind + ")"],
        [badge(text, text, kind), r.advice ? el("div", { class: "muted wrap", text: plain(r.advice) }) : null],
        r.last_ok || "-", String(r.listings ?? "-"), String(r.matching ?? "-"), r.last_new_on || "-"];
    })));
}

function areaCard(ctx, current) {
  if (!current) return null;
  const places = el("textarea", { rows: "3", value: joined(current.places), placeholder: "Toronto\nPorto, PT" });
  const radius = input({ type: "number", min: "1", max: "2000", value: String(current.radius_km || 50) });
  keepFields(ctx, "area", { places, radius });
  return card("Where to search",
    muted("Optional. New jobs further than this from every place are skipped. Remote jobs and places Rolekeel does not know are never skipped."),
    current.unknown?.length ? el("p", { class: "banner", text: "Not found: " + current.unknown.join(", ") + ". While a place is unknown, distance is not used." }) : null,
    form("Save places", async () => {
      await api("/api/area", { places: lines(places.value), radius_km: radius.value });
      ctx.saved("area");
      await changed("Places saved.");
    }, el("div", { class: "fields" }, field("Places, one per line", places, "A town, or town and country code."), field("Distance in km", radius))),
    el("p", { class: "muted" }, "Place data: ", safeLink(current.credit[1], current.credit[0])));
}

function employerCard(overview, follow) {
  if (!overview?.employers?.length) return null;
  return card("Employers worth following",
    muted("Counted from jobs already read. Adding one is your choice; check the site's terms first."),
    table(["Employer", "Openings", "Matching", "Their careers page"], overview.employers.map((e) => [
      [e.company, el("div", { class: "muted wrap", text: e.titles.slice(0, 3).join(" · ") })], String(e.openings), String(e.matching),
      e.careers ? el("button", { type: "button", text: "Add as source", "aria-label": "Add " + e.company + " as a source",
        onclick: () => follow({ kind: e.careers.kind, board: e.careers.board, company: e.company }) }) : e.website ? safeLink(e.website, "Open careers page") : "address not known"])));
}

/* Where to look by hand, by country and profession: a maintained list of public pages, none of them requested here. */
function guideNodes(guide) {
  const out = [];
  if (guide.read_from && guide.read_from.length) out.push(muted("Profession read from your profile and facts: " + guide.read_from.join(", ")
    + ". Type another under Profession to look at a different one."));
  if (guide.automatic.length) out.push(muted("Rolekeel can read for you: " + guide.automatic.map((a) => a.kind + (a.board ? " (" + a.board + ")" : "")).join(", ") + ". See \"Sources you could add\"."));
  else out.push(muted("No automatic source fits this country and profession. That is normal for health, teaching, trades and public sector work: the pages below are the way in."));
  const line = (e) => [safeLink(e.url, e.name), " (" + e.kind + (e.starting ? ", for people starting out" : "") + "). " + e.note + " Checked " + (e.checked || "never") + ": " + e.status_text + "."
    + (e.unconfirmed ? " Unconfirmed: " + e.unconfirmed : "")];
  let employers = null;
  for (const section of guide.sections) {
    if (section.employers && section.employers.length && !employers) employers = section.employers;
    if (section.kind === "worldwide") {
      out.push(el("h3", { text: "Worldwide" }), muted("Not tied to one country: listed once here."), list(section.links.map(line)));
      continue;
    }
    if (section.kind === "region") {
      out.push(el("h3", { text: section.country_name + " (a region)" }));
      if (section.links.length) out.push(list(section.links.map(line)));
      if (section.nationals && section.nationals.length) {
        out.push(el("details", null, el("summary", { text: "National employment services of " + section.country_name + " (" + section.nationals.length + ")" }),
          list(section.nationals.map((n) => [n.country_name + ": ", safeLink(n.url, n.name)]))));
      } else if (!section.links.length) out.push(muted("No page of the catalogue covers this region as a whole."));
      continue;
    }
    out.push(el("h3", { text: (section.country_name || section.country || "Any country") + ": " + section.label }));
    if (section.no_national_page) out.push(list(section.self_help));
    out.push(section.links.length ? list(section.links.map(line)) : null);
  }
  if (employers) out.push(el("p", { class: "muted", text: "Employers to look for" }), list(employers.map(([kind, where]) => kind + ". " + where)));
  out.push(el("ol", null, guide.steps.map((step) => el("li", { class: "wrap", text: step }))));
  return out;
}

function guideCard(overview) {
  if (!overview?.guide) return null;
  const country = input({ placeholder: "One or more, for example: Singapore, Saudi Arabia, or a region such as EU", "aria-label": "Countries" });
  const profession = input({ placeholder: "nurse, electrician, teacher...", "aria-label": "Profession" });
  const box = el("div", null, guideNodes(overview.guide));
  const show = actionButton("Show", async () => {
    const q = new URLSearchParams({ country: country.value.trim(), profession: profession.value.trim() });
    box.replaceChildren(...guideNodes(await api("/api/sources/guide?" + q)));
  }, null, "Looking");
  return card("Where to look by hand",
    muted("For work no program may read for you. These are public pages to open in your browser; none is requested by Rolekeel. Each shows when its address was last checked. Defaults come from your countries and job titles."),
    el("div", { class: "row" }, country, profession, show), box);
}

/* An employer's own job list, looked for by name. Only when the button is pressed; nothing is added until you add it. */
function finderCard(info, add, off, seen) {
  const names = el("textarea", { rows: "4", "aria-label": "Employer names, one per line", spellcheck: "false", disabled: off });
  const output = el("div", { "aria-live": "polite" });
  const run = async () => {
    const lines = names.value.split("\n").map((x) => x.trim()).filter(Boolean);
    if (!lines.length) throw new Error("Type at least one employer name.");
    output.replaceChildren(muted("Asking, one request at a time. This can take up to a minute."));
    let result;
    try { result = await api("/api/boards/find", { names: lines }); } catch (error) { output.replaceChildren(); throw error; }
    const rows = [];
    for (const employer of result.employers) {
      for (const item of employer.found) {
        rows.push([employer.name,
          [item.provider + ": " + item.board + (item.company ? " (" + item.company + ")" : ""),
            el("div", { class: "muted wrap", text: item.titles.join(" \u00b7 ") })],
          item.open ? plural(item.open, "open job") + (item.matching === null ? "" : ", " + item.matching + " match your titles") : "found, no open jobs",
          item.already ? "Already a source" : el("button", { type: "button", text: "Add", "aria-label": "Add " + item.provider + " board " + item.board + " as a source",
            onclick: async (event) => { const row = await add({ kind: item.provider, board: item.board }); if (row) event.target.disabled = true; } })]);
      }
      if (!employer.found.length) rows.push([employer.name, employer.unchecked ? "not checked: the run stopped before this employer" : "nothing found",
        "That says nothing about the employer: its jobs may be under another name or on another system.", ""]);
    }
    output.replaceChildren(table(["Employer", "Job list", "Jobs", ""], rows),
      muted(result.requests + " request(s) made of " + result.budget + " allowed."),
      ...result.refused_text.map(muted), ...(result.stopped_text ? [muted(result.stopped_text)] : []));
  };
  // the employers your own searches turned up: put in the box to read, change and send, never looked up unasked
  let given = 0; // five at a time: about as many as one run's requests reach
  const fill = seen?.length ? el("button", { type: "button", text: "Use employers from my results", disabled: off, onclick: () => {
    if (given >= seen.length) given = 0;
    names.value = seen.slice(given, given + 5).map((e) => e.company).join("\n");
    given += 5;
  } }) : null;
  return card("Find an employer's own job page",
    muted("Type the names of employers, one per line. Rolekeel looks for each one's public job list at Greenhouse, Lever, Ashby and Personio, and shows what it finds. Nothing is added until you press Add."),
    field("Employer names", names, "For example: Acme Robotics GmbH", "full"),
    el("div", { class: "row" }, actionButton("Find", run, { class: "primary", disabled: off }, "Asking"), fill),
    muted(info.asks), muted(info.notice), output);
}

function suggestedCard(overview, follow, off) {
  if (!overview?.suggested?.length) return null;
  const names = new Map(overview.kinds.map((k) => [k.kind, k.label]));
  return card("Sources you could add",
    muted("Picked from your titles and countries; nothing has been requested from them. Check a site's terms before you add it."),
    table(["Source", "Why", ""], overview.suggested.map((s) => {
      const button = el("button", { type: "button", text: "Add", disabled: off, "aria-label": "Add " + s.kind + " " + s.board,
        onclick: () => { follow({ kind: s.kind, board: s.board }); button.disabled = true; } });
      return [(names.get(s.kind) || s.kind) + ": " + s.board, s.because, button];
    })));
}

/* The daily search: Windows asks you to confirm, in its own box. */
function scheduleCard(ctx, data) {
  if (!data) return null;
  const time = input({ type: "time", value: data.installed ? data.time || "" : "08:17", required: true });
  keepFields(ctx, "schedule", { time });
  const notifyBox = el("input", { type: "checkbox", onchange: async (e) => {
    try { await api("/api/notify", { on: e.target.checked }); } catch (error) { fail(error); }
  } });
  notifyBox.checked = data.notify;
  const waiting = el("p", { role: "alert", class: "banner" });
  waiting.hidden = true;
  const install = actionButton(data.installed ? "Change the time" : "Search every day", async () => {
    if (!time.value) throw new Error("Choose a time.");
    waiting.hidden = false;
    waiting.textContent = "Waiting for your confirmation. A Windows box asking yes or no has opened on top of your screen. If you do not see it, look in the taskbar.";
    try {
      await api("/api/schedule/install", { time: time.value });
      ctx.saved("schedule");
    } finally {
      waiting.hidden = true;
    }
    await changed("Rolekeel will now search every day at " + time.value + ".");
  }, { class: "primary" }, "Waiting");
  const remove = data.installed ? actionButton("Stop the daily search", async () => {
    if (!await ask("Stop searching automatically every day?")) return;
    await api("/api/schedule/remove", {});
    await changed("The daily search is off.");
  }) : null;
  const report = String(data.last_report || "").replace(/\s*\(rolekeel [^)]*\)/g, "").split("\n")
    .filter((line) => !/rolekeel |--limit|^\s*Next\s*:/.test(line)).join("\n").trim();
  return card("Search every day automatically",
    el("p", null, data.installed ? badge("on", "on", "good") : badge("off", "off"),
      " Once a day Windows reads your sources and writes a report, also when this window is closed. It cannot apply or send anything."),
    data.supported ? el("div", { class: "row end" }, field("Time of day", time), install, remove)
      : [muted("Setting this up is not available for this copy of Rolekeel. It needs the installed version on Windows."), el("div", { class: "row" }, remove)],
    data.installed && data.time ? muted("Runs every day at " + data.time + ", when this computer is on and you are signed in.") : null,
    data.can_notify ? el("div", { class: "row" },
      el("label", { class: "check" }, notifyBox, " Notify me when it finds new jobs or a source stops working"),
      actionButton("Send a test notification", async () => {
        await api("/api/notify/test", {});
        message("Sent. It appears in the corner of your screen and in the notification centre.");
      }, { class: "quiet" }, "Sending")) : null,
    waiting,
    report ? el("details", null, el("summary", { text: "Last daily report" }), el("div", { class: "pre", tabindex: "0", text: plain(report) })) : null);
}

const LEFT_WHY = { title: "title not wanted", lane: "title not in your directions", match: "title filter of the source",
  arrangement: "place of work", employment_type: "kind of job", limit: "over the source's limit" };

/* What the last search held back, so that nothing is lost without your seeing it. */
function leftOutCard(found) {
  if (!found || !(found.titles?.length || found.suggested?.length || found.elsewhere?.length)) return null;
  const rows = (found.titles || []).slice(0, 40);
  const take = (row) => row.ids.length ? actionButton("Add", async () => {
    const result = await api("/api/discovery/keep", { ids: row.ids });
    await changed(plural(result.added.length, "job", "jobs") + " added to your vacancies.");
  }, { class: "quiet", "aria-label": "Add " + row.title }) : "";
  const away = (found.elsewhere || []).slice(0, 40);
  return card("Left out by your filters",
    muted("From the last reading of your sources: " + plural(found.total, "posting", "postings") + " held back. Add any you want, or widen your titles above. Jobs too far away are not listed."),
    rows.length ? table(["Title", "Why", "Count", ""], rows.map((row) => [
      [el("div", { class: "wrap", text: plain(row.title) }), row.close ? badge("close", "close to your search", "warn") : null,
        el("div", { class: "muted wrap", text: plain(row.companies.slice(0, 3).join(" · ")) })],
      LEFT_WHY[row.why] || row.why, String(row.count), take(row)])) : null,
    away.length ? [el("h3", { text: "Outside the countries you search (" + found.elsewhere.length + ")" }),
      table(["Job", "Why", ""], away.map((row) => [
        [el("div", { class: "wrap", text: plain(row.title) }), el("div", { class: "muted wrap", text: plain(row.company) })],
        el("div", { class: "wrap muted", text: plain(row.reason) }),
        row.stored ? "" : take({ title: row.title, ids: [row.id] })]))] : null,
    found.suggested?.length ? [el("h3", { text: "Titles you could also search for" }),
      list(found.suggested.map((s) => s.title + " (" + plain(s.because) + ")"))] : null);
}

/* What a search imports at all. Everything left empty takes everything. */
function targetCard(known) {
  const titles = el("textarea", { rows: "4", value: joined(known.titles), placeholder: "data analyst\nbusiness analyst" });
  const exclude = el("textarea", { rows: "4", value: joined(known.exclude_titles), placeholder: "senior" });
  const countries = el("textarea", { rows: "2", value: joined(known.countries), placeholder: "for example Canada" });
  const cities = el("textarea", { rows: "2", value: joined(known.cities), placeholder: "for example Toronto" });
  const radius = input({ type: "number", min: "1", max: "2000", value: known.radius_km ? String(known.radius_km) : "" });
  const where = checks([["onsite", "On site"], ["hybrid", "Hybrid"], ["remote", "Remote"]], known.arrangements || []);
  const kinds = checks(EMPLOYMENT, known.employment_types || []);
  const only = el("input", { type: "checkbox" });
  only.checked = !!known.only_my_titles;
  const collect = () => {
    const out = {};
    for (const [key, box] of [["titles", titles], ["exclude_titles", exclude], ["countries", countries], ["cities", cities]]) {
      const found = lines(box.value);
      if (found.length) out[key] = found;
    }
    if (radius.value.trim()) out.radius_km = radius.value.trim();
    if (where.values().length) out.arrangements = where.values();
    if (kinds.values().length) out.employment_types = kinds.values();
    if (only.checked) out.only_my_titles = true;
    return out;
  };
  const node = el("details", { class: "card", open: Object.keys(known).length > 0 },
    el("summary", { text: "Only import jobs like these (optional)" }),
    muted("Applies to new jobs from every source. A job whose title, place or type is not stated is never left out for that reason. Unless you tick \"Only my job titles\", other titles that read as your field are taken too and marked; titles you skip never are."),
    el("div", { class: "fields" },
      el("div", null,
        field("Job titles to take", titles, "One per line. These come first. Common forms of a title in the languages Rolekeel knows match too."),
        el("label", { class: "check" }, only, " Only my job titles (the ones here and in your search directions)")),
      field("Titles to skip", exclude, "One per line."),
      field("Countries", countries, "One per line. Empty uses the countries in your profile."),
      field("Cities", cities, "One per line."),
      field("Distance around the cities in km", radius)),
    el("div", { class: "fields" }, field("Place of work", where.node), field("Kind of job", kinds.node)));
  return { node, collect };
}

function budgetCard(known, defaults) {
  const labels = { jobs: ["New jobs per search", "What finds no room waits and is taken in next time, without downloading it again."],
    pages: ["Pages per long list", "Each provider's own ceiling still applies."], minutes: ["Minutes per search", "Sources there was no time for go first next time."] };
  const inputs = Object.fromEntries(Object.keys(labels).map((key) => [key,
    input({ type: "number", min: "1", step: "1", value: known[key] ? String(known[key]) : "", placeholder: String(defaults[key]) })]));
  const node = card("Search budget", el("div", { class: "fields" }, Object.entries(labels).map(([key, [label, help]]) => field(label, inputs[key], help))));
  const collect = () => Object.fromEntries(Object.entries(inputs).map(([key, box]) => [key, box.value.trim()]).filter(([, v]) => v));
  return { node, collect };
}

async function sourcesScreen(ctx) {
  const { overview, onDirty } = ctx;
  const [data, raw, schedule, health, held, activity] = await Promise.all([
    api("/api/sources/form"), api("/api/sources").catch(() => ({ text: "" })), api("/api/schedule").catch(() => null),
    api("/api/sources/overview").catch(() => null), api("/api/discovery/left-out").catch(() => null),
    api("/api/sources/health").catch(() => null)]);
  const sourceBox = el("div");
  const laneBox = el("div");
  const lanes = () => [...laneBox.children];
  const syncLanes = () => { for (const row of sourceBox.children) row.options(); };
  for (const item of data.lanes) laneBox.append(laneRow(item, syncLanes));
  for (const item of data.sources) sourceBox.append(sourceRow(item, data, lanes));
  syncLanes();
  let target = targetCard(data.target || {});
  let budget = budgetCard(data.budget || {}, data.budget_defaults);
  const collect = () => ({ sources: [...sourceBox.children].map((row) => row.read()), lanes: lanes().map((row) => row.read()), target: target.collect(), budget: budget.collect() });
  // the sources about to be switched on that ask for a yes first; null when you say no
  const agreed = new Set(); // kinds whose terms were already answered with yes when the source was added
  const accept = async (kinds) => {
    const found = [];
    for (const kind of Object.keys(data.terms)) {
      if (!kinds.includes(kind) || data.sources.some((x) => x.kind === kind)) continue;
      if (agreed.has(kind)) { found.push(kind); continue; }
      if (!await confirmTerms(data.terms[kind])) { // declined: the entry that asked for it does not stay behind
        for (const row of [...sourceBox.children]) if (row.read().kind === kind) row.remove();
        none.hidden = sourceBox.children.length > 0;
        return null;
      }
      found.push(kind);
    }
    return found;
  };
  const before = JSON.stringify(collect());
  const formDirty = () => JSON.stringify(collect()) !== before;
  const text = editor("Sources file", raw.text, 18);
  onDirty(formDirty);
  onDirty(text.dirty);
  const off = !!data.problem;
  // what was typed and not yet saved comes back after a redraw
  const draft = ctx.kept("sources");
  if (draft) {
    laneBox.replaceChildren(...draft.lanes.map((item) => laneRow(item, syncLanes)));
    sourceBox.replaceChildren(...draft.sources.map((item) => sourceRow(item, data, lanes)));
    syncLanes();
    target = targetCard(draft.target);
    budget = budgetCard(draft.budget, data.budget_defaults);
  }
  ctx.keep("sources", () => formDirty() ? collect() : undefined);
  const typedText = ctx.kept("sourcesText");
  if (typedText !== undefined) text.area.value = typedText;
  ctx.keep("sourcesText", () => text.dirty() ? text.area.value : undefined);

  const none = muted("None yet. Add one above. You can also add single jobs by hand under Vacancies.");
  none.hidden = sourceBox.children.length > 0;
  // the same terms dialog as on "Save sources", shown when the source is added; null when you say no
  const addChecked = async (item) => {
    const kind = item.kind;
    if (data.terms[kind] && !agreed.has(kind) && !data.sources.some((x) => x.kind === kind)) {
      if (!await confirmTerms(data.terms[kind])) return null;
      agreed.add(kind);
    }
    return addRow(item);
  };
  const addRow = (item) => {
    none.hidden = true;
    const row = sourceRow(item, data, lanes);
    sourceBox.append(row);
    row.options();
    return row;
  };
  const address = input({ placeholder: "https://jobs.lever.co/companyname", spellcheck: "false", disabled: off });
  const paste = form("Add from address", async () => {
    if (!address.value.trim()) throw new Error("Paste the address of a careers page first.");
    const found = await detectAddress(address.value.trim());
    const row = await addChecked(found);
    if (!row) return;
    address.value = "";
    message("Added to the list below. Press \"Save sources\" to keep it." + (found.notice ? " " + found.notice : ""));
    row.scrollIntoView({ block: "nearest" });
  }, el("div", { class: "fields" }, field("Careers page address", address,
    "Open an employer's list of jobs in your browser and copy the address. Works for Greenhouse, Lever, Ashby, Personio, Recruitee, Workable, Teamtailor and RSS feeds. For an employer's own website Rolekeel can look once at that page for the system behind it.", "full")),
  { disabled: off });
  const kind = select(data.kinds.map((k) => [k.kind, k.label]), data.kinds[0].kind, { "aria-label": "Type of source to add" });
  keepFields(ctx, "add", { address, kind });

  const saveSources = async () => {
    if (text.dirty() && !await ask("The Advanced editor has unsaved changes. Saving this form discards them. Continue?")) return false;
    const values = collect();
    if (values.sources.some((x) => !x.board)) throw new Error("Fill in the company name or address of every source, or remove it.");
    if (values.lanes.some((x) => !x.name)) throw new Error("Give every search direction a name, or remove it.");
    if (!values.sources.length && !values.lanes.length && data.sources.length && !await ask("Remove all job sources?")) return false;
    const accept_terms = await accept(values.sources.map((x) => x.kind));
    if (!accept_terms) return false;
    await api("/api/sources/form", { ...values, accept_terms });
    ctx.saved("sources", "sourcesText");
    dirtyChecks = [];
    await changed("Sources saved.");
    return true;
  };
  const saveButton = () => actionButton("Save sources", saveSources, { class: "primary", disabled: off }, "Saving");
  const save = saveButton();
  const findNow = async () => {
    if (formDirty()) {
      if (!await ask("Your changes to the sources are not saved yet. Save them and search?", "Save and search")) return;
      if (!await saveSources()) return;
    }
    await startSearch(false);
    go("today");
  };
  const saveText = actionButton("Save text", async () => {
    if (formDirty() && !await ask("The form has unsaved changes. Saving the text discards them. Continue?")) return;
    const accept_terms = await accept(Object.keys(data.terms).filter((kind) => new RegExp("kind\\s*=\\s*[\"']" + kind + "[\"']").test(text.area.value)));
    if (!accept_terms) return;
    await api("/api/sources", { text: text.area.value, accept_terms });
    ctx.saved("sources", "sourcesText");
    dirtyChecks = [];
    await changed("Saved.");
  }, null, "Saving");

  return [heading("Sources"),
    overview.has_sources && !overview.vacancies ? el("section", { class: "card hint" }, el("h2", { text: "Next step: find your first jobs" }),
      el("div", { class: "row" }, actionButton("Find jobs now", findNow, { class: "primary", disabled: searching() }, "Starting"))) : null,
    data.problem ? el("section", { class: "card caution" }, el("h2", { text: "Your sources file has an error" }),
      el("p", { class: "wrap", text: data.problem }), muted("Correct it under Advanced. The form is off so that nothing gets overwritten.")) : null,
    card("Add a source", paste,
      el("div", { class: "row" }, el("span", { class: "muted", text: "Or choose a type:" }), kind,
        el("button", { type: "button", text: "Add", "aria-label": "Add a source of the chosen type", disabled: off, onclick: async () => (await addChecked({ kind: kind.value }))?.focusFirst() })),
      muted("Check a site's terms before you add it."),
      ...(data.uk ? [muted("UK health service jobs are not read automatically. Search them on the NHS Jobs website and add the ones you want under Vacancies."),
        safeLink("https://www.jobs.nhs.uk", "Open the NHS Jobs website")] : [])),
    finderCard(data.finder, addChecked, off, health?.employers),
    healthCard(health),
    activityCard(activity),
    guideCard(health),
    card("Your sources", none, sourceBox, el("div", { class: "row" }, saveButton())),
    suggestedCard(health && { ...health, kinds: data.kinds }, async (item) => {
      const row = await addChecked(item);
      if (!row) return;
      row.scrollIntoView({ block: "nearest" });
      message("Added to your sources. Press \"Save sources\" to keep it.");
    }, off),
    target.node,
    budget.node,
    leftOutCard(held),
    el("details", { class: "card", open: data.lanes.length > 0 }, el("summary", { text: "Search directions (optional)" }),
      muted("The kinds of job you want, most important first. A job belongs to the first direction that matches its title. Without any, every title is taken."),
      laneBox,
      el("div", { class: "row" }, el("button", { type: "button", text: "Add a direction", disabled: off, onclick: () => { laneBox.append(laneRow({}, syncLanes)); syncLanes(); } }))),
    el("div", { class: "row save-row" }, save),
    areaCard(ctx, health?.area),
    employerCard(health, async (item) => {
      const row = await addChecked(item);
      if (!row) return;
      row.scrollIntoView({ block: "nearest" });
      message("Added to your sources. Press \"Save sources\" to keep it.");
    }),
    scheduleCard(ctx, schedule),
    el("details", { class: "card", open: off }, el("summary", { text: "Advanced: edit the sources file as text" }),
      muted("Not needed for normal use. An invalid file is not saved."), text.area, el("div", { class: "row" }, saveText))];
}

/* ------------------------------------------------------------------------------------------------ keep-alive */
/* The program closes itself a few minutes after the last request, so say we are still here. */
let lost = false;
/* ------------------------------------------------------------------------------------------------ your data */
const sizeText = (bytes) => bytes < 1e6 ? Math.max(1, Math.round(bytes / 1e3)) + " KB" : (bytes / 1e6).toFixed(1) + " MB";
const WAITING_FOR_YES = "Waiting for your answer in the confirmation box on top of your screen.";

/* What is held about the vacancies of one data folder means nothing in another. */
function otherFolder() {
  state.mail = null;
  state.drafts.clear();
  state.cvImport = null;
}

/* Folders and files are chosen in a Windows dialog opened by the program; this page never sends a path. */
async function dataScreen() {
  const s = await api("/api/storage");
  const picked = s.picked || {};
  const waiting = el("p", { role: "alert", class: "banner" });
  waiting.hidden = true;
  const askServer = async (path) => {
    waiting.hidden = false;
    waiting.textContent = WAITING_FOR_YES;
    try {
      return await api(path, {});
    } finally {
      waiting.hidden = true;
    }
  };
  const choose = (text, purpose, then) => actionButton(text, async () => {
    if (purpose === "data") planBox.replaceChildren(); // the plan was for the folder chosen before
    const r = await api("/api/storage/choose", { purpose });
    if (r.chosen) await (then ? then(r) : refresh());
  }, { disabled: !s.can_choose }, "Choosing");
  const open = (text, what) => actionButton(text, () => api("/api/storage/open", { what }), null, "Opening");
  const chosenLine = (label, value) => value ? el("p", { class: "wrap" }, label + ": ", el("strong", { text: value })) : null;

  const planBox = el("div", { class: "stack" });
  const showPlan = async (r) => {
    const plan = r.preview;
    planBox.replaceChildren(
      el("p", { class: "wrap", text: plan.action === "use"
        ? plan.to + " already holds Rolekeel data. Nothing will be copied; Rolekeel will use it as it is."
        : plan.action === "new" ? "The current folder cannot be read, so nothing can be copied. Rolekeel will start a new, empty data folder in " + plan.to + " and leave the old one alone."
        : plan.files + " files (" + sizeText(plan.bytes) + ") will be copied to " + plan.to + ". Every file is checked, and the old folder stays as it is." }),
      el("div", { class: "row" }, actionButton(plan.action === "use" ? "Use this folder" : plan.action === "new" ? "Start a new folder there" : "Move my data there", async () => {
        const done = await askServer("/api/storage/move");
        otherFolder();
        await changed("Rolekeel now uses " + done.data + ". The old folder was kept. " + (done.schedule || ""));
      }, { class: "primary" }, "Working")));
  };

  const backBox = el("div", { class: "stack" });
  const showBack = (r) => backBox.replaceChildren(
    el("p", { role: "status" }, el("strong", { text: r.answer })),
    ...r.lines.map((line) => el("p", { class: "wrap", text: line })),
    ...r.reasons.map((line) => el("p", { class: "wrap", text: "Why not: " + line })),
    r.ok ? el("p", { class: "muted", text: "Going back keeps this version installed and your current data as it is. It makes two new folders: your data as it was before the upgrade, and the previous program. Nothing is deleted or overwritten." }) : null,
    r.ok ? el("div", { class: "row" }, actionButton("Go back to the previous version", async () => {
      const done = await askServer("/api/rollback/go-back");
      backBox.replaceChildren(
        el("p", { role: "status" }, el("strong", { text: "Done. This version is still installed and your data is unchanged." })),
        el("p", { class: "wrap", text: "Previous program: " + done.program }),
        el("p", { class: "wrap", text: "Your data as it was before the upgrade: " + done.data }),
        el("p", { class: "wrap", text: "A fresh checked copy of your current data: " + done.safety }),
        el("p", { class: "wrap", text: "What was done and how to undo it: " + done.readme }));
    }, null, "Going back")) : null);

  const out = [heading("Your data"),
    s.can_choose ? null : muted("Choosing folders needs the installed Rolekeel app for Windows."), waiting,
    card("Where your data is kept",
      el("p", { class: "wrap" }, el("strong", { text: s.data })),
      muted(s.files + " files, " + sizeText(s.bytes) + ": your profile, documents, vacancies, applications and history. Updating or removing Rolekeel keeps this folder."),
      el("div", { class: "row" }, open("Open folder", "data"), choose("Choose another folder", "data", showPlan)),
      planBox),
    card("Back up",
      el("p", { text: "Writes everything in your data folder into one .zip file. Keep it somewhere safe: it holds your personal data and is not encrypted." }),
      chosenLine("Backups go to", picked.backup || s.backup_default),
      picked.backup || s.backup_default_exists ? null : muted("Rolekeel creates this folder when you press Back up now, after asking once."),
      el("div", { class: "row" }, choose(picked.backup ? "Choose another backup folder" : "Choose backup folder", "backup"),
        actionButton("Back up now", async () => {
          const r = await (picked.backup || s.backup_default_exists ? api("/api/storage/backup", {}) : askServer("/api/storage/backup"));
          await changed("Backup saved: " + r.saved);
        }, { class: "primary" }, "Backing up"))),
    card("Restore",
      el("p", { text: "Unpacks a backup into a new folder and switches to it. Nothing in your current folder is changed." }),
      chosenLine("Backup file", picked["restore-file"]),
      chosenLine("Restore into", picked["restore-folder"] || (picked["restore-file"] ? s.restore_default + " (a new folder, made by the restore)" : "")),
      el("div", { class: "row" }, choose("Choose backup file", "restore-file"),
        actionButton("Restore", async () => {
          const r = await askServer("/api/storage/restore");
          otherFolder();
          await changed("Restored. Rolekeel now uses " + r.data + ". " + (r.schedule || ""));
        }, { class: picked["restore-file"] ? "primary" : "", disabled: !picked["restore-file"] }, "Restoring"),
        el("details", null, el("summary", { text: "Restore into a different folder" }),
          el("div", { class: "row" }, choose("Choose empty folder", "restore-folder"))))),
    card("Go back to the previous version",
      el("p", { text: "If the last upgrade did not suit you: Rolekeel checks that the copies it saved are complete, tells you what you made since (it stays in your current data), and on your confirmation unpacks the previous program and your data from before the upgrade into new folders. Nothing is overwritten or deleted." }),
      el("div", { class: "row" }, actionButton("Check whether I can go back", async () => showBack(await api("/api/rollback/check", {})), null, "Checking")),
      backBox),
    card("Copies for you",
      el("p", { text: "A folder of your choice for exports, for example your applications as a spreadsheet." }),
      chosenLine("Export folder", s.export_folder),
      el("div", { class: "row" },
        choose(s.export_folder ? "Change export folder" : "Choose export folder", "export", async () => {
          await api("/api/storage/export-folder", {});
          await refresh();
        }),
        actionButton("Export application history", async () => {
          const r = await api("/api/storage/export", {});
          await changed("Saved: " + r.saved);
        }, { disabled: !s.export_folder }, "Exporting"),
        s.export_folder ? open("Open export folder", "export") : null))];
  return out;
}

/* "Save a copy as" for one application document. */
function saveCopies(id, files) {
  const names = files.map((f) => String(f).split("/").pop()).filter(Boolean);
  if (!names.length) return null;
  const which = select(names, names[0]);
  return el("div", { class: "row end" }, field("Save a copy of", which), actionButton("Save as", async () => {
    const r = await api("/api/vacancy/save-as", { id, name: which.value });
    if (r.saved) message("Saved a copy: " + r.saved);
  }, null, "Saving"));
}

async function ping() {
  if (!token || state.closed) return;
  try {
    await api("/api/ping");
    if (lost) message("Connected to Rolekeel again.");
    lost = false;
  } catch (error) {
    if (!lost) fail(error);
    lost = true;
  }
}

/* ------------------------------------------------------------------------------------------------ start */
const THEME_KEY = "rolekeel-theme";
const systemDark = window.matchMedia("(prefers-color-scheme: dark)");
const darkNow = () => (document.documentElement.dataset.theme || (systemDark.matches ? "dark" : "light")) === "dark";
const themeLabel = () => { $("theme").textContent = darkNow() ? "Use light theme" : "Use dark theme"; };

async function closeRolekeel() {
  const warning = (searching() ? "A search is still running and would be stopped. " : "") + (unsaved() ? "Unsaved input on this screen is lost. " : "");
  if (!await ask(warning + "Close Rolekeel?")) return;
  try {
    await api("/api/quit", {});
  } catch (error) {
    fail(error);
    return;
  }
  state.closed = true;
  dirtyChecks = [];
  clearTimeout(polling);
  document.querySelector(".sidebar").hidden = true;
  document.querySelector(".shell").className = "";
  $("job").replaceChildren();
  $("banner").replaceChildren();
  $("messages").replaceChildren();
  $("screen").replaceChildren(heading("Rolekeel is closed"), el("p", { text: "You can close this window now. Your data is saved on this computer." }));
  window.close();
}

function start() {
  takeToken();
  const chosen = localStorage.getItem(THEME_KEY);
  if (chosen === "light" || chosen === "dark") document.documentElement.dataset.theme = chosen;
  themeLabel();
  systemDark.addEventListener("change", themeLabel);
  $("theme").addEventListener("click", () => {
    const next = darkNow() ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem(THEME_KEY, next);
    themeLabel();
  });
  $("skip").addEventListener("click", () => $("main").focus());
  $("quit").addEventListener("click", closeRolekeel);
  for (const screen of SCREENS.filter((s) => !s.parent)) {
    $("nav").append(el("a", { href: "#/" + screen.id, "data-id": screen.id, text: screen.title }));
  }
  window.addEventListener("hashchange", async () => {
    if (location.hash && !location.hash.startsWith("#/")) {
      takeToken(); // a newly printed address pasted into the same window
    } else if (location.hash === shownHash) {
      return;
    } else if (unsaved()) {
      const wanted = location.hash;
      history.replaceState(null, "", shownHash || location.pathname); // stay until the person has answered
      if (!await ask("You have unsaved input on this screen. Leave without saving?", "Leave")) return;
      history.replaceState(null, "", wanted);
    }
    render(true);
  });
  // A reload (F5, Ctrl+R) with typed input asks inside the window. The browser's own "Leave site?" box is not used:
  // in this window nothing answers it, so the whole window stops responding until it is handled.
  window.addEventListener("keydown", async (event) => {
    const reload = event.key === "F5" || ((event.ctrlKey || event.metaKey) && !event.altKey && event.key.toLowerCase() === "r");
    if (!reload || !unsaved()) return;
    event.preventDefault();
    if (!await ask("You have unsaved input on this screen. Reload and lose it?", "Reload")) return;
    dirtyChecks = [];
    location.reload();
  }, true);
  setInterval(ping, 30000);
  setInterval(() => { if (!document.hidden) sync(); }, 3000);
  for (const event of ["focus", "pageshow"]) window.addEventListener(event, sync);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) { ping(); sync(); } });
  if (!token) {
    $("screen").replaceChildren(heading("Rolekeel"), empty("Open Rolekeel from the address it printed."));
    return;
  }
  render(true);
  pollJob(); // a search started before a reload is shown again
}

start();
