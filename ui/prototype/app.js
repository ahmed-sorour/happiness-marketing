/* Happiness Marketing — J1 prototype. Vanilla JS, no build, synthetic data only.
   State machine mirrors docs/contract.ar.md "next phase":
   draft → in_review → (changes_requested ⇄ new version in_review) → approved (+ one ProductionTask per kind). */
(function () {
  "use strict";
  var STORE_KEY = "hm-proto-v1";
  var I = window.HM_I18N;
  var F = window.HM_FIXTURES;

  // ---------- state ----------
  function freshState() {
    return { lang: "ar", role: "approver", failNext: false, data: JSON.parse(JSON.stringify(F)), nextId: 10000 };
  }
  var S;
  try { S = JSON.parse(localStorage.getItem(STORE_KEY)) || freshState(); } catch (e) { S = freshState(); }
  function save() { try { localStorage.setItem(STORE_KEY, JSON.stringify(S)); } catch (e) { /* private mode */ } }
  function id() { return ++S.nextId; }

  // ---------- helpers ----------
  function t(key, vars) {
    var s = (I[S.lang] && I[S.lang][key]) || I.en[key] || key;
    if (vars) Object.keys(vars).forEach(function (k) { s = s.split("{" + k + "}").join(vars[k]); });
    return s;
  }
  function L(v) { return v == null ? "" : typeof v === "string" ? v : (v[S.lang] || v.en || v.ar || ""); }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function locale() { return S.lang === "ar" ? "ar-EG-u-nu-latn" : "en-GB"; }
  function fmtDate(iso) { return new Intl.DateTimeFormat(locale(), { day: "numeric", month: "short", year: "numeric" }).format(new Date(iso)); }
  function fmtMoney(v, cur) { return new Intl.NumberFormat(locale()).format(v) + " " + cur; }
  function brand(bid) { return S.data.brands.filter(function (b) { return b.id === bid; })[0]; }
  function proposalsOf(bid) { return S.data.proposals.filter(function (p) { return p.brand_id === bid; }).sort(function (a, b) { return b.id - a.id; }); }
  function proposal(pid) { return S.data.proposals.filter(function (p) { return p.id === pid; })[0]; }
  function latest(p) { return p.versions[p.versions.length - 1]; }
  function openRevision(p) { return p.revisions.filter(function (r) { return r.status === "open"; })[0]; }
  function tasksOf(bid) {
    var ids = proposalsOf(bid).map(function (p) { return p.id; });
    return S.data.tasks.filter(function (x) { return ids.indexOf(x.proposal_id) >= 0; });
  }
  function user() { return S.data.users[S.role]; }
  function chip(status, ns) { return '<span class="chip" data-status="' + esc(status) + '">' + esc(t((ns || "status") + "." + status)) + "</span>"; }
  function prov(kind, meta) {
    return '<span class="prov" data-prov="' + kind + '">' + esc(t("prov." + kind)) + "</span>" +
      (meta ? ' <span class="muted small">' + esc(meta) + "</span>" : "");
  }
  function state(kind, icon, title, body, action) {
    return '<div class="state" data-state="' + kind + '"' + (kind === "error" || kind === "failed" ? ' role="alert"' : "") + '>' +
      '<div class="state-icon" aria-hidden="true">' + icon + "</div><h3>" + esc(title) + "</h3><p>" + esc(body) + "</p>" + (action || "") + "</div>";
  }
  function toast(msg) {
    var r = document.getElementById("toasts");
    var el = document.createElement("div");
    el.className = "toast"; el.textContent = msg; r.appendChild(el);
    setTimeout(function () { el.remove(); }, 4500);
  }
  function brandName(b) { return L(b.name); }
  function pendingCount(bid) {
    return proposalsOf(bid).filter(function (p) { return p.status === "in_review"; }).length;
  }
  // Simulated async action: in-flight state, optional injected failure (execution-failed state).
  function act(btn, fn) {
    btn.setAttribute("aria-busy", "true"); btn.disabled = true;
    var prev = document.getElementById("action-error"); if (prev) prev.innerHTML = "";
    setTimeout(function () {
      btn.removeAttribute("aria-busy"); btn.disabled = false;
      if (S.failNext) {
        S.failNext = false; save();
        var slot = document.getElementById("action-error");
        if (slot) {
          slot.innerHTML = '<div class="alert" data-tone="danger" role="alert"><p><strong>' + esc(t("failed.title")) + "</strong>" + esc(t("failed.body")) + "</p></div>";
          slot.focus();
        }
        renderControls();
        return;
      }
      if (fn() === false) { save(); return; }
      save(); route();
    }, 700);
  }

  // ---------- shell ----------
  var NAV = [
    { group: "nav.g.overview", items: [{ key: "director", path: "" }] },
    { group: "nav.g.understand", items: [{ key: "intel", path: "/intel" }] },
    { group: "nav.g.plan", items: [{ key: "strategy", planned: true }, { key: "proposals", path: "/proposals" }] },
    { group: "nav.g.produce", items: [{ key: "tasks", path: "/tasks" }, { key: "creative", path: "/creative" }, { key: "calendar", planned: true }] },
    { group: "nav.g.run", items: [{ key: "media", planned: true }] },
    { group: "nav.g.measure", items: [{ key: "performance", planned: true }] },
    { group: "nav.g.operate", items: [{ key: "agents", planned: true }, { key: "settings", planned: true }] }
  ];

  function renderShell(bid, activeKey) {
    document.documentElement.lang = S.lang;
    document.documentElement.dir = S.lang === "ar" ? "rtl" : "ltr";
    var bn = document.getElementById("banner"); bn.textContent = t("banner"); bn.setAttribute("aria-label", t("banner.label"));
    document.querySelector(".skip-link").textContent = t("skip");
    document.getElementById("logo-text").textContent = t("product");
    document.querySelector(".logo").setAttribute("aria-label", t("product"));
    document.getElementById("nav-toggle").setAttribute("aria-label", t("nav.toggle"));
    document.getElementById("nav-toggle-label").textContent = t("nav.menu");

    // Language toggle
    var lg = document.getElementById("lang");
    lg.setAttribute("aria-label", t("lang.label"));
    lg.innerHTML = ["ar", "en"].map(function (l) {
      return '<button type="button" data-lang="' + l + '" aria-pressed="' + (S.lang === l) + '" lang="' + l + '">' + (l === "ar" ? '<span class="hide-sm">العربية</span><span class="show-sm">عربي</span>' : '<span class="hide-sm">English</span><span class="show-sm">EN</span>') + "</button>";
    }).join("");

    // Brand switcher
    var sw = document.getElementById("switcher");
    var b = bid && brand(bid);
    sw.innerHTML = '<button type="button" class="btn btn-sm" aria-haspopup="true" aria-expanded="false" id="switch-btn">' +
      '<span class="muted hide-sm">' + esc(t("brand.label")) + "</span> <strong><bdi>" + esc(b ? brandName(b) : t("brand.choose")) + "</bdi></strong>" +
      (b ? ' <span class="chip chip-plain hide-sm">' + esc(t("model." + b.model)) + "</span>" : "") + " ▾</button>" +
      '<ul class="brand-menu" id="brand-menu" hidden>' + S.data.brands.map(function (x) {
        var n = pendingCount(x.id);
        return '<li><a href="#/b/' + x.id + '"' + (x.id === bid ? ' aria-current="true"' : "") + "><span><bdi>" + esc(brandName(x)) + "</bdi><br><span class=\"muted small\">" + esc(t("model." + x.model)) + "</span></span>" +
          (n ? '<span class="chip" data-status="in_review">' + esc(t("pending.n", { n: n })) + "</span>" : "") + "</a></li>";
      }).join("") + '<li><a href="#/">' + esc(t("brand.all")) + "</a></li></ul>";

    // Side nav
    var nav = document.getElementById("sidenav");
    var shell = document.getElementById("shell");
    if (!b) { nav.hidden = true; shell.classList.add("shell-single"); document.getElementById("nav-toggle").hidden = true; }
    else {
      nav.hidden = false; shell.classList.remove("shell-single"); document.getElementById("nav-toggle").hidden = false;
      nav.setAttribute("aria-label", t("nav.label"));
      nav.innerHTML = '<button type="button" class="btn btn-sm nav-close" id="nav-close">✕ ' + esc(t("nav.close")) + "</button>" + NAV.map(function (g) {
        return "<h2>" + esc(t(g.group)) + "</h2><ul>" + g.items.map(function (it) {
          if (it.planned) return '<li><span class="planned">' + esc(t("mod." + it.key)) + " <small>" + esc(t("planned")) + "</small></span></li>";
          return '<li><a href="#/b/' + bid + it.path + '"' + (activeKey === it.key ? ' aria-current="page"' : "") + ">" + esc(t("mod." + it.key)) + "</a></li>";
        }).join("") + "</ul>";
      }).join("") + '<h2>' + esc(t("nav.g.proto")) + '</h2><ul><li><a href="#/states"' + (activeKey === "states" ? ' aria-current="page"' : "") + ">" + esc(t("mod.states")) + "</a></li></ul>";
    }
    renderControls();
  }

  function renderControls() {
    var c = document.getElementById("controls");
    c.innerHTML = '<details><summary>' + esc(t("ctl.title")) + "</summary><div class=\"stack\" style=\"margin-top:8px\">" +
      '<div class="field"><label for="role">' + esc(t("ctl.role")) + '</label><select id="role">' +
      ["approver", "viewer"].map(function (r) { return '<option value="' + r + '"' + (S.role === r ? " selected" : "") + ">" + esc(L(S.data.users[r].name)) + "</option>"; }).join("") +
      "</select></div>" +
      '<label class="row small"><input type="checkbox" id="failnext"' + (S.failNext ? " checked" : "") + "> " + esc(t("ctl.fail")) + "</label>" +
      '<button type="button" class="btn btn-sm" id="reset">' + esc(t("ctl.reset")) + "</button></div></details>";
  }

  // ---------- views ----------
  function viewBrands() {
    var cards = S.data.brands.map(function (b) {
      var n = pendingCount(b.id);
      var open = proposalsOf(b.id).filter(function (p) { return p.status === "changes_requested"; }).length;
      return '<article class="card card-link brand-card stack"><div class="row"><span class="brand-initial" aria-hidden="true">' + esc(brandName(b).slice(0, 1)) + "</span><div>" +
        '<h2 style="margin:0;font-size:var(--text-lg)"><a class="stretched" href="#/b/' + b.id + '"><bdi>' + esc(brandName(b)) + "</bdi></a></h2>" +
        '<span class="muted small">' + esc(t("model." + b.model)) + "</span></div></div>" +
        '<div class="row">' + (n ? chip("in_review") + ' <span class="small num">' + esc(t("pending.n", { n: n })) + "</span>" : '<span class="muted small">' + esc(t("pending.none")) + "</span>") +
        (open ? " " + chip("changes_requested") : "") + "</div></article>";
    }).join("");
    return '<div class="page"><div class="page-header"><p class="muted small">' + esc(L(S.data.orgName)) + "</p><h1>" + esc(t("brands.title")) + "</h1><p class=\"muted\">" + esc(t("brands.lead")) + "</p></div>" +
      '<div class="grid">' + cards + "</div>" +
      '<section class="card" style="margin-top:24px"><h2>' + esc(t("onboard.title")) + '</h2><p class="muted">' + esc(t("onboard.body")) + '</p><span class="chip chip-plain">' + esc(t("planned")) + "</span></section></div>";
  }

  function crumbs(b, items) {
    return '<nav class="breadcrumb" aria-label="' + esc(t("crumb")) + '"><ol><li><a href="#/">' + esc(t("brands.title")) + '</a></li><li><a href="#/b/' + b.id + '"><bdi>' + esc(brandName(b)) + "</bdi></a></li>" +
      (items || []).map(function (x, i, a) { return i === a.length - 1 ? '<li aria-current="page">' + esc(x[0]) + "</li>" : '<li><a href="' + x[1] + '">' + esc(x[0]) + "</a></li>"; }).join("") + "</ol></nav>";
  }

  function viewDirector(b) {
    var ps = proposalsOf(b.id);
    var waiting = ps.filter(function (p) { return p.status === "in_review"; });
    var blocked = ps.filter(function (p) { return p.status === "changes_requested"; });
    var tasks = tasksOf(b.id);
    var gaps = b.intel.sections.filter(function (s) { return s.gap; });
    var decide = waiting.length ? '<ul class="list">' + waiting.map(function (p) {
      return '<li class="list-item"><div><h3><a href="#/b/' + b.id + "/p/" + p.id + '"><bdi>' + esc(L(p.title)) + "</bdi></a></h3><span class=\"muted small\">" + esc(t("version.n", { n: latest(p).version })) + "</span></div>" + chip("in_review") + "</li>";
    }).join("") + "</ul>" : state("empty", "✓", t("decide.empty.title"), t("decide.empty.body"));
    return '<div class="page">' + crumbs(b) + '<div class="page-header"><h1>' + esc(t("mod.director")) + '</h1><p class="muted">' + esc(t("director.lead")) + "</p></div>" +
      '<div class="review"><div class="stack-lg">' +
      '<section class="card" aria-labelledby="h-decide"><div class="card-header"><h2 id="h-decide">' + esc(t("decide.title")) + "</h2>" + (waiting.length ? '<span class="chip chip-plain num">' + waiting.length + "</span>" : "") + "</div>" + decide + "</section>" +
      (blocked.length ? '<section class="card" aria-labelledby="h-blocked"><h2 id="h-blocked">' + esc(t("blocked.title")) + '</h2><ul class="list">' + blocked.map(function (p) {
        return '<li class="list-item"><div><h3><a href="#/b/' + b.id + "/p/" + p.id + '"><bdi>' + esc(L(p.title)) + '</bdi></a></h3><p class="muted small">' + esc(openRevision(p) ? openRevision(p).comment : "") + "</p></div>" + chip("changes_requested") + "</li>";
      }).join("") + "</ul></section>" : "") +
      '<section class="card" aria-labelledby="h-tasks"><div class="card-header"><h2 id="h-tasks">' + esc(t("mod.tasks")) + '</h2><a href="#/b/' + b.id + '/tasks">' + esc(t("viewall")) + "</a></div>" +
      (tasks.length ? '<div class="row">' + ["todo", "in_progress", "done"].map(function (s) {
        return chip(s, "task") + ' <span class="num">' + tasks.filter(function (x) { return x.status === s; }).length + "</span>";
      }).join(" ") + "</div>" : '<p class="muted">' + esc(t("tasks.empty.body")) + "</p>") + "</section>" +
      "</div>" +
      '<aside class="card" aria-labelledby="h-ctx"><h2 id="h-ctx">' + esc(t("ctx.title")) + '</h2><p class="small muted">' + esc(t("ctx.complete", { n: b.intel.completeness })) + '</p><div class="meter" role="img" aria-label="' + esc(t("ctx.complete", { n: b.intel.completeness })) + '"><span style="width:' + b.intel.completeness + '%"></span></div>' +
      (gaps.length ? '<div class="alert" data-tone="warning" style="margin-top:16px"><p><strong>' + esc(t("ctx.gaps")) + "</strong>" + esc(gaps.map(function (g) { return t("intel." + g.key); }).join("، ")) + "</p></div>" : "") +
      '<p style="margin-top:16px"><a class="btn btn-block" href="#/b/' + b.id + '/intel">' + esc(t("ctx.open")) + "</a></p></aside></div></div>";
  }

  function viewIntel(b) {
    return '<div class="page">' + crumbs(b, [[t("mod.intel")]]) + '<div class="page-header"><h1>' + esc(t("mod.intel")) + '</h1><p class="muted">' + esc(t("intel.lead")) + "</p></div>" +
      '<div class="alert" data-tone="info" style="margin-bottom:24px"><p>' + esc(t("intel.synthetic")) + "</p></div>" +
      '<div class="grid">' + b.intel.sections.map(function (s) {
        return '<section class="card stack" aria-labelledby="i-' + s.key + '"><div class="card-header"><h2 id="i-' + s.key + '">' + esc(t("intel." + s.key)) + "</h2>" +
          '<span class="chip chip-plain">' + esc(t("conf." + s.conf)) + "</span></div><p>" + esc(L(s.text)) + '</p><p class="small muted">' + esc(t("source")) + ": " + esc(L(s.source)) + "</p>" +
          (s.gap ? '<div class="alert" data-tone="warning"><p>' + esc(t("intel.gap")) + "</p></div>" : "") + "</section>";
      }).join("") + "</div></div>";
  }

  function viewProposals(b) {
    var ps = proposalsOf(b.id);
    var body = ps.length ? '<div class="table-wrap"><table class="table"><caption class="visually-hidden">' + esc(t("mod.proposals")) + "</caption><thead><tr><th scope=\"col\">" + esc(t("col.title")) + '</th><th scope="col">' + esc(t("col.status")) + '</th><th scope="col">' + esc(t("col.version")) + '</th><th scope="col">' + esc(t("col.updated")) + "</th></tr></thead><tbody>" +
      ps.map(function (p) {
        return '<tr><td><a href="#/b/' + b.id + "/p/" + p.id + '"><bdi>' + esc(L(p.title)) + "</bdi></a></td><td>" + chip(p.status) + '</td><td class="num">' + latest(p).version + '</td><td class="num">' + esc(fmtDate(latest(p).created)) + "</td></tr>";
      }).join("") + "</tbody></table></div>" : state("empty", "✎", t("proposals.empty.title"), t("proposals.empty.body"));
    return '<div class="page">' + crumbs(b, [[t("mod.proposals")]]) + '<div class="page-header"><h1>' + esc(t("mod.proposals")) + "</h1></div>" + body + "</div>";
  }

  function viewProposal(b, p) {
    var v = latest(p);
    var rev = openRevision(p);
    var canDecide = user().canApprove;
    var panel;
    if (p.status === "approved") {
      var ap = p.approval;
      panel = '<div class="alert" data-tone="success"><p><strong>' + esc(t("approved.title", { n: ap.version })) + "</strong>" + esc(t("approved.by", { who: L(S.data.users.approver.name), when: fmtDate(ap.approved_at) })) + "</p></div>" +
        '<p class="small panel-detail">' + esc(t("approved.tasks")) + '</p><div class="actions"><a class="btn btn-primary" href="#/b/' + b.id + '/tasks">' + esc(t("approved.cta")) + "</a></div>";
    } else if (p.status === "draft") {
      panel = '<p class="small panel-detail">' + esc(t("draft.body")) + '</p><div class="actions"><button type="button" class="btn btn-primary" data-act="submit">' + esc(t("draft.submit")) + "</button></div>";
    } else if (p.status === "changes_requested") {
      panel = '<div class="alert" data-tone="warning"><p><strong>' + esc(t("cr.title", { n: rev ? rev.version : v.version })) + "</strong>" + esc(t("cr.body")) + "</p></div>" +
        '<div class="actions" style="margin-top:12px"><button type="button" class="btn" disabled>' + esc(t("approve.btn", { n: v.version })) + '</button></div><p class="small muted panel-detail">' + esc(t("cr.why")) + "</p>";
    } else if (!canDecide) {
      panel = '<div class="alert" data-tone="warning"><p><strong>' + esc(t("denied.title")) + "</strong>" + esc(t("denied.body")) + "</p></div>";
    } else {
      panel = '<p class="small panel-detail">' + esc(t("review.body", { n: v.version })) + "</p>" +
        '<div class="actions"><button type="button" class="btn btn-primary" data-act="approve" data-version="' + v.version + '">' + esc(t("approve.btn", { n: v.version })) + "</button>" +
        '<button type="button" class="btn btn-danger-quiet" data-act="changes">' + esc(t("changes.btn")) + "</button></div>";
    }

    var history = p.versions.slice().reverse().map(function (x) {
      var rs = p.revisions.filter(function (r) { return r.version === x.version; });
      var approvedHere = p.approval && p.approval.version === x.version;
      return '<li data-tone="' + (approvedHere ? "success" : rs.some(function (r) { return r.status === "open"; }) ? "warning" : "info") + '"><strong>' + esc(t("version.n", { n: x.version })) + '</strong> <span class="muted small num">' + esc(fmtDate(x.created)) + "</span>" +
        rs.map(function (r) { return '<div class="small">' + chip(r.status, "rev") + " " + esc(r.comment) + "</div>"; }).join("") +
        (approvedHere ? '<div class="small">' + chip("approved") + "</div>" : "") + "</li>";
    }).join("");

    return '<div class="page">' + crumbs(b, [[t("mod.proposals"), "#/b/" + b.id + "/proposals"], [L(p.title)]]) +
      '<div class="page-header"><div class="row">' + chip(p.status) + ' <span class="muted small">' + esc(t("version.of", { n: v.version, m: p.versions.length })) + "</span></div><h1><bdi>" + esc(L(p.title)) + "</bdi></h1></div>" +
      '<div class="review"><div class="review-content stack-lg">' +
      '<section class="card" aria-labelledby="h-brief"><h2 id="h-brief">' + esc(t("brief")) + '</h2><div class="prose">' + esc(L(v.brief)) + "</div></section>" +
      (v.budget || v.kpis.length ? '<section class="card" aria-labelledby="h-num"><div class="card-header"><h2 id="h-num">' + esc(t("numbers")) + '</h2></div><p class="small muted">' + esc(t("numbers.note")) + '</p><div class="grid">' +
        (v.budget ? '<div class="metric" data-prov="estimate"><span class="small">' + esc(t("budget")) + '</span><span class="metric-value">' + esc(fmtMoney(v.budget.value, v.budget.currency)) + "</span>" + prov("estimate") + '<span class="small muted">' + esc(L(v.budget.basis)) + "</span></div>" : "") +
        v.kpis.map(function (k) { return '<div class="metric" data-prov="estimate"><span class="small">' + esc(t("kpi." + k.key)) + '</span><span class="metric-value"><bdi>' + esc(k.value) + "</bdi></span>" + prov("estimate") + '<span class="small muted">' + esc(L(k.basis)) + "</span></div>"; }).join("") +
        "</div></section>" : "") +
      (v.reco ? '<section class="reco-block" aria-labelledby="h-reco"><div class="row"><h2 id="h-reco" class="visually-hidden">' + esc(t("prov.reco")) + "</h2>" + prov("reco") + "</div><p style=\"margin:8px 0 0\">" + esc(L(v.reco)) + '</p><p class="small muted" style="margin:4px 0 0">' + esc(t("reco.note")) + "</p></section>" : "") +
      '<section class="card" aria-labelledby="h-hist"><h2 id="h-hist">' + esc(t("history")) + '</h2><ol class="timeline">' + history + "</ol></section>" +
      '</div><aside class="card decision-panel" aria-labelledby="h-decision"><h2 id="h-decision" class="panel-detail">' + esc(t("decision")) + '</h2><div id="action-error" tabindex="-1"></div>' + panel + "</aside></div>" +
      dialogs(v) + "</div>";
  }

  function dialogs(v) {
    return '<dialog class="dialog" id="dlg-approve" aria-labelledby="dlg-approve-h"><form method="dialog"><h2 id="dlg-approve-h">' + esc(t("approve.confirm.title", { n: v.version })) + "</h2>" +
      "<p>" + esc(t("approve.confirm.body", { n: v.version })) + "</p><ul>" + F.taskKinds.map(function (k) { return "<li>" + esc(t("kind." + k)) + " — " + esc(L(F.taskOwners[k])) + "</li>"; }).join("") + "</ul>" +
      '<p class="small muted">' + esc(t("approve.confirm.note")) + '</p><div class="dialog-actions"><button class="btn" value="cancel">' + esc(t("cancel")) + '</button><button class="btn btn-primary" value="ok">' + esc(t("approve.confirm.ok", { n: v.version })) + "</button></div></form></dialog>" +
      '<dialog class="dialog" id="dlg-changes" aria-labelledby="dlg-changes-h"><form method="dialog" novalidate><h2 id="dlg-changes-h">' + esc(t("changes.title", { n: v.version })) + "</h2>" +
      '<div class="field"><label for="rev-comment">' + esc(t("changes.label")) + ' <span class="required" aria-hidden="true">*</span></label><textarea id="rev-comment" maxlength="3000" required aria-describedby="rev-hint rev-err"></textarea>' +
      '<span id="rev-hint" class="hint">' + esc(t("changes.hint")) + '</span><span id="rev-err" class="error"></span></div>' +
      '<div class="dialog-actions"><button class="btn" value="cancel" formnovalidate>' + esc(t("cancel")) + '</button><button class="btn btn-primary" value="ok">' + esc(t("changes.send")) + "</button></div></form></dialog>";
  }

  function viewTasks(b) {
    var ts = tasksOf(b.id);
    if (!ts.length) return '<div class="page">' + crumbs(b, [[t("mod.tasks")]]) + '<div class="page-header"><h1>' + esc(t("mod.tasks")) + "</h1></div>" +
      state("empty", "☐", t("tasks.empty.title"), t("tasks.empty.body"), '<a class="btn btn-primary" href="#/b/' + b.id + '/proposals">' + esc(t("tasks.empty.cta")) + "</a>") + "</div>";
    var groups = {};
    ts.forEach(function (x) { (groups[x.proposal_id] = groups[x.proposal_id] || []).push(x); });
    return '<div class="page">' + crumbs(b, [[t("mod.tasks")]]) + '<div class="page-header"><h1>' + esc(t("mod.tasks")) + '</h1><p class="muted">' + esc(t("tasks.lead")) + "</p></div><div class=\"stack-lg\">" +
      Object.keys(groups).map(function (pid) {
        var p = proposal(+pid);
        var list = groups[pid];
        var allDone = list.every(function (x) { return x.status === "done"; });
        return '<section class="card" aria-labelledby="tg-' + pid + '"><div class="card-header"><h2 id="tg-' + pid + '"><bdi>' + esc(L(p.title)) + '</bdi></h2><span class="muted small">' + esc(t("tasks.from", { n: p.approval.version })) + "</span></div>" +
          (allDone ? state("completed", "✓", t("tasks.done.title"), t("tasks.done.body")) :
          '<div class="table-wrap"><table class="table"><thead><tr><th scope="col">' + esc(t("col.kind")) + '</th><th scope="col">' + esc(t("col.owner")) + '</th><th scope="col">' + esc(t("col.status")) + "</th></tr></thead><tbody>" +
          list.map(function (x) {
            return "<tr><td>" + esc(t("kind." + x.kind)) + "</td><td>" + esc(L(x.owner)) + '</td><td><div class="row">' + chip(x.status, "task") +
              '<label class="visually-hidden" for="ts-' + x.id + '">' + esc(t("task.update", { k: t("kind." + x.kind) })) + '</label><select id="ts-' + x.id + '" data-task="' + x.id + '" class="btn btn-sm">' +
              ["todo", "in_progress", "done"].map(function (s) { return '<option value="' + s + '"' + (x.status === s ? " selected" : "") + ">" + esc(t("task." + s)) + "</option>"; }).join("") + "</select></div></td></tr>";
          }).join("") + "</tbody></table></div>") + "</section>";
      }).join("") + "</div></div>";
  }

  var GRADIENTS = ["linear-gradient(160deg,#2d3fb8,#14161f)", "linear-gradient(160deg,#146c43,#0d2a1d)", "linear-gradient(160deg,#5b33a3,#1d1233)"];
  function viewCreative(b) {
    var ts = tasksOf(b.id).map(function (x) { return x.id; });
    var as = S.data.assets.filter(function (a) { return ts.indexOf(a.task_id) >= 0; });
    var head = '<div class="page">' + crumbs(b, [[t("mod.creative")]]) + '<div class="page-header"><h1>' + esc(t("mod.creative")) + '</h1><p class="muted">' + esc(t("creative.lead")) + "</p></div>";
    if (!as.length) return head + state("empty", "◻", t("creative.empty.title"), t("creative.empty.body")) + "</div>";
    return head + '<div class="grid">' + as.map(function (a, i) {
      var task = S.data.tasks.filter(function (x) { return x.id === a.task_id; })[0];
      var p = proposal(task.proposal_id);
      var frame = a.state === "pending" ? state("pending", "…", t("asset.pending.title"), t("asset.pending.body")) :
        a.state === "failed" ? state("failed", "!", t("asset.failed.title"), t("asset.failed.body")) :
        '<div class="asset-frame" data-format="' + a.format + '" style="background:' + GRADIENTS[i % 3] + '" role="img" aria-label="' + esc(t("asset.preview") + ": " + L(a.headline)) + '"><span class="synthetic-tag">' + esc(t("asset.synthetic")) + '</span><span class="asset-headline">' + esc(L(a.headline)) + "</span></div>";
      var actions = a.state === "ready" ? (user().canApprove ? '<div class="row"><button type="button" class="btn btn-primary btn-sm" data-asset="' + a.id + '" data-decision="accepted">' + esc(t("asset.accept")) + '</button><button type="button" class="btn btn-danger-quiet btn-sm" data-asset="' + a.id + '" data-decision="changes">' + esc(t("changes.btn")) + "</button></div>" : '<p class="small muted">' + esc(t("denied.body")) + "</p>") :
        a.state === "accepted" ? chip("approved") : a.state === "changes" ? chip("changes_requested") : "";
      return '<article class="card asset"><div class="card-header"><h2 class="small" style="font-size:var(--text-md)">' + esc(t("kind." + task.kind)) + " · " + esc(t("format." + a.format)) + '</h2></div><p class="small muted" style="margin:0"><bdi>' + esc(L(p.title)) + "</bdi> — " + esc(t("version.n", { n: p.approval.version })) + "</p>" + frame + actions + "</article>";
    }).join("") + "</div></div>";
  }

  function viewStates() {
    var demo = [
      ["loading", "", t("st.loading.title"), t("st.loading.body")],
      ["empty", "✎", t("proposals.empty.title"), t("proposals.empty.body")],
      ["error", "!", t("st.error.title"), t("st.error.body")],
      ["denied", "🔒", t("denied.title"), t("denied.body")],
      ["pending", "…", t("st.pending.title"), t("st.pending.body")],
      ["failed", "!", t("failed.title"), t("failed.body")],
      ["completed", "✓", t("tasks.done.title"), t("tasks.done.body")]
    ];
    return '<div class="page"><div class="page-header"><h1>' + esc(t("mod.states")) + '</h1><p class="muted">' + esc(t("states.lead")) + '</p></div><div class="grid">' +
      demo.map(function (d) {
        var body = d[0] === "loading" ? '<div class="card" aria-busy="true"><p class="visually-hidden">' + esc(d[2]) + '</p><div class="stack"><div class="skeleton" style="width:60%"></div><div class="skeleton"></div><div class="skeleton" style="width:80%"></div></div></div>'
          : state(d[0], d[1], d[2], d[3], d[0] === "error" || d[0] === "failed" ? '<button type="button" class="btn btn-sm">' + esc(t("retry")) + "</button>" : "");
        return '<section aria-labelledby="sg-' + d[0] + '"><h2 id="sg-' + d[0] + '" class="small muted" style="font-size:var(--text-sm)"><code>' + d[0] + "</code></h2>" + body + "</section>";
      }).join("") + "</div>" +
      '<h2 style="margin-top:32px">' + esc(t("prov.title")) + '</h2><div class="card"><div class="grid">' +
      '<div class="metric" data-prov="actual"><span class="small">' + esc(t("kpi.orders")) + '</span><span class="metric-value num">352</span>' + prov("actual", t("prov.actual.meta")) + "</div>" +
      '<div class="metric" data-prov="estimate"><span class="small">' + esc(t("kpi.orders")) + '</span><span class="metric-value num">320–410</span>' + prov("estimate", t("prov.estimate.meta")) + "</div>" +
      '<div class="reco-block">' + prov("reco") + '<p style="margin:8px 0 0">' + esc(t("prov.reco.example")) + "</p></div></div></div></div>";
  }

  function viewNotFound() {
    return '<div class="page-narrow">' + state("error", "?", t("nf.title"), t("nf.body"), '<a class="btn btn-primary" href="#/">' + esc(t("brands.title")) + "</a>") + "</div>";
  }

  // ---------- router ----------
  function route() {
    var h = location.hash.replace(/^#/, "") || "/";
    var m, html, bid = null, active = null, title = t("brands.title");
    if (h === "/" ) { html = viewBrands(); }
    else if (h === "/states") { html = viewStates(); active = "states"; title = t("mod.states"); bid = S.lastBrand || null; }
    else if ((m = h.match(/^\/b\/([\w-]+)(\/.*)?$/)) && brand(m[1])) {
      var b = brand(m[1]); bid = b.id; S.lastBrand = bid; var sub = m[2] || "";
      var pm = sub.match(/^\/p\/(\d+)$/);
      if (sub === "") { html = viewDirector(b); active = "director"; }
      else if (sub === "/intel") { html = viewIntel(b); active = "intel"; }
      else if (sub === "/proposals") { html = viewProposals(b); active = "proposals"; }
      else if (sub === "/tasks") { html = viewTasks(b); active = "tasks"; }
      else if (sub === "/creative") { html = viewCreative(b); active = "creative"; }
      else if (pm && proposal(+pm[1]) && proposal(+pm[1]).brand_id === bid) { html = viewProposal(b, proposal(+pm[1])); active = "proposals"; title = L(proposal(+pm[1]).title); }
      else html = viewNotFound();
      if (active && title === t("brands.title")) title = t("mod." + active);
      title += " · " + brandName(b);
    } else html = viewNotFound();
    renderShell(bid, active);
    document.title = title + " · " + t("product");
    var main = document.getElementById("main");
    main.innerHTML = html;
    document.getElementById("sidenav").removeAttribute("data-open");
    save();
  }

  // B3/B4 at prototype level: approval binds to the version the reviewer saw (stale → 409-style conflict)
  // and a repeated approval of the same version is a no-op (no duplicate production tasks).
  function approveVersion(p, shown) {
    if (p.approval && p.approval.version === shown) { toast(t("toast.replay")); return; }
    var current = latest(p).version;
    if (p.status !== "in_review" || current !== shown) {
      var slot = document.getElementById("action-error");
      slot.innerHTML = '<div class="alert" data-tone="warning" role="alert"><p><strong>' + esc(t("conflict.title", { n: shown })) + "</strong>" +
        esc(t("conflict.body", { m: current })) + '</p></div><p><button type="button" class="btn btn-sm btn-block" data-act="reload">' + esc(t("conflict.cta", { m: current })) + "</button></p>";
      slot.focus();
      return false;
    }
    var ap = { id: id(), version: shown, approver: user().id, approved_at: new Date().toISOString() };
    p.approval = ap; p.status = "approved";
    // Contract: one ProductionTask per kind, created in the same transaction as the approval.
    F.taskKinds.forEach(function (k) {
      var task = { id: id(), approval_id: ap.id, proposal_id: p.id, kind: k, owner: F.taskOwners[k], status: "todo" };
      S.data.tasks.push(task);
      if (k === "design") S.data.assets.push({ id: id(), task_id: task.id, format: "feed", state: "pending", headline: { ar: "", en: "" } });
    });
    toast(t("toast.approved", { n: shown }));
  }
  function closeNav(focusToggle) {
    document.getElementById("sidenav").removeAttribute("data-open");
    var tg = document.getElementById("nav-toggle"); tg.setAttribute("aria-expanded", "false");
    if (focusToggle) tg.focus();
  }
  // ---------- events ----------
  document.addEventListener("click", function (e) {
    var el = e.target.closest("button, a");
    var sn = document.getElementById("sidenav");
    if (sn.getAttribute("data-open") === "true" && !sn.contains(e.target) && !(el && el.id === "nav-toggle")) closeNav(false);
    if (!el) {
      var menu = document.getElementById("brand-menu"); if (menu) menu.hidden = true; return;
    }
    if (el.dataset.lang) { S.lang = el.dataset.lang; save(); route(); return; }
    if (el.id === "switch-btn") {
      var mn = document.getElementById("brand-menu"); mn.hidden = !mn.hidden; el.setAttribute("aria-expanded", String(!mn.hidden));
      if (!mn.hidden) mn.querySelector("a").focus(); return;
    }
    if (el.id === "nav-close") { closeNav(true); return; }
    if (el.id === "nav-toggle") { var n = document.getElementById("sidenav"); var open = n.getAttribute("data-open") === "true"; n.setAttribute("data-open", String(!open)); el.setAttribute("aria-expanded", String(!open)); if (!open) document.getElementById("nav-close").focus(); return; }
    if (el.id === "reset") { localStorage.removeItem(STORE_KEY); S = freshState(); route(); toast(t("ctl.reset.done")); return; }

    var m = location.hash.match(/^#\/b\/([\w-]+)\/p\/(\d+)$/);
    var p = m && proposal(+m[2]);
    if (el.dataset.act === "submit" && p) {
      act(el, function () { p.status = "in_review"; toast(t("toast.submitted")); });
    }
    if (el.dataset.act === "approve" && p) {
      var dlg = document.getElementById("dlg-approve");
      dlg.returnValue = ""; dlg.showModal();
      dlg.onclose = function () {
        if (dlg.returnValue !== "ok") return;
        act(el, function () { return approveVersion(p, +el.dataset.version); });
      };
    }
    if (el.dataset.act === "changes" && p) {
      var d2 = document.getElementById("dlg-changes");
      var ta = document.getElementById("rev-comment");
      var err = document.getElementById("rev-err");
      d2.returnValue = ""; d2.showModal();
      d2.querySelector("form").onsubmit = function (ev) {
        if (ev.submitter && ev.submitter.value === "cancel") return;
        if (!ta.value.trim()) { ev.preventDefault(); err.textContent = t("changes.required"); ta.setAttribute("aria-invalid", "true"); ta.focus(); }
      };
      d2.onclose = function () {
        if (d2.returnValue !== "ok") return;
        var comment = ta.value.trim();
        act(el, function () {
          p.revisions.push({ id: id(), version: latest(p).version, status: "open", author: user().id, created: new Date().toISOString(), comment: comment });
          p.status = "changes_requested";
          toast(t("toast.changes"));
        });
      };
    }
    if (el.dataset.asset) {
      var a = S.data.assets.filter(function (x) { return x.id === +el.dataset.asset; })[0];
      act(el, function () { a.state = el.dataset.decision; toast(t(el.dataset.decision === "accepted" ? "toast.asset.ok" : "toast.changes")); });
    }
    if (el.dataset.act === "reload") { route(); return; }
    if (el.id === "sim-stale" && p) {
      var lv2 = latest(p);
      p.versions.push({ version: lv2.version + 1, created: new Date().toISOString(), brief: { ar: lv2.brief.ar + "\n\n— نسخة أحدث أُرسلت من جلسة أخرى.", en: lv2.brief.en + "\n\n— Newer version submitted from another session." }, budget: lv2.budget, kpis: lv2.kpis, reco: lv2.reco });
      save(); el.disabled = true; el.textContent = t("ctl.stale.done"); return;
    }
    if (el.id === "sim-replay" && p) {
      var before = S.data.tasks.length;
      approveVersion(p, p.approval.version); save();
      el.disabled = true; el.textContent = t("ctl.replay.done", { n: S.data.tasks.length - before });
      return;
    }
    if (el.id === "sim-revise") {
      var pr = proposal(+el.dataset.pid); var r = openRevision(pr); var lv = latest(pr);
      r.status = "resolved";
      pr.versions.push({ version: lv.version + 1, created: new Date().toISOString(), brief: { ar: lv.brief.ar + "\n\n— تعديل استجابةً لطلب: " + r.comment, en: lv.brief.en + "\n\n— Revised in response to: " + r.comment }, budget: lv.budget, kpis: lv.kpis, reco: lv.reco });
      pr.status = "in_review"; save(); route(); toast(t("toast.revised", { n: lv.version + 1 }));
    }
  });
  document.addEventListener("change", function (e) {
    if (e.target.id === "role") { S.role = e.target.value; save(); route(); }
    if (e.target.id === "failnext") { S.failNext = e.target.checked; save(); }
    if (e.target.dataset.task) {
      var x = S.data.tasks.filter(function (k) { return k.id === +e.target.dataset.task; })[0];
      x.status = e.target.value; save(); route(); toast(t("toast.task"));
    }
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && document.getElementById("sidenav").getAttribute("data-open") === "true") { closeNav(true); return; }
    if (e.key === "Escape") { var mn = document.getElementById("brand-menu"); if (mn && !mn.hidden) { mn.hidden = true; document.getElementById("switch-btn").focus(); } }
  });
  window.addEventListener("hashchange", function () {
    var main = document.getElementById("main");
    main.setAttribute("aria-busy", "true");
    route();
    main.removeAttribute("aria-busy");
    main.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  });

  // Prototype-only helper: simulate the producer resubmitting a revised version (someone else's action in the real product).
  var origRoute = route;
  route = function () {
    origRoute();
    var m = location.hash.match(/^#\/b\/[\w-]+\/p\/(\d+)$/);
    var p = m && proposal(+m[1]);
    var sim = p && (p.status === "changes_requested" ? '<button type="button" class="btn btn-sm btn-block" id="sim-revise" data-pid="' + p.id + '">' + esc(t("ctl.revise", { n: latest(p).version + 1 })) + "</button>"
      : p.status === "in_review" && user().canApprove ? '<button type="button" class="btn btn-sm btn-block" id="sim-stale">' + esc(t("ctl.stale", { n: latest(p).version + 1 })) + "</button>"
      : p.status === "approved" ? '<button type="button" class="btn btn-sm btn-block" id="sim-replay">' + esc(t("ctl.replay")) + "</button>" : "");
    if (sim) document.querySelector(".decision-panel").insertAdjacentHTML("beforeend", '<div class="proto-only"><p class="small muted">' + esc(t("ctl.title")) + "</p>" + sim + "</div>");
  };
  route();
})();
