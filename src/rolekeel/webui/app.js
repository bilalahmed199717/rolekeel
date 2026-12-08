/* Rolekeel desktop interface: a thin layer over the local API (server.py, service.py).
 *
 * Everything from the API is untrusted text. It reaches the page only through el() / textContent, and a URL
 * becomes a link only through safeLink().
 *
 * To add a screen: write `async function myScreen(ctx)` that returns an array of nodes, and add one entry to
 * SCREENS. ctx.arg is the part of the address after the screen id, ctx.overview is /api/overview, and
 * ctx.onDirty(fn) registers an "has unsaved input" check. */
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
const fail = (error) => message(error.message || String(error), "error");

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
    throw new Error("Rolekeel did not answer. Check that it is still running, then open the address it printed.");
  }
  if (!response.ok) throw new Error(data.error || "The request failed (" + response.status + ").");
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
  try {
    await action();
  } catch (error) {
    fail(error);
  } finally {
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
  { id: "vacancies", title: "Vacancies", render: vacanciesScreen },
  { id: "vacancy", title: "Vacancy", render: vacancyScreen, parent: "vacancies" }, // no entry in the sidebar
  { id: "applications", title: "Applications", render: applicationsScreen },
  { id: "insights", title: "Insights", render: insightsScreen },
  { id: "skills", title: "Skills", render: skillsScreen },
  { id: "cv", title: "CV", render: cvScreen },
  { id: "profile", title: "Profile", render: profileScreen },
  { id: "sources", title: "Sources", render: sourcesScreen },
];

const state = { lane: "", skillLane: "", limit: 25, discovering: false, discovery: null, filter: "", started: false, drafts: new Map() };
let generation = 0;
let shownHash = "";
let dirtyChecks = [];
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
    dirtyChecks = [];
    $("screen").replaceChildren(muted("Loading."));
  }
  let nodes;
  const checks = [];
  try {
    const overview = await api("/api/overview");
    if (mine !== generation) return;
    chrome(overview);
    if (!state.started) { // first run: begin with the guided setup
      state.started = true;
      if (!overview.profile_filled && !overview.demo && screen.id === "today" && !overview.problems.length) {
        go("profile");
        return;
      }
    }
    nodes = await screen.render({ arg, overview, onDirty: (check) => checks.push(check) });
  } catch (error) {
    if (mine !== generation) return;
    $("screen").replaceChildren(heading(screen.title),
      empty(el("p", { text: "This screen could not be loaded." }),
        el("button", { type: "button", text: "Try again", onclick: () => render(true) })));
    fail(error);
    return;
  }
  if (mine !== generation) return;
  dirtyChecks = checks;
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
  const notes = [];
  if (overview.demo) notes.push("Demo workspace: the person and the vacancies are fictional.");
  if (overview.fictional) notes.push("The profile still describes the fictional demo person. Replace it with your own facts.");
  notes.push(...overview.problems);
  $("banner").replaceChildren(...notes.map((text) => el("div", { class: "banner wrap", text })));
}

/* ------------------------------------------------------------------------------------------------ Today */
/* The shortlist's next step is written for the command line; say it for this window. */
function nextStep(item) {
  const text = String(item.next || "");
  if (/^(Check it is still open|Find the posting)/.test(text)) {
    return "Check that it is still open: open the vacancy and use \"Check now\", or record what you saw on the posting.";
  }
  if (/^Put your CV/.test(text)) return "Add your CV on the vacancy page and look at the checks.";
  if (/^rolekeel review/.test(text)) return "Open the vacancy, look at the documents and questions, then approve in a terminal.";
  return text;
}

function sourceResult(r) {
  const name = el("strong", { text: r.source });
  if (r.resting_until !== undefined) return [name, ": resting until " + r.resting_until + ", not read."];
  if (r.error) return [name, " ", badge("error", "error", "bad"), " " + r.error];
  const parts = [plural(r.listed, "listing"), r.matching + " matching", r.added.length + " new"];
  if (r.duplicate) parts.push(plural(r.duplicate, "duplicate") + " skipped");
  if (r.waiting) parts.push(r.waiting + " waiting for a later run (limit)");
  if (r.closed) parts.push(r.closed + " now closed");
  return [name, ": " + parts.join(", ") + ".",
    r.shrunk ? " The board lists far fewer openings than before." : "",
    r.skipped.length ? list(r.skipped) : null,
    r.added.length ? list(r.added.map((id) => vacancyLink(id, id))) : null];
}

async function discover(everything) {
  state.discovering = true;
  state.discovery = null;
  const onToday = () => route().screen.id === "today";
  if (onToday()) await refresh();
  try {
    const data = await api("/api/discovery/run", { all: everything });
    state.discovery = data.sources;
    const found = data.sources.reduce((n, s) => n + (s.added ? s.added.length : 0), 0);
    const failed = data.sources.filter((s) => s.error).length;
    message("Finished reading your sources: " + plural(found, "new vacancy", "new vacancies") +
      (failed ? ", " + plural(failed, "source") + " with an error (see Today)" : "") + ".");
  } finally {
    state.discovering = false;
    if (onToday()) await refresh();
  }
}

async function todayScreen(ctx) {
  const { overview } = ctx;
  const find = !overview.has_sources
    ? el("button", { type: "button", class: "primary", text: "Add job sources", onclick: () => go("sources") })
    : actionButton(state.discovering ? "Reading sources" : "Find new jobs", () => discover(false),
      { class: "primary", disabled: state.discovering });
  const out = [heading("Today", find)];

  if (!overview.profile_filled) {
    out.push(el("section", { class: "card hint" }, el("h2", { text: "Fill in your profile" }),
      el("p", null, "Vacancies are compared with your facts. Until they are filled in, the decisions mean little. ",
        link("profile", "Open Profile"), ".")));
  }
  if (!overview.has_sources) {
    out.push(el("section", { class: "card hint" }, el("h2", { text: "No job sources yet" }),
      el("p", null, "List employer boards or feeds under ", link("sources", "Sources"), ", or add jobs one by one under ",
        link("vacancies", "Vacancies"), ".")));
  }
  out.push(muted([plural(overview.vacancies, "vacancy", "vacancies") + " stored", plural(overview.applications, "application"),
    overview.waiting + " waiting for a response", overview.follow_up + " to follow up",
    "sources last read: " + (overview.last_discovery || "never")].join(" · ")));

  if (state.discovering) {
    out.push(card("Reading your sources", el("p", { role: "status", text: "This can take a minute. Other changes wait until it is finished." })));
  }
  if (state.discovery) {
    const resting = state.discovery.some((r) => r.resting_until !== undefined);
    out.push(card("Last search",
      state.discovery.length ? list(state.discovery.map(sourceResult)) : muted("No source was read."),
      el("div", { class: "row" },
        resting && actionButton("Read resting sources too", () => discover(true), null, "Reading sources"),
        el("button", { type: "button", class: "quiet", text: "Hide", onclick: () => { state.discovery = null; refresh(); } }))));
  }

  const query = () => api("/api/shortlist?limit=" + state.limit + "&lane=" + encodeURIComponent(state.lane));
  let data;
  try {
    data = await query();
    if (state.lane && !data.lanes.includes(state.lane)) { // the lane was removed from sources.toml
      state.lane = "";
      data = await query();
    }
  } catch (error) {
    out.push(empty("The shortlist could not be built: " + error.message));
    return out;
  }

  const head = el("div", { class: "row spread" }, el("h2", { text: "Shortlist (" + data.total + ")" }));
  if (data.lanes.length) {
    const lanes = select([["", "All lanes"], ...data.lanes.map((n) => [n, n])], state.lane, {
      id: "lane",
      onchange: (e) => { state.lane = e.target.value; refresh().then(() => $("lane") && $("lane").focus()); },
    });
    head.append(el("div", { class: "row" }, el("label", { for: "lane", text: "Lane" }), lanes));
  }
  out.push(head);

  if (!data.items.length) {
    out.push(empty("Nothing to shortlist. ", overview.vacancies ? "Every stored vacancy is handled or left out." : "Add a job or find new ones."));
  }
  for (const item of data.items) {
    out.push(el("article", { class: "card" },
      el("div", { class: "row spread" },
        el("div", null, el("h2", null, vacancyLink(item.id, item.title)), el("div", { class: "muted wrap", text: item.company })),
        el("div", { class: "row" }, badge(item.decision), badge(item.verification))),
      facts([
        ["Why", item.why.length ? item.why.join("; ") : "nothing in the records speaks for it yet"],
        ["Confirmed", item.meets.length ? list(item.meets) : "nothing positively confirmed"],
        ["Open points", item.uncertain.length ? list(item.uncertain) : "none"],
        ["Notes", item.notes.length ? list(item.notes) : null],
        ["Next step", nextStep(item)],
      ]),
      el("div", { class: "row" },
        el("button", {
          type: "button", text: "Open vacancy", "aria-label": "Open vacancy: " + item.title + ", " + item.company,
          onclick: () => go(vacancyRoute(item.id)),
        }),
        safeLink(item.url, "Open posting"))));
  }
  if (data.total > data.items.length && state.limit < 500) {
    out.push(el("button", {
      type: "button", text: "Show more (" + (data.total - data.items.length) + " not shown)",
      onclick: () => { state.limit = Math.min(500, state.limit + 50); refresh(); },
    }));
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
    country: input({ maxlength: "2", placeholder: "DE" }),
    arrangement: select([["", "Not said"], ["onsite", "On site"], ["hybrid", "Hybrid"], ["remote", "Remote"]], ""),
    description: el("textarea", { rows: "9", required: true }),
  };
  const dirty = () => [f.company, f.title, f.description].some((n) => n.value.trim());
  const body = form("Add job", async () => {
    const values = Object.fromEntries(Object.entries(f).map(([k, node]) => [k, node.value.trim()]));
    values.country = values.country.toUpperCase();
    const result = await api("/api/vacancy/add", values);
    dirtyChecks = [];
    go(vacancyRoute(result.id));
  }, el("div", { class: "fields" },
    field("Company", f.company), field("Job title", f.title),
    field("Posting address", f.url, "Used to find the posting again and to detect duplicates."),
    field("Location", f.location, "City or free text, as the posting says it."),
    field("Country code", f.country, "Two letters. Leave empty if unknown."),
    field("Arrangement", f.arrangement),
    field("Description", f.description, "Paste the whole posting. Requirements are read from this text.", "full")));
  return { node: el("details", { class: "card", open }, el("summary", { text: "Add a job" }), body), dirty };
}

async function vacanciesScreen({ onDirty }) {
  const { items } = await api("/api/vacancies");
  const adding = addJobForm(!items.length);
  onDirty(adding.dirty);
  const results = el("div");
  const count = el("p", { class: "muted", role: "status" });
  const draw = () => {
    const needle = state.filter.trim().toLowerCase();
    const shown = items.filter((v) => !needle || [v.id, v.company, v.title, v.location, v.decision, v.history,
      v.verification, v.status, v.lane, v.dismissed ? "dismissed" : ""].join(" ").toLowerCase().includes(needle));
    count.textContent = shown.length + " of " + plural(items.length, "vacancy", "vacancies");
    if (!shown.length) {
      results.replaceChildren(empty(items.length ? "No vacancy matches the filter." : "No vacancies yet. Add a job above, or read your sources from Today."));
      return;
    }
    results.replaceChildren(table(["Job", "Company", "Location", "Decision", "Still open", "History", "Status"], shown.map((v) =>
      v.error
        ? [v.id, "Unreadable file: " + v.error, "", "", "", "", ""]
        : [[vacancyLink(v.id, v.title), v.lane ? el("div", { class: "muted", text: "lane " + v.lane }) : null],
          v.company, v.location, badge(v.decision), badge(v.verification), badge(v.history),
          [badge(v.status), v.dismissed ? [" ", badge("dismissed")] : null]])));
  };
  const filter = input({
    type: "search", id: "filter", value: state.filter, class: "grow", placeholder: "Company, title, place, decision, status",
    oninput: (e) => { state.filter = e.target.value; draw(); },
  });
  draw();
  return [heading("Vacancies"), adding.node,
    el("div", { class: "row" }, el("label", { for: "filter", text: "Filter" }), filter), count, results];
}

/* ------------------------------------------------------------------------------------------------ Vacancy detail */
const OUTCOMES = ["assessment", "interview", "offer", "rejected", "withdrawn"];

function outcomeForm(id, suggested) {
  const status = select(OUTCOMES, suggested ? suggested.suggested : "assessment");
  const date = input({ type: "date", value: suggested ? suggested.date : today(), max: today(), required: true });
  const note = input({ maxlength: "2000" });
  return form("Record outcome", async () => {
    await api("/api/vacancy/status", { id, status: status.value, date: date.value, note: note.value });
    await changed("Outcome recorded.");
  }, el("div", { class: "fields" }, field("What happened", status), field("On which day", date), field("Note", note, "Optional, for yourself.")));
}

/* Any stored value, as readable nodes. */
function show(v) {
  if (Array.isArray(v)) return v.length ? list(v.map(show)) : "none";
  if (v && typeof v === "object") return facts(Object.entries(v).map(([k, x]) => [k.replace(/_/g, " "), show(x)]));
  return String(v);
}

function copyButton(text, source) {
  return actionButton("Copy command", async () => {
    try {
      await navigator.clipboard.writeText(text);
    } catch (error) {
      getSelection().selectAllChildren(source);
      throw new Error("Copying was refused. The command is selected; copy it with the keyboard.");
    }
    message("Command copied.");
  }, null, "Copying");
}

async function vacancyScreen({ arg: id }) {
  if (!id) return [heading("Vacancy"), empty("No vacancy chosen. ", link("vacancies", "Go to the list"), ".")];
  const d = await api("/api/vacancy?id=" + encodeURIComponent(id));
  const v = d.vacancy;
  const out = [el("div", null, link("vacancies", "Back to vacancies")),
    heading(v.title, badge(d.decision), badge(d.verification), badge(d.status)),
    el("div", { class: "muted wrap", text: [v.company, v.location, v.country, v.arrangement, v.employment_type].filter(Boolean).join(" · ") })];
  if (v.url) out.push(el("div", null, safeLink(v.url)));
  if (d.dismissed) {
    out.push(el("section", { class: "card caution" },
      el("p", { class: "wrap", text: "Dismissed (" + d.dismissed + "). It is kept but not shortlisted." })));
  }

  const SEVERITY = { block: "BLOCKED", review: "REVIEW" };
  const reason = ([severity, text]) => [badge(SEVERITY[severity] || severity, severity), " " + text];
  const evidence = d.duplicate_evidence.map((e) => e.join(" - "));
  const verify = actionButton("Check now", async () => {
    const here = stayingHere();
    const r = await api("/api/vacancy/verify", { id });
    if (here()) await changed("Check result: " + r.status + ". " + r.detail);
  }, null, "Checking");
  const seen = (what) => actionButton("I saw it " + what, async () => {
    await api("/api/vacancy/seen", { id, seen: what });
    await changed("Recorded that you saw it " + what + ".");
  });

  out.push(el("div", { class: "grid" },
    card("Decision", el("p", null, badge(d.decision)),
      d.reasons.length ? list(d.reasons.map(reason)) : muted("No rule raised anything."),
      el("h3", { text: "Confirmed by your profile" }), d.meets.length ? list(d.meets) : muted("Nothing positively confirmed."),
      d.skills_mentioned.length ? el("p", { class: "wrap", text: "Your skills the posting mentions: " + d.skills_mentioned.join(", ") }) : null,
      d.model_notes.length ? [el("h3", { text: "Notes from a model" }), list(d.model_notes)] : null,
      d.advice ? el("details", null, el("summary", { text: "Model advice (does not change the decision)" }), show(d.advice)) : null,
      muted("ELIGIBLE means no rule stops this, not that you qualify.")),
    el("div", { class: "stack" },
      card("Applied before?", el("p", null, badge(d.duplicate)),
        evidence.length ? list(evidence) : muted("No earlier record matches."),
        el("h3", { text: "Your history for this vacancy" }),
        d.history.length
          ? list(d.history.map((h) => [h.date || "date unknown", h.status, h.note].filter(Boolean).join(" - ")))
          : muted("Nothing recorded.")),
      card("Is it still open?", el("p", null, badge(d.verification), d.checked_on ? " last checked " + d.checked_on : ""),
        el("div", { class: "row" }, verify, seen("open"), seen("closed"))))));

  out.push(card("Description",
    el("div", { class: "pre", tabindex: "0", text: v.description || "" }),
    el("details", null, el("summary", { text: "All stored fields" }),
      show(Object.fromEntries(Object.entries(v).filter(([k]) => k !== "description"))))));

  const file = el("input", { type: "file", accept: ".md,.txt,.docx,.pdf", required: true });
  const checks = d.documents;
  out.push(card("Documents",
    d.files.length ? list(d.files) : muted("No documents yet. Add at least your CV."),
    checks.problems.length ? [el("h3", { text: "Problems" }), list(checks.problems)] : null,
    checks.unchecked.length ? [el("h3", { text: "Not checked (you acknowledge these when approving)" }), list(checks.unchecked)] : null,
    checks.warnings.length ? [el("h3", { text: "Warnings" }), list(checks.warnings)] : null,
    d.files.length && !checks.problems.length && !checks.unchecked.length ? muted("The document checks found no problem.") : null,
    form("Add document", async () => {
      const chosen = file.files[0];
      if (chosen.size > 8000000) throw new Error("That file is larger than 8 MB.");
      const r = await api("/api/vacancy/document", { id, name: chosen.name, content: await readBase64(chosen) });
      const n = r.check.problems.length;
      await changed("Saved " + r.saved + ". " + (n ? plural(n, "problem") + " found; see Documents." : "No problems found."));
    }, el("div", { class: "fields" }, field("File (.md, .txt, .docx or .pdf, up to 8 MB)", file)))));

  out.push(draftCard(id, d.files));

  /* Approval and submission. There is deliberately no way to approve from this window. */
  const recorded = d.submitted || (d.status && d.status !== "seen");
  if (!recorded) {
    out.push(card("Blockers and open questions",
      d.blockers.length ? [el("h3", { text: "Blockers (resolve before approval)" }), list(d.blockers)] : muted("No blockers."),
      d.questions.length ? [el("h3", { text: "Open questions (you answer each one in the terminal when approving)" }), list(d.questions)] : muted("No open questions.")));
    const command = el("code", { class: "command", text: d.approve_command });
    out.push(card("Approval",
      el("p", null, d.approved ? badge("approved", "approved", "good") : badge("not approved", "not approved", "warn")),
      d.approved
        ? el("p", { text: "This exact package is approved. If a document, the vacancy or your profile changes, the approval no longer counts." })
        : [el("p", { text: "Approval is done by you in a terminal, not in this window. Run this command, read the package, then type the approval line it shows:" }),
          command,
          d.blockers.length ? muted("It will be refused while there are blockers.") : null,
          el("div", { class: "row" }, copyButton(d.approve_command, command),
            el("button", { type: "button", text: "Refresh", onclick: refresh }))]));
  }

  const canSubmit = d.approved && !d.submitted;
  const note = input({ maxlength: "2000", disabled: !canSubmit });
  const cv = input({ maxlength: "200", disabled: !canSubmit });
  out.push(card("Submission",
    d.submitted ? el("p", { text: "A submission is recorded for this vacancy." })
      : [el("p", { text: "Rolekeel sends nothing. Submit the application yourself on the employer's site, then record it here." }),
        form("I submitted it", async () => {
          if (!confirm("Record that you have submitted this application yourself? This is recorded once.")) return;
          await api("/api/vacancy/submitted", { id, note: note.value, cv: cv.value });
          await changed("Submission recorded.");
        }, el("div", { class: "fields" }, field("Note", note, "Optional."), field("CV variant", cv, "Optional name, to compare CV versions later.")),
        { disabled: !canSubmit }),
        canSubmit ? null : muted("Available after you have approved this package.")]));

  out.push(card("Record a later outcome",
    recorded ? outcomeForm(id)
      : muted("Available once an application is recorded. If you applied before using Rolekeel, import it under Applications.")));

  if (!d.dismissed) {
    const why = input({ maxlength: "500" });
    out.push(card("Dismiss",
      el("p", { text: "Keep the vacancy but stop shortlisting it. This window cannot undo that." }),
      form("Dismiss vacancy", async () => {
        if (!confirm("Dismiss this vacancy? It cannot be undone from this window.")) return;
        await api("/api/vacancy/dismiss", { id, reason: why.value });
        await changed("Dismissed.");
      }, el("div", { class: "fields" }, field("Reason", why, "Optional.")), { class: "" })));
  }
  return out;
}

/* A CV draft built from facts.toml: it selects and orders what you recorded, and writes nothing new. */
function draftCard(id, files) {
  const exists = files.includes("documents/" + id + "/cv-draft.docx");
  const draft = state.drafts.get(id);
  const make = actionButton(exists ? "Replace the draft" : "Draft a CV", async () => {
    if (exists && !confirm("Overwrite cv-draft.docx? Any edits you made in that file are lost.")) return;
    const here = stayingHere();
    const r = await api("/api/vacancy/cv", { id, replace: exists });
    state.drafts.set(id, r);
    if (here()) await changed("Draft saved as " + r.file + ".");
  }, null, "Drafting");
  return card("Tailored CV draft",
    el("p", null, "Builds a Word file from your recorded facts only, putting what this posting names first. Edit your facts under ",
      link("cv", "CV"), "."),
    exists ? muted("cv-draft.docx is in this vacancy's documents folder. Open it there to read or edit it.") : null,
    el("div", { class: "row" }, make),
    draft ? [
      el("h3", { text: "Preview of " + draft.file + " as drafted" }),
      el("div", { class: "pre command", tabindex: "0", text: draft.preview }),
      el("h3", { text: "Named in the posting, not in your records (not added)" }),
      draft.missing.length ? list(draft.missing) : muted("None from the skill list."),
      draft.excluded.length ? [el("h3", { text: "Left out because they are not verified or confirmed" }), list(draft.excluded)] : null,
      draft.check.problems.length ? [el("h3", { text: "Document check problems" }), list(draft.check.problems)] : null,
    ] : null);
}

/* Suggestions from saved e-mail. Reading them changes nothing; you record what you agree with. */
function mailCard(panel) {
  const file = el("input", { type: "file", accept: ".eml,.mbox" });
  const result = el("div", { "aria-live": "polite" });
  const read = actionButton("Look for outcomes", async () => {
    const f = file.files[0];
    if (!f) throw new Error("Choose an .eml or .mbox file first.");
    if (f.size > 8000000) throw new Error("That file is larger than 8 MB.");
    const r = await api("/api/mail/suggest", { name: f.name, content: await readBase64(f) });
    const c = r.counts;
    result.replaceChildren(el("div", null,
      el("p", { text: plural(c.read, "message") + " read, " + c["with news"] + " with news, " + c.ambiguous + " not matched to one application." }),
      r.suggestions.length ? table(["Application", "Now", "Suggested", "Date", "Subject", "Action"], r.suggestions.map((m) => [
        [el("div", { text: m.company }), el("div", { class: "muted", text: m.title })],
        badge(m.now), badge(m.suggested), m.date || "unknown", m.subject,
        el("button", {
          type: "button", text: "Review and record", "aria-label": "Review and record: " + m.company + ", " + m.title,
          onclick: () => showOutcomePanel(panel, m, m),
        }),
      ])) : muted("No suggestion. This does not mean there is no news.")));
  }, null, "Reading");
  return el("details", { class: "card" }, el("summary", { text: "Suggest outcomes from saved e-mail" }),
    el("p", { text: "Choose a saved message (.eml) or a mailbox export (.mbox), up to 8 MB. The messages are not stored, no link is followed and your records are not changed. Check each suggestion against the message before you record it." }),
    el("div", { class: "row end" }, field("Mail file", file), read),
    result);
}

function showOutcomePanel(panel, application, suggestion) {
  panel.replaceChildren(card("Record outcome: " + application.company + ", " + application.title,
    outcomeForm(application.id, suggestion),
    el("div", { class: "row" }, el("button", { type: "button", class: "quiet", text: "Cancel", onclick: () => panel.replaceChildren() }))));
  panel.scrollIntoView({ block: "nearest" });
  panel.querySelector("select").focus();
}

/* ------------------------------------------------------------------------------------------------ Applications */
const COLUMN_HELP = [
  ["company", "required"], ["title", "required: the job title"],
  ["status", "required: seen, applied, assessment, interview, offer, rejected or withdrawn"],
  ["applied_on", "day you applied, YYYY-MM-DD"], ["status_on", "day of the current status, YYYY-MM-DD"],
  ["furthest_stage", "applied, assessment, interview or offer"], ["url", "posting address"],
  ["requisition_id", "the employer's job number"], ["location", "city or free text"], ["country", "two-letter code"],
  ["source", "where you found it"], ["category", "your own role group"], ["cv_variant", "which CV you sent"], ["note", "free text"],
];

function importResult(r) {
  const rows = (items) => list(items.map(([row, why]) => "Row " + row + ": " + why));
  return [
    el("p", {
      role: "status",
      text: "Preview: " + (r.errors.length
        ? plural(r.errors.length, "row") + " invalid, so nothing can be imported until they are corrected."
        : plural(r.added.length, "record") + " would be added, " + r.skipped.length + " skipped."),
    }),
    r.errors.length ? [el("h3", { text: "Errors" }), rows(r.errors)] : null,
    r.skipped.length ? [el("h3", { text: "Skipped" }), rows(r.skipped)] : null,
    r.added.length ? table(["Company", "Title", "Status", "Applied on"], r.added.slice(0, 200).map((a) => [a.company, a.title, badge(a.status), a.applied_on])) : null,
    r.added.length > 200 ? muted("Only the first 200 are shown.") : null,
  ];
}

function importCard() {
  const file = el("input", { type: "file", accept: ".csv,.json" });
  const result = el("div");
  const showResult = (r) => result.replaceChildren(el("div", null, importResult(r)));
  let chosen = null;
  const importButton = actionButton("Import", async () => {
    const r = await api("/api/history/import", chosen);
    if (r.errors.length || !r.added.length) {
      showResult(r);
      return;
    }
    await changed("Imported " + plural(r.added.length, "record") + ". The previous tracker is saved as " + r.backup + ".");
  }, { class: "primary" }, "Importing");
  importButton.hidden = true;
  file.addEventListener("change", () => { chosen = null; importButton.hidden = true; result.replaceChildren(); });
  const preview = actionButton("Preview", async () => {
    const f = file.files[0];
    if (!f) throw new Error("Choose a .csv or .json file first.");
    const body = { name: f.name, content: await readUtf8(f) };
    const r = await api("/api/history/preview", body);
    if (file.files[0] !== f) return;
    chosen = body;
    importButton.hidden = r.errors.length > 0 || !r.added.length;
    showResult(r);
  }, null, "Reading");
  const undo = actionButton("Undo last import", async () => {
    if (!confirm("Take back the latest import? Records you changed afterwards stay.")) return;
    const r = await api("/api/history/undo", {});
    await changed("Removed " + plural(r.removed, "record") + ", kept " + r.kept + " you had changed. Backup: " + r.backup + ".");
  });
  return el("details", { class: "card" }, el("summary", { text: "Import past applications" }),
    el("p", { text: "A CSV file (comma or semicolon) with a header row, or a JSON list of objects. Leave unknown values empty. One invalid row stops the whole import. Imported records are history, not approvals." }),
    el("details", null, el("summary", { text: "Column names" }), facts(COLUMN_HELP.map(([name, help]) => [el("code", { text: name }), help]))),
    el("div", { class: "row end" }, field("File", file), preview, importButton, undo),
    result);
}

async function applicationsScreen() {
  const [{ items }, vacancies] = await Promise.all([api("/api/applications"), api("/api/vacancies").catch(() => ({ items: [] }))]);
  const stored = new Set(vacancies.items.map((v) => v.id));
  items.sort((a, b) => String(b.applied_on || "").localeCompare(String(a.applied_on || "")));
  const panel = el("div");
  const record = (a) => el("button", {
    type: "button", text: "Record outcome", "aria-label": "Record outcome: " + a.title + ", " + a.company,
    onclick: () => showOutcomePanel(panel, a),
  });
  return [heading("Applications"), importCard(), mailCard(panel), panel,
    items.length ? table(["Job", "Company", "Status", "Applied on", "Source", "Action"], items.map((a) => [
      [stored.has(a.id) ? vacancyLink(a.id, a.title) : el("span", { text: a.title }),
        a.imported ? el("div", { class: "muted", text: "imported" }) : null,
        a.url ? el("div", null, safeLink(a.url, "posting")) : null],
      a.company, badge(a.status), a.applied_on || "not recorded", a.source, a.status === "seen" ? null : record(a)]))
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
const measures = (group) => MEASURES.map(([key, label]) => bar(label, group[key], group.applications));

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

async function insightsScreen() {
  const s = await api("/api/stats");
  const n = s.overall.applications;
  if (!n) return [heading("Insights"), empty("Nothing to analyse yet. ", link("applications", "Import your past applications"), " or record new ones.")];
  const figure = (number, label) => el("div", { class: "figure" }, el("strong", { text: String(number) }), label);
  const statuses = Object.entries(s.status_now).sort((a, b) => b[1] - a[1]);
  const missing = Object.entries(s.missing).filter(([, count]) => count);
  return [heading("Insights"),
    el("p", { text: "Counts from your own records as of " + s.as_of + ". They do not show causes: a rejection or silence does not say why. Percentages appear only where a group has " + ENOUGH + " or more applications." }),
    el("div", { class: "figures" }, figure(n, "applications"), figure(s.imported, "of them imported"),
      figure(s.pending.length, "waiting for a response"), figure(s.follow_up.length, "waiting " + s.follow_up_days + "+ days")),
    el("div", { class: "grid" },
      card("All applications", measures(s.overall)),
      card("Sent " + s.mature.days + " or more days ago", s.mature.applications ? measures(s.mature) : muted("None that old yet.")),
      card("Status now", statuses.map(([name, count]) => bar(name, count, n)))),
    card("Follow-up list",
      muted("A reminder to look, not a reason by itself to contact anyone."),
      s.follow_up.length
        ? table(["Days waiting", "Company", "Job"], s.follow_up.map((p) => [String(p.days), p.company, p.title]))
        : muted("Nothing has been waiting " + s.follow_up_days + " days or more.")),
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
  const data = await api("/api/skills?lane=" + encodeURIComponent(state.skillLane));
  const n = data.postings;
  const picker = lanes.length ? select([["", "All lanes"], ...lanes.map((name) => [name, name])], state.skillLane, {
    id: "skill-lane",
    onchange: (e) => { state.skillLane = e.target.value; refresh().then(() => $("skill-lane") && $("skill-lane").focus()); },
  }) : null;
  const head = heading("Skills", picker && [el("label", { for: "skill-lane", text: "Lane" }), picker]);
  if (!n) return [head, empty("No postings to read yet. Add vacancies, or read your sources from Today.")];
  const rows = (items) => items.map((row) => [
    bar(row.skill, row.postings, n),
    row.as_preferred ? el("div", { class: "muted", text: "also nice-to-have in " + row.as_preferred }) : null,
  ]);
  return [head,
    el("p", { text: "Across " + plural(n, "posting") + " you could still consider (not blocked, not dismissed). A mention is counted, not a checked requirement." }),
    n < 20 ? muted("Few postings so far: treat this as a hint, not a trend.") : null,
    el("div", { class: "grid" },
      card("Asked for and not in your records", data.missing.length ? rows(data.missing) : muted("Nothing from the skill list.")),
      card("Asked for and already yours", data.yours.length ? rows(data.yours) : muted("None."))),
    card("Yours that no posting names", data.unused.length ? list(data.unused) : muted("None."))];
}

/* ------------------------------------------------------------------------------------------------ CV */
const FACT_EXAMPLE = `[[fact]]
kind = "employment"      # summary, education, employment, skill, project, qualification, language, other
name = "Job title"
organisation = "Employer"
start = "2024-03"
end = "2025-02"
status = "confirmed"     # verified, confirmed, inferred, unsupported
# evidence = "evidence/reference.pdf"   # required for "verified": a file inside your workspace
details = ["One thing you did, in your own words."]
`;

async function cvScreen({ onDirty }) {
  const data = await api("/api/facts");
  const text = editor("facts.toml", data.text, 24);
  onDirty(text.dirty);
  const save = actionButton("Save facts", async () => {
    await api("/api/facts", { text: text.area.value });
    text.mark();
    await changed("facts.toml saved.");
  }, { class: "primary" }, "Saving");
  const insert = el("button", {
    type: "button", text: "Insert an example entry",
    onclick: () => {
      const now = text.area.value.replace(/\s+$/, "");
      text.area.value = (now ? now + "\n\n" : "") + FACT_EXAMPLE;
      text.area.focus();
    },
  });
  const begin = data.text ? null : actionButton("Start from my profile", async () => {
    if (text.dirty() && !confirm("Discard what you typed and create the file from your profile?")) return;
    const r = await api("/api/facts/start", {});
    await changed("facts.toml created with " + plural(r.items, "entry", "entries") + " from your profile. Add your jobs, studies and projects.");
  });
  return [heading("CV"),
    el("p", null, "A CV draft is built only from the facts below: nothing is written for you. To draft one, open a vacancy under ",
      link("vacancies", "Vacancies"), " and use \"Draft a CV\"."),
    card("facts.toml",
      muted("What you can claim. Only verified and confirmed facts are used; a document that names an inferred or unsupported item cannot be approved. An invalid file is not saved."),
      text.area, el("div", { class: "row" }, save, insert, begin))];
}

/* ------------------------------------------------------------------------------------------------ Profile */
const LEVELS = [["none", "none"], ["a1", "A1"], ["a2", "A2"], ["b1", "B1"], ["b2", "B2"], ["c1", "C1"], ["c2", "C2"], ["native", "native"]];
const codes = (text) => text.toUpperCase().split(/[\s,;]+/).filter(Boolean);
const lines = (text) => text.split("\n").map((s) => s.trim()).filter(Boolean);

function languageRow(name, level) {
  const language = input({ value: name, placeholder: "english", "aria-label": "Language", class: "grow" });
  const choice = select(LEVELS, level, { "aria-label": "Level" });
  const row = el("div", { class: "lang-row" }, language, choice,
    el("button", { type: "button", class: "quiet", text: "Remove", "aria-label": "Remove language", onclick: () => row.remove() }));
  row.read = () => [language.value.trim().toLowerCase(), choice.value];
  return row;
}

function guidedForm(values) {
  const f = {
    name: input({ value: values.name, required: true, autocomplete: "off" }),
    email: input({ type: "email", value: values.email, autocomplete: "off" }),
    phone: input({ value: values.phone, autocomplete: "off", placeholder: "+" }),
    country: input({ value: values.country, maxlength: "2", placeholder: "DE" }),
    city: input({ value: values.city }),
    relocate: select([["", "Not said"], ["yes", "Yes"], ["maybe", "Maybe"], ["no", "No"]], String(values.relocate || "").toLowerCase()),
    work_authorisation: input({ value: values.work_authorisation.join(", "), placeholder: "DE, FR" }),
    needs_sponsorship: input({ value: values.needs_sponsorship.join(", "), placeholder: "US, GB" }),
    years_experience: input({ type: "number", min: "0", step: "any", value: String(Number(values.years_experience) || 0) }),
    skills: el("textarea", { rows: "7", value: values.skills.join("\n") }),
    qualifications: el("textarea", { rows: "4", value: values.qualifications.join("\n") }),
  };
  const languages = el("div", null, Object.entries(values.languages).map(([name, level]) => languageRow(name, String(level).toLowerCase())));
  if (!languages.children.length) languages.append(languageRow("", "none"));
  const collect = () => ({
    name: f.name.value.trim(), email: f.email.value.trim(), phone: f.phone.value.trim(),
    country: f.country.value.trim().toUpperCase(), city: f.city.value.trim(), relocate: f.relocate.value,
    work_authorisation: codes(f.work_authorisation.value), needs_sponsorship: codes(f.needs_sponsorship.value),
    years_experience: f.years_experience.value || 0, skills: lines(f.skills.value), qualifications: lines(f.qualifications.value),
    languages: Object.fromEntries([...languages.children].map((row) => row.read()).filter(([name]) => name)),
  });
  const group = (title, ...body) => el("fieldset", null, el("legend", { text: title }), body);
  const content = [
    group("About you", el("div", { class: "fields" },
      field("Name", f.name, "As it appears on your CV."),
      field("E-mail", f.email, "Used only to check your documents."),
      field("Phone", f.phone, "With + and the country code. Used only to check your documents."))),
    group("Where you are", el("div", { class: "fields" },
      field("Country you live in", f.country, "Two-letter code, for example DE or PK."),
      field("City", f.city),
      field("Would you relocate?", f.relocate))),
    group("Right to work",
      muted("Write only what is true today. Rolekeel knows no immigration law; it compares these lists with each posting. A country goes in one list, not both."),
      el("div", { class: "fields" },
        field("Countries where you may work now", f.work_authorisation, "Two-letter codes separated by commas."),
        field("Countries where you need sponsorship", f.needs_sponsorship, "Where you could work only if the employer sponsors a visa."))),
    group("Languages",
      muted("Your level in each language: none, A1 to C2, or native. Enter \"none\" for a language you do not speak but see in postings."),
      languages,
      el("button", { type: "button", text: "Add language", onclick: () => { const row = languageRow("", "none"); languages.append(row); row.querySelector("input").focus(); } })),
    group("Background", el("div", { class: "fields" },
      field("Years of experience", f.years_experience, "Relevant work experience. 0 is fine."),
      field("Skills", f.skills, "One per line. Only skills you really have."),
      field("Qualifications", f.qualifications, "One per line: degrees, licences, certificates."))),
  ];
  return { content, collect };
}

function editor(label, text, rows) {
  const area = el("textarea", { class: "code", spellcheck: "false", wrap: "off", rows: String(rows), "aria-label": label, value: text });
  let saved = area.value;
  return { area, dirty: () => area.value !== saved, mark: () => { saved = area.value; } };
}

async function profileScreen({ overview, onDirty }) {
  // a broken profile.toml must still be repairable in the text editor
  const [values, profile] = await Promise.all([api("/api/setup"), api("/api/profile")]);
  const guided = guidedForm(values);
  const before = JSON.stringify(guided.collect());
  const guidedDirty = () => JSON.stringify(guided.collect()) !== before;
  const text = editor("profile.toml", profile.text, 24);
  onDirty(guidedDirty);
  onDirty(text.dirty);

  const saveGuided = form("Save profile", async () => {
    if (text.dirty() && !confirm("The text editor below has unsaved changes. Saving this form discards them. Continue?")) return;
    await api("/api/setup", guided.collect());
    await changed("Profile saved. The previous file is kept as profile.toml.bak.");
  }, guided.content);

  const saveText = actionButton("Save text", async () => {
    if (guidedDirty() && !confirm("The form above has unsaved changes. Saving the text discards them. Continue?")) return;
    await api("/api/profile", { text: text.area.value });
    await changed("profile.toml saved. The previous file is kept as profile.toml.bak.");
  }, { class: "primary" }, "Saving");

  return [heading("Profile"),
    !overview.profile_filled && el("section", { class: "card hint" }, el("h2", { text: "Start here" }),
      el("p", { text: "Rolekeel compares each vacancy with the facts you write down. Everything stays in your workspace on this computer. Empty means \"not said\", and such points are marked for your review." }),
      el("p", null, "After saving, add ", link("sources", "job sources"), " or ", link("vacancies", "add a job"), ".")),
    el("section", { class: "card" }, el("h2", { text: "Guided setup" }),
      muted("Saving rewrites profile.toml: your other settings stay, comments in the file do not. The previous file is kept as profile.toml.bak."),
      saveGuided),
    el("details", { class: "card", open: overview.problems.length > 0 }, el("summary", { text: "Advanced: edit profile.toml" }),
      muted("All settings, including search preferences, salary, exclusions and your own rules (docs/CONFIGURATION.md). An invalid file is not saved."),
      text.area, el("div", { class: "row" }, saveText))];
}

/* ------------------------------------------------------------------------------------------------ Sources */
const EXAMPLE = `# Lanes are your search directions, most important first. A title belongs to the first lane that matches.
# Without lanes, every title is taken.
[[lane]]
name = "data"
titles = ["data analyst", "business intelligence"]
exclude_titles = ["senior", "director"]

# One [[source]] per board or feed. kind: greenhouse, lever, lever-eu, ashby, personio, rss, jobicy or file.
# board: the company's name in its careers-page address (rss: the https address of the feed). Replace the example.
[[source]]
kind = "greenhouse"
board = "example-company"
# match = "analyst"        # title contains
# limit = 10               # new vacancies per run, newest first
# lane = "data"            # use only this lane for this source
`;

/* Display only: registering the task stays a command the person runs. */
function scheduleCard(data) {
  if (!data) return null;
  const command = el("code", { class: "command", text: data.command });
  return card("Run automatically",
    el("p", { text: "This window does not register anything. If you want sources read every day, run the command yourself in a terminal." }),
    el("div", { class: "pre command", tabindex: "0", text: data.lines.join("\n") }),
    command,
    el("div", { class: "row" }, copyButton(data.command, command)),
    data.last_report
      ? el("details", null, el("summary", { text: "Last saved daily report" }), el("div", { class: "pre", tabindex: "0", text: data.last_report }))
      : muted("No daily report has been saved yet."));
}

async function sourcesScreen({ onDirty }) {
  const [data, schedule] = await Promise.all([api("/api/sources"), api("/api/schedule").catch(() => null)]);
  const text = editor("sources.toml", data.text, 18);
  onDirty(text.dirty);
  const save = actionButton("Save sources", async () => {
    await api("/api/sources", { text: text.area.value });
    text.mark();
    await changed("sources.toml saved.");
  }, { class: "primary" }, "Saving");
  const insert = el("button", {
    type: "button", text: "Insert example",
    onclick: () => {
      const now = text.area.value.replace(/\s+$/, "");
      text.area.value = (now ? now + "\n\n" : "") + EXAMPLE;
      text.area.focus();
    },
  });
  return [heading("Sources"),
    card("sources.toml",
      muted("Where new vacancies come from. At least one [[source]] is needed. Check a source's terms before you add it. An invalid file is not saved."),
      text.area, el("div", { class: "row" }, save, insert)),
    card("Source health",
      data.health.length ? table(["Source", "Last read", "Last success", "Listings", "New last time", "Problems"], data.health.map((h) => {
        const problems = [h.last_error, h.failures ? plural(h.failures, "failure") + " in a row" : "",
          h.empty_runs ? plural(h.empty_runs, "run") + " without anything new" : "",
          h.shrunk ? "lists far fewer openings than before" : ""].filter(Boolean);
        return [h.source, h.last_run || "never", h.last_success || "never", String(h.listed ?? ""), String(h.added ?? ""),
          problems.length ? list(problems) : "none"];
      })) : muted("No source has been read yet. Use \"Find new jobs\" on Today.")),
    scheduleCard(schedule)];
}

/* ------------------------------------------------------------------------------------------------ keep-alive */
/* The program closes itself a few minutes after the last request, so say we are still here. */
let lost = false;
async function ping() {
  if (!token) return;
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
  for (const screen of SCREENS.filter((s) => !s.parent)) {
    $("nav").append(el("a", { href: "#/" + screen.id, "data-id": screen.id, text: screen.title }));
  }
  window.addEventListener("hashchange", () => {
    if (location.hash && !location.hash.startsWith("#/")) {
      takeToken(); // a newly printed address pasted into the same window
    } else if (location.hash === shownHash) {
      return;
    } else if (unsaved() && !confirm("You have unsaved input on this screen. Leave without saving?")) {
      history.replaceState(null, "", shownHash || location.pathname);
      return;
    }
    render(true);
  });
  window.addEventListener("beforeunload", (event) => { if (unsaved()) event.preventDefault(); });
  setInterval(ping, 30000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) ping(); });
  if (!token) {
    $("screen").replaceChildren(heading("Rolekeel"), empty("Open Rolekeel from the address it printed."));
    return;
  }
  render(true);
}

start();
