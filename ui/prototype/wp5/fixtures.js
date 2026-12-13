/* WP5 synthetic fixtures and a local simulator of the WP4 Director ledger.
 *
 * Every value here is invented for design work. The shapes follow draft PR #8
 * (backend/wp4-local-director @ 863d53d): Director.preview() returns {plan, digest}, and
 * Director.inspect() returns {run, nodes, attempts, artifacts, events, next_cursor, next_wake,
 * tariff, actual_microusd, estimated_microusd}. The simulator reproduces PR #8's state rules
 * (claim order by node key, retry backoff 2^(generation-1) s, three attempts, 30 s lease,
 * reservation = input tokens + 128, transitive skip, close on cancel/revoke/expiry) so the
 * screens show consistent states. It is not the backend and makes no network calls.
 */
(function () {
  "use strict";

  // Deterministic stand-in for SHA-256 hex (display only; NOT a real digest).
  function fakeHex(seed, len) {
    var out = "", h = 2166136261 >>> 0, i = 0;
    while (out.length < (len || 64)) {
      var s = seed + ":" + i++;
      for (var j = 0; j < s.length; j++) { h ^= s.charCodeAt(j); h = Math.imul(h, 16777619) >>> 0; }
      out += ("00000000" + h.toString(16)).slice(-8);
    }
    return out.slice(0, len || 64);
  }

  // director_fixture._APPROVED_ROUTES (PR #8), plus the two roles WP4 lists without a worker route.
  var ROUTES = {
    analyst: { role: "analyst", operation: "research.fixture", parents: [] },
    brief: { role: "creative-director", operation: "brief.fixture", parents: ["analyst"] },
    copy: { role: "copy-specialist", operation: "copy.draft", parents: ["brief"] },
    design: { role: "design-specialist", operation: "design.draft", parents: ["brief"] },
    video: { role: "video-specialist", operation: "video.draft", parents: ["brief", "copy", "design"] },
    voice: { role: "voice-specialist", operation: "voice.draft", parents: ["brief", "copy"] }
  };
  var ROLES = [
    { role: "marketing-director", capability: "plan", node: null, state: "coordinator" },
    { role: "analyst", capability: "research.fixture", node: "analyst", state: "active" },
    { role: "creative-director", capability: "brief.fixture", node: "brief", state: "active" },
    { role: "copy-specialist", capability: "copy.draft", node: "copy", state: "active" },
    { role: "design-specialist", capability: "design.draft", node: "design", state: "active" },
    { role: "video-specialist", capability: "video.draft", node: "video", state: "active" },
    { role: "voice-specialist", capability: "voice.draft", node: "voice", state: "active" },
    { role: "media-buying", capability: "reserved", node: null, state: "reserved" }
  ];
  var POLICY = { registry: "local-v1", graph: "six-v1", adapter: "fixture-v1", catalog: "cedar-v1",
    tariff: "fixture-usd-v1", seed: 1, attempts: 3, lease: 30, output_tokens: 128 };
  var TARIFF = { input_microusd_per_mtok: 100000, output_microusd_per_mtok: 200000, currency: "USD" };
  var ORDER = ["analyst", "brief", "copy", "design", "video", "voice"];
  var TASKS = { copy: 13, design: 14, video: 15, voice: 16 };       // WP3 production_task ids (synthetic)
  var KIND = { copy: "copy", design: "design", video: "video", voice: "voice" };
  // Simulated tokens: canonical request content (grows with dependencies) and artifact output.
  var INPUT = { analyst: 212, brief: 268, copy: 301, design: 297, video: 388, voice: 342 };
  var OUTPUT = { analyst: 21, brief: 22, copy: 22, design: 23, video: 22, voice: 22 };
  var T0 = Date.UTC(2026, 11, 13, 9, 0, 0) / 1000;               // synthetic clock origin
  var ACTOR = "fixture-pilot-operator";

  function estimate(inp, out) {   // director_fixture.estimate()
    return Math.ceil((inp * TARIFF.input_microusd_per_mtok + out * TARIFF.output_microusd_per_mtok) / 1e6);
  }

  var SNAPSHOT = { proposal_id: 7, version: 2, title: "Cedar Launch — إطلاق سيدار (حملة خيالية)",
    brief: "حملة تجريبية مختلَقة لمنتج خيالي اسمه Cedar. الهدف: محتوى تعريفي للقنوات الاجتماعية.\nلا توجد بيانات عملاء حقيقية.",
    created_by: ACTOR, created_at: "2026-12-12 14:05:00" };

  function plan(ceiling) {
    var nodes = {};
    ORDER.forEach(function (k) {
      var r = ROUTES[k];
      nodes[k] = { role: r.role, operation: r.operation, parents: r.parents.slice().sort(),
        schema: r.operation + ".v1", task_id: TASKS[k] || null };
    });
    return { tenant: "pilot", brand: "royal-fit-hub", proposal: 7, version: 2, approval: 3,
      snapshot: SNAPSHOT, nodes: nodes, policy: Object.assign({}, POLICY), ceiling: ceiling || 100000, ttl: 3600 };
  }

  function preview(ceiling) {
    var p = plan(ceiling);
    return { plan: p, digest: fakeHex("plan:" + p.ceiling + ":" + p.version) };
  }

  // ---- simulator of the ledger (one grant, at most one run) ----
  function Sim() {
    this.now = T0; this.grant = null; this.run = null; this.nodes = {}; this.attempts = [];
    this.artifacts = []; this.events = []; this.revoked = null; this.preview = preview();
    this.refusal = null;
  }
  var WORKER = "local-worker", WORKER_OPS = ["claim", "settle", "retry", "deny", "discard", "finish"], HUMAN_CLOSE = ["cancelled", "revoked"];
  Sim.prototype.event = function (operation, reason, node, generation) {
    // Proposed in the WP5 agreement: the local worker runs under its own system identity, so automatic
    // execution (claim, settle, retry, deny, discard, finish, expiry closes) is told apart from human decisions.
    var human = WORKER_OPS.indexOf(operation) < 0 && !(operation === "close" && HUMAN_CLOSE.indexOf(reason) < 0);
    this.events.push({ seq: this.events.length + 1, actor: human ? ACTOR : WORKER, run: this.run ? this.run.id : null,
      node: node || null, generation: generation || null, operation: operation, reason: reason, at: this.now,
      correlation: fakeHex("evt:" + this.events.length + operation + reason, 64) });
  };
  Sim.prototype.tick = function (s) { this.now += s; return this; };
  Sim.prototype.authorize = function () {
    var p = this.preview.plan;
    this.grant = { grant_id: 21, expires: this.now + p.ttl, issued: this.now, ceiling: p.ceiling,
      attempt_limit: p.policy.attempts, digest: this.preview.digest, actor: ACTOR };
    this.event("authorize", "accepted");
    return this;
  };
  Sim.prototype.start = function () {
    this.run = { id: 9, grant_id: this.grant.grant_id, status: "running", created: this.now, finished: null };
    var self = this;
    ORDER.forEach(function (k) {
      self.nodes[k] = { run: 9, name: k, task_id: TASKS[k] || null, status: ROUTES[k].parents.length ? "waiting" : "ready",
        generation: 0, available: 0 };
    });
    this.event("start", "running"); this.event("start", "accepted");
    return this;
  };
  Sim.prototype.validity = function () {
    if (this.revoked) return "revoked";
    if (this.now >= this.grant.expires) return "expired";
    return "";
  };
  Sim.prototype.close = function (reason) {
    var self = this;
    this.attempts.forEach(function (a) { if (a.status === "running") { a.status = reason; a.charged = a.reserved; } });
    ORDER.forEach(function (k) {
      var n = self.nodes[k];
      if (["succeeded", "failed", "skipped", "cancelled"].indexOf(n.status) < 0) n.status = "cancelled";
    });
    this.run.status = "cancelled"; this.run.finished = this.now;
    this.event("close", reason);
  };
  Sim.prototype.refresh = function () {
    var self = this, changed = true;
    while (changed) {
      changed = false;
      ORDER.forEach(function (k) {
        var n = self.nodes[k];
        if (n.status === "waiting" && ROUTES[k].parents.some(function (p) { return ["failed", "skipped"].indexOf(self.nodes[p].status) >= 0; })) {
          n.status = "skipped"; changed = true;
        }
      });
    }
    ORDER.forEach(function (k) {
      var n = self.nodes[k];
      if (n.status === "waiting" && ROUTES[k].parents.every(function (p) { return self.nodes[p].status === "succeeded"; })) n.status = "ready";
    });
    var st = ORDER.map(function (k) { return self.nodes[k].status; });
    if (st.every(function (s) { return ["succeeded", "skipped", "failed"].indexOf(s) >= 0; }) && this.run.status === "running") {
      this.run.status = st.indexOf("failed") >= 0 ? "failed" : "succeeded"; this.run.finished = this.now;
      this.event("finish", this.run.status);
    }
  };
  Sim.prototype.settle = function (a, reason, usage) {
    var retry = (reason === "deadline" || reason === "transient") && a.generation < POLICY.attempts;
    var n = this.nodes[a.node];
    a.status = reason;
    a.charged = usage ? usage[0] + usage[1] : a.reserved;
    a.input_tokens = usage ? usage[0] : null; a.output_tokens = usage ? usage[1] : null;
    a.estimated_microusd = usage ? estimate(usage[0], usage[1]) : null;
    n.status = retry ? "retry_wait" : (reason === "success" ? "succeeded" : "failed");
    n.available = this.now + (retry ? Math.pow(2, a.generation - 1) : 0);
    this.event(retry ? "retry" : "settle", reason, a.node, a.generation);
  };
  // One worker step: expire leases, claim the lowest ready node key, run the fixture adapter.
  // outcome: "success" | "transient" | "invalid_output" | "hang" (claimed; result not yet returned).
  Sim.prototype.step = function (outcome) {
    if (!this.run || this.run.status !== "running") return null;
    var reason = this.validity();
    if (reason) { this.close(reason); return null; }
    var self = this;
    this.attempts.forEach(function (a) { if (a.status === "running" && a.deadline <= self.now) self.settle(a, "deadline", null); });
    this.refresh();
    var name = ORDER.slice().sort().filter(function (k) {
      var n = self.nodes[k]; return (n.status === "ready" || n.status === "retry_wait") && n.available <= self.now;
    })[0];
    if (!name) return null;
    var n = this.nodes[name], gen = n.generation + 1, reserved = INPUT[name] + POLICY.output_tokens;
    var used = this.attempts.reduce(function (s, a) { return s + (a.status === "running" ? a.reserved : a.charged); }, 0);
    if (used + reserved > this.grant.ceiling) { n.status = "failed"; this.event("deny", "budget", name); this.refresh(); return null; }
    var a = { run: 9, node: name, generation: gen, deadline: this.now + POLICY.lease,
      request_hash: fakeHex("req:" + name), reserved: reserved, charged: 0, input_tokens: null, output_tokens: null,
      estimated_microusd: null, status: "running" };
    this.attempts.push(a); n.status = "running"; n.generation = gen;
    this.event("claim", "leased", name, gen);
    if (outcome === "hang") return a;
    if (outcome === "success") {
      var art = { format: ROUTES[name].operation + ".v1", synthetic: true,
        text: (fakeHex("c:" + name).charCodeAt(0) % 2 ? "Cedar " : "Maple ") + ROUTES[name].operation + " " + fakeHex("f:" + name, 16) };
      this.artifacts.push({ run: 9, node: name, generation: gen,
        content: JSON.stringify({ format: art.format, synthetic: true, text: art.text }), digest: fakeHex("art:" + name) });
      this.settle(a, "success", [INPUT[name], OUTPUT[name]]);
    } else {
      this.settle(a, outcome, null);
    }
    this.refresh();
    return a;
  };
  Sim.prototype.cancel = function () {
    if (this.run.status === "running") this.close("cancelled");
    this.event("cancel", "accepted");
    return this;
  };
  Sim.prototype.revoke = function () {
    this.revoked = this.now;
    if (this.run && this.run.status === "running") this.close("revoked");
    this.event("revoke", "accepted");
    return this;
  };
  Sim.prototype.inspect = function () {   // Director.inspect() shape
    var self = this;
    var wakes = this.attempts.filter(function (a) { return a.status === "running"; }).map(function (a) { return a.deadline; });
    ORDER.forEach(function (k) { if (self.nodes[k] && self.nodes[k].status === "retry_wait") wakes.push(self.nodes[k].available); });
    if (this.run && this.run.status === "running") wakes.push(this.grant.expires);
    return { run: this.run && Object.assign({}, this.run),
      nodes: ORDER.map(function (k) { return Object.assign({}, self.nodes[k]); }),
      attempts: this.attempts.map(function (a) { return Object.assign({}, a); }),
      artifacts: this.artifacts.slice(), events: this.events.slice(), next_cursor: this.events.length,
      next_wake: wakes.length ? Math.min.apply(null, wakes) : null, tariff: POLICY.tariff, actual_microusd: 0,
      estimated_microusd: this.attempts.reduce(function (s, a) { return s + (a.estimated_microusd || 0); }, 0) };
  };

  // ---- scenarios: scripted runs of the simulator ----
  function done(sim, names) { names.forEach(function () { sim.tick(2).step("success"); }); return sim; }
  var SCENARIOS = {
    preview: function () { return new Sim().tick(600); },
    authorized: function () { return new Sim().tick(600).authorize().tick(40); },
    running: function () {
      var s = new Sim().tick(600).authorize().tick(40).start();
      done(s, ["analyst", "brief"]); s.tick(2).step("hang"); return s.tick(9);
    },
    retrying: function () {
      var s = new Sim().tick(600).authorize().tick(40).start();
      done(s, ["analyst", "brief", "copy"]); s.tick(2).step("transient");   // design attempt 1 -> retry_wait
      s.tick(0).step("hang");                                                // video waits; voice claimed
      return s;
    },
    succeeded: function () {
      var s = new Sim().tick(600).authorize().tick(40).start();
      done(s, ["analyst", "brief", "copy"]); s.tick(2).step("transient");
      s.tick(2).step("success"); s.tick(2).step("success"); s.tick(2).step("success");
      return s.tick(30);
    },
    partial: function () {
      var s = new Sim().tick(600).authorize().tick(40).start();
      done(s, ["analyst", "brief", "copy"]); s.tick(2).step("transient");   // design #1
      s.tick(0).step("success");                                             // voice (design waits for its backoff)
      s.tick(1).step("transient");                                           // design #2
      s.tick(2).step("invalid_output");                                      // design #3 -> failed, video skipped
      return s.tick(20);
    },
    cancelled: function () {
      var s = new Sim().tick(600).authorize().tick(40).start();
      done(s, ["analyst", "brief"]); s.tick(2).step("hang"); s.tick(6).cancel();
      return s.tick(30);
    },
    expired: function () {
      var s = new Sim().tick(600).authorize().tick(40).start();
      done(s, ["analyst"]); s.tick(3600).step("success");                    // grant expired before the next claim
      return s.tick(5);
    },
    budget: function () {
      // Ceiling below what the plan needs: brief is refused at claim (deny:budget, no attempt row), dependents skipped.
      var s = new Sim().tick(600); s.preview = preview(600); s.authorize().tick(40).start();
      s.tick(2).step("success"); s.tick(2).step("success");
      return s.tick(10);
    },
    stale: function () { var s = new Sim().tick(600); s.refusal = { status: 409, reason: "stale_preview" }; return s; }
  };

  window.HM_WP5 = { ROUTES: ROUTES, ROLES: ROLES, POLICY: POLICY, TARIFF: TARIFF, ORDER: ORDER, KIND: KIND,
    INPUT: INPUT, OUTPUT: OUTPUT, ACTOR: ACTOR, SNAPSHOT: SNAPSHOT, estimate: estimate, preview: preview,
    Sim: Sim, SCENARIOS: SCENARIOS, fakeHex: fakeHex };
})();
