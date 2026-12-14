/* WP6 Market Intelligence workspace — synthetic prototype.
 * Arabic-first (RTL), English second. Data: HM_WP6 (fixtures.js); strings: HM_WP6_I18N (i18n.js).
 * Nothing here calls a server or the network. Increment 1 screens show what the storage/manifest increment
 * would serve; every other screen is a future-stage prototype on fixtures, not active functionality.
 */
(function () {
  "use strict";
  var W = window.HM_WP6, I = window.HM_WP6_I18N;
  var params = new URLSearchParams(location.search);
  function stored(k, d) { try { return localStorage.getItem(k) || d; } catch (e) { return d; } }
  function store(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } }
  var state = { lang: params.get("lang") || stored("hm-wp6-lang", "ar"), brand: params.get("b") || "royal-fit-hub", scenario: params.get("s") || stored("hm-wp6-scenario", "review") };
  if (!I[state.lang]) state.lang = "ar";
  if (!W.BRANDS[state.brand]) state.brand = "royal-fit-hub";
  if (!W.SCENARIOS[state.scenario]) state.scenario = "review";
  var S;                                   // per-scenario mutable state, rebuilt by reset()
  function reset() {
    var sc = W.SCENARIOS[state.scenario];
    S = { sc: sc, clock: sc.clock, staleDigest: !!sc.staleDigest, dossierRev: 1, choices: {}, rationale: {}, decision: null, reconfirmed: {},
      briefs: JSON.parse(JSON.stringify(W.BRIEFS)), formErrors: null, form: null, reviewErrors: null, notice: null };
    if (sc.decided) {
      S.decision = { id: W.DECISION.id, at: W.DECISION.at, actor: W.DECISION.actor, d: W.DECISION.dispositions, rationale: {} };
      Object.keys(W.DECISION.rationale).forEach(function (k) { S.decision.rationale[k] = W.DECISION.rationale[k]; });
      S.briefs["royal-fit-hub"][0].status = "decided";
    }
    if (!sc.dossier) S.briefs["royal-fit-hub"][0].status = "draft";
  }
  reset();

  // ---------- helpers ----------
  function t(key, vars) {
    var s = I[state.lang][key];
    if (s == null) s = I.ar[key];
    if (s == null) { console.error("missing string " + key); s = key; }
    return vars ? s.replace(/\{(\w+)\}/g, function (_, k) { return vars[k] != null ? vars[k] : ""; }) : s;
  }
  function esc(s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#x27;"); }
  function L(o) { return o == null ? "" : typeof o === "string" ? o : (o[state.lang] != null ? o[state.lang] : o.ar); }
  function num(n) { return Number(n).toLocaleString("en-US"); }   // Latin digits in both languages (design system §7)
  function date(s) { return s ? '<time class="num" dir="ltr" datetime="' + esc(s) + '">' + esc(s) + "</time>" : t("unknown"); }
  function code(s) { return '<code class="ref" dir="ltr">' + esc(s) + "</code>"; }
  function bdi(s) { return "<bdi>" + esc(s) + "</bdi>"; }
  function money(v) { return '<span class="num" dir="ltr">' + (v.minor / 100).toFixed(2) + " " + esc(v.cur) + "</span> " + t("per." + v.per); }
  function addDays(s, n) { var d = new Date(s + "T00:00:00Z"); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); }
  function days(a, b) { return Math.round((new Date(b + "T00:00:00Z") - new Date(a + "T00:00:00Z")) / 864e5); }
  function list(items) { return items.join(state.lang === "ar" ? "، " : ", "); }
  var TONE = {
    supported: "success", accepted: "success", fresh: "success", decided: "success", high: "success",
    moderate: "info", dossier: "info", expiring: "warning", pending: "neutral", draft: "neutral", observation: "neutral", calculation: "neutral",
    contested: "warning", hypothesis: "warning", low: "warning", stale: "danger", superseded: "danger", missing: "danger",
    insufficient: "danger", gap: "danger", rejected: "muted", reconfirmed: "success"
  };
  var GLYPH = { success: "✓", info: "●", neutral: "○", warning: "◐", danger: "✕", muted: "■" };
  function chip(token, label) {
    var tone = TONE[token] || "neutral";
    return '<span class="chip" data-tone="' + tone + '" data-token="' + esc(token) + '"><span class="glyph" aria-hidden="true">' + GLYPH[tone] + "</span>" + esc(label) + "</span>";
  }
  function synth() { return '<span class="chip synthetic-chip" data-token="synthetic">' + t("prov.synthetic") + "</span>"; }
  function region(label, inner) { return '<div class="table-wrap" role="region" tabindex="0" aria-label="' + esc(label) + '">' + inner + "</div>"; }
  function header(title, lead, crumbs) {
    var c = crumbs ? '<nav class="breadcrumb" aria-label="' + t("crumb") + '"><ol><li><a href="#/">' + t("nav.overview") + "</a></li>" +
      crumbs.map(function (x, i) { return "<li>" + (i === crumbs.length - 1 ? '<span aria-current="page">' + x[0] + "</span>" : '<a href="' + x[1] + '">' + x[0] + "</a>") + "</li>"; }).join("") + "</ol></nav>" : "";
    return '<header class="page-header">' + c + '<h1 id="page-title" tabindex="-1">' + title + "</h1>" + (lead ? '<p class="lead muted">' + lead + "</p>" : "") + "</header>";
  }
  function stage(kind) { return '<p class="stage-note" data-stage="' + kind + '" role="note"><strong>' + t("stage." + kind) + "</strong> " + t("stage." + kind + ".body") + "</p>"; }
  function stageTag(kind) { return '<p class="stage-tag">' + (kind === "inc1" ? chip("dossier", t("inc.binding") + " · " + t("inc.n", { n: 1 }).replace(":", "")) : chip("pending", t("inc.proto"))) + "</p>"; }
  function stateBlock(kind, icon, title, body, action) {
    return '<div class="state" data-state="' + kind + '"><div class="state-icon" aria-hidden="true">' + icon + "</div><h2>" + title + "</h2><p>" + body + "</p>" + (action || "") + "</div>";
  }
  function brand() { return W.BRANDS[state.brand]; }
  function sources() {
    var b = brand(), all = b.manifest.sources.slice();
    if (S.sc.corrected && b.correction) all.push(b.correction);
    return all;
  }
  function latestRev(id) { return sources().filter(function (s) { return s.id === id; }).reduce(function (m, s) { return Math.max(m, s.rev); }, 0); }
  function source(id, rev) { return sources().filter(function (s) { return s.id === id && s.rev === rev; })[0] || null; }
  function passage(s, loc) { return s.passages.filter(function (p) { return p.loc === loc; })[0]; }
  function manifestDigest() { return W.digest(sources().map(function (s) { return s.id + "@" + s.rev + ":" + s.digest; }).sort().join("|")); }
  function policy(cat) { return W.POLICY.categories.filter(function (c) { return c.key === cat; })[0]; }
  // Exclusive validity end (#17 valid_until_exclusive): the earlier of the policy expiry and the day after any offer end.
  // Valid-until per the freshness policy: the earlier of the policy expiry and any offer/effective end.
  function validUntil(s) {
    var p = policy(s.category), base = p.from === "verified" ? s.verified : p.from === "observed" ? s.observed : p.from === "window_end" ? (s.window ? s.window[1] : null) : null;
    if (!base) return null;
    var until = addDays(base, p.days);
    if (s.offer_end && addDays(s.offer_end, 1) < until) until = addDays(s.offer_end, 1);
    return until;
  }
  function freshness(s) {
    if (latestRev(s.id) > s.rev) return "superseded";
    var u = validUntil(s);
    if (!u) return "missing";
    if (S.clock >= u) return "stale";
    return days(S.clock, u) <= 3 ? "expiring" : "fresh";
  }
  var RANK = { fresh: 0, expiring: 1, stale: 2, missing: 3, superseded: 4 };
  function claims() { var b = brand(); return b.dossier && S.sc.dossier ? b.dossier.claims : []; }
  function claim(id) { return claims().filter(function (c) { return c.id === id; })[0] || null; }
  function claimFresh(c) {
    if (S.reconfirmed[c.id]) return "reconfirmed";
    if (c.category === "currency") return "missing";
    return c.refs.map(function (r) { var s = source(r.src, r.rev); return s ? freshness(s) : "missing"; }).reduce(function (a, b) { return RANK[b] > RANK[a] ? b : a; }, "fresh");
  }
  // Supersession with changed substance needs a revised claim; unchanged substance can be reconfirmed.
  function substanceChanged(c) {
    return c.refs.some(function (r) {
      var lr = latestRev(r.src); if (lr <= r.rev) return false;
      return passage(source(r.src, r.rev), r.loc).text !== (passage(source(r.src, lr), r.loc) || {}).text;
    });
  }
  function primaryOk(c) { return c.refs.some(function (r) { var s = source(r.src, r.rev); return s && s.primary === true; }); }
  // Why a claim cannot be accepted (null when it can).
  function acceptBlock(c) {
    if (c.status === "gap") return "gap";
    if (c.status === "insufficient") return "insufficient";
    if (c.regulated && !primaryOk(c)) return "regulated";
    var f = claimFresh(c);
    if (f === "stale" || f === "superseded" || f === "missing") return "fresh_" + f;
    return null;
  }
  function disposition(c) { return S.decision ? (S.decision.d[c.id] || "pending") : (S.choices[c.id] || "pending"); }
  function eligible(c) { var f = claimFresh(c); return disposition(c) === "accepted" && (f === "fresh" || f === "expiring" || f === "reconfirmed"); }
  function briefs() { return S.briefs[state.brand] || []; }
  // Source revisions a brief pins (#17: chosen per brief; an empty list is an explicit evidence gap).
  function baseRefs() { var m = brand().manifest.sources; return m.filter(function (s) { return !m.some(function (o) { return o.id === s.id && o.rev > s.rev; }); }).map(function (s) { return s.id + "@" + s.rev; }); }
  function briefRefs(x) { return x.sources || baseRefs(); }
  function refSource(k) { var p = k.split("@"); return source(p[0], parseInt(p[1], 10)); }
  var SLUG = /^[a-z][a-z0-9-]{0,47}$/;
  function langLine(o) { return t("lang." + o.lang) + " · " + t("dialect." + o.dialect) + " · " + t("register." + o.register); }

  // ---------- shell ----------
  var NAV = [
    ["nav.g.research", [["overview", "#/", 1], ["briefs", "#/briefs", 1], ["sources", "#/sources", 1]]],
    ["nav.g.dossier", [["wp.brand", "#/wp/brand"], ["wp.competitors", "#/wp/competitors"], ["wp.audience", "#/wp/audience"], ["wp.market", "#/wp/market"]]],
    ["nav.g.govern", [["review", "#/review"], ["freshness", "#/freshness"]]],
    ["nav.g.proto", [["payload", "#/payload", 1], ["states", "#/states", 1]]]
  ];
  function route() { var h = location.hash.replace(/^#\/?/, ""); var p = h.split("/"); return { name: p[0] || "overview", args: p.slice(1) }; }
  function navKey(r) { return r.name === "payload" ? "payload" : r.name === "wp" ? "wp." + r.args[0] : r.name === "brief" ? "briefs" : r.name === "source" ? "sources" : r.name === "claim" ? "wp." + ((claim(r.args[0]) || {}).wp || "") : r.name; }
  function shell() {
    var Lg = state.lang;
    document.documentElement.lang = Lg; document.documentElement.dir = Lg === "ar" ? "rtl" : "ltr";
    document.title = t("doc.title", { brand: L(brand().name) });
    document.getElementById("skip").textContent = t("skip");
    var b = document.getElementById("banner"); b.textContent = t("banner"); b.setAttribute("aria-label", t("banner.label"));
    document.getElementById("logo-text").textContent = t("product");
    document.getElementById("mode-chip").textContent = t("synthetic.chip") + " · " + W.ADAPTER;
    document.getElementById("nav-toggle-label").textContent = t("nav.toggle");
    var lang = document.getElementById("lang"); lang.setAttribute("aria-label", t("lang.label"));
    lang.innerHTML = '<button type="button" lang="ar" data-lang="ar" aria-pressed="' + (Lg === "ar") + '">العربية</button><button type="button" lang="en" data-lang="en" aria-pressed="' + (Lg === "en") + '">English</button>';
    var cur = navKey(route());
    var nav = document.getElementById("sidenav"); nav.setAttribute("aria-label", t("nav.label"));
    nav.innerHTML = '<div class="field brand-pick"><label for="brand-select">' + t("brand.label") + '</label><select id="brand-select">' +
      Object.keys(W.BRANDS).map(function (k) { return '<option value="' + k + '"' + (k === state.brand ? " selected" : "") + ">" + esc(L(W.BRANDS[k].name)) + "</option>"; }).join("") + "</select></div>" +
      NAV.map(function (g) {
        return "<h2>" + t(g[0]) + "</h2><ul>" + g[1].map(function (i) {
          return '<li><a href="' + i[1] + '"' + (cur === i[0] ? ' aria-current="page"' : "") + ">" + t("nav." + i[0]) + (i[2] ? "" : ' <small class="nav-stage">' + t("nav.future") + "</small>") + "</a></li>";
        }).join("") + "</ul>";
      }).join("");
    var c = document.getElementById("controls");
    c.innerHTML = "<summary>" + t("proto.controls") + '</summary><p class="small muted">' + t("proto.note") + '</p><label for="scenario">' + t("proto.scenario") + '</label><select id="scenario">' +
      Object.keys(W.SCENARIOS).map(function (s) { return '<option value="' + s + '"' + (s === state.scenario ? " selected" : "") + ">" + t("sc." + s) + "</option>"; }).join("") +
      '</select><p class="small muted">' + t("proto.clock", { d: S.clock }) + '</p><button type="button" class="btn btn-sm btn-ghost" id="proto-reset">' + t("proto.reset") + "</button>";
  }

  // ---------- shared fragments ----------
  function claimCard(c) {
    var f = claimFresh(c), d = disposition(c);
    return '<article class="card claim-card" data-claim="' + c.id + '" data-status="' + c.status + '" aria-labelledby="ct-' + c.id + '">' +
      '<div class="row claim-chips">' + chip(c.kind, t("kind." + c.kind)) + chip(c.status, t("status." + c.status)) + chip(c.grade, t("grade.label", { g: t("grade." + c.grade) })) + chip(f, t("fresh." + f)) + chip(d, t("disp." + d)) + synth() + "</div>" +
      '<h3 class="claim-text" id="ct-' + c.id + '">' + ctext(c) + "</h3>" + translationNote(c) +
      (c.value ? '<p class="small">' + t("claim.value") + ": " + money(c.value) + "</p>" : "") +
      '<p class="small muted">' + esc(L(c.limits)) + "</p>" +
      '<p class="small"><a href="#/claim/' + c.id + '">' + t("claim.inspect", { n: c.refs.length }) + '</a> <span class="muted">' + code(c.id) + "</span></p></article>";
  }
  function fallback(c) { var from = c.tr.from.slice(0, 2); return !c.tr.by && from !== state.lang ? from : null; }
  // Claim text in the reading language, or the original with its language marked when no translation exists.
  function ctext(c) { var f = fallback(c); return f ? '<span lang="' + esc(c.tr.from) + '" dir="auto">' + esc(c.text[f]) + "</span>" : esc(L(c.text)); }
  function translationNote(c) {
    var from = c.tr.from.slice(0, 2);
    if (from === state.lang) return "";
    if (!c.tr.by) return '<p class="fallback small" data-fallback="true"><strong>' + t("tr.missing") + "</strong> " + t("tr.missing.body", { l: t("lang." + c.tr.from) }) + "</p>";
    return '<p class="small muted tr-note">' + t("tr.note", { from: t("lang." + c.tr.from), by: c.tr.by }) + "</p>";
  }
  function noDossier() {
    return stateBlock("pending", "◇", t("st.nodossier.title"), t("st.nodossier.body", { brand: esc(L(brand().name)) }), '<p><a class="btn btn-sm" href="#/briefs">' + t("nav.briefs") + "</a></p>");
  }
  function dossierMeta() {
    var b = brand(), d = b.dossier;
    return '<dl class="kv small dossier-meta"><dt>' + t("dossier.id") + "</dt><dd>" + code(d.id + " · r" + (S.dossierRev)) + "</dd><dt>" + t("dossier.brief") + '</dt><dd><a href="#/brief/' + d.brief + '">' + code(d.brief + " · r" + d.briefRev) + "</a></dd>" +
      "<dt>" + t("dossier.generated") + "</dt><dd>" + date(d.generated) + "</dd><dt>" + t("dossier.digest") + "</dt><dd>" + code(d.digest.slice(0, 16) + "…") + "</dd><dt>" + t("manifest.title") + "</dt><dd>" + code(b.manifest.id) + "</dd></dl>";
  }

  // ---------- views ----------
  function viewOverview() {
    var b = brand(), bs = briefs(), cs = claims(), srcs = sources();
    var decided = cs.filter(function (c) { return disposition(c) !== "pending"; }).length;
    var staleAcc = cs.filter(function (c) { return disposition(c) === "accepted" && !eligible(c); }).length;
    var dossierCard = cs.length ? "<p>" + t("ov.dossier.count", { n: cs.length, d: decided }) + '</p><div class="meter" aria-hidden="true"><span style="width:' + Math.round(100 * decided / cs.length) + '%"></span></div><p><a href="#/review">' + t("nav.review") + "</a></p>" : '<p class="muted">' + t("ov.dossier.none") + "</p>";
    return header(t("ov.title", { brand: bdi(L(b.name)) }), t("ov.lead")) + '<p class="synthetic-note">' + t("synthetic.detail") + "</p>" +
      '<div class="wp6-grid section">' +
      '<section class="card stack-sm" aria-labelledby="ov-b"><h2 class="card-title" id="ov-b">' + t("nav.briefs") + "</h2><p>" + t("ov.briefs.count", { n: bs.length }) + "</p>" +
        (bs[0] ? '<p class="small">' + esc(L(bs[0].question)) + "</p>" : "") + '<p class="actions-row"><a class="btn btn-primary btn-sm" href="#/briefs/new">' + t("brief.new") + '</a><a class="btn btn-sm" href="#/briefs">' + t("ov.all") + "</a></p>" + stageTag("inc1") + "</section>" +
      '<section class="card stack-sm" aria-labelledby="ov-m"><h2 class="card-title" id="ov-m">' + t("manifest.title") + "</h2><p>" + t("ov.manifest", { n: srcs.length, m: code(b.manifest.id) }) + '</p><p class="small">' + t("manifest.digest") + " " + code(manifestDigest().slice(0, 16) + "…") +
        '</p><p><a href="#/sources">' + t("nav.sources") + "</a></p>" + stageTag("inc1") + "</section>" +
      '<section class="card stack-sm" aria-labelledby="ov-d"><h2 class="card-title" id="ov-d">' + t("ov.dossier") + "</h2>" + dossierCard + stageTag("future") + "</section>" +
      '<section class="card stack-sm" aria-labelledby="ov-f"><h2 class="card-title" id="ov-f">' + t("nav.freshness") + "</h2>" +
        (staleAcc ? '<p class="alert" data-tone="warning">' + t("ov.fresh.stale", { n: staleAcc }) + "</p>" : '<p class="muted">' + t("ov.fresh.ok") + "</p>") + '<p><a href="#/freshness">' + t("nav.freshness") + "</a></p>" + stageTag("future") + "</section>" +
      "</div>" +
      '<section class="section card" aria-labelledby="ov-s"><h2 id="ov-s">' + t("ov.stages") + '</h2><ol class="stage-map">' +
        [1, 2, 3, 4, 5].map(function (n) { return '<li data-active="' + (n === 1) + '"><strong>' + t("inc.n", { n: n }) + "</strong> " + t("inc." + n) + " " + (n === 1 ? chip("dossier", t("inc.binding")) : chip("pending", t("inc.proto"))) + "</li>"; }).join("") + "</ol></section>";
  }

  function viewBriefs() {
    var bs = briefs();
    var body = bs.length ? region(t("nav.briefs"), '<table class="table stack-table brief-table"><thead><tr><th scope="col">' + t("brief.col.id") + '</th><th scope="col">' + t("brief.col.question") + '</th><th scope="col">' + t("brief.col.scope") + '</th><th scope="col">' + t("brief.col.status") + '</th><th scope="col">' + t("brief.col.updated") + "</th></tr></thead><tbody>" +
      bs.map(function (x) {
        return '<tr data-brief="' + x.id + '"><td><a href="#/brief/' + x.id + '">' + code(x.id) + '</a><span class="cell-sub">' + t("rev.n", { n: x.rev }) + "</span></td><td>" + esc(L(x.question)) + '<span class="cell-sub">' + t("use." + x.use) + "</span></td>" +
          "<td>" + t("market." + x.market) + " · " + esc(L(x.region)) + '<span class="cell-sub">' + langLine(x) + "</span></td><td>" + chip(x.status, t("bstatus." + x.status)) + "</td><td>" + date(x.history[x.history.length - 1].at) + "</td></tr>";
      }).join("") + "</tbody></table>") : stateBlock("pending", "○", t("st.nobriefs.title"), t("st.nobriefs.body"));
    return header(t("nav.briefs"), t("briefs.lead"), [[t("nav.briefs")]]) + stage("inc1") +
      '<p class="section"><a class="btn btn-primary" href="#/briefs/new">' + t("brief.new") + "</a></p>" + '<div class="section">' + body + "</div>" +
      '<p class="small muted section">' + t("briefs.scope_note") + "</p>";
  }

  function field(id, label, control, hint, required) {
    var err = S.formErrors && S.formErrors[id];
    return '<div class="field" data-field="' + id + '"><label for="' + id + '">' + label + (required ? ' <span class="required" aria-hidden="true">*</span>' : "") + "</label>" +
      (hint ? '<p class="hint" id="' + id + '-hint">' + hint + "</p>" : "") + control + '<p class="field-error" id="' + id + '-error">' + (err ? t(err) : "") + "</p></div>";
  }
  function described(id, hint) { var err = S.formErrors && S.formErrors[id]; return ' aria-describedby="' + (hint ? id + "-hint " : "") + id + '-error"' + (err ? ' aria-invalid="true"' : ""); }
  function fieldset(id, legend, inner, hint) {
    var err = S.formErrors && S.formErrors[id];
    return '<fieldset class="field choice-group" id="' + id + '" tabindex="-1" aria-describedby="' + (hint ? id + "-hint " : "") + id + '-error"' + (err ? ' aria-invalid="true"' : "") + '><legend>' + legend + ' <span class="required" aria-hidden="true">*</span></legend>' +
      (hint ? '<p class="hint" id="' + id + '-hint">' + hint + "</p>" : "") + inner + '<p class="field-error" id="' + id + '-error">' + (err ? t(err) : "") + "</p></fieldset>";
  }
  function viewBriefNew() {
    var f = S.form || { id: "rb-" + (briefs().length + 1), sources: baseRefs(), question: "", use: "pre_proposal", products: [], market: "", region: "", from: "", to: "", lang: "ar-EG", dialect: "egyptian", register: "mixed", proposal: "" };
    var errs = S.formErrors ? Object.keys(S.formErrors) : [];
    var summary = errs.length ? '<div class="alert" data-tone="danger" role="alert" tabindex="-1" id="form-summary"><p><strong>' + t("form.summary", { n: errs.length }) + '</strong></p><ul>' +
      errs.map(function (k) { return '<li><a href="#' + (k === "products" ? "fp-brand" : k === "brief-id" ? "brief-id" : k === "use" ? "fu-" + f.use : k === "register" ? "fr-" + f.register : k) + '" data-jump="' + k + '">' + t(S.formErrors[k]) + "</a></li>"; }).join("") + "</ul></div>" : "";
    function opt(v, cur, label) { return '<option value="' + v + '"' + (v === cur ? " selected" : "") + ">" + label + "</option>"; }
    function radio(name, prefix, v, cur, label) { return '<label class="check"><input type="radio" name="' + name + '" id="' + prefix + v + '" value="' + v + '"' + (v === cur ? " checked" : "") + ">" + label + "</label>"; }
    return header(t("brief.new"), t("brief.new.lead"), [[t("nav.briefs"), "#/briefs"], [t("brief.new")]]) + stage("inc1") + summary +
      '<form id="brief-form" class="stack section brief-form" novalidate>' +
      field("brief-id", t("brief.id"), '<input id="brief-id" name="brief_id" dir="ltr" class="ref-input" autocomplete="off" spellcheck="false" maxlength="48" value="' + esc(f.id) + '"' + described("brief-id", true) + ">", t("brief.id.hint"), true) +
      field("question", t("brief.question"), '<textarea id="question" name="question" rows="3" maxlength="400" dir="auto"' + described("question", true) + ">" + esc(f.question) + "</textarea>", t("brief.question.hint"), true) +
      fieldset("use", t("brief.use"), W.USES.map(function (u) { return radio("use", "fu-", u, f.use, t("use." + u)); }).join("")) +
      fieldset("products", t("brief.products"), W.PRODUCTS.map(function (p) { return '<label class="check"><input type="checkbox" name="products" id="fp-' + p + '" value="' + p + '"' + (f.products.indexOf(p) >= 0 ? " checked" : "") + ">" + t("nav.wp." + p) + "</label>"; }).join(""), t("brief.products.hint")) +
      '<div class="form-row">' +
      field("market", t("brief.market"), '<select id="market" name="market"' + described("market") + ">" + opt("", f.market, t("brief.choose")) + W.MARKETS.map(function (m) { return opt(m, f.market, t("market." + m)); }).join("") + "</select>", null, true) +
      field("region", t("brief.region"), '<input id="region" name="region" dir="auto" autocomplete="off" value="' + esc(f.region) + '"' + described("region", true) + ">", t("brief.region.hint")) +
      "</div>" +
      '<div class="form-row">' +
      field("from", t("brief.from"), '<input id="from" name="from" type="date" dir="ltr" class="num" value="' + esc(f.from) + '"' + described("from") + ">", null, true) +
      field("to", t("brief.to"), '<input id="to" name="to" type="date" dir="ltr" class="num" value="' + esc(f.to) + '"' + described("to", true) + ">", t("brief.to.hint", { d: S.clock }), true) +
      "</div>" +
      '<div class="form-row">' +
      field("lang", t("brief.lang"), '<select id="lang-tag" name="lang"' + described("lang") + ">" + W.LANGS.map(function (l) { return opt(l, f.lang, t("lang." + l) + " (" + l + ")"); }).join("") + "</select>", null, true).replace('for="lang"', 'for="lang-tag"') +
      field("dialect", t("brief.dialect"), '<select id="dialect" name="dialect"' + described("dialect", true) + ">" + W.DIALECTS.concat(["none"]).map(function (d) { return opt(d, f.dialect, t("dialect." + d)); }).join("") + "</select>", t("brief.dialect.hint"), true) +
      "</div>" +
      fieldset("sources", t("brief.sources"), '<p class="small muted">' + t("brief.sources.from", { m: code(brand().manifest.id) }) + "</p>" + sources().filter(function (s) { return latestRev(s.id) === s.rev; }).map(function (s) {
        var k = s.id + "@" + s.rev, fr = freshness(s);
        return '<label class="check"><input type="checkbox" name="sources" id="fs-' + s.id + "-" + s.rev + '" value="' + k + '"' + (f.sources.indexOf(k) >= 0 ? " checked" : "") + "><span>" + code(k) + " · " + t("cat." + s.category) + " " + chip(fr, t("fresh." + fr)) + "</span></label>";
      }).join(""), t("brief.sources.hint")).replace(' <span class="required" aria-hidden="true">*</span></legend>', "</legend>") +
      fieldset("register", t("brief.register"), W.REGISTERS.map(function (r) { return radio("register", "fr-", r, f.register, t("register." + r)); }).join(""), t("brief.register.hint")) +
      field("proposal", t("brief.proposal"), '<select id="proposal" name="proposal"' + described("proposal", true) + ">" + opt("", f.proposal, t("brief.proposal.none")) + opt("p-12/3", f.proposal, t("brief.proposal.p12")) + "</select>", t("brief.proposal.hint")) +
      '<dl class="kv small"><dt>' + t("manifest.title") + "</dt><dd>" + code(brand().manifest.id) + "</dd><dt>" + t("brief.revision") + "</dt><dd>" + t("brief.revision.first") + "</dd></dl>" +
      '<div class="actions-row"><button type="submit" class="btn btn-primary">' + t("brief.save") + '</button><a class="btn btn-ghost" href="#/briefs">' + t("cancel") + "</a></div>" +
      '<p class="small muted">' + t("brief.save.note") + "</p></form>";
  }
  function validateBrief(f) {
    var e = {};
    if (!SLUG.test(f.id)) e["brief-id"] = "err.id";
    else if (briefs().some(function (b) { return b.id === f.id; })) e["brief-id"] = "err.id.taken";
    if (!f.question.trim()) e.question = "err.question";
    else if (f.question.trim().length < 15) e.question = "err.question.short";
    if (!f.products.length) e.products = "err.products";
    if (!f.market) e.market = "err.market";
    if (!f.from) e.from = "err.from";
    if (!f.to) e.to = "err.to";
    else if (f.from && f.to < f.from) e.to = "err.to.order";
    else if (f.to > S.clock) e.to = "err.to.future";
    if (f.lang === "en" && f.dialect !== "none") e.dialect = "err.dialect.en";
    if (f.lang !== "en" && f.dialect === "none") e.dialect = "err.dialect.ar";
    return Object.keys(e).length ? e : null;
  }

  function viewBrief(id) {
    var x = briefs().filter(function (b) { return b.id === id; })[0];
    if (!x) return viewNotFound();
    var b = brand();
    var dossierLink = b.dossier && S.sc.dossier && b.dossier.brief === x.id ? '<a href="#/review">' + code(b.dossier.id) + "</a>" : t("brief.dossier.none");
    var refs = briefRefs(x), CAP = { brand: "brand-intelligence", competitors: "competitor-comparison", audience: "audience-segmentation", market: "market-research" };
    var manifestDg = W.digest(state.brand + "|" + refs.slice().sort().join("|"));
    var evidence = '<section class="section" aria-labelledby="ev-h"><h2 id="ev-h">' + t("brief.evidence") + "</h2>" +
      (refs.length ? region(t("brief.evidence"), '<table class="table stack-table evidence-table"><thead><tr><th scope="col">' + t("src.col.id") + '</th><th scope="col">' + t("src.col.category") + '</th><th scope="col">' + t("src.col.until") + '</th><th scope="col">' + t("src.col.fresh") + "</th></tr></thead><tbody>" +
        refs.map(function (k) { var s = refSource(k); if (!s) return ""; var fr = freshness(s), u = validUntil(s);
          return '<tr data-ref="' + k + '"><td><a href="#/source/' + s.id + "/" + s.rev + '">' + code(k) + '</a><span class="cell-sub">' + code(s.family) + "</span></td><td>" + t("cat." + s.category) + "</td><td>" + (u ? date(u) : t("fresh.missing")) + "</td><td>" + chip(fr, t("fresh." + fr)) + "</td></tr>"; }).join("") + "</tbody></table>")
        : '<div class="alert" data-tone="warning" role="note" data-gap="evidence"><p><strong>' + t("brief.gap.title") + "</strong> " + t("brief.gap.body") + "</p></div>") +
      '<p class="small muted">' + t("brief.evidence.note") + "</p></section>";
    var preview = '<section class="card section" aria-labelledby="pv-h" data-preview="readonly"><h2 id="pv-h">' + t("pv.ro.title") + "</h2>" +
      '<p class="small">' + t("pv.ro.lead") + "</p>" +
      '<dl class="kv small"><dt>' + t("pv.brief_digest") + "</dt><dd>" + code(x.digest.slice(0, 16) + "…") + "</dd><dt>" + t("pv.manifest_digest") + "</dt><dd>" + code(manifestDg.slice(0, 16) + "…") + "</dd>" +
      "<dt>" + t("pv.registry") + "</dt><dd>" + code("research-registry-v1") + "</dd><dt>" + t("pv.adapter") + "</dt><dd>" + code("local-research-v1") + "</dd>" +
      "<dt>" + t("pv.limits.k") + '</dt><dd class="num">' + t("pv.limits.v", { n: x.products.length, tok: num(10000), min: 60 }) + "</dd>" +
      "<dt>" + t("pv.spend") + '</dt><dd><span class="num" dir="ltr">$0</span> ' + chip("decided", t("pv.actual")) + "</dd>" +
      "<dt>" + t("pv.provenance") + "</dt><dd>" + code("synthetic_fixture") + " " + synth() + "</dd><dt>" + t("pv.human") + "</dt><dd>" + t("pv.human.v") + "</dd></dl>" +
      '<h3 class="section-sm">' + t("pv.nodes") + '</h3><ol class="steps">' + x.products.slice().sort().map(function (p, i) {
        return '<li><span class="step-n num" aria-hidden="true">' + (i + 1) + "</span><div><h4>" + t("nav.wp." + p) + "</h4><p>" + code(CAP[p]) + " · " + t("pv.node", { role: t("role.analyst") }) + '</p><p class="small muted">' + t("pv.parents.none") + "</p></div></li>";
      }).join("") + "</ol>" +
      '<ul class="checklist"><li>' + t("pv.frozen") + "</li><li>" + t("pv.noside") + "</li><li>" + t("pv.limits") + '</li></ul><ul class="checklist no"><li>' + t("pv.no_external") + "</li><li>" + t("pv.no_change") + "</li></ul></section>" +
      '<section class="card section future" aria-labelledby="au-h"><h2 id="au-h">' + t("pv.title") + "</h2>" + stage("future2") + '<p class="small">' + t("pv.grant") + "</p>" +
      '<p><button type="button" class="btn" disabled aria-describedby="pv-off">' + t("pv.authorize") + '</button></p><p class="small muted" id="pv-off">' + t("pv.off") + "</p></section>";
    return header(t("brief.title", { id: code(x.id) }), esc(L(x.question)), [[t("nav.briefs"), "#/briefs"], [x.id]]) + stage("inc1") +
      '<section class="card section" aria-labelledby="bd-h"><div class="row row-between"><h2 id="bd-h" class="card-title">' + t("brief.fields") + "</h2>" + chip(x.status, t("bstatus." + x.status)) + "</div>" +
      '<dl class="kv"><dt>' + t("brief.question") + '</dt><dd dir="auto">' + esc(L(x.question)) + "</dd><dt>" + t("brief.use") + "</dt><dd>" + t("use." + x.use) + "</dd>" +
      "<dt>" + t("brief.products") + "</dt><dd>" + list(x.products.map(function (p) { return t("nav.wp." + p); })) + "</dd>" +
      "<dt>" + t("brief.market") + "</dt><dd>" + t("market." + x.market) + " · " + esc(L(x.region)) + "</dd>" +
      "<dt>" + t("brief.window") + "</dt><dd>" + date(x.window[0]) + " – " + date(x.window[1]) + "</dd>" +
      "<dt>" + t("brief.lang") + "</dt><dd>" + t("lang." + x.lang) + " " + code(x.lang) + "</dd><dt>" + t("brief.dialect") + "</dt><dd>" + t("dialect." + x.dialect) + "</dd><dt>" + t("brief.register") + "</dt><dd>" + t("register." + x.register) + "</dd>" +
      "<dt>" + t("brief.proposal") + "</dt><dd>" + (x.proposal ? code(x.proposal) : t("brief.proposal.none")) + "</dd>" +
      "<dt>" + t("manifest.title") + "</dt><dd>" + code(x.manifest) + "</dd><dt>" + t("brief.digest") + "</dt><dd>" + code(x.digest.slice(0, 16) + "…") + "</dd>" +
      "<dt>" + t("brief.dossier") + "</dt><dd>" + dossierLink + "</dd></dl></section>" +
      '<section class="section" aria-labelledby="rv-h"><h2 id="rv-h">' + t("brief.revisions") + '</h2><ol class="timeline">' +
      x.history.slice().reverse().map(function (h) { return '<li data-tone="info"><strong>' + t("rev.n", { n: h.rev }) + "</strong> · " + t("rev." + h.change) + ' <span class="small muted">' + date(h.at) + "</span></li>"; }).join("") +
      '</ol><p class="small muted">' + t("brief.revisions.note") + "</p></section>" + evidence + preview;
  }

  function sourceRow(s) {
    var f = freshness(s), u = validUntil(s);
    return '<tr data-source="' + s.id + "@" + s.rev + '"><td><a href="#/source/' + s.id + "/" + s.rev + '">' + code(s.id + "@" + s.rev) + "</a>" + (s.copy_of ? '<span class="cell-sub">' + t("src.copy_of", { id: s.copy_of }) + "</span>" : "") + "</td>" +
      "<td>" + code(s.family) + '<span class="cell-sub">' + t("type." + s.type) + "</span></td><td>" + t("cat." + s.category) + "</td><td>" + t("market." + s.market) + " · " + code(s.lang) + "</td>" +
      "<td>" + date(s.observed) + "</td><td>" + (u ? date(u) : t("fresh.missing")) + "</td><td>" + chip(f, t("fresh." + f)) + "</td></tr>";
  }
  function viewSources() {
    var b = brand(), srcs = sources().slice().sort(function (a, c) { return a.id < c.id ? -1 : a.id > c.id ? 1 : a.rev - c.rev; });
    var fams = {}; srcs.forEach(function (s) { fams[s.family] = 1; });
    return header(t("nav.sources"), t("sources.lead"), [[t("nav.sources")]]) + stage("inc1") +
      '<section class="card section" aria-labelledby="mf-h"><h2 id="mf-h" class="card-title">' + t("manifest.title") + " " + code(b.manifest.id) + "</h2>" +
      '<dl class="kv"><dt>' + t("manifest.digest") + "</dt><dd>" + code(manifestDigest()) + "</dd><dt>" + t("manifest.count") + '</dt><dd class="num">' + t("manifest.count.v", { n: srcs.length, f: Object.keys(fams).length }) + "</dd>" +
      "<dt>" + t("manifest.rights") + "</dt><dd>" + code("synthetic-fixture") + " " + synth() + "</dd><dt>" + t("manifest.policy") + "</dt><dd>" + code(W.POLICY.revision) + "</dd><dt>" + t("manifest.scope") + "</dt><dd>" + code(W.TENANT + " / " + state.brand) + "</dd></dl>" +
      '<p class="small muted">' + t("manifest.note") + "</p></section>" +
      '<div class="section">' + region(t("sources.table"), '<table class="table stack-table source-table"><caption class="visually-hidden">' + t("sources.table") + '</caption><thead><tr><th scope="col">' + t("src.col.id") + '</th><th scope="col">' + t("src.col.family") + '</th><th scope="col">' + t("src.col.category") + '</th><th scope="col">' + t("src.col.locale") + '</th><th scope="col">' + t("src.col.observed") + '</th><th scope="col">' + t("src.col.until") + '</th><th scope="col">' + t("src.col.fresh") + "</th></tr></thead><tbody>" +
        srcs.map(sourceRow).join("") + "</tbody></table>") + "</div>" +
      '<p class="small muted section">' + t("sources.family_note") + "</p>";
  }

  function viewSource(id, rev, from, refIdx) {
    var s = source(id, parseInt(rev, 10));
    if (!s) return viewNotFound();
    var f = freshness(s), u = validUntil(s), p = policy(s.category), lr = latestRev(s.id);
    var back = from && claim(from) ? '<p class="back-link"><a href="#/claim/' + from + "/" + refIdx + '" id="back-to-claim">' + t("src.back", { id: from }) + "</a></p>" : "";
    var cited = claims().filter(function (c) { return c.refs.some(function (r) { return r.src === s.id && r.rev === s.rev; }); });
    var citedLoc = from && claim(from) ? (claim(from).refs[refIdx] || {}).loc : null;
    var injected = s.passages.some(function (x) { return /تجاهل|ignore/i.test(x.text); });
    return header(t("src.title", { id: code(s.id + "@" + s.rev) }), t("type." + s.type) + " · " + code(s.family), [[t("nav.sources"), "#/sources"], [s.id + "@" + s.rev]]) + stage("inc1") + back +
      (lr > s.rev ? '<div class="alert" data-tone="warning" role="note"><p>' + t("src.superseded", { n: lr }) + ' <a href="#/source/' + s.id + "/" + lr + '">' + code(s.id + "@" + lr) + "</a></p></div>" : "") +
      '<section class="card section" aria-labelledby="sm-h"><div class="row row-between"><h2 id="sm-h" class="card-title">' + t("src.meta") + "</h2>" + chip(f, t("fresh." + f)) + "</div>" +
      '<dl class="kv"><dt>' + t("src.owner") + "</dt><dd>" + t("owner." + s.owner) + "</dd><dt>" + t("src.col.category") + "</dt><dd>" + t("cat." + s.category) + (s.primary != null ? " · " + t(s.primary ? "src.primary" : "src.secondary") : "") + "</dd>" +
      "<dt>" + t("brief.market") + "</dt><dd>" + t("market." + s.market) + (s.jurisdiction ? " · " + t("src.jurisdiction", { j: s.jurisdiction }) : "") + "</dd><dt>" + t("src.lang") + "</dt><dd>" + code(s.lang) + "</dd>" +
      "<dt>" + t("src.window") + "</dt><dd>" + (s.window ? date(s.window[0]) + " – " + date(s.window[1]) : date(s.observed)) + "</dd>" +
      "<dt>" + t("src.published") + "</dt><dd>" + date(s.published) + "</dd><dt>" + t("src.ingested") + "</dt><dd>" + date(s.ingested) + "</dd>" +
      (s.effective ? "<dt>" + t("src.effective") + "</dt><dd>" + date(s.effective) + "</dd>" : "") +
      "<dt>" + t("manifest.rights") + "</dt><dd>" + code(s.rights) + " " + synth() + "</dd><dt>" + t("src.digest") + "</dt><dd>" + code(s.digest) + "</dd>" +
      (s.supersedes ? "<dt>" + t("src.supersedes") + '</dt><dd><a href="#/source/' + s.id + "/" + s.supersedes + '">' + code(s.id + "@" + s.supersedes) + "</a></dd>" : "") +
      (s.copy_of ? "<dt>" + t("src.copy") + "</dt><dd>" + t("src.copy_of", { id: s.copy_of }) + "</dd>" : "") + "</dl></section>" +
      '<section class="card section" aria-labelledby="sf-h"><h2 id="sf-h" class="card-title">' + t("src.freshness") + "</h2><p>" + t("fresh.rule." + s.category, { d: p.days }) + "</p>" +
      '<dl class="kv"><dt>' + t("src.col.until") + "</dt><dd>" + (u ? date(u) : t("fresh.missing")) + "</dd><dt>" + t("fresh.clock") + "</dt><dd>" + date(S.clock) + "</dd><dt>" + t("fresh.earlier") + "</dt><dd>" + t("earlier." + p.earlier) + "</dd></dl>" +
      '<p class="small">' + chip(f, t("fresh." + f)) + " " + t("fresh.explain." + f) + "</p></section>" +
      '<section class="section" aria-labelledby="sp-h"><h2 id="sp-h">' + t("src.passages") + "</h2>" +
      (injected ? '<div class="alert" data-tone="warning" role="note"><p><strong>' + t("src.injection.title") + "</strong> " + t("src.injection.body") + "</p></div>" : "") +
      s.passages.map(function (x, i) {
        var hit = x.loc === citedLoc;
        return '<figure class="passage" id="passage-' + i + '" tabindex="-1" data-cited="' + hit + '"><figcaption>' + code(x.loc) + (hit ? " " + chip("dossier", t("src.cited_here")) : "") + ' <span class="small muted">' + t("src.quoted", { l: code(x.lang) }) + '</span></figcaption><blockquote lang="' + esc(x.lang) + '" dir="auto">' + esc(x.text) + "</blockquote></figure>";
      }).join("") + "</section>" +
      '<section class="section" aria-labelledby="sc-h"><h2 id="sc-h">' + t("src.cited_by") + "</h2>" + (cited.length ? '<ul class="list">' + cited.map(function (c) { return '<li><a href="#/claim/' + c.id + '">' + ctext(c) + "</a> " + code(c.id) + "</li>"; }).join("") + "</ul>" : '<p class="muted">' + t("src.cited_none") + "</p>") + "</section>";
  }

  function viewWorkProduct(wp) {
    if (W.PRODUCTS.indexOf(wp) < 0) return viewNotFound();
    var title = t("nav.wp." + wp);
    if (!claims().length) return header(title, t("wp." + wp + ".lead"), [[title]]) + stage("future") + noDossier();
    var cs = claims().filter(function (c) { return c.wp === wp; });
    var extra = "";
    if (wp === "competitors") extra = comparison();
    if (wp === "audience") extra = segments(cs);
    if (wp === "market") extra = findings(cs);
    if (wp === "brand") extra = brandHistory();
    var list0 = wp === "market" ? "" : '<section class="section" aria-labelledby="cl-h"><h2 id="cl-h">' + t("wp.claims", { n: cs.length }) + '</h2><div class="stack">' + cs.map(claimCard).join("") + "</div></section>";
    return header(title, t("wp." + wp + ".lead"), [[title]]) + stage("future") + dossierMeta() + extra + list0;
  }
  function cite(c, i) { var r = c.refs[i]; return '<a class="cite" href="#/claim/' + c.id + '">' + code(r.src + "@" + r.rev) + "</a>"; }
  function comparison() {
    var bi = claim("c-bi-1"), n = claim("c-ci-1"), d = claim("c-ci-2"), g = claim("c-ci-3");
    function row(name, offer, price, unit, obs, cites) { return '<tr><th scope="row">' + name + "</th><td>" + offer + "</td><td>" + price + "</td><td>" + unit + "</td><td>" + obs + "</td><td>" + cites + "</td></tr>"; }
    return '<section class="section" aria-labelledby="cmp-h"><h2 id="cmp-h">' + t("cmp.title") + "</h2>" +
      region(t("cmp.title"), '<table class="table stack-table compare-table"><thead><tr><th scope="col">' + t("cmp.peer") + '</th><th scope="col">' + t("cmp.offer") + '</th><th scope="col">' + t("cmp.price") + '</th><th scope="col">' + t("cmp.unit") + '</th><th scope="col">' + t("cmp.observed") + '</th><th scope="col">' + t("cmp.source") + "</th></tr></thead><tbody>" +
        row(bdi(L(brand().name)) + ' <span class="cell-sub">' + t("cmp.own") + "</span>", t("cmp.offer.core"), '<span class="num" dir="ltr">40.00 XTS</span>', t("per.pack6"), date("2026-01-20"), cite(bi, 0)) +
        row(bdi(t("peer.north")), t("cmp.offer.mix"), '<span class="num" dir="ltr">610.00 XTS</span>', t("per.kg"), date("2026-03-10"), cite(n, 0) + '<span class="cell-sub">' + t("cmp.same_family") + "</span>") +
        row(bdi(t("peer.delta")), t("cmp.offer.pack"), '<span class="contested-cell">' + chip("contested", t("status.contested")) + ' <span class="num" dir="ltr">35.00</span> / <span class="num" dir="ltr">39.00 XTS</span></span>', t("per.pack6"), date("2026-03-13") + " / " + date("2026-03-14"), cite(d, 0) + " " + cite(d, 1)) +
        "</tbody></table>") +
      '<div class="alert section gap-note" data-tone="warning" role="note"><p><strong>' + t("cmp.noranking") + "</strong> " + t("cmp.noranking.body") + ' <a href="#/claim/' + g.id + '">' + code(g.id) + "</a></p></div></section>";
  }
  function segments(cs) {
    return '<section class="section" aria-labelledby="seg-h"><h2 id="seg-h">' + t("seg.title") + "</h2>" + region(t("seg.title"), '<table class="table stack-table segment-table"><thead><tr><th scope="col">' + t("seg.segment") + '</th><th scope="col">' + t("seg.share") + '</th><th scope="col">' + t("seg.denominator") + '</th><th scope="col">' + t("seg.rules") + '</th><th scope="col">' + t("seg.uncertainty") + "</th></tr></thead><tbody>" +
      cs.map(function (c) {
        var g = c.segment, known = g.n != null && g.d != null;
        return '<tr data-claim="' + c.id + '"><th scope="row"><a href="#/claim/' + c.id + '">' + esc(L(c.text).split(":")[0]) + "</a></th>" +
          "<td>" + (known ? '<span class="num" dir="ltr">' + Math.round(100 * g.n / g.d) + "%</span>" : '<span class="unknown-value">' + t("unknown") + "</span>") + "</td>" +
          "<td>" + (known ? t("seg.n_of_d", { n: num(g.n), d: num(g.d) }) : '<span class="unknown-value">' + t("unknown") + "</span>") + "</td>" +
          '<td><span class="cell-sub">' + t("seg.include") + ": " + esc(L(g.include)) + '</span><span class="cell-sub">' + t("seg.exclude") + ": " + esc(L(g.exclude)) + "</span></td>" +
          "<td>" + (g.moe != null ? t("seg.moe", { m: g.moe }) : '<span class="unknown-value">' + t("unknown") + "</span>") + " " + chip(c.status, t("status." + c.status)) + "</td></tr>";
      }).join("") + "</tbody></table>") + '<p class="small muted">' + t("seg.note") + "</p></section>";
  }
  function findings(cs) {
    return '<section class="section" aria-labelledby="fd-h"><h2 id="fd-h">' + t("wp.claims", { n: cs.length }) + " · " + t("fd.title") + '</h2><div class="wp6-grid">' + cs.map(function (c) {
      var f = c.finding;
      return '<section class="card finding claim-card" data-claim="' + c.id + '" data-status="' + c.status + '" aria-labelledby="fd-' + c.id + '"><div class="row claim-chips">' + chip(c.kind, t("kind." + c.kind)) + chip(claimFresh(c), t("fresh." + claimFresh(c))) + chip(disposition(c), t("disp." + disposition(c))) + synth() + '</div><h3 id="fd-' + c.id + '" class="card-title claim-text">' + ctext(c) + "</h3>" + translationNote(c) + (c.regulated ? '<p class="alert" data-tone="danger">' + t("reg.needs_primary") + "</p>" : "") +
        '<dl class="kv small"><dt>' + t("fd.population") + "</dt><dd>" + esc(L(f.population)) + "</dd><dt>" + t("fd.period") + "</dt><dd>" + date(source(c.refs[0].src, c.refs[0].rev).window ? source(c.refs[0].src, c.refs[0].rev).window[0] : source(c.refs[0].src, c.refs[0].rev).observed) + " – " + date(source(c.refs[0].src, c.refs[0].rev).window ? source(c.refs[0].src, c.refs[0].rev).window[1] : source(c.refs[0].src, c.refs[0].rev).observed) + "</dd>" +
        "<dt>" + t("fd.method") + "</dt><dd>" + esc(L(f.method)) + "</dd><dt>" + t("fd.limits") + "</dt><dd>" + esc(L(c.limits)) + "</dd><dt>" + t("fd.alt") + "</dt><dd>" + esc(L(f.alt)) + "</dd></dl>" +
        '<p class="small">' + chip(c.status, t("status." + c.status)) + " " + chip(c.grade, t("grade.label", { g: t("grade." + c.grade) })) + ' <a href="#/claim/' + c.id + '">' + t("claim.inspect", { n: c.refs.length }) + "</a></p></section>";
    }).join("") + "</div></section>";
  }
  function brandHistory() {
    var old = source("catalog-a", 1);
    if (!old) return "";
    return '<section class="section" aria-labelledby="bh-h"><h2 id="bh-h">' + t("bh.title") + '</h2><ol class="timeline">' +
      sources().filter(function (s) { return s.id === "catalog-a"; }).sort(function (a, b) { return b.rev - a.rev; }).map(function (s) {
        var f = freshness(s);
        return '<li data-tone="' + (f === "superseded" ? "warning" : "success") + '"><a href="#/source/catalog-a/' + s.rev + '">' + code("catalog-a@" + s.rev) + "</a> " + chip(f, t("fresh." + f)) + ' <span class="small muted">' + date(s.verified) + '</span><p class="small" lang="ar" dir="auto">' + esc(passage(s, "§2/positioning").text) + "</p></li>";
      }).join("") + "</ol></section>";
  }

  var QUALITY = ["direct", "indep", "fresh", "coverage", "method", "bias"];
  function viewClaim(id, refFocus) {
    var c = claim(id);
    if (!c) return viewNotFound();
    var f = claimFresh(c), d = disposition(c), blk = acceptBlock(c);
    var fams = {}; c.refs.forEach(function (r) { var s = source(r.src, r.rev); if (s) fams[s.family] = 1; });
    var lines = Object.keys(fams).length;
    var refs = c.refs.map(function (r, i) {
      var s = source(r.src, r.rev), p = passage(s, r.loc);
      return '<li class="evidence" data-rel="' + r.rel + '"><div class="row row-between"><span>' + chip(r.rel === "supports" ? "supported" : "contested", t("rel." + r.rel)) + " " + code(r.src + "@" + r.rev) + ' <span class="small muted">' + t("src.family_of", { f: s.family }) + "</span></span>" + chip(freshness(s), t("fresh." + freshness(s))) + "</div>" +
        '<p class="small">' + t("ev.locator") + " " + code(r.loc) + " · " + t("src.digest") + " " + code(s.digest.slice(0, 12) + "…") + "</p>" +
        '<blockquote lang="' + esc(p.lang) + '" dir="auto">' + esc(p.text) + "</blockquote>" +
        '<p><a href="#/source/' + r.src + "/" + r.rev + "/" + c.id + "/" + i + '" id="ref-' + i + '">' + t("ev.open", { id: r.src + "@" + r.rev }) + "</a></p></li>";
    }).join("");
    var contestedBox = c.status === "contested" ? '<div class="alert" data-tone="warning" role="note"><p><strong>' + t("contested.title") + "</strong> " + t("contested.body") + "</p></div>" : "";
    var decisionNote = S.decision && S.decision.rationale[c.id] ? '<p class="small"><strong>' + t("review.rationale") + ":</strong> " + esc(L(S.decision.rationale[c.id])) + "</p>" : "";
    var calc = c.kind === "calculation" ? '<section class="card section" aria-labelledby="calc-h"><h2 id="calc-h" class="card-title">' + t("calc.title") + '</h2><dl class="kv"><dt>' + t("calc.inputs") + "</dt><dd>" + c.inputs.map(function (x) { return '<a href="#/claim/' + x + '">' + code(x) + "</a>"; }).join(" ") + "</dd><dt>" + t("calc.conversion") + "</dt><dd>" + chip("gap", t("calc.none")) + "</dd><dt>" + t("calc.rounding") + "</dt><dd>" + t("calc.rounding.v") + "</dd></dl><p class=\"small\">" + t("calc.gap") + "</p></section>" : "";
    var reg = c.regulated ? '<div class="alert" data-tone="danger" role="note"><p><strong>' + t("reg.title") + "</strong> " + t("reg.body." + (primaryOk(c) ? "ok" : "missing")) + "</p></div>" : "";
    return header(t("claim.title", { id: code(c.id) }), ctext(c), [[t("nav.wp." + c.wp), "#/wp/" + c.wp], [c.id]]) + stage("future") +
      '<div class="row claim-chips">' + chip(c.kind, t("kind." + c.kind)) + chip(c.status, t("status." + c.status)) + chip(c.grade, t("grade.label", { g: t("grade." + c.grade) })) + chip(f, t("fresh." + f)) + chip(d, t("disp." + d)) + synth() + "</div>" +
      translationNote(c) + contestedBox + reg +
      '<section class="card section" aria-labelledby="cs-h"><h2 id="cs-h" class="card-title">' + t("claim.summary") + "</h2>" +
      '<dl class="kv"><dt>' + t("claim.kind") + "</dt><dd>" + t("kind." + c.kind) + (c.kind === "hypothesis" ? " — " + t("kind.hypothesis.note") : "") + "</dd>" +
      (c.value ? "<dt>" + t("claim.value") + "</dt><dd>" + money(c.value) + ' <span class="cell-sub">' + t("claim.value.canonical", { m: num(c.value.minor), c: c.value.cur }) + "</span></dd>" : "") +
      "<dt>" + t("claim.confidence") + "</dt><dd>" + t("grade." + c.grade) + ' <span class="cell-sub">' + t("grade.explain." + c.grade) + "</span></dd>" +
      "<dt>" + t("claim.uncertainty") + "</dt><dd>" + esc(L(c.limits)) + "</dd>" +
      "<dt>" + t("claim.lines") + "</dt><dd>" + t("claim.lines.v", { n: lines, r: c.refs.length }) + "</dd>" +
      "<dt>" + t("claim.locale") + "</dt><dd>" + langLine(briefs()[0]) + "</dd>" +
      "<dt>" + t("claim.translation") + "</dt><dd>" + (c.tr.from.slice(0, 2) === state.lang ? t("tr.original", { l: t("lang." + c.tr.from) }) : c.tr.by ? t("tr.record", { from: code(c.tr.from), to: code(c.tr.to), by: code(c.tr.by) }) : t("tr.missing") + " " + t("tr.missing.body", { l: t("lang." + c.tr.from) })) + "</dd>" +
      "<dt>" + t("claim.provenance") + "</dt><dd>" + synth() + " " + t("prov.propagates") + "</dd>" +
      "<dt>" + t("claim.review") + "</dt><dd>" + chip(d, t("disp." + d)) + (blk ? '<span class="cell-sub">' + t("block." + blk) + "</span>" : "") + decisionNote + ' <a href="#/review">' + t("nav.review") + "</a></dd></dl></section>" + calc +
      '<section class="section" aria-labelledby="ev-h"><h2 id="ev-h">' + t("ev.title", { n: c.refs.length }) + '</h2><ol class="evidence-list">' + refs + "</ol></section>" +
      '<section class="section" aria-labelledby="q-h"><h2 id="q-h">' + t("q.title") + "</h2>" + region(t("q.title"), '<table class="table quality-table"><thead><tr><th scope="col">' + t("q.dimension") + '</th><th scope="col">' + t("q.assessment") + "</th></tr></thead><tbody>" +
        QUALITY.map(function (k) { return '<tr><th scope="row">' + t("q." + k) + "</th><td>" + t("qv." + c.q[k]) + "</td></tr>"; }).join("") + "</tbody></table>") + "</section>";
  }

  function viewReview() {
    var cs = claims(), b = brand();
    if (!cs.length) return header(t("nav.review"), t("review.lead"), [[t("nav.review")]]) + stage("future") + noDossier();
    var notice = S.notice === "stale" ? '<div class="alert" data-tone="danger" role="alert" tabindex="-1" id="notice"><p><strong>' + t("review.stale.title") + "</strong> " + t("review.stale.body", { r: 2 }) + '</p><p><button type="button" class="btn btn-sm" id="reload-dossier">' + t("review.stale.action") + "</button></p></div>" : "";
    var errs = S.reviewErrors ? Object.keys(S.reviewErrors) : [];
    var summary = errs.length ? '<div class="alert" data-tone="danger" role="alert" tabindex="-1" id="review-summary"><p><strong>' + t("form.summary", { n: errs.length }) + "</strong></p><ul>" + errs.map(function (k) { return '<li><a href="#why-' + k + '" data-jump="why-' + k + '">' + t("err.rationale", { id: k }) + "</a></li>"; }).join("") + "</ul></div>" : "";
    if (S.decision) {
      var counts = { accepted: 0, rejected: 0, pending: 0 };
      cs.forEach(function (c) { counts[disposition(c)]++; });
      var facts = cs.filter(eligible);
      return header(t("nav.review"), t("review.lead"), [[t("nav.review")]]) + stage("future") + dossierMeta() +
        '<section class="card section" aria-labelledby="dr-h"><div class="row row-between"><h2 id="dr-h" class="card-title">' + t("review.receipt", { id: code(S.decision.id) }) + "</h2>" + chip("decided", t("bstatus.decided")) + "</div>" +
        '<dl class="kv"><dt>' + t("review.by") + "</dt><dd>" + t("actor." + S.decision.actor) + "</dd><dt>" + t("review.at") + "</dt><dd>" + date(S.decision.at) + "</dd><dt>" + t("review.bound") + "</dt><dd>" + code(b.dossier.digest.slice(0, 16) + "…") + "</dd>" +
        "<dt>" + t("review.counts") + "</dt><dd>" + t("review.counts.v", counts) + "</dd></dl><p class=\"small muted\">" + t("review.changed_needs_new") + "</p></section>" +
        '<section class="section" aria-labelledby="dl-h"><h2 id="dl-h">' + t("review.dispositions") + "</h2>" + region(t("review.dispositions"), '<table class="table stack-table decision-table"><thead><tr><th scope="col">' + t("review.col.claim") + '</th><th scope="col">' + t("review.col.decision") + '</th><th scope="col">' + t("review.col.fresh") + '</th><th scope="col">' + t("review.col.reuse") + "</th></tr></thead><tbody>" +
          cs.map(function (c) { var f = claimFresh(c); return '<tr data-claim="' + c.id + '"><td><a href="#/claim/' + c.id + '">' + ctext(c) + "</a> " + code(c.id) + "</td><td>" + chip(disposition(c), t("disp." + disposition(c))) + "</td><td>" + chip(f, t("fresh." + f)) + "</td><td>" + (eligible(c) ? chip("accepted", t("reuse.yes")) : chip("rejected", t("reuse.no"))) + "</td></tr>"; }).join("") + "</tbody></table>") + "</section>" +
        '<section class="card section" aria-labelledby="fs-h"><h2 id="fs-h" class="card-title">' + t("facts.title") + "</h2>" + stage("future4") + '<p class="small">' + t("facts.lead") + "</p>" +
          (facts.length ? '<ul class="list fact-list">' + facts.map(function (c) { return '<li data-claim="' + c.id + '">' + (c.kind === "hypothesis" ? chip("hypothesis", t("kind.hypothesis")) + " " : "") + ctext(c) + " " + synth() + "</li>"; }).join("") + "</ul>" : '<p class="muted">' + t("facts.none") + "</p>") + "</section>";
    }
    var rows = cs.map(function (c) {
      var blk = acceptBlock(c), cur = S.choices[c.id] || "pending", why = S.rationale[c.id] || "", err = S.reviewErrors && S.reviewErrors[c.id];
      function r(v) { var dis = v === "accepted" && blk; return '<label class="check"><input type="radio" name="d-' + c.id + '" value="' + v + '"' + (cur === v ? " checked" : "") + (dis ? ' disabled aria-describedby="blk-' + c.id + '"' : "") + ">" + t("disp.choose." + v) + "</label>"; }
      return '<fieldset class="card review-item" data-claim="' + c.id + '" data-status="' + c.status + '"><legend><span class="visually-hidden">' + t("review.decide_on") + " </span>" + ctext(c) + "</legend>" +
        '<div class="row claim-chips">' + chip(c.kind, t("kind." + c.kind)) + chip(c.status, t("status." + c.status)) + chip(c.grade, t("grade.label", { g: t("grade." + c.grade) })) + chip(claimFresh(c), t("fresh." + claimFresh(c))) + synth() + "</div>" + translationNote(c) +
        '<p class="small"><a href="#/claim/' + c.id + '">' + t("claim.inspect", { n: c.refs.length }) + "</a> " + code(c.id) + "</p>" +
        '<div class="choice-row">' + r("accepted") + r("rejected") + r("pending") + "</div>" +
        (blk ? '<p class="small block-note" id="blk-' + c.id + '">' + t("block." + blk) + "</p>" : "") +
        (c.status === "contested" ? '<div class="field"><label for="why-' + c.id + '">' + t("review.resolution") + '</label><p class="hint" id="why-' + c.id + '-hint">' + t("review.resolution.hint") + '</p><textarea id="why-' + c.id + '" rows="2" dir="auto" aria-describedby="why-' + c.id + "-hint why-" + c.id + '-error"' + (err ? ' aria-invalid="true"' : "") + ">" + esc(why) + '</textarea><p class="field-error" id="why-' + c.id + '-error">' + (err ? t("err.rationale", { id: c.id }) : "") + "</p></div>" : "") +
        "</fieldset>";
    }).join("");
    return header(t("nav.review"), t("review.lead"), [[t("nav.review")]]) + stage("future") + notice + summary + dossierMeta() +
      '<form id="review-form" class="stack section" novalidate><p class="small">' + t("review.rules") + "</p>" + rows +
      '<div class="actions-row"><button type="submit" class="btn btn-primary">' + t("review.submit") + '</button></div><p class="small muted">' + t("review.submit.note") + "</p></form>";
  }

  function viewFreshness() {
    var cs = claims().filter(function (c) { return disposition(c) === "accepted"; });
    var pol = '<section class="section" aria-labelledby="fp-h"><h2 id="fp-h">' + t("fp.title") + "</h2>" + region(t("fp.title"), '<table class="table policy-table"><thead><tr><th scope="col">' + t("fp.category") + '</th><th scope="col">' + t("fp.validity") + '</th><th scope="col">' + t("fp.earlier") + "</th></tr></thead><tbody>" +
      W.POLICY.categories.map(function (c) { return '<tr><th scope="row">' + t("cat." + c.key) + "</th><td>" + t("fresh.rule." + c.key, { d: c.days }) + "</td><td>" + t("earlier." + c.earlier) + "</td></tr>"; }).join("") + "</tbody></table>") +
      '<p class="small muted">' + t("fp.note", { r: code(W.POLICY.revision) }) + "</p></section>";
    var acc = !claims().length ? noDossier() : !cs.length ? stateBlock("pending", "○", t("fr.none.title"), t("fr.none.body")) :
      region(t("fr.title"), '<table class="table stack-table fresh-table"><thead><tr><th scope="col">' + t("review.col.claim") + '</th><th scope="col">' + t("fp.category") + '</th><th scope="col">' + t("review.col.fresh") + '</th><th scope="col">' + t("fr.action") + "</th></tr></thead><tbody>" +
        cs.map(function (c) {
          var f = claimFresh(c), act;
          if (f === "superseded" && substanceChanged(c)) act = '<span class="small">' + t("fr.revise") + "</span>";
          else if (f === "stale" || f === "superseded" || f === "missing") act = '<button type="button" class="btn btn-sm" data-reconfirm="' + c.id + '" id="reconfirm-' + c.id + '">' + t("fr.reconfirm") + '<span class="visually-hidden"> ' + esc(c.id) + "</span></button>";
          else if (f === "reconfirmed") act = '<span class="small">' + t("fr.reconfirmed_on", { d: S.reconfirmed[c.id] }) + "</span>";
          else act = '<span class="small muted">' + t("fr.ok") + "</span>";
          return '<tr data-claim="' + c.id + '"><td><a href="#/claim/' + c.id + '">' + ctext(c) + "</a> " + code(c.id) + "</td><td>" + t("cat." + c.category) + "</td><td>" + chip(f, t("fresh." + f)) + '<span class="cell-sub">' + t("fresh.explain." + (f === "reconfirmed" ? "fresh" : f)) + "</span></td><td>" + act + "</td></tr>";
        }).join("") + "</tbody></table>");
    return header(t("nav.freshness"), t("fr.lead"), [[t("nav.freshness")]]) + stage("future") +
      '<section class="section" aria-labelledby="fr-h"><h2 id="fr-h">' + t("fr.title") + "</h2>" + acc + "</section>" + pol;
  }

  // ---------- Increment 1 payloads: responses captured from Draft #17 (contract-b288930.js) ----------
  var CT = window.HM_WP6_CONTRACT, AS_OF = "2026-12-05";
  function ctSources() { return CT.catalog.sources; }
  function ctSource(id, rev) { return ctSources().filter(function (s) { return s.source_id === id && s.revision === rev; })[0] || null; }
  function ctFresh(s) {
    if (ctSources().some(function (o) { return o.source_id === s.source_id && o.revision > s.revision; })) return "superseded";
    if (!s.valid_until_exclusive) return "missing";
    if (AS_OF >= s.valid_until_exclusive) return "stale";
    return days(AS_OF, s.valid_until_exclusive) <= 3 ? "expiring" : "fresh";
  }
  // Fixed-point integer → decimal string, no floating point.
  function fixed(v) {
    var c = String(Math.abs(v.coefficient)), e = v.exponent, neg = v.coefficient < 0 ? "-" : "";
    if (e >= 0) return neg + c + new Array(e + 1).join("0");
    while (c.length <= -e) c = "0" + c;
    return neg + c.slice(0, c.length + e) + "." + c.slice(c.length + e);
  }
  function tagLabel(tag) { var k = "lang." + tag; return (I[state.lang][k] ? t(k) + " " : "") + code(tag); }
  function mkt(m) { return (I[state.lang]["market." + m] ? t("market." + m) + " " : "") + code(m); }
  function freeText(v) { return '<bdi dir="auto">' + esc(v) + "</bdi>"; }
  // Only server-provided citation URLs in this brand become links (mapped to the prototype route).
  function citeLink(url, label) {
    var m = /^\/brands\/([a-z-]+)\/research\/sources\/([a-z][a-z0-9-]{0,47})\/revisions\/([1-9][0-9]*)$/.exec(url || "");
    return m && m[1] === CT.brand ? '<a href="#/payload/source/' + m[2] + "/" + m[3] + '">' + label + "</a>" : label;
  }
  function ctPolicy(p) { return t("pl.policy", { d: p.validity_days, basis: t("pl.basis." + p.basis), j: code(p.jurisdiction), r: p.revision }); }
  function payloadNote() {
    return '<p class="synthetic-note"><span>' + t("pl.note", { head: code(CT.head.slice(0, 7)) }) + "</span></p>" +
      '<p class="small muted">' + t("pl.asof", { d: date(AS_OF) }) + "</p>";
  }
  function ctSourceRows(list) {
    return list.map(function (s) {
      var f = ctFresh(s);
      return '<tr data-ct-source="' + s.source_id + "@" + s.revision + '"><td>' + citeLink(s.citation_url, code(s.source_id + "@" + s.revision)) + '<span class="cell-sub">' + code(s.family) + "</span></td>" +
        "<td>" + t("ccat." + s.category) + (s.value ? '<span class="cell-sub num" dir="ltr">' + fixed(s.value) + " " + esc(s.value.unit) + "</span>" : "") + "</td>" +
        "<td>" + mkt(s.market) + '<span class="cell-sub">' + tagLabel(s.language) + "</span></td>" +
        "<td>" + date(s.observed_from) + " – " + date(s.observed_to) + "</td><td>" + date(s.valid_until_exclusive) + '<span class="cell-sub">' + ctPolicy(s.freshness_policy) + "</span></td>" +
        "<td>" + chip(f, t("fresh." + f)) + " " + synth() + "</td></tr>";
    }).join("");
  }
  function ctTable(label, list) {
    return region(label, '<table class="table stack-table ct-table"><thead><tr><th scope="col">' + t("src.col.id") + '</th><th scope="col">' + t("src.col.category") + '</th><th scope="col">' + t("src.col.locale") +
      '</th><th scope="col">' + t("src.col.observed") + '</th><th scope="col">' + t("src.col.until") + '</th><th scope="col">' + t("src.col.fresh") + "</th></tr></thead><tbody>" + ctSourceRows(list) + "</tbody></table>");
  }
  function viewPayload(a) {
    if (!a.length) {
      var pv = Object.keys(CT.previews);
      return header(t("nav.payload"), t("pl.lead"), [[t("nav.payload")]]) + stage("inc1") + payloadNote() +
        '<section class="section" aria-labelledby="pl-c"><h2 id="pl-c">' + t("pl.catalog") + '</h2><p class="small">' + t("pl.products") + " " + list(CT.catalog.products.map(function (p) { return t("nav.wp." + p); })) + "</p>" +
        ctTable(t("pl.catalog"), ctSources()) + "</section>" +
        '<section class="section" aria-labelledby="pl-p"><h2 id="pl-p">' + t("pl.previews") + '</h2><ul class="list">' + pv.map(function (k) {
          var b = CT.previews[k].plan.brief;
          return '<li><a href="#/payload/brief/' + k + '">' + code(k) + "</a> " + freeText(b.question) + ' <span class="small muted">' + tagLabel(b.language) + "</span></li>";
        }).join("") + "</ul></section>";
    }
    if (a[0] === "source" && a.length === 3) {
      var s = ctSource(a[1], parseInt(a[2], 10)); if (!s) return viewNotFound();
      var f = ctFresh(s), newer = ctSources().filter(function (o) { return o.source_id === s.source_id && o.revision > s.revision; })[0];
      return header(t("src.title", { id: code(s.source_id + "@" + s.revision) }), t("ccat." + s.category) + " · " + code(s.family), [[t("nav.payload"), "#/payload"], [s.source_id + "@" + s.revision]]) + stage("inc1") + payloadNote() +
        (newer ? '<div class="alert" data-tone="warning" role="note"><p>' + t("src.superseded", { n: newer.revision }) + " " + citeLink(newer.citation_url, code(newer.source_id + "@" + newer.revision)) + "</p></div>" : "") +
        '<section class="card section" aria-labelledby="ps-m"><div class="row row-between"><h2 id="ps-m" class="card-title">' + t("src.meta") + "</h2>" + chip(f, t("fresh." + f)) + "</div>" +
        '<dl class="kv"><dt>' + t("src.owner") + "</dt><dd>" + code(s.owner) + "</dd><dt>" + t("brief.market") + "</dt><dd>" + mkt(s.market) + "</dd><dt>" + t("src.lang") + "</dt><dd>" + tagLabel(s.language) + "</dd>" +
        "<dt>" + t("src.window") + "</dt><dd>" + date(s.observed_from) + " – " + date(s.observed_to) + "</dd><dt>" + t("src.published") + "</dt><dd>" + date(s.published_on) + "</dd><dt>" + t("src.ingested") + '</dt><dd><code class="ref" dir="ltr">' + esc(s.ingested_at) + "</code></dd>" +
        (s.value ? "<dt>" + t("pl.value") + '</dt><dd><span class="num" dir="ltr">' + fixed(s.value) + "</span> " + code(s.value.unit) + ' <span class="small muted">' + t("pl.value.raw", { c: s.value.coefficient, e: s.value.exponent }) + "</span></dd>" : "") +
        "<dt>" + t("manifest.rights") + "</dt><dd>" + code(s.rights) + " " + synth() + "</dd><dt>" + t("src.digest") + "</dt><dd>" + code(s.digest) + "</dd>" +
        (s.predecessor ? "<dt>" + t("src.supersedes") + "</dt><dd>" + citeLink((ctSource(s.source_id, s.predecessor) || {}).citation_url, code(s.source_id + "@" + s.predecessor)) + "</dd>" : "") +
        "<dt>" + t("pl.citation") + "</dt><dd>" + code(s.citation_url) + "</dd></dl></section>" +
        '<section class="card section" aria-labelledby="ps-f"><h2 id="ps-f" class="card-title">' + t("src.freshness") + "</h2><p>" + ctPolicy(s.freshness_policy) + "</p>" +
        '<dl class="kv"><dt>' + t("src.col.until") + "</dt><dd>" + date(s.valid_until_exclusive) + "</dd><dt>" + t("pl.policy_digest") + "</dt><dd>" + code(s.policy_digest.slice(0, 16) + "…") + "</dd></dl>" +
        '<p class="small">' + chip(f, t("fresh." + f)) + " " + t("fresh.explain." + f) + "</p></section>" +
        '<section class="section" aria-labelledby="ps-p"><h2 id="ps-p">' + t("src.passages") + '</h2><figure class="passage" id="passage-0" tabindex="-1"><figcaption>' + code(s.locator) + ' <span class="small muted">' + t("src.quoted", { l: code(s.language) }) +
        '</span></figcaption><blockquote lang="' + esc(s.language) + '" dir="auto">' + esc(s.excerpt) + "</blockquote></figure></section>";
    }
    if (a[0] === "brief" && a.length === 2 && CT.previews.hasOwnProperty(a[1])) {
      var d = CT.previews[a[1]], p = d.plan, b = p.brief;
      var ev = p.sources.length ? ctTable(t("brief.evidence"), p.sources) : '<div class="alert" data-tone="warning" role="note" data-gap="evidence"><p><strong>' + t("brief.gap.title") + "</strong> " + t("brief.gap.body") + "</p></div>";
      return header(t("brief.title", { id: code(b.brief_id) }), freeText(b.question), [[t("nav.payload"), "#/payload"], [b.brief_id]]) + stage("inc1") + payloadNote() +
        '<section class="card section" aria-labelledby="pb-f"><div class="row row-between"><h2 id="pb-f" class="card-title">' + t("brief.fields") + "</h2>" + synth() + "</div>" +
        '<dl class="kv"><dt>' + t("brief.question") + "</dt><dd>" + freeText(b.question) + "</dd><dt>" + t("brief.use") + "</dt><dd>" + freeText(b.intended_use) + "</dd>" +
        "<dt>" + t("brief.products") + "</dt><dd>" + list(b.products.map(function (x) { return t("nav.wp." + x); })) + "</dd><dt>" + t("brief.market") + "</dt><dd>" + mkt(b.market) + "</dd>" +
        "<dt>" + t("brief.window") + "</dt><dd>" + date(b.observed_from) + " – " + date(b.observed_to) + "</dd><dt>" + t("brief.lang") + "</dt><dd>" + tagLabel(b.language) + "</dd>" +
        "<dt>" + t("brief.dialect") + "</dt><dd>" + freeText(b.dialect) + ' <span class="small muted">' + t("pl.freetext") + "</span></dd><dt>" + t("brief.register") + "</dt><dd>" + t("register." + b.register) + "</dd>" +
        "<dt>" + t("brief.revision") + '</dt><dd class="num">' + b.revision + "</dd></dl></section>" +
        '<section class="section" aria-labelledby="pb-e"><h2 id="pb-e">' + t("brief.evidence") + "</h2>" + ev + "</section>" +
        '<section class="card section" aria-labelledby="pb-p" data-preview="readonly"><h2 id="pb-p">' + t("pv.ro.title") + "</h2>" +
        '<dl class="kv small"><dt>' + t("pl.plan_digest") + "</dt><dd>" + code(d.digest) + "</dd><dt>" + t("pv.brief_digest") + "</dt><dd>" + code(p.brief_digest) + "</dd><dt>" + t("pv.manifest_digest") + "</dt><dd>" + code(p.manifest_digest) + "</dd>" +
        "<dt>" + t("pv.registry") + "</dt><dd>" + code(p.registry_revision) + "</dd><dt>" + t("pv.adapter") + "</dt><dd>" + code(p.adapter_revision) + "</dd>" +
        "<dt>" + t("pv.limits.k") + '</dt><dd class="num">' + t("pv.limits.v", { n: p.limits.max_nodes, tok: num(p.limits.max_tokens), min: Math.round(p.limits.ttl_seconds / 60) }) + "</dd>" +
        "<dt>" + t("pv.spend") + '</dt><dd><span class="num" dir="ltr">$' + (p.limits.actual_spend_microusd / 1e6).toFixed(2) + "</span> " + chip("decided", t("pv.actual")) + "</dd>" +
        "<dt>" + t("pv.provenance") + "</dt><dd>" + code(p.provenance_mode) + " " + synth() + "</dd><dt>" + t("pv.human") + "</dt><dd>" + (p.requires_human_authorization ? t("pv.human.v") : "—") + "</dd></dl>" +
        '<h3>' + t("pv.nodes") + '</h3><ol class="steps">' + p.graph.map(function (g, i) {
          return '<li><span class="step-n num" aria-hidden="true">' + (i + 1) + "</span><div><h4>" + t("nav.wp." + g.node) + "</h4><p>" + code(g.capability) + " · " + code(g.actor_role) + '</p><p class="small muted">' + (g.parents.length ? list(g.parents.map(code)) : t("pv.parents.none")) + "</p></div></li>";
        }).join("") + "</ol></section>";
    }
    return viewNotFound();
  }

  function viewStates() {
    function cell(title, inner) { return '<section class="card" aria-label="' + esc(title) + '">' + inner + "</section>"; }
    return header(t("nav.states"), t("states.lead"), [[t("nav.states")]]) + '<div class="wp6-grid section">' +
      cell(t("st.loading"), '<div aria-busy="true"><p class="visually-hidden" role="status">' + t("st.loading") + '</p><div class="skeleton" style="height:20px;width:60%"></div><div class="skeleton" style="height:14px;margin-top:12px"></div></div>') +
      cell(t("st.nobriefs.title"), stateBlock("pending", "○", t("st.nobriefs.title"), t("st.nobriefs.body"))) +
      cell(t("st.nodossier.title"), stateBlock("pending", "◇", t("st.nodossier.title"), t("st.nodossier.body", { brand: esc(L(brand().name)) }))) +
      cell(t("st.notfound.title"), stateBlock("error", "?", t("st.notfound.title"), t("st.notfound.body"))) +
      cell(t("status.insufficient"), stateBlock("denied", "∅", t("st.insufficient.title"), t("st.insufficient.body"))) +
      cell(t("status.contested"), stateBlock("pending", "≠", t("contested.title"), t("contested.body"))) +
      cell(t("status.gap"), stateBlock("denied", "⊘", t("cmp.noranking"), t("cmp.noranking.body"))) +
      cell(t("review.stale.title"), stateBlock("error", "↻", t("review.stale.title"), t("review.stale.body", { r: 2 }))) +
      cell(t("st.conflict.title"), stateBlock("error", "↻", t("st.conflict.title"), t("st.conflict.body"))) +
      cell(t("st.refused.title"), stateBlock("denied", "!", t("st.refused.title"), t("st.refused.body"))) +
      cell(t("st.unavailable.title"), stateBlock("error", "…", t("st.unavailable.title"), t("st.unavailable.body"))) +
      cell(t("brief.gap.title"), stateBlock("denied", "∅", t("brief.gap.title"), t("brief.gap.body"))) +
      cell(t("st.writefail.title"), stateBlock("error", "!", t("st.writefail.title"), t("st.writefail.body"))) +
      cell(t("reg.title"), stateBlock("denied", "§", t("reg.title"), t("reg.body.missing"))) +
      cell(t("tr.missing"), stateBlock("pending", "⇄", t("tr.missing"), t("tr.missing.body", { l: t("lang.ar-EG") }))) +
      cell(t("src.injection.title"), stateBlock("pending", "❝", t("src.injection.title"), t("src.injection.body"))) +
      "</div>";
  }
  function viewNotFound() {
    return header(t("st.notfound.title"), null) + '<div class="state" data-state="error"><div class="state-icon" aria-hidden="true">?</div><p>' + t("st.notfound.body") + '</p><p><a class="btn btn-sm" href="#/">' + t("nav.overview") + "</a></p></div>";
  }

  function view(r) {
    switch (r.name) {
      case "overview": return viewOverview();
      case "briefs": return r.args[0] === "new" ? viewBriefNew() : r.args.length ? viewNotFound() : viewBriefs();
      case "brief": return viewBrief(r.args[0]);
      case "sources": return viewSources();
      case "source": return viewSource(r.args[0], r.args[1], r.args[2], r.args[3]);
      case "wp": return viewWorkProduct(r.args[0]);
      case "claim": return viewClaim(r.args[0], r.args[1]);
      case "review": return viewReview();
      case "freshness": return viewFreshness();
      case "states": return viewStates();
      case "payload": return viewPayload(r.args);
      default: return viewNotFound();
    }
  }

  // ---------- render + events ----------
  var lastRoute = null;
  function render(opts) {
    shell();
    var r = route();
    var main = document.getElementById("main");
    main.innerHTML = '<div class="page wp6">' + view(r) + "</div>";
    // Phones show stacked rows: each cell carries its column header as a label.
    [].forEach.call(main.querySelectorAll("table.stack-table"), function (tb) {
      var heads = [].map.call(tb.querySelectorAll("thead th"), function (h) { return h.textContent; });
      [].forEach.call(tb.querySelectorAll("tbody tr"), function (tr) { [].forEach.call(tr.children, function (cell, i) { if (cell.tagName === "TD" && heads[i]) cell.setAttribute("data-label", heads[i]); }); });
    });
    var key = r.name + "/" + r.args.join("/");
    var focusId = opts && opts.focus;
    if (!focusId && key !== lastRoute) {
      if (r.name === "claim" && r.args[1] != null && document.getElementById("ref-" + r.args[1])) focusId = "ref-" + r.args[1];
      else if (r.name === "source" && r.args[2] != null) { var hit = document.querySelector('.passage[data-cited="true"]'); if (hit) focusId = hit.id; }
      else if (lastRoute !== null) focusId = "page-title";
    }
    if (focusId) { var f = document.getElementById(focusId); if (f) f.focus(); }
    lastRoute = key;
  }
  function toast(msg) {
    var r = document.getElementById("toasts"), el = document.createElement("div");
    el.className = "toast"; el.textContent = msg; r.appendChild(el);
    setTimeout(function () { el.remove(); }, 4000);
  }
  function confirmDialog(title, body, check, okLabel, onOk) {
    var dlg = document.getElementById("confirm");
    dlg.innerHTML = '<form method="dialog" id="dialog-form"><h2 id="confirm-title">' + esc(title) + "</h2><p>" + esc(body) + "</p>" +
      (check ? '<label class="check"><input type="checkbox" id="dialog-check" aria-describedby="dialog-error">' + esc(check) + '</label><p class="field-error" id="dialog-error"></p>' : "") +
      '<div class="dialog-actions"><button class="btn" value="keep" autofocus>' + t("cancel") + '</button><button class="btn btn-primary" value="ok" id="dialog-ok">' + esc(okLabel) + "</button></div></form>";
    dlg.querySelector("#dialog-ok").addEventListener("click", function (e) {
      var cb = dlg.querySelector("#dialog-check");
      if (cb && !cb.checked) { e.preventDefault(); cb.setAttribute("aria-invalid", "true"); dlg.querySelector("#dialog-error").textContent = t("err.attest"); cb.focus(); }
    });
    dlg.onclose = function () { if (dlg.returnValue === "ok") onOk(); };
    dlg.showModal();
  }
  function setScenario(s) { state.scenario = s; store("hm-wp6-scenario", s); reset(); render(); }
  function readBriefForm() {
    var fm = document.getElementById("brief-form");
    function v(n) { var el = fm.elements[n]; return el ? (el.value || "") : ""; }
    var use = fm.querySelector('input[name="use"]:checked'), reg = fm.querySelector('input[name="register"]:checked');
    return { id: v("brief_id").trim(), sources: [].slice.call(fm.querySelectorAll('input[name="sources"]:checked')).map(function (x) { return x.value; }), question: v("question"), use: use ? use.value : "", products: [].slice.call(fm.querySelectorAll('input[name="products"]:checked')).map(function (x) { return x.value; }),
      market: v("market"), region: v("region"), from: v("from"), to: v("to"), lang: v("lang"), dialect: v("dialect"), register: reg ? reg.value : "", proposal: v("proposal") };
  }
  function readReview() {
    claims().forEach(function (c) {
      var r = document.querySelector('input[name="d-' + c.id + '"]:checked'); S.choices[c.id] = r ? r.value : "pending";
      var w = document.getElementById("why-" + c.id); if (w) S.rationale[c.id] = w.value;
    });
  }

  document.addEventListener("click", function (e) {
    var b = e.target.closest("button, a"); if (!b) return;
    if (b.dataset.lang) { state.lang = b.dataset.lang; store("hm-wp6-lang", state.lang); render(); return; }
    if (b.id === "nav-toggle") {
      var nav = document.getElementById("sidenav"), open = nav.dataset.open !== "true";
      nav.dataset.open = String(open); b.setAttribute("aria-expanded", String(open)); if (open) { var a = nav.querySelector("select, a"); if (a) a.focus(); } return;
    }
    if (b.closest("#sidenav") && b.tagName === "A") { var nv = document.getElementById("sidenav"); nv.dataset.open = "false"; document.getElementById("nav-toggle").setAttribute("aria-expanded", "false"); }
    if (b.dataset.jump) { e.preventDefault(); var tgt = document.getElementById(b.getAttribute("href").slice(1)); if (tgt) tgt.focus(); return; }
    if (b.id === "proto-reset") { setScenario(state.scenario); return; }
    if (b.id === "reload-dossier") { S.staleDigest = false; S.notice = null; S.dossierRev = 2; toast(t("toast.reloaded", { r: 2 })); render({ focus: "page-title" }); return; }
    if (b.dataset.reconfirm) {
      var id = b.dataset.reconfirm;
      confirmDialog(t("fr.dialog.title", { id: id }), t("fr.dialog.body"), t("fr.dialog.check"), t("fr.reconfirm"), function () {
        S.reconfirmed[id] = S.clock; toast(t("toast.reconfirmed", { id: id })); render({ focus: "page-title" });
      });
    }
  });
  document.addEventListener("submit", function (e) {
    if (e.target.id === "brief-form") {
      e.preventDefault();
      var f = readBriefForm(), errs = validateBrief(f);
      S.form = f; S.formErrors = errs;
      if (errs) { render({ focus: "form-summary" }); return; }
      var list0 = S.briefs[state.brand] = S.briefs[state.brand] || [];
      var nid = f.id;
      var regionTxt = f.region.trim() || t("brief.region.none");
      list0.push({ brand: state.brand, id: nid, rev: 1, created: S.clock, actor: "operator", status: "draft", question: { ar: f.question.trim(), en: f.question.trim() }, use: f.use, products: f.products, market: f.market,
        region: { ar: regionTxt, en: regionTxt }, window: [f.from, f.to], lang: f.lang, dialect: f.dialect, register: f.register, proposal: f.proposal || null, manifest: brand().manifest.id, sources: f.sources.slice().sort(),
        history: [{ rev: 1, at: S.clock, change: "created" }], digest: W.digest(state.brand + nid + f.question) });
      S.form = null; S.formErrors = null;
      toast(t("toast.brief", { id: nid })); location.hash = "#/brief/" + nid; return;
    }
    if (e.target.id === "review-form") {
      e.preventDefault(); readReview();
      if (S.staleDigest) { S.notice = "stale"; render({ focus: "notice" }); return; }
      var errs2 = {};
      claims().forEach(function (c) { if (c.status === "contested" && S.choices[c.id] === "accepted" && !(S.rationale[c.id] || "").trim()) errs2[c.id] = 1; });
      S.reviewErrors = Object.keys(errs2).length ? errs2 : null;
      if (S.reviewErrors) { render({ focus: "review-summary" }); return; }
      var d = {}, rat = {};
      claims().forEach(function (c) { d[c.id] = S.choices[c.id] || "pending"; if ((S.rationale[c.id] || "").trim() && d[c.id] !== "pending") rat[c.id] = { ar: S.rationale[c.id], en: S.rationale[c.id] }; });
      S.decision = { id: "dd-1", at: S.clock, actor: "approver", d: d, rationale: rat };
      S.briefs["royal-fit-hub"][0].status = "decided";
      toast(t("toast.decided")); render({ focus: "page-title" });
    }
  });
  document.addEventListener("change", function (e) {
    if (e.target.id === "scenario") setScenario(e.target.value);
    if (e.target.id === "brand-select") { state.brand = e.target.value; S.form = null; S.formErrors = null; location.hash = "#/"; render({ focus: "page-title" }); }
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { var nav = document.getElementById("sidenav"); if (nav.dataset.open === "true") { nav.dataset.open = "false"; var tg = document.getElementById("nav-toggle"); tg.setAttribute("aria-expanded", "false"); tg.focus(); } }
  });
  window.addEventListener("hashchange", function () { render(); });
  render();
  window.HM_WP6_APP = { setScenario: setScenario, state: state, S: function () { return S; }, claims: claims, claimFresh: claimFresh, acceptBlock: acceptBlock, eligible: eligible };
})();
