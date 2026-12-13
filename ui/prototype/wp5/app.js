/* WP5 Marketing Director workspace — synthetic prototype.
 * Arabic-first (RTL), English second. Data: HM_WP5 (fixtures.js); strings: HM_WP5_I18N (i18n.js).
 * Nothing here calls a server or a network; every state is produced by the local simulator.
 */
(function () {
  "use strict";
  var W = window.HM_WP5, I = window.HM_WP5_I18N;
  var params = new URLSearchParams(location.search);
  function stored(k, d) { try { return localStorage.getItem(k) || d; } catch (e) { return d; } }
  function store(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } }
  var state = {
    lang: params.get("lang") || stored("hm-wp5-lang", "ar"),
    scenario: params.get("s") || stored("hm-wp5-scenario", "running"),
    histCursor: 0, authError: false, ceilErr: false, ceilDraft: null
  };
  if (!I[state.lang]) state.lang = "ar";
  if (!W.SCENARIOS[state.scenario]) state.scenario = "running";
  var sim = W.SCENARIOS[state.scenario]();
  var lastRunStatus = sim.run ? sim.run.status : null;

  // ---------- helpers ----------
  function t(key, vars) {
    var s = I[state.lang][key];
    if (s == null) s = I.ar[key];
    if (s == null) { console.error("missing string " + key); s = key; }
    return vars ? s.replace(/\{(\w+)\}/g, function (_, k) { return vars[k] != null ? vars[k] : ""; }) : s;
  }
  function esc(s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#x27;"); }
  function num(n) { return Number(n).toLocaleString("en-US"); }   // Latin digits until D-004
  function iso(epoch) { return new Date(epoch * 1000).toISOString().replace(".000Z", "Z"); }
  function time(epoch) { return epoch == null ? "—" : '<time class="num" dir="ltr" datetime="' + iso(epoch) + '">' + iso(epoch) + "</time>"; }
  function usd(micro) { return t("usd", { v: (micro / 1e6).toFixed(6) }); }
  function code(s, n) { return '<code class="ref" dir="ltr" title="' + esc(s) + '">' + esc(n ? s.slice(0, n) + "…" : s) + "</code>"; }
  function bdi(s) { return "<bdi>" + esc(s) + "</bdi>"; }
  function nodeName(k) { return t("node." + k); }
  function list(items) { return items.join(state.lang === "ar" ? "، " : ", "); }
  var TONE = {
    succeeded: "success", success: "success", active: "success", approved: "success",
    running: "info", ready: "info",
    waiting: "neutral", coordinator: "neutral",
    retry_wait: "warning", transient: "warning", deadline: "warning", skipped: "warning",
    failed: "danger", invalid_output: "danger", invalid_input: "danger", denied: "danger",
    cancelled: "muted", revoked: "muted", expired: "muted", approval_changed: "muted", plan_changed: "muted", reserved: "muted"
  };
  var GLYPH = { success: "✓", info: "●", neutral: "○", warning: "↻", danger: "✕", muted: "■" };
  function chip(token, labelKey) {
    var tone = TONE[token] || "neutral";
    var glyph = token === "skipped" ? "⤼" : GLYPH[tone];
    return '<span class="chip" data-tone="' + tone + '" data-token="' + esc(token) + '"><span class="glyph" aria-hidden="true">' + glyph + "</span>" + esc(t(labelKey)) + "</span>";
  }
  function prov(kind) { return '<span class="prov" data-prov="' + kind + '">' + t("prov." + kind) + "</span>"; }
  function syntheticNote() { return '<p class="synthetic-note">' + t("synthetic.detail") + " " + t("synthetic.adapter", { a: W.POLICY.adapter, c: W.POLICY.catalog }) + "</p>"; }
  function region(label, inner) { return '<div class="table-wrap" role="region" tabindex="0" aria-label="' + esc(label) + '">' + inner + "</div>"; }
  function header(titleKey, leadKey, crumbs) {
    var c = crumbs ? '<nav class="breadcrumb" aria-label="' + t("crumb") + '"><ol><li><a href="#/">' + t("nav.overview") + "</a></li>" +
      crumbs.map(function (x, i) { return "<li>" + (i === crumbs.length - 1 ? '<span aria-current="page">' + x[0] + "</span>" : '<a href="' + x[1] + '">' + x[0] + "</a>") + "</li>"; }).join("") + "</ol></nav>" : "";
    return '<header class="page-header">' + c + '<h1 id="page-title" tabindex="-1">' + t(titleKey) + "</h1>" + (leadKey ? '<p class="lead muted">' + t(leadKey) + "</p>" : "") + "</header>";
  }
  function stateBlock(kind, icon, titleKey, bodyKey, action) {
    return '<div class="state" data-state="' + kind + '"><div class="state-icon" aria-hidden="true">' + icon + "</div><h3>" + t(titleKey) + "</h3><p>" + t(bodyKey) + "</p>" + (action || "") + "</div>";
  }
  function data() { return sim.run ? sim.inspect() : null; }
  function finishedCount(d) { return d.nodes.filter(function (n) { return ["succeeded", "failed", "skipped", "cancelled"].indexOf(n.status) >= 0; }).length; }
  function lastAttempt(d, node) { return d.attempts.filter(function (a) { return a.node === node; }).pop(); }
  function closeReason(d) { var e = d.events.filter(function (e) { return e.operation === "close"; }).pop(); return e ? e.reason : null; }
  function eventLabel(e) {
    var k = "ev." + e.operation + "." + e.reason;
    return I.ar[k] ? t(k) : t("ev.unknown", { op: e.operation, reason: e.reason });
  }
  var GRANT_TOKEN = { active: "ready", used: "succeeded", revoked: "revoked", expired: "expired" };
  function grantState() {
    if (!sim.grant) return null;
    if (sim.revoked) return "revoked";
    if (sim.run) return "used";
    return sim.now >= sim.grant.expires ? "expired" : "active";
  }
  function failedAncestor(d, k) {
    var byName = {}; d.nodes.forEach(function (n) { byName[n.name] = n; });
    var seen = {}, queue = W.ROUTES[k].parents.slice();
    while (queue.length) { var q = queue.shift(); if (seen[q]) continue; seen[q] = 1; if (byName[q].status === "failed") return q; queue = queue.concat(W.ROUTES[q].parents); }
    return null;
  }
  function maxEstimate(p) {
    return W.ORDER.reduce(function (s, k) { return s + p.policy.attempts * W.estimate(W.INPUT[k], p.policy.output_tokens); }, 0);
  }
  function expectedEstimate() { return W.ORDER.reduce(function (s, k) { return s + W.estimate(W.INPUT[k], W.OUTPUT[k]); }, 0); }
  function usedTokens(d) { return d.attempts.reduce(function (s, a) { return s + (a.status === "running" ? a.reserved : a.charged); }, 0); }
  function reservedTokens(d) { return d.attempts.reduce(function (s, a) { return s + (a.status === "running" ? a.reserved : 0); }, 0); }

  // ---------- shell ----------
  var NAV = [
    ["nav.g.work", [["overview", "#/"], ["plan", "#/plan"], ["grant", "#/grant"], ["run", "#/run"], ["graph", "#/graph"], ["artifacts", "#/artifacts"], ["history", "#/history"], ["usage", "#/usage"]]],
    ["nav.g.system", [["agents", "#/agents"]]],
    ["nav.g.proto", [["states", "#/states"]]]
  ];
  function route() { var h = location.hash.replace(/^#\/?/, ""); var p = h.split("/"); return { name: p[0] || "overview", arg: p[1] || "" }; }
  function shell() {
    var L = state.lang;
    document.documentElement.lang = L; document.documentElement.dir = L === "ar" ? "rtl" : "ltr";
    document.title = t("doc.title");
    document.getElementById("skip").textContent = t("skip");
    var b = document.getElementById("banner"); b.textContent = t("banner"); b.setAttribute("aria-label", t("banner.label"));
    document.getElementById("logo-text").textContent = t("product");
    document.getElementById("mode-chip").textContent = t("synthetic.chip") + " · " + W.POLICY.adapter;
    document.getElementById("nav-toggle-label").textContent = t("nav.toggle");
    var lang = document.getElementById("lang"); lang.setAttribute("aria-label", t("lang.label"));
    lang.innerHTML = '<button type="button" lang="ar" data-lang="ar" aria-pressed="' + (L === "ar") + '">العربية</button><button type="button" lang="en" data-lang="en" aria-pressed="' + (L === "en") + '">English</button>';
    var r = route().name;
    var nav = document.getElementById("sidenav"); nav.setAttribute("aria-label", t("nav.label"));
    nav.innerHTML = NAV.map(function (g) {
      return "<h2>" + t(g[0]) + "</h2><ul>" + g[1].map(function (i) {
        return '<li><a href="' + i[1] + '"' + (r === i[0] ? ' aria-current="page"' : "") + ">" + t("nav." + i[0]) + "</a></li>";
      }).join("") + "</ul>";
    }).join("");
    var c = document.getElementById("controls");
    c.innerHTML = "<summary>" + t("proto.controls") + '</summary><p class="small muted">' + t("proto.note") + '</p><label for="scenario">' + t("proto.scenario") + '</label><select id="scenario">' +
      Object.keys(W.SCENARIOS).map(function (s) { return '<option value="' + s + '"' + (s === state.scenario ? " selected" : "") + ">" + t("sc." + s) + "</option>"; }).join("") +
      '</select><button type="button" class="btn btn-sm" id="proto-step">' + t("proto.step") + '</button><button type="button" class="btn btn-sm btn-ghost" id="proto-reset">' + t("proto.reset") + "</button>";
  }

  // ---------- views ----------
  function viewOverview() {
    var d = data(), p = sim.preview.plan;
    var phase = !sim.grant ? "preview" : !d ? "authorized" : d.run.status === "running" ? "running" : d.run.status;
    var nextKey = { preview: "ov.next.preview", authorized: "ov.next.authorized", running: "ov.next.running", failed: "ov.next.failed", succeeded: "ov.next.succeeded", cancelled: "ov.next.cancelled" }[phase];
    var go = phase === "preview" || phase === "authorized" ? ["#/plan", "ov.go.plan"] : phase === "running" ? ["#/run", "ov.go.run"] : ["#/artifacts", "ov.go.artifacts"];
    var runCard = d ? '<div class="row row-between">' + chip(d.run.status, "rs." + d.run.status) + '<span class="small muted">' + t("run.n", { id: d.run.id }) + "</span></div>" +
      '<div class="progress-line"><div class="meter" aria-hidden="true"><span style="width:' + Math.round(100 * finishedCount(d) / 6) + '%"></span></div><span class="small">' + t("run.progress", { d: finishedCount(d), n: 6 }) + "</span></div>" +
      '<p><a href="#/run">' + t("ov.go.run") + "</a></p>" : '<p class="muted">' + t("ov.no_run") + "</p>";
    var est = d ? d.estimated_microusd : 0;
    return header("nav.overview", "ov.lead") + syntheticNote() +
      '<div class="wp5-grid section">' +
      '<section class="card stack-sm" aria-labelledby="ov-p"><h2 class="card-title" id="ov-p">' + t("ov.proposal") + '</h2><p class="proposal-item"><strong>' + bdi(p.snapshot.title) + "</strong></p>" +
      '<div class="row">' + chip("approved", "plan.version") + '<span class="small num">' + t("plan.version") + " " + p.version + " · " + t("plan.approval") + " " + p.approval + "</span></div>" +
      '<p class="small muted">' + t("ov.approval_note") + "</p></section>" +
      '<section class="card stack-sm" aria-labelledby="ov-n"><h2 class="card-title" id="ov-n">' + t("ov.next") + "</h2><p>" + t(nextKey) + '</p><p><a class="btn btn-primary" href="' + go[0] + '">' + t(go[1]) + "</a></p></section>" +
      '<section class="card stack-sm" aria-labelledby="ov-r"><h2 class="card-title" id="ov-r">' + t("ov.runcard") + "</h2>" + runCard + "</section>" +
      '<section class="card stack-sm" aria-labelledby="ov-u"><h2 class="card-title" id="ov-u">' + t("nav.usage") + "</h2>" +
      '<div class="metric" data-prov="estimate">' + prov("estimate") + '<span class="metric-value num" dir="ltr">' + esc(usd(est)) + '</span><span class="small muted num">' + t("micro", { n: num(est) }) + "</span></div>" +
      '<div class="metric metric-actual">' + prov("actual") + '<span class="metric-value num" dir="ltr">$0</span></div></section>' +
      "</div>";
  }

  function planSteps(p) {
    return '<ol class="steps">' + W.ORDER.map(function (k, i) {
      var n = p.nodes[k];
      var needs = n.parents.length ? t("plan.needs", { list: list(n.parents.map(nodeName)) }) : t("plan.needs.none");
      return '<li><span class="step-n num" aria-hidden="true">' + (i + 1) + "</span><div><h3><span class=\"visually-hidden\">" + t("plan.step.n", { n: i + 1 }) + ": </span>" + nodeName(k) + "</h3>" +
        "<p>" + t("role." + n.role) + " · " + t("cap." + n.operation) + ' · <code class="ref" dir="ltr">' + esc(n.schema) + "</code></p>" +
        "<p>" + needs + " · " + (n.task_id ? t("plan.task", { id: n.task_id }) : t("plan.run_only")) + "</p></div></li>";
    }).join("") + "</ol>";
  }
  function authPanel(p) {
    if (sim.grant) {
      var gs = grantState();
      return '<div class="alert" data-tone="' + (gs === "active" ? "success" : "info") + '" role="status"><p><strong>' + t("grant.done_note", { id: sim.grant.grant_id }) + "</strong></p><p>" + chip(GRANT_TOKEN[gs], "grant.st." + gs) + "</p></div>" +
        '<p><a class="btn btn-block" href="#/grant">' + t("grant.open") + "</a></p>" +
        (sim.run && sim.run.status !== "running" ? '<p class="small">' + t("run.rerun") + "</p>" : "") + '<p class="small muted">' + t("auth.single") + "</p>";
    }
    var err = state.authError;
    return '<form id="auth-form" novalidate class="stack-sm">' +
      "<p><strong>" + t("auth.allows") + '</strong></p><ul class="checklist"><li>' + t("auth.a1", { v: p.version }) + "</li><li>" + t("auth.a2") + "</li><li>" + t("auth.a3", { n: p.policy.attempts, c: num(p.ceiling) }) + "</li></ul>" +
      "<p><strong>" + t("auth.denies") + '</strong></p><ul class="checklist no"><li>' + t("auth.d1") + "</li><li>" + t("auth.d2") + "</li><li>" + t("auth.d3") + "</li></ul>" +
      '<label class="check"><input type="checkbox" id="auth-confirm" aria-describedby="auth-error"' + (err ? ' aria-invalid="true"' : "") + ">" + t("auth.confirm") + "</label>" +
      '<p class="field-error" id="auth-error">' + (err ? t("auth.need_confirm") : "") + "</p>" +
      '<button type="submit" class="btn btn-primary btn-block">' + t("auth.submit") + '</button><p class="small muted">' + t("auth.single") + "</p></form>";
  }
  function ceilingForm(p) {
    if (sim.grant) return "";
    var err = state.ceilErr;
    return '<form id="ceiling-form" class="field section" novalidate><label for="ceiling">' + t("plan.ceiling.edit") + '</label>' +
      '<p class="small muted" id="ceiling-hint">' + t("plan.ceiling.hint") + '</p><div class="row"><input id="ceiling" name="ceiling" class="input num" dir="ltr" inputmode="numeric" autocomplete="off" value="' + esc(state.ceilDraft != null ? state.ceilDraft : String(p.ceiling)) + '" aria-describedby="ceiling-hint ceiling-error"' + (err ? ' aria-invalid="true"' : "") + ">" +
      '<button type="submit" class="btn">' + t("plan.ceiling.apply") + '</button></div><p class="field-error" id="ceiling-error">' + (err ? t("plan.ceiling.err") : "") + "</p></form>";
  }
  function viewGrant() {
    var crumbs = [[t("plan.title"), "#/plan"], [t("nav.grant")]];
    if (!sim.grant) return header("nav.grant", null, crumbs) + stateBlock("pending", "◇", "grant.none.title", "grant.none.body", '<p><a class="btn btn-primary" href="#/plan">' + t("ov.go.plan") + "</a></p>");
    var g = sim.grant, gs = grantState(), p = sim.preview.plan;
    var left = Math.max(0, Math.round((g.expires - sim.now) / 60));
    var runLink = sim.run ? '<a href="#/run">' + t("run.n", { id: sim.run.id }) + "</a> " + chip(sim.run.status, "rs." + sim.run.status) : t("grant.run.none");
    return header("nav.grant", "grant.lead", crumbs) + syntheticNote() +
      '<section class="card section" aria-labelledby="grant-h"><div class="row row-between"><h2 id="grant-h" class="card-title">' + t("grant.id") + ' <span class="num">#' + g.grant_id + "</span></h2>" + chip(GRANT_TOKEN[gs], "grant.st." + gs) + "</div>" +
      (gs === "revoked" ? '<div class="alert" data-tone="warning" role="status"><p>' + t("grant.revoked") + "</p></div>" : "") +
      '<dl class="kv"><dt>' + t("plan.proposal") + "</dt><dd>" + bdi(p.snapshot.title) + "</dd>" +
      "<dt>" + t("grant.approval") + '</dt><dd class="num">' + t("grant.approval.v", { a: p.approval, v: p.version }) + "</dd>" +
      "<dt>" + t("grant.by") + "</dt><dd>" + bdi(t("actor." + g.actor)) + "</dd><dt>" + t("grant.issued") + "</dt><dd>" + time(g.issued) + "</dd>" +
      "<dt>" + t("grant.expires") + "</dt><dd>" + time(g.expires) + (gs === "active" ? '<span class="cell-sub">' + t("grant.left", { n: left }) + "</span>" : "") + "</dd>" +
      "<dt>" + t("plan.ceiling") + '</dt><dd class="num">' + num(g.ceiling) + " " + t("unit.tokens") + "</dd><dt>" + t("grant.limit") + '</dt><dd class="num">' + g.attempt_limit + "</dd>" +
      "<dt>" + t("plan.digest") + "</dt><dd>" + code(g.digest, 16) + "</dd><dt>" + t("grant.run") + "</dt><dd>" + runLink + "</dd></dl>" +
      (gs === "active" ? '<div class="actions-row section"><button type="button" class="btn btn-primary" id="start">' + t("grant.start") + '</button><button type="button" class="btn btn-danger-quiet" id="revoke">' + t("grant.revoke") + "</button></div>" : "") +
      (gs === "used" && sim.run.status === "running" ? '<div class="actions-row section"><button type="button" class="btn btn-danger-quiet" id="revoke">' + t("grant.revoke") + "</button></div>" : "") +
      '<p class="small muted">' + t("auth.single") + "</p></section>";
  }
  function viewPlan() {
    var pv = sim.preview, p = pv.plan;
    var refusal = sim.refusal ? '<div class="alert" data-tone="danger" role="alert" tabindex="-1" id="notice"><p><strong>' + t("st.stale.title") + "</strong> " + t("st.stale.body") + '</p><p><button type="button" class="btn btn-sm" id="reload-plan">' + t("st.stale.action") + "</button></p></div>" : "";
    var exp = expectedEstimate(), max = maxEstimate(p);
    return header("plan.title", "plan.lead", [[t("plan.title")]]) + refusal + syntheticNote() +
      '<div class="review section"><div class="review-content stack-lg">' +
      '<section class="card" aria-labelledby="scope-h"><h2 id="scope-h">' + t("plan.scope") + '</h2><dl class="kv">' +
      "<dt>" + t("plan.proposal") + "</dt><dd>" + bdi(p.snapshot.title) + "</dd>" +
      "<dt>" + t("plan.version") + '</dt><dd class="num">' + p.version + "</dd><dt>" + t("plan.approval") + '</dt><dd class="num">#' + p.approval + "</dd>" +
      "<dt>" + t("plan.digest") + "</dt><dd>" + code(pv.digest, 16) + "</dd>" +
      "<dt>" + t("plan.ttl") + "</dt><dd>" + t("plan.ttl.v", { n: p.ttl / 60 }) + "</dd>" +
      "<dt>" + t("plan.attempts") + '</dt><dd class="num">' + p.policy.attempts + "</dd><dt>" + t("plan.lease") + "</dt><dd>" + t("plan.lease.v", { n: p.policy.lease }) + "</dd>" +
      "<dt>" + t("plan.ceiling") + '</dt><dd class="num">' + num(p.ceiling) + " " + t("unit.tokens") + "</dd>" +
      "<dt>" + t("plan.versions") + '</dt><dd><code class="ref" dir="ltr">' + [p.policy.registry, p.policy.graph, p.policy.adapter, p.policy.catalog].join(" · ") + "</code></dd></dl>" + ceilingForm(p) + "</section>" +
      '<section class="card" aria-labelledby="steps-h"><div class="row row-between"><h2 id="steps-h">' + t("plan.steps") + '</h2><a class="small" href="#/graph">' + t("nav.graph") + "</a></div>" + planSteps(p) + "</section>" +
      '<section class="card" aria-labelledby="cost-h"><h2 id="cost-h">' + t("plan.cost") + '</h2><div class="metric-cards">' +
      '<div class="metric" data-prov="estimate">' + prov("estimate") + '<span class="small">' + t("plan.cost.expected") + '</span><span class="metric-value num" dir="ltr">' + esc(usd(exp)) + "</span></div>" +
      '<div class="metric" data-prov="estimate">' + prov("estimate") + '<span class="small">' + t("plan.cost.max") + '</span><span class="metric-value num" dir="ltr">' + esc(usd(max)) + "</span></div>" +
      '<div class="metric metric-actual">' + prov("actual") + '<span class="small">' + t("plan.cost.actual") + '</span><span class="metric-value num" dir="ltr">$0</span></div></div>' +
      '<p class="small muted">' + t("plan.cost.note") + " " + t("plan.tariff") + ': <code class="ref" dir="ltr">' + p.policy.tariff + "</code></p></section>" +
      '</div><aside class="card decision-panel" aria-labelledby="auth-h"><h2 id="auth-h" class="panel-title">' + t("auth.title") + "</h2>" + authPanel(p) + "</aside></div>";
  }

  function runAlert(d) {
    var r = d.run;
    var rerun = '<p class="small">' + t("run.rerun") + ' <a href="#/plan">' + t("run.rerun.go") + "</a></p>";
    if (r.status === "cancelled") { var why = closeReason(d) || "cancelled"; return '<div class="alert" data-tone="warning" role="status"><div><p><strong>' + t("run.closed." + why) + "</strong> " + t("run.closed.after") + "</p>" + rerun + "</div></div>"; }
    if (r.status === "failed") {
      var f = d.nodes.filter(function (n) { return n.status === "failed"; })[0];
      var detail = f.generation ? t("run.failed.detail", { step: nodeName(f.name), n: f.generation }) : t("run.failed.budget", { step: nodeName(f.name) });
      return '<div class="alert" data-tone="danger" role="status"><div><p><strong>' + t("run.failed") + "</strong> " + detail + "</p>" + rerun + "</div></div>";
    }
    if (r.status === "succeeded") return '<div class="alert" data-tone="success" role="status"><p><strong>' + t("run.succeeded") + "</strong> " + t("run.closed.after") + "</p></div>";
    var rw = d.nodes.filter(function (n) { return n.status === "retry_wait"; })[0];
    if (rw) return '<div class="alert" data-tone="warning" role="status"><p>' + t("run.retrying", { step: nodeName(rw.name), g: rw.generation + 1, n: W.POLICY.attempts }) + "</p></div>";
    return "";
  }
  function viewRun() {
    var d = data();
    if (!d) return header("run.title", null, [[t("run.title")]]) + stateBlock("pending", "▷", "run.none.title", "run.none.body", '<p><a class="btn btn-primary" href="#/plan">' + t("ov.go.plan") + "</a></p>");
    var r = d.run, done = finishedCount(d);
    var tone = r.status === "failed" ? "danger" : r.status === "succeeded" ? "success" : r.status === "cancelled" ? "warning" : "";
    var arts = {}; d.artifacts.forEach(function (a) { arts[a.node] = a; });
    var rows = d.nodes.map(function (n) {
      var a = lastAttempt(d, n.name), route = W.ROUTES[n.name];
      var last = a ? chip(a.status, "as." + a.status) + (a.status === "running" ? '<span class="cell-sub">' + t("run.lease_until") + " " + time(a.deadline) + "</span>" : "") +
        (n.status === "retry_wait" ? '<span class="cell-sub">' + t("run.next_try") + " " + time(n.available) + "</span>" : "") : "—";
      if (n.status === "failed" && !a) last = chip("denied", "ev.deny.budget");
      if (n.status === "skipped") { var fa = failedAncestor(d, n.name); if (fa) last = '<span class="small">' + t("run.blocked_by", { step: nodeName(fa) }) + "</span>"; }
      var name = arts[n.name] ? '<a href="#/artifacts/' + n.name + '">' + nodeName(n.name) + "</a>" : nodeName(n.name);
      return '<tr data-node="' + n.name + '"><th scope="row">' + name + "</th><td>" + t("role." + route.role) + "</td><td>" + chip(n.status, "ns." + n.status) + "</td>" +
        '<td class="num">' + (n.generation ? t("run.attempt.v", { g: n.generation, n: W.POLICY.attempts }) : "—") + "</td><td>" + last + "</td>" +
        '<td class="num">' + (n.task_id ? "#" + n.task_id : t("agents.task.none")) + "</td></tr>";
    }).join("");
    return header("run.title", null, [[t("run.title")]]) +
      '<div class="card stack-sm"><div class="row row-between"><h2 class="card-title">' + t("run.n", { id: r.id }) + "</h2>" + chip(r.status, "rs." + r.status) + "</div>" +
      '<div class="progress-line"><div class="meter"' + (tone ? ' data-tone="' + tone + '"' : "") + ' aria-hidden="true"><span style="width:' + Math.round(100 * done / 6) + '%"></span></div><span class="small" id="run-progress">' + t("run.progress", { d: done, n: 6 }) + "</span></div>" +
      '<dl class="kv"><dt>' + t("run.started") + "</dt><dd>" + time(r.created) + "</dd>" + (r.finished ? "<dt>" + t("run.finished") + "</dt><dd>" + time(r.finished) + "</dd>" : "") +
      (d.next_wake ? "<dt>" + t("run.wake") + "</dt><dd>" + time(d.next_wake) + "</dd>" : "") +
      "<dt>" + t("run.grant") + '</dt><dd class="num">#' + r.grant_id + "</dd></dl>" +
      (r.status === "running" ? '<p class="small muted">' + t("run.live") + '</p><div class="actions-row"><button type="button" class="btn btn-danger-quiet" id="cancel-run">' + t("run.cancel") + "</button></div>" : "") +
      "</div>" + '<div class="section" id="run-alert">' + runAlert(d) + "</div>" + syntheticNote() +
      '<section class="section" aria-labelledby="steps-t"><h2 id="steps-t">' + t("plan.steps") + "</h2>" +
      region(t("plan.steps"), '<table class="table"><thead><tr><th scope="col">' + t("run.col.step") + '</th><th scope="col">' + t("run.col.agent") + '</th><th scope="col">' + t("run.col.status") + '</th><th scope="col">' + t("run.col.attempt") + '</th><th scope="col">' + t("run.col.last") + '</th><th scope="col">' + t("run.col.task") + "</th></tr></thead><tbody>" + rows + "</tbody></table>") + "</section>";
  }

  // Dependency graph: layered DAG; columns run in reading direction (right-to-left in Arabic), rows on narrow screens.
  var LAYOUT = { analyst: [0, 0.5], brief: [1, 0.5], copy: [2, 0], design: [2, 1], voice: [3, 0], video: [3, 1] };
  function graphSvg(statusOf) {
    var narrow = window.matchMedia("(max-width: 599px)").matches, rtl = state.lang === "ar";
    var NW = narrow ? 148 : 176, NH = 64, GX = 232, GY = 104, PAD = 16, GAP = 24;
    var cols = 4, rows = 2;
    var w = narrow ? PAD * 2 + (NW + GAP) * (rows - 1) + NW : PAD * 2 + GX * (cols - 1) + NW;
    var h = narrow ? PAD * 2 + GX * 0.62 * (cols - 1) + NH : PAD * 2 + GY * (rows - 1) + NH;
    function pos(k) {
      var c = LAYOUT[k][0], r = LAYOUT[k][1];
      if (narrow) { var nx = PAD + r * (NW + GAP); return [rtl ? w - nx - NW : nx, PAD + c * GX * 0.62]; }
      var x = PAD + c * GX; if (rtl) x = w - x - NW;
      return [x, PAD + r * GY];
    }
    var edges = "", nodes = "";
    W.ORDER.forEach(function (k) {
      W.ROUTES[k].parents.forEach(function (p) {
        var a = pos(p), b = pos(k), x1, y1, x2, y2, dpath;
        var ps = statusOf(p), st = ps === "succeeded" ? "done" : (ps === "failed" || ps === "skipped") ? "blocked" : "";
        if (narrow) { x1 = a[0] + NW / 2; y1 = a[1] + NH; x2 = b[0] + NW / 2; y2 = b[1]; dpath = "M" + x1 + " " + y1 + " C" + x1 + " " + (y1 + 30) + " " + x2 + " " + (y2 - 30) + " " + x2 + " " + y2; }
        else {
          var fwd = rtl ? -1 : 1;
          x1 = rtl ? a[0] : a[0] + NW; y1 = a[1] + NH / 2; x2 = rtl ? b[0] + NW : b[0]; y2 = b[1] + NH / 2;
          dpath = "M" + x1 + " " + y1 + " C" + (x1 + fwd * 50) + " " + y1 + " " + (x2 - fwd * 50) + " " + y2 + " " + x2 + " " + y2;
        }
        edges += '<path class="graph-edge" data-state="' + st + '" d="' + dpath + '" marker-end="url(#arrow' + (st ? "-" + st : "") + ')"/>';
      });
    });
    W.ORDER.forEach(function (k) {
      var p = pos(k), s = statusOf(k), tone = TONE[s] || "neutral";
      var tx = p[0] + NW / 2;
      nodes += '<g class="graph-node" data-node="' + k + '" data-tone="' + tone + '"><rect x="' + p[0] + '" y="' + p[1] + '" width="' + NW + '" height="' + NH + '" rx="10"/>' +
        '<text class="g-title" x="' + tx + '" y="' + (p[1] + 26) + '" text-anchor="middle">' + esc(nodeName(k)) + "</text>" +
        '<text class="g-status" x="' + tx + '" y="' + (p[1] + 48) + '" text-anchor="middle">' + esc((tone === "warning" && s === "skipped" ? "⤼ " : GLYPH[tone] + " ") + t(s ? "ns." + s : "ns.waiting")) + "</text></g>";
    });
    var summary = W.ORDER.map(function (k) { return nodeName(k) + " (" + t("ns." + (statusOf(k) || "waiting")) + ")"; });
    summary = list(summary);
    function marker(id, color) { return '<marker id="' + id + '" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="' + color + '"/></marker>'; }
    return '<svg viewBox="0 0 ' + Math.round(w) + " " + Math.round(h) + '" role="img" aria-labelledby="graph-title" data-orientation="' + (narrow ? "vertical" : "horizontal") + '"><title id="graph-title">' + esc(t("graph.img", { summary: summary })) + "</title><defs>" +
      marker("arrow", "#9aa0b1") + marker("arrow-done", "#146c43") + marker("arrow-blocked", "#b42318") + "</defs>" + edges + nodes + "</svg>";
  }
  function viewGraph() {
    var d = data(), st = {};
    if (d) d.nodes.forEach(function (n) { st[n.name] = n.status; });
    var feeds = {}; W.ORDER.forEach(function (k) { W.ROUTES[k].parents.forEach(function (p) { (feeds[p] = feeds[p] || []).push(k); }); });
    var rows = W.ORDER.map(function (k) {
      var s = st[k] || "waiting";
      return '<tr><th scope="row">' + nodeName(k) + "</th><td>" + (list(W.ROUTES[k].parents.map(nodeName)) || t("graph.none")) + "</td><td>" + (list((feeds[k] || []).map(nodeName)) || t("graph.none")) + "</td><td>" + chip(s, "ns." + s) + "</td></tr>";
    }).join("");
    var legend = ["waiting", "ready", "running", "retry_wait", "succeeded", "failed", "skipped", "cancelled"].map(function (s) { return "<li>" + chip(s, "ns." + s) + "</li>"; }).join("");
    return header("graph.title", "graph.lead", [[t("graph.title")]]) +
      '<div class="graph-wrap">' + graphSvg(function (k) { return st[k] || "waiting"; }) + '</div><h2 class="visually-hidden">' + t("graph.legend") + '</h2><ul class="legend" aria-label="' + t("graph.legend") + '">' + legend + "</ul>" +
      '<section class="section" aria-labelledby="dep-t"><h2 id="dep-t">' + t("graph.table") + "</h2>" +
      region(t("graph.table"), '<table class="table"><thead><tr><th scope="col">' + t("run.col.step") + '</th><th scope="col">' + t("graph.col.needs") + '</th><th scope="col">' + t("graph.col.feeds") + '</th><th scope="col">' + t("run.col.status") + "</th></tr></thead><tbody>" + rows + "</tbody></table>") + "</section>";
  }

  function viewArtifacts(arg) {
    var d = data();
    if (arg) return viewArtifact(d, arg);
    var crumbs = [[t("art.title")]];
    if (!d || !d.artifacts.length) return header("art.title", "art.lead", crumbs) + stateBlock("pending", "◇", "art.empty.title", "art.empty.body");
    var rows = d.artifacts.map(function (a) {
      var c = JSON.parse(a.content), n = d.nodes.filter(function (x) { return x.name === a.node; })[0];
      return '<tr><th scope="row"><a href="#/artifacts/' + a.node + '">' + nodeName(a.node) + "</a></th><td><code class=\"ref\" dir=\"ltr\">" + esc(c.format) + '</code></td><td class="num">' + a.generation + '</td><td class="num">' + (n.task_id ? "#" + n.task_id : t("agents.task.none")) + "</td><td>" + code(a.digest, 12) + "</td></tr>";
    }).join("");
    return header("art.title", "art.lead", crumbs) + syntheticNote() +
      '<div class="section">' + region(t("art.title"), '<table class="table"><thead><tr><th scope="col">' + t("art.col.step") + '</th><th scope="col">' + t("art.col.format") + '</th><th scope="col">' + t("art.col.attempt") + '</th><th scope="col">' + t("art.col.task") + '</th><th scope="col">' + t("art.digest") + "</th></tr></thead><tbody>" + rows + "</tbody></table>") + "</div>";
  }
  function viewArtifact(d, node) {
    var crumbs = [[t("art.title"), "#/artifacts"], [W.ROUTES[node] ? nodeName(node) : esc(node)]];
    var a = d && d.artifacts.filter(function (x) { return x.node === node; })[0];
    if (!a) return header("art.detail", null, crumbs) + stateBlock("pending", "◇", "art.empty.title", "art.missing", '<p><a href="#/artifacts">' + t("art.back") + "</a></p>");
    var c = JSON.parse(a.content), n = d.nodes.filter(function (x) { return x.name === node; })[0], r = W.ROUTES[node];
    var pretty = JSON.stringify(c, null, 2);
    return header("art.detail", null, crumbs) +
      '<p class="alert" data-tone="warning">' + t("art.not_published") + "</p>" +
      '<div class="review section"><div class="review-content stack-lg"><section class="card" aria-labelledby="ac-h"><div class="row row-between"><h2 id="ac-h">' + nodeName(node) + "</h2>" + '<span class="chip synthetic-chip">' + t("art.synthetic") + "</span></div>" +
      '<p class="small muted">' + t("art.text") + '</p><p class="artifact-text" dir="auto">' + esc(c.text) + "</p></section>" +
      '<section class="card" aria-labelledby="raw-h"><h2 id="raw-h">' + t("art.raw") + '</h2><pre class="raw" dir="ltr" tabindex="0" aria-labelledby="raw-h">' + esc(pretty) + "</pre></section></div>" +
      '<aside class="card decision-panel" aria-labelledby="meta-h"><h2 id="meta-h" class="panel-title">' + t("art.content") + '</h2><dl class="kv">' +
      "<dt>" + t("run.col.agent") + "</dt><dd>" + t("role." + r.role) + "</dd><dt>" + t("agents.col.cap") + "</dt><dd>" + t("cap." + r.operation) + "</dd>" +
      "<dt>" + t("art.col.format") + '</dt><dd><code class="ref" dir="ltr">' + esc(c.format) + "</code></dd>" +
      "<dt>" + t("art.synthetic") + "</dt><dd>" + (c.synthetic === true ? t("art.yes") : "—") + "</dd>" +
      "<dt>" + t("art.col.attempt") + '</dt><dd class="num">' + t("run.attempt.v", { g: a.generation, n: W.POLICY.attempts }) + "</dd>" +
      "<dt>" + t("art.col.task") + '</dt><dd class="num">' + (n.task_id ? "#" + n.task_id : t("agents.task.none")) + "</dd>" +
      "<dt>" + t("art.inputs") + "</dt><dd>" + (list(r.parents.map(function (p) { return '<a href="#/artifacts/' + p + '">' + nodeName(p) + "</a>"; })) || t("graph.none")) + "</dd>" +
      "<dt>" + t("art.digest") + "</dt><dd>" + code(a.digest) + "</dd></dl>" +
      '<p><button type="button" class="btn btn-sm" id="copy-digest" data-digest="' + esc(a.digest) + '">' + t("art.copy") + '</button></p><p><a href="#/artifacts">' + t("art.back") + "</a></p></aside></div>";
  }

  // Audit pages mirror Director.inspect(run, cursor, limit): ordinals ascend from 1, a page is seq > cursor,
  // next_cursor is the last ordinal shown, and "previous" is max(0, cursor - limit) because ordinals are contiguous.
  var HIST_LIMIT = 12;
  function viewHistory() {
    var d = data(), all = d ? d.events : sim.events;
    var crumbs = [[t("hist.title")]];
    if (!all.length) return header("hist.title", "hist.lead", crumbs) + stateBlock("pending", "≡", "hist.empty", "run.none.body");
    var cursor = state.histCursor, page = all.filter(function (e) { return e.seq > cursor; }).slice(0, HIST_LIMIT);
    var next = page.length ? page[page.length - 1].seq : cursor, more = all.some(function (e) { return e.seq > next; });
    var rows = page.map(function (e) {
      return '<tr><td class="num" data-label="' + t("hist.col.seq") + '">' + e.seq + '</td><td data-label="' + t("hist.col.at") + '">' + time(e.at) + '</td><td data-label="' + t("hist.col.actor") + '">' + bdi(t("actor." + e.actor)) + '</td><td class="audit-what" data-label="' + t("hist.col.what") + '">' + eventLabel(e) + '</td><td data-label="' + t("hist.col.step") + '">' +
        (e.node ? nodeName(e.node) + (e.generation ? '<span class="cell-sub">' + t("run.attempt.v", { g: e.generation, n: W.POLICY.attempts }) + "</span>" : "") : "—") + "</td></tr>";
    }).join("");
    var range = page.length ? t("hist.range", { a: page[0].seq, b: next }) : t("hist.caught_up");
    var pager = '<nav class="pager section" aria-label="' + t("hist.pages") + '">' +
      (cursor > 0 ? '<a class="btn btn-sm btn-ghost" id="hist-start" href="#/history" data-cursor="0">' + t("hist.start") + "</a>" +
        '<a class="btn btn-sm" id="hist-prev" href="#/history" data-cursor="' + Math.max(0, cursor - HIST_LIMIT) + '">' + t("hist.prev") + "</a>" : "") +
      (more ? '<a class="btn btn-sm" id="hist-next" href="#/history" data-cursor="' + next + '">' + t("hist.next") + "</a>" : '<span class="small muted" id="hist-end">' + t("hist.caught_up") + "</span>") + "</nav>";
    return header("hist.title", "hist.lead", crumbs) + '<p class="small muted num section" id="hist-range" tabindex="-1">' + range + "</p>" +
      region(t("hist.title"), '<table class="table audit-table"><thead><tr><th scope="col">' + t("hist.col.seq") + '</th><th scope="col">' + t("hist.col.at") + '</th><th scope="col">' + t("hist.col.actor") + '</th><th scope="col">' + t("hist.col.what") + '</th><th scope="col">' + t("hist.col.step") + "</th></tr></thead><tbody>" + rows + "</tbody></table>") + pager;
  }

  function viewUsage() {
    var d = data(), p = sim.preview.plan, crumbs = [[t("use.title")]];
    if (!d || !d.attempts.length) return header("use.title", "use.lead", crumbs) + stateBlock("pending", "≈", "use.none", "run.none.body");
    var used = usedTokens(d), reserved = reservedTokens(d), settled = used - reserved, ceiling = sim.grant.ceiling;
    var unknownN = d.attempts.filter(function (a) { return a.status !== "running" && a.input_tokens == null; }).length, unknown = unknownN > 0;
    var rows = d.attempts.map(function (a) {
      var unk = a.status !== "running" && a.input_tokens == null;
      var u = '<span class="muted">' + t("use.unknown") + "</span>";
      return "<tr><th scope=\"row\">" + nodeName(a.node) + '</th><td class="num">' + a.generation + "</td><td>" + chip(a.status, "as." + a.status) + "</td>" +
        '<td class="n num">' + (a.input_tokens != null ? num(a.input_tokens) : a.status === "running" ? "—" : u) + '</td><td class="n num">' + (a.output_tokens != null ? num(a.output_tokens) : a.status === "running" ? "—" : u) + "</td>" +
        '<td class="n num">' + (a.status === "running" ? '<span class="cell-sub">' + t("use.reserved") + "</span>" + num(a.reserved) : num(a.charged)) + "</td>" +
        '<td class="n num" dir="ltr">' + (a.estimated_microusd != null ? esc(t("micro", { n: a.estimated_microusd })) : unk ? u : "—") + "</td></tr>";
    }).join("");
    return header("use.title", "use.lead", crumbs) + syntheticNote() +
      '<div class="metric-cards section">' +
      '<div class="card metric" data-prov="estimate">' + prov("estimate") + '<span class="small">' + t(unknown ? "use.partial" : "use.estimate") + '</span><span class="metric-value num" dir="ltr">' + esc(usd(d.estimated_microusd)) + '</span><span class="small muted num">' + t("micro", { n: num(d.estimated_microusd) }) + "</span>" + (unknown ? '<span class="small" id="partial-note">' + t("use.partial.note") + "</span>" : "") + "</div>" +
      '<div class="card metric metric-actual">' + prov("actual") + '<span class="small">' + t("use.actual") + '</span><span class="metric-value num" dir="ltr">$0</span></div>' +
      '<div class="card metric"><span class="small">' + t("use.ceiling") + '</span><span class="metric-value num">' + Math.max(1, Math.round(1000 * used / ceiling)) / 10 + '%</span><div class="meter" aria-hidden="true"><span style="width:' + Math.max(1, Math.round(100 * used / ceiling)) + '%"></span></div><span class="small muted num">' + t("use.ceiling.v", { u: num(used), c: num(ceiling) }) + "</span>" +
        '<dl class="kv small"><dt>' + t("use.settled") + '</dt><dd class="num">' + num(settled) + "</dd><dt>" + t("use.active") + '</dt><dd class="num">' + num(reserved) + "</dd>" +
        "<dt>" + t("use.unknown_n") + '</dt><dd class="num">' + unknownN + "</dd></dl></div></div>" +
      '<section class="section" aria-labelledby="att-h"><h2 id="att-h">' + t("run.col.attempt") + "</h2>" +
      region(t("use.title"), '<table class="table"><thead><tr><th scope="col">' + t("use.col.step") + '</th><th scope="col">' + t("use.col.attempt") + '</th><th scope="col">' + t("use.col.result") + '</th><th scope="col" class="n">' + t("use.col.in") + '</th><th scope="col" class="n">' + t("use.col.out") + '</th><th scope="col" class="n">' + t("use.col.charged") + '</th><th scope="col" class="n">' + t("use.col.estimate") + "</th></tr></thead><tbody>" + rows +
        '</tbody><tfoot><tr><th scope="row" colspan="5">' + t("use.total") + '</th><td class="n num">' + num(used) + '</td><td class="n num" dir="ltr">' + esc(t("micro", { n: d.estimated_microusd })) + "</td></tr></tfoot></table>") +
      (unknown ? '<p class="alert section" data-tone="warning">' + t("use.unknown.note") + "</p>" : "") + "</section>" +
      '<details class="card section"><summary><strong>' + t("use.formula") + "</strong></summary><p class=\"small\">" + esc(t("use.formula.body", { i: num(W.TARIFF.input_microusd_per_mtok), o: num(W.TARIFF.output_microusd_per_mtok), t: p.policy.tariff })) + "</p></details>";
  }

  function viewAgents() {
    var p = W.POLICY;
    var rows = W.ROLES.map(function (r) {
      var route = r.node ? W.ROUTES[r.node] : null;
      var task = r.node ? (W.KIND[r.node] ? t("agents.task.kind", { k: t("kind." + W.KIND[r.node]) }) : t("agents.task.none")) : "—";
      return '<tr data-role="' + r.role + '"><th scope="row">' + t("role." + r.role) + "</th><td>" + t("cap." + r.capability) + (r.capability !== "plan" && r.capability !== "reserved" ? '<span class="cell-sub"><code class="ref" dir="ltr">' + esc(r.capability) + "</code></span>" : "") + "</td>" +
        "<td>" + (route ? '<code class="ref" dir="ltr">' + esc(route.operation + ".v1") + "</code>" : "—") + "</td>" +
        "<td>" + (route ? (list(route.parents.map(nodeName)) || t("graph.none")) : "—") + "</td><td>" + task + "</td><td>" + chip(r.state, "agents.state." + r.state) + "</td></tr>";
    }).join("");
    return header("agents.title", "agents.lead", [[t("agents.title")]]) +
      '<section class="card section" aria-labelledby="ver-h"><h2 id="ver-h">' + t("agents.versions") + '</h2><ul class="inline-list">' +
      ["registry", "graph", "adapter", "catalog", "tariff"].map(function (k) { return '<li><code class="ref" dir="ltr">' + k + ": " + esc(p[k]) + "</code></li>"; }).join("") + "</ul></section>" +
      '<div class="section">' + region(t("agents.title"), '<table class="table"><thead><tr><th scope="col">' + t("agents.col.role") + '</th><th scope="col">' + t("agents.col.cap") + '</th><th scope="col">' + t("agents.col.output") + '</th><th scope="col">' + t("agents.col.needs") + '</th><th scope="col">' + t("agents.col.task") + '</th><th scope="col">' + t("agents.col.state") + "</th></tr></thead><tbody>" + rows + "</tbody></table>") + "</div>" +
      '<p class="alert section" data-tone="info">' + t("agents.reserved.note") + "</p>";
  }

  function viewStates() {
    function cell(titleKey, inner) { return '<section class="card" aria-label="' + esc(titleKey) + '">' + inner + "</section>"; }
    return header("states.title", "states.lead", [[t("states.title")]]) + '<div class="wp5-grid section">' +
      cell(t("st.loading"), '<div aria-busy="true"><p class="visually-hidden" role="status">' + t("st.loading") + '</p><div class="skeleton" style="height:20px;width:60%"></div><div class="skeleton" style="height:14px;margin-top:12px"></div><div class="skeleton" style="height:14px;margin-top:8px;width:80%"></div></div>') +
      cell(t("st.empty.title"), stateBlock("pending", "○", "st.empty.title", "st.empty.body")) +
      cell(t("st.denied.title"), stateBlock("denied", "⦸", "st.denied.title", "st.denied.body")) +
      cell(t("st.notfound.title"), stateBlock("error", "?", "st.notfound.title", "st.notfound.body")) +
      cell(t("st.error.title"), stateBlock("error", "!", "st.error.title", "st.error.body", '<p><button type="button" class="btn btn-sm">' + t("st.retry") + "</button></p>")) +
      cell(t("st.lost.title"), stateBlock("error", "?", "st.lost.title", "st.lost.body", '<p><a class="btn btn-sm" href="#/grant">' + t("st.lost.check") + "</a></p>")) +
      cell(t("st.stale.title"), stateBlock("error", "↻", "st.stale.title", "st.stale.body")) +
      cell(t("st.graph_invalid.title"), stateBlock("denied", "✕", "st.graph_invalid.title", "st.graph_invalid.body")) +
      cell(t("st.conflict.title"), stateBlock("denied", "≠", "st.conflict.title", "st.conflict.body")) +
      "</div>";
  }

  var VIEWS = { overview: viewOverview, plan: viewPlan, grant: viewGrant, run: viewRun, graph: viewGraph, artifacts: viewArtifacts, history: viewHistory, usage: viewUsage, agents: viewAgents, states: viewStates };

  // ---------- render + events ----------
  var lastRoute = null;
  function render(opts) {
    shell();
    var r = route(), view = VIEWS[r.name] || viewOverview;
    var main = document.getElementById("main");
    main.innerHTML = '<div class="page">' + view(r.arg) + "</div>";
    var key = r.name + "/" + r.arg;
    if (opts && opts.focus) { var f = document.getElementById(opts.focus); if (f) f.focus(); }
    else if (key !== lastRoute && lastRoute !== null) { var h = document.getElementById("page-title"); if (h) h.focus(); }
    lastRoute = key;
    var n = document.getElementById("notice"); if (n && opts && opts.notice) n.focus();
  }
  function toast(msg) {
    var r = document.getElementById("toasts"), el = document.createElement("div");
    el.className = "toast"; el.textContent = msg; r.appendChild(el);
    setTimeout(function () { el.remove(); }, 4000);
  }
  function announceRunChange() {
    var s = sim.run ? sim.run.status : null;
    if (s && s !== lastRunStatus) toast(t("run.n", { id: sim.run.id }) + ": " + t("rs." + s));
    lastRunStatus = s;
  }
  function confirmDialog(title, body, keepLabel, okLabel, onOk) {
    var dlg = document.getElementById("confirm");
    dlg.innerHTML = '<form method="dialog"><h2 id="confirm-title">' + esc(title) + "</h2><p>" + esc(body) + '</p><div class="dialog-actions"><button class="btn" value="keep" autofocus>' + esc(keepLabel) + '</button><button class="btn btn-danger-quiet" value="ok">' + esc(okLabel) + "</button></div></form>";
    dlg.onclose = function () { if (dlg.returnValue === "ok") onOk(); };
    dlg.showModal();
  }
  function setScenario(s) {
    state.scenario = s; store("hm-wp5-scenario", s); sim = W.SCENARIOS[s](); lastRunStatus = sim.run ? sim.run.status : null;
    state.authError = false; state.ceilErr = false; state.ceilDraft = null; state.histCursor = 0; render();
  }

  document.addEventListener("click", function (e) {
    var b = e.target.closest("button, a"); if (!b) return;
    if (b.dataset.lang) { state.lang = b.dataset.lang; store("hm-wp5-lang", state.lang); render(); return; }
    if (b.id === "nav-toggle") {
      var nav = document.getElementById("sidenav"), open = nav.dataset.open !== "true";
      nav.dataset.open = String(open); b.setAttribute("aria-expanded", String(open)); if (open) { var a = nav.querySelector("a"); if (a) a.focus(); } return;
    }
    if (b.closest("#sidenav") && b.tagName === "A") { var nv = document.getElementById("sidenav"); nv.dataset.open = "false"; document.getElementById("nav-toggle").setAttribute("aria-expanded", "false"); }
    if (b.id === "start") { sim.tick(5).start(); toast(t("toast.started", { id: sim.run.id })); lastRunStatus = "running"; location.hash = "#/run"; return; }
    if (b.id === "revoke") {
      confirmDialog(t("grant.revoke") + "?", sim.run && sim.run.status === "running" ? t("grant.revoke.running", { id: sim.run.id }) : t("auth.single"), t("run.cancel.keep"), t("grant.revoke"), function () { sim.tick(1).revoke(); toast(t("toast.revoked", { id: sim.grant.grant_id })); render(); });
      return;
    }
    if (b.id === "cancel-run") {
      confirmDialog(t("run.cancel.title", { id: sim.run.id }), t("run.cancel.body"), t("run.cancel.keep"), t("run.cancel.confirm"), function () {
        sim.tick(1).cancel(); toast(t("toast.cancelled", { id: sim.run.id })); lastRunStatus = sim.run.status; render({ focus: "page-title" });
      });
      return;
    }
    if (b.id === "proto-step") {
      var a2 = sim.tick(2).step("success"); toast(a2 ? t("toast.step") : t("toast.nostep")); announceRunChange(); render(); return;
    }
    if (b.id === "proto-reset") { setScenario(state.scenario); return; }
    if (b.id === "reload-plan") { sim.refusal = null; render({ focus: "page-title" }); return; }
    if (b.dataset.cursor != null && b.closest(".pager")) { e.preventDefault(); state.histCursor = parseInt(b.dataset.cursor, 10); render({ focus: "hist-range" }); return; }
    if (b.id === "copy-digest") {
      var dg = b.dataset.digest;
      (navigator.clipboard ? navigator.clipboard.writeText(dg) : Promise.reject()).then(function () { toast(t("art.copied")); }, function () { toast(dg); });
    }
  });
  document.addEventListener("submit", function (e) {
    if (e.target.id === "ceiling-form") {
      e.preventDefault();
      var raw = document.getElementById("ceiling").value.trim().replace(/[,\u066c\s]/g, "").replace(/[\u0660-\u0669]/g, function (c) { return String(c.charCodeAt(0) - 0x660); });
      var c = /^[0-9]+$/.test(raw) ? parseInt(raw, 10) : NaN;
      if (!(c >= 1 && c <= 1000000)) { state.ceilErr = true; state.ceilDraft = document.getElementById("ceiling").value; render({ focus: "ceiling" }); return; }
      state.ceilErr = false; state.ceilDraft = null; sim.preview = W.preview(c); sim.refusal = null; toast(t("toast.plan")); render({ focus: "ceiling" }); return;
    }
    if (e.target.id !== "auth-form") return;
    e.preventDefault();
    if (!document.getElementById("auth-confirm").checked) { state.authError = true; render({ focus: "auth-confirm" }); return; }
    state.authError = false;
    sim.tick(5).authorize(); toast(t("toast.authorized", { id: sim.grant.grant_id })); location.hash = "#/grant";
  });
  document.addEventListener("change", function (e) {
    if (e.target.id === "scenario") setScenario(e.target.value);
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { var nav = document.getElementById("sidenav"); if (nav.dataset.open === "true") { nav.dataset.open = "false"; var tg = document.getElementById("nav-toggle"); tg.setAttribute("aria-expanded", "false"); tg.focus(); } }
  });
  window.addEventListener("hashchange", function () { render(); });
  var mq = window.matchMedia("(max-width: 599px)");
  (mq.addEventListener ? mq.addEventListener.bind(mq, "change") : mq.addListener.bind(mq))(function () { if (route().name === "graph") render(); });
  render({ notice: true });
  window.HM_WP5_APP = { setScenario: setScenario, sim: function () { return sim; }, state: state };
})();
