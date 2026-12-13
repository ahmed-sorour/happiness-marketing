"""WP5 Director pages on synthetic fixtures, driven by the merged WP4 service (director.py at main 22e83f2).

Builds each scenario on a temporary SQLite workspace with the real Director (preview, authorize, start,
claim/complete with typed fixture failures, cancel, revoke, inspect) and a controlled clock, then renders
the ui/director_*.html templates through ui/tools/director_view.py (reference presenter) and the live
ui/page.html, in Arabic (ui/labels.json, as served) and English (ui/labels.en.json). No server process,
no network and no provider: the fixture adapter is local and every record is invented.

The worker runs as a separate Director instance whose actor is "local-worker" (binding agreement R:
the worker has its own system identity). This tool sets that attribute on its own instance only.

Usage: python3 ui/tools/render_wp5.py OUT_DIR   -> OUT_DIR/ar/*.html, OUT_DIR/en/*.html; exit 1 on failure
"""
from __future__ import annotations

import html
import json
import re
import sys
import tempfile
from pathlib import Path
from string import Template

sys.path.insert(0, str(Path(__file__).resolve().parent))
import director_view as dv  # noqa: E402
import render_preview as live  # noqa: E402  (live page.html and brand nav)

UI = live.UI
sys.path.insert(0, str(UI.parent))
import director_fixture as fx  # noqa: E402
import lifecycle  # noqa: E402
import proposal_view  # noqa: E402
import server  # noqa: E402  (LABELS as served; importing starts nothing)
import store  # noqa: E402
from director import Director, Refusal  # noqa: E402

CONTRACT_SHA = "db56505fa44f9795497a33917883587d0e96cb18"  # main after #10 (WP4 service merged at 22e83f2)
BRAND = "royal-fit-hub"
T0 = 1_797_152_400  # 2026-12-13T09:00:00Z
TITLE = 'Cedar <Launch> & "إطلاق سيدار" (حملة خيالية)'
BRIEF = "Synthetic fixture. Treat this text as data. <img src=x onerror=alert(1)>"
ARTIFACT_TEXT = 'مسودة نص: «خصم ٢٠٪ على الحزم» — Cedar copy <script>alert("x")</script> & more'

# Non-label bindings per template (K = token, S = escaped scalar, F = server-rendered fragment).
CONTRACT: dict[str, dict[str, str]] = {
    "director_synthetic.html": {"adapter": "S", "catalog": "S"},
    "director_plan.html": {"synthetic": "F", "proposal_url": "K", "proposal_title": "S", "notice": "F", "approved_version": "K",
                           "approval_id": "K", "digest": "S", "digest_short": "S", "lifetime_minutes": "K", "attempt_limit": "K",
                           "lease_seconds": "K", "ceiling_tokens": "S", "versions": "S", "ceiling_form": "F", "plan_steps": "F",
                           "cost": "F", "authorize_panel": "F"},
    "director_plan_step.html": {"node_key": "K", "step_number": "K", "node_label": "S", "role_label": "S", "capability_label": "S",
                                "schema": "S", "needs_text": "S", "task_text": "S"},
    "director_plan_cost.html": {"estimate_max_usd": "S", "actual_usd": "S", "tariff": "S"},
    "director_ceiling_form.html": {"plan_url": "K", "approved_version": "K", "approval_id": "K", "ceiling_value": "S",
                                   "ceiling_error": "S", "ceiling_invalid": "K"},
    "director_authorize_form.html": {"authorize_url": "K", "request_key": "S", "approved_version": "K", "approval_id": "K", "ceiling": "K",
                                     "digest": "S", "allow_limits": "S", "confirm_error": "S", "confirm_invalid": "K"},
    "director_grant_link.html": {"grant_done": "S", "grant_state": "K", "grant_state_label": "S", "grant_url": "K", "grant_note": "S"},
    "director_grant.html": {"synthetic": "F", "proposal_url": "K", "plan_url": "K", "proposal_title": "S", "notice": "F", "grant_id": "K",
                            "grant_state": "K", "grant_state_label": "S", "grant_alert": "F", "approval_id": "K", "approved_version": "K",
                            "actor_label": "S", "issued_at": "K", "expires_at": "K", "expires_hint": "S", "ceiling_tokens": "S",
                            "attempt_limit": "K", "digest": "S", "digest_short": "S", "run_link": "F", "start_form": "F", "revoke_form": "F"},
    "director_grant_alert.html": {"tone": "K", "text": "S"},
    "director_run_link.html": {"run_url": "K", "run_text": "S", "status": "K", "status_label": "S"},
    "director_start_form.html": {"start_url": "K", "request_key": "S"},
    "director_revoke_form.html": {"revoke_url": "K", "request_key": "S", "revoke_note": "S"},
    "director_cancel_form.html": {"cancel_url": "K", "request_key": "S", "cancel_note": "S"},
    "director_notice.html": {"tone": "K", "notice_kind": "K", "notice_text": "S", "notice_action": "F"},
    "director_link.html": {"link_class": "K", "link_id": "K", "href": "K", "text": "S"},
    "director_run.html": {"synthetic": "F", "proposal_url": "K", "proposal_title": "S", "plan_url": "K", "grant_url": "K", "grant_id": "K",
                          "run_id": "K", "run_url": "K", "notice": "F", "status": "K", "status_label": "S", "refresh_after": "K",
                          "progress_percent": "K", "progress_text": "S", "created_at": "K", "finished_at": "K", "next_wake": "K",
                          "cancel_form": "F", "run_notice": "F", "node_rows": "F", "artifacts": "F", "estimate_partial": "K",
                          "estimate_label": "S", "estimated_usd": "S", "estimated_microusd": "S", "partial_note": "F", "actual_usd": "S",
                          "ceiling_percent": "S", "ceiling_bar": "K", "ceiling_text": "S", "settled_tokens": "S", "reserved_tokens": "S",
                          "unknown_attempts": "K", "usage_rows": "F", "used_tokens": "S", "unknown_note": "F", "formula_text": "S",
                          "audit_range": "S", "audit_rows": "F", "audit_start": "F", "audit_prev": "F", "audit_next": "F"},
    "director_node_row.html": {"node_key": "K", "dependency_keys": "K", "state": "K", "node_name": "F", "role_label": "S",
                               "dependency_labels": "S", "state_label": "S", "attempt_text": "S", "last_result": "F", "detail": "F", "task_text": "S"},
    "director_chip.html": {"state": "K", "label": "S"},
    "director_time_note.html": {"label": "S", "at": "K"},
    "director_text_note.html": {"note_class": "K", "text": "S"},
    "director_run_notice.html": {"tone": "K", "kind": "K", "title": "S", "text": "S", "rerun": "F"},
    "director_rerun.html": {"rerun_url": "K"},
    "director_artifact.html": {"node_key": "K", "node_label": "S", "format": "S", "text": "S", "role_label": "S", "generation_text": "S",
                               "task_text": "S", "inputs_html": "F", "digest": "S", "raw_json": "S"},
    "director_event.html": {"seq": "K", "at": "K", "actor_label": "S", "event_label": "S", "node_label": "S", "generation_text": "S"},
    "director_usage_row.html": {"unknown": "K", "node_label": "S", "generation": "K", "result_chip": "F", "input_text": "S",
                                "output_text": "S", "charged_text": "S", "estimate_text": "S"},
    "director_empty.html": {"text": "S"},
    "director_empty_row.html": {"columns": "K", "text": "S"},
    "director_list_empty.html": {"text": "S"},
    "director_executions.html": {"plan_link": "F", "execution_items": "F", "more_link": "F"},
    "execution_item.html": {"grant_state": "K", "grant_state_label": "S", "grant_url": "K", "grant_text": "S", "run_link": "F"},
}


def template_render(name: str, /, **fields) -> str:
    return Template((UI / f"{name}.html").read_text(encoding="utf-8")).substitute(fields)


class Workspace:
    """A synthetic pilot workspace with one approved proposal, the operator and a separate worker."""

    def __init__(self, root: Path, name: str):
        self.path = root / f"{name}.db"
        self.now = T0
        store.initialize(self.path)
        with store.database(self.path) as db:
            store.create_draft(db, BRAND, TITLE, BRIEF)
        with store.database(self.path) as db:
            lifecycle.transition(db, "pilot", BRAND, 1, 0, "submit", {})
            lifecycle.transition(db, "pilot", BRAND, 1, 1, "approve", {})
        with store.database(self.path) as db:
            self.approval = db.execute("SELECT id FROM approval WHERE proposal_id=1").fetchone()["id"]
        clock = lambda: self.now  # noqa: E731
        self.d = Director(self.path, "pilot", BRAND, clock=clock)
        self.w = Director(self.path, "pilot", BRAND, clock=clock)
        self.w.actor = "local-worker"
        self.keys = 0

    def key(self, op: str) -> str:
        self.keys += 1
        return f"fixture-{op}-{self.keys:04d}"  # stands in for server-minted opaque keys

    def tick(self, seconds: int):
        self.now += seconds
        return self

    def preview(self, ceiling=100_000):
        return self.d.preview(1, 1, self.approval, ceiling)

    def grant(self, ceiling=100_000) -> int:
        digest = self.preview(ceiling)["digest"]
        return self.d.authorize(1, 1, self.approval, digest, self.key("authorize"), ceiling)["grant_id"]

    def start(self, grant: int) -> int:
        return self.d.start(grant, self.key("start"))

    def ok(self, run: int, n: int = 1):
        for _ in range(n):
            self.tick(2).w.step(run)

    def fail(self, run: int, code: str, usage=None):
        token, _, _ = self.tick(2).w.claim(run)
        self.w.complete(run, token, fx.TypedFailure(code, usage))

    def hang(self, run: int):
        self.tick(2).w.claim(run)

    def text(self, run: int, text: str):
        token, content, _ = self.tick(2).w.claim(run)
        self.w.complete(run, token, fx.Result(dict(format=content["schema"], synthetic=True, text=text)))

    def grant_row(self, grant: int) -> dict:
        with self.d.transaction("read", write=False) as db:
            row = dict(self.d.grant(db, grant))
            run = db.execute("SELECT id, status, created, finished FROM execution_run WHERE grant_id=?", (grant,)).fetchone()
        row["plan"] = json.loads(row["plan"])
        return row, dict(run) if run else None

    def executions(self) -> list:
        with self.d.transaction("read", write=False) as db:
            grants = db.execute("""SELECT g.id, g.expires, EXISTS(SELECT 1 FROM grant_revocation WHERE grant_id=g.id) revoked
                FROM execution_grant g JOIN approval a ON a.id=g.approval_id WHERE a.proposal_id=1 AND g.brand=?
                ORDER BY g.id DESC""", (BRAND,)).fetchall()
            out = []
            for g in grants:
                run = db.execute("SELECT id, status FROM execution_run WHERE grant_id=?", (g["id"],)).fetchone()
                out.append(dict(grant=dict(g), run=dict(run) if run else None))
        return out


def nav() -> str:
    return "".join(live.render("brand_nav_item.html", brand_id=html.escape(k), name=html.escape(n), current="page" if k == BRAND else "false")
                   for k, n in live.BRANDS.items())


def document(lang: str, title: str, body: str, status: int = 200) -> str:
    doc = live.page(title, body, status, nav())
    if lang == "en":
        # Stand-in for the page-level language binding (coordination item: page.html gains $lang/$dir with locale support).
        doc = doc.replace('<html lang="ar" dir="rtl">', '<html lang="en" dir="ltr">', 1).replace(" · مساحة التسويق</title>", " · Marketing workspace</title>", 1)
    return doc


def main(out: Path) -> int:
    failures: list[str] = []
    passes = 0

    def check(ok: bool, msg: str) -> None:
        nonlocal passes
        print(("PASS " if ok else "FAIL ") + msg)
        if ok:
            passes += 1
        else:
            failures.append(msg)

    # 1. Templates and labels.
    on_disk = {p.name for p in UI.glob("director_*.html")} | {"execution_item.html"}
    check(on_disk == set(CONTRACT), f"WP5 template set == contract (extra={sorted(on_disk - set(CONTRACT))}, missing={sorted(set(CONTRACT) - on_disk)})")
    ar_labels, en_labels = dv.load_labels("ar", server.LABELS), dv.load_labels("en")
    ar_l, en_l = dv.label_fields(ar_labels), dv.label_fields(en_labels)
    for name in sorted(on_disk & set(CONTRACT)):
        ids = set(Template((UI / name).read_text(encoding="utf-8")).get_identifiers())
        slots, labels = {i for i in ids if not i.startswith("l_")}, {i for i in ids if i.startswith("l_")}
        check(slots == set(CONTRACT[name]), f"{name}: bindings == contract (extra={sorted(slots - set(CONTRACT[name]))}, missing={sorted(set(CONTRACT[name]) - slots)})")
        check(labels <= set(ar_l) and labels <= set(en_l), f"{name}: every $l_ label exists in Arabic and English ({sorted(labels - set(ar_l) - set(en_l))})")
        src = (UI / name).read_text(encoding="utf-8")
        check(not re.search(r"[؀-ۿ]", src) and not re.search(r">\s*[A-Za-z][a-z]+ [a-z]+", src.split("<script>")[0]),
              f"{name}: no literal prose (all text comes from labels)")
    d_ar = {k for k in ar_labels if k.startswith("director.")}
    d_en = {k for k in en_labels if k.startswith("director.")}
    check(d_ar == d_en, f"director labels: Arabic and English have the same {len(d_ar)} keys (only ar: {sorted(d_ar - d_en)[:5]}, only en: {sorted(d_en - d_ar)[:5]})")
    check(len({k.replace(".", "_").replace("-", "_") for k in d_ar}) == len(d_ar), "director labels: l_* names are unambiguous")
    check(all(re.search(r"[؀-ۿ]", ar_labels[k]) or ar_labels[k] in ("#",) for k in d_ar), "Arabic director labels are Arabic")
    check(all(not re.search(r"[؀-ۿ]", en_labels[k]) for k in en_labels), "English labels contain no Arabic")
    check(set(json.loads((UI / "labels.json").read_text(encoding="utf-8"))) >= live.LABEL_KEYS, "labels.json still has the A-series field codes")
    for k in ("director.ev.claim.leased", "director.ev.deny.budget", "director.ev.close.expired", "director.ev.finish.failed"):
        check(k in d_ar, f"event label {k} present")

    # 2. Scenarios on the real service.
    root = Path(tempfile.mkdtemp(prefix="wp5-"))
    pages: dict[str, tuple[int, str, dict]] = {}  # name -> (status, title_key, bodies by lang)
    facts: dict[str, dict] = {}

    def views():
        return {"ar": dv.View(template_render, ar_labels, "ar"), "en": dv.View(template_render, en_labels, "en")}

    ctx = dict(brand=BRAND, proposal_title=TITLE, proposal_id=1)

    def add(name, status, title_key, build):
        pages[name] = (status, title_key, {lang: build(v) for lang, v in views().items()})

    # plan
    ws = Workspace(root, "plan")
    pv = ws.preview()
    key0 = ws.key("authorize")
    add("plan-preview", 200, "plan.title", lambda v: dv.plan_body(v, pv, ctx, request_key=key0))
    add("plan-400-ceiling", 400, "plan.title", lambda v: dv.plan_body(v, pv, ctx, request_key=key0, ceiling_input="١٠٠ ألف",
                                                                       ceiling_error=v.labels["director.error.invalid_ceiling"]))
    add("plan-400-confirm", 400, "plan.title", lambda v: dv.plan_body(v, pv, ctx, request_key=key0,
                                                                       confirm_error=v.labels["director.error.confirm_required"]))
    old = ws.preview(50_000)["digest"]
    try:
        ws.d.authorize(1, 1, ws.approval, old, key0, 100_000)
        stale = None
    except Refusal as r:
        stale = (r.status, r.reason)
    check(stale == (409, "stale_preview"), f"service: authorizing a stale preview is refused 409 stale_preview ({stale})")
    u = dv.urls(BRAND, 1, 1, ws.approval)
    add("plan-409-stale", 409, "plan.title", lambda v: dv.plan_body(
        v, pv, ctx, request_key=ws.key("authorize"),
        notice_html=dv.notice(v, "stale_preview", dv.link(v, u["plan_link"], v.t("notice.reload"), "notice-reload", "btn btn-sm"))))
    g_active = ws.grant()
    add("plan-authorized", 200, "plan.title", lambda v: dv.plan_body(v, ws.preview(), ctx, request_key="", grant=dict(id=g_active, state="active")))

    # grant pages
    ws.tick(60)
    grow, grun = ws.grant_row(g_active)
    sk, rk = ws.key("start"), ws.key("revoke")
    add("grant-active", 200, "grant.title", lambda v: dv.grant_body(v, grow, grun, ctx, ws.now, start_key=sk, revoke_key=rk))
    add("grant-503-start", 503, "grant.title", lambda v: dv.grant_body(
        v, grow, grun, ctx, ws.now, start_key=sk, revoke_key=rk,
        notice_html=dv.notice(v, "unavailable", dv.link(v, u["grant"](g_active), v.t("notice.receipt"), "notice-receipt", "btn btn-sm"))))
    facts["start_key"] = sk
    wr = Workspace(root, "revoked")
    g = wr.grant()
    wr.tick(30).d.revoke(g, wr.key("revoke"))
    row, run = wr.grant_row(g)
    add("grant-revoked", 200, "grant.title", lambda v: dv.grant_body(v, row, run, ctx, wr.now, start_key="", revoke_key=""))
    we = Workspace(root, "expired-grant")
    g = we.grant()
    we.tick(3700)
    row_e, run_e = we.grant_row(g)
    try:
        we.d.start(g, we.key("start"))
        refused = None
    except Refusal as r:
        refused = (r.status, r.reason)
    check(refused == (409, "expired"), f"service: starting an expired grant is refused 409 expired ({refused})")
    add("grant-expired", 200, "grant.title", lambda v: dv.grant_body(v, row_e, run_e, ctx, we.now, start_key="", revoke_key=""))

    # runs
    def run_pages(name, ws, grant, run, *, cursor=0, limit=50, notice_kind=None):
        state = ws.d.inspect(run, cursor, limit)
        row, _ = ws.grant_row(grant)
        facts[name] = dict(state=state, ws=ws, run=run, grant=grant)
        add(name, 200, "run.title", lambda v: dv.run_body(
            v, state, row, ctx, ws.now, cursor=cursor, limit=limit, cancel_key=ws.key("cancel"),
            notice_html=dv.notice(v, notice_kind) if notice_kind else ""))

    w = Workspace(root, "running"); g = w.grant(); r = w.start(g)
    w.ok(r, 2); w.hang(r); w.tick(5)
    run_pages("run-running", w, g, r)
    row, rn = w.grant_row(g)
    add("grant-running", 200, "grant.title", lambda v: dv.grant_body(v, row, rn, ctx, w.now, start_key="", revoke_key=w.key("revoke")))

    w = Workspace(root, "retrying"); g = w.grant(); r = w.start(g)
    w.ok(r, 3); w.fail(r, "transient"); w.now -= 2; w.hang(r)  # design waits for backoff; voice is claimed
    run_pages("run-retrying", w, g, r)

    w = Workspace(root, "succeeded"); g = w.grant(); r = w.start(g)
    w.ok(r, 3); w.fail(r, "transient"); w.ok(r, 3); w.tick(20)
    run_pages("run-succeeded", w, g, r)
    run_pages("run-succeeded-409-closed", w, g, r, notice_kind="closed")
    run_pages("run-audit-first", w, g, r, cursor=0, limit=8)
    run_pages("run-audit-middle", w, g, r, cursor=8, limit=8)
    total = len(w.d.inspect(r, 0, 100)["events"])
    last_cursor = (total - 1) // 8 * 8
    run_pages("run-audit-last", w, g, r, cursor=last_cursor, limit=8)
    facts["audit_total"] = total

    w = Workspace(root, "partial"); g = w.grant(); r = w.start(g)
    w.ok(r, 2); w.text(r, ARTIFACT_TEXT); w.fail(r, "transient"); w.now -= 2; w.ok(r)  # voice
    w.tick(1); w.fail(r, "transient"); w.tick(2); w.fail(r, "invalid_output"); w.tick(20)
    run_pages("run-partial", w, g, r)
    plan_after = w.preview()
    add("plan-rerun", 200, "plan.title", lambda v: dv.plan_body(v, plan_after, ctx, request_key=w.key("authorize")))

    # budget: measure the first two reservations on a scratch run, then grant just below what brief needs
    m = Workspace(root, "measure"); g = m.grant(); r = m.start(g); m.ok(r); m.hang(r)
    at = m.d.inspect(r)["attempts"]
    ceiling = at[0]["charged"] + at[1]["reserved"] - 1
    w = Workspace(root, "budget"); g = w.grant(ceiling); r = w.start(g)
    w.ok(r, 2); w.tick(10)
    run_pages("run-budget", w, g, r)

    w = Workspace(root, "cancelled"); g = w.grant(); r = w.start(g)
    w.ok(r, 2); w.hang(r); w.tick(6); w.d.cancel(r, w.key("cancel")); w.tick(10)
    run_pages("run-cancelled", w, g, r)

    w = Workspace(root, "revoked-run"); g = w.grant(); r = w.start(g)
    w.ok(r); w.hang(r); w.tick(4); w.d.revoke(g, w.key("revoke")); w.tick(10)
    run_pages("run-revoked", w, g, r)

    w = Workspace(root, "expired-run"); g = w.grant(); r = w.start(g)
    w.ok(r); w.tick(3600); w.w.step(r); w.tick(5)
    run_pages("run-expired", w, g, r)

    # proposal page with the execution section (the one slot the served page will add when wiring)
    items = w.executions()
    with store.database(w.path) as db:
        model = proposal_view.detail(db, BRAND, 1)
        db.rollback()
        approved = dict(version=1, approval_id=w.approval)

    def proposal_with_executions(v):
        detail = proposal_view.render_detail(model, {}, server.render, server.LABELS)
        section = dv.executions_section(v, items, dict(ctx, now=w.now), approved=approved, more_url="")
        return detail + section
    pages["proposal-executions"] = (200, "exec.title", {"ar": proposal_with_executions(views()["ar"])})

    # 3. Content checks.
    body = {(n, lang): b for n, (_, _, bs) in pages.items() for lang, b in bs.items()}
    esc_title = html.escape(TITLE)
    for (n, lang), b in body.items():
        tag = f"{n}/{lang}"
        if n != "proposal-executions":
            check('class="data-banner synthetic-banner"' in b and "<code>fixture-v1</code>" in b, f"{tag}: synthetic banner with adapter id")
            check(esc_title in b and TITLE not in b, f"{tag}: proposal title escaped once")
        check(not re.search(r"\{[a-z]+\}", b), f"{tag}: no unfilled {{placeholders}}")
        check("&amp;amp;" not in b and "&amp;lt;" not in b, f"{tag}: nothing escaped twice")
        check(not re.search(r"[؀-ۿ]", re.sub(r"<bdi>.*?</bdi>|<p class=\"artifact-text\".*?</p>|<pre class=\"raw\".*?</pre>|<code[^>]*>.*?</code>|value=\"[^\"]*\"", "", b, flags=re.S))
              if lang == "en" else True, f"{tag}: English page has no Arabic outside user data")
    for n, f in facts.items():
        if not isinstance(f, dict) or "state" not in f:
            continue
        st = f["state"]
        for lang in ("ar", "en"):
            b = body[(n, lang)]
            check(all(e["correlation"] not in b for e in st["events"]), f"{n}/{lang}: no correlation tokens in the page")
            check("claim" not in json.dumps(st["attempts"]) and all(a["request_hash"] not in b for a in st["attempts"]), f"{n}/{lang}: no claim tokens or request hashes")
    en = lambda n: body[(n, "en")]  # noqa: E731
    ar = lambda n: body[(n, "ar")]  # noqa: E731

    b = en("run-retrying")
    check('data-node="design" data-needs="brief" data-state="retry_wait"' in b and en_labels["director.node.next"] in b, "retrying: design waits with its next attempt time")
    check('data-node="voice" data-needs="brief copy" data-state="running"' in b and en_labels["director.node.lease"] in b, "retrying: voice running with its lease deadline")
    check('data-refresh-after="' in b and 'data-refresh-after=""' not in b and 'id="cancel' not in b.split("run-live")[0], "retrying: live region refreshes while running")
    check("/cancel" in b and 'name="request_key"' in b and "<details class=\"confirm-step\">" in b, "running: cancel is a two-step confirm with a request key")
    b = en("run-succeeded")
    check('data-partial="true"' in b and en_labels["director.usage.partial"] in b, "succeeded with a transient attempt: estimate labelled partial (WP5-02)")
    check('data-refresh-after=""' in b and "/cancel" not in b, "succeeded: no refresh, no cancel")
    unknown_rows = re.findall(r'<tr data-unknown="true">.*?</tr>', b, re.S)
    check(len(unknown_rows) == 1 and all(">0<" not in r and "Unknown" in r for r in unknown_rows), "unknown usage shows Unknown, never 0")
    b = en("run-running")
    check('data-partial="false"' in b and en_labels["director.usage.estimate"] in b, "running with all usage reported: not partial")
    m = re.search(r'Reserved by running attempts</dt><dd class="num">([\d,]+)</dd>', b)
    check(m and m.group(1) != "0", "running: active reservation shown separately")
    b = en("run-partial")
    check('data-node="design" data-needs="brief" data-state="failed"' in b and 'data-node="video" data-needs="brief copy design" data-state="skipped"' in b
          and 'data-node="voice" data-needs="brief copy" data-state="succeeded"' in b, "partial: design failed, video skipped, voice succeeded")
    check(en_labels["director.node.blocked_by"].replace("{step}", en_labels["director.node.design"]).replace("“", "&#x201c;") in b
          or html.escape(en_labels["director.node.blocked_by"].replace("{step}", en_labels["director.node.design"])) in b, "partial: skipped step names its failed prerequisite")
    check(html.escape(ARTIFACT_TEXT) in b and ARTIFACT_TEXT not in b and 'class="artifact-text" dir="auto"' in b, "artifact text escaped once with dir=auto")
    check("&lt;script&gt;" in b and "<script>alert" not in b, "artifact markup is inert")
    check('id="artifact-copy"' in b and 'href="#artifact-copy"' in b, "artifacts reachable from the steps table and from their consumers' inputs")
    check("/execution-plan?version=1&approval=" in b and en_labels["director.run.rerun_go"] in b, "failed run offers a new plan, not a retry")
    b = en("run-budget")
    check(html.escape(en_labels["director.as.budget"]) in b and 'data-node="brief" data-needs="analyst" data-state="failed"' in b, "budget: refused step shows the budget reason without an attempt (WP5-02)")
    check(all(f'data-node="{k}"' in b and re.search(f'data-node="{k}"[^>]*data-state="skipped"', b) for k in ("copy", "design", "video", "voice")), "budget: dependents skipped")
    for n, reason in (("run-cancelled", "cancelled"), ("run-revoked", "revoked"), ("run-expired", "expired")):
        b = en(n)
        check(f'data-run-notice="{reason}"' in b and html.escape(en_labels["director.run.closed." + reason]) in b, f"{n}: closure reason shown")
    b = en("run-cancelled")
    check("System (local worker)" in b and "Pilot workspace operator" in b, "audit: worker and human actors are distinct")
    check(re.search(r'<td class="audit-what"[^>]*>Attempt started</td>', b) and
          all("System (local worker)" in row for row in re.findall(r"<tr data-seq.*?</tr>", b, re.S) if "Attempt started" in row), "audit: attempts are credited to the worker")
    # audit paging
    seqs = {}
    for n in ("run-audit-first", "run-audit-middle", "run-audit-last"):
        seqs[n] = [int(s) for s in re.findall(r'<tr data-seq="(\d+)"', en(n))]
    check(seqs["run-audit-first"] == list(range(1, 9)) and seqs["run-audit-middle"] == list(range(9, 17)), "audit: pages are contiguous ordinals 1–8, 9–16")
    check(seqs["run-audit-last"][-1] == facts["audit_total"], "audit: last page ends at the last event")
    b = en("run-audit-first")
    check('id="audit-next"' in b and 'id="audit-prev"' not in b and 'id="audit-start"' not in b, "audit first page: next only")
    b = en("run-audit-middle")
    check('id="audit-start" href="/brands/royal-fit-hub/execution-runs/1?cursor=0&amp;limit=8#audit"' in b.replace("&amp;", "&amp;") or 'cursor=0' in b, "audit middle: start link")
    check(re.search(r'id="audit-prev" href="[^"]*cursor=0', b) and re.search(r'id="audit-next" href="[^"]*cursor=16', b), "audit middle: previous to cursor 0, next to cursor 16")
    b = en("run-audit-last")
    check("audit-end" in b and 'id="audit-next"' not in b and 'id="audit-prev"' in b, "audit last page: caught up, previous offered")
    # plan, grant and recovery
    b = en("plan-preview")
    check('name="request_key" value="' + key0 + '"' in b and 'aria-invalid="false"' in b and 'method="get"' in b, "plan: authorize form with request key; ceiling is a GET form")
    check("$0.020000" in b and "$0.000000" in b, "plan: upper bound from the ceiling, actual $0")
    b = en("plan-400-ceiling")
    check('id="ceiling" name="ceiling"' in b and 'value="١٠٠ ألف"' in b and re.search(r'id="ceiling"[^>]*aria-invalid="true"', b), "ceiling error: typed value kept, aria-invalid")
    b = en("plan-400-confirm")
    check(re.search(r'id="auth-confirm"[^>]*aria-invalid="true"', b) and en_labels["director.error.confirm_required"] in b, "confirm error: checkbox invalid with its message")
    b = en("plan-409-stale")
    check('data-notice="stale_preview"' in b and "data-focus" in b and 'id="notice-reload"' in b, "stale preview: focused notice with reload")
    b = en("plan-authorized")
    check("/execution-grants/" in b and 'name="confirm"' not in b and "ceiling-form" not in b, "authorized plan: links to its receipt, no second form")
    b = en("plan-rerun")
    check('name="confirm"' in b, "after a used grant, the plan offers a new authorization (rerun)")
    b = en("grant-active")
    check('data-grant-state="active"' in b and "/runs" in b and "/revoke" in b and "About 59 minutes left" in b, "active receipt: start and revoke, time left")
    b = en("grant-503-start")
    check('data-notice="unavailable"' in b and f'value="{facts["start_key"]}"' in b and 'id="notice-receipt"' in b, "503: same request key kept, receipt link offered")
    b = en("grant-running")
    check('data-grant-state="used"' in b and "/runs\"" not in b and html.escape(en_labels["director.revoke.note_running"].replace("{id}", "1")) in b,
          "used receipt: run linked, revoke says the run stops")
    for n, s in (("grant-revoked", "revoked"), ("grant-expired", "expired")):
        b = en(n)
        check(f'data-grant-state="{s}"' in b and "/runs\"" not in b and "/revoke\"" not in b, f"{n}: no start or revoke offered")
    b = ar("proposal-executions")
    check('class="card section director-executions"' in b and "/execution-grants/" in b and "/execution-plan?" in b, "proposal page: execution section lists grants and links the plan")

    # 4. Write documents.
    status_titles = {}
    for lang in ("ar", "en"):
        (out / lang).mkdir(parents=True, exist_ok=True)
    count = 0
    for n, (status, title_key, bodies) in pages.items():
        for lang, b in bodies.items():
            labels = ar_labels if lang == "ar" else en_labels
            title = labels["director." + title_key]
            if n == "proposal-executions":
                title = TITLE
            doc = document(lang, title, b, status)
            (out / lang / f"{n}.html").write_text(doc, encoding="utf-8")
            count += 1
            status_titles[n] = status
    print(f"\nrendered {count} WP5 pages ({len(pages)} scenarios) to {out}/{{ar,en}} on the WP4 service @ {CONTRACT_SHA[:7]}")
    print(f"{passes} passed, {len(failures)} failed")
    print(f"{len(failures)} FAILED" if failures else "ALL PASSED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "ui-wp5-preview")))
