"""WP5 Director pages on synthetic fixtures, driven by the merged WP4 service (director.py at main 22e83f2).

Builds each scenario on a temporary SQLite workspace with the real Director (preview, authorize, start,
claim/complete with typed fixture failures, cancel, revoke, inspect) and a controlled clock. It then renders the
ui/director_*.html templates with the models of Draft #12 (director_web.py at 955b230, mirrored in
ui/tools/director_view.py) through the live ui/page.html, in Arabic (ui/labels.json, as served) and English
(ui/labels.en.json). No server process, no network and no provider: the fixture adapter is local and every record is
invented. Worker operations run on a second Director whose actor is "local-worker", as in #12's director_worker.py.

Checks: each template binds only the slots #12 serves (strict string.Template substitution), the mirror's models carry
exactly #12's keys, labels exist in both catalogs and are all used, escaping, and the stated behaviour per scenario.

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
import server  # noqa: E402  (LABELS as served; importing starts nothing)
import store  # noqa: E402
from director import Director, Refusal  # noqa: E402

BACKEND_SHA = "a449d45"  # Draft #12 head whose bindings these templates follow
BRAND = "royal-fit-hub"
T0 = 1_797_152_400  # 2026-12-13T09:00:00Z
TITLE = 'Cedar <Launch> & "إطلاق سيدار" (حملة خيالية)'
BRIEF = "Synthetic fixture. Treat this text as data. <img src=x onerror=alert(1)>"
ARTIFACT_TEXT = 'مسودة نص: «خصم ٢٠٪ على الحزم» — Cedar copy <script>alert("x")</script> & more'

# Slots Draft #12 passes to each template (director_web.present()/form() and server.py), transcribed at 955b230.
# Templates may bind any subset: string.Template.substitute fails on a slot that is not passed.
FORM = {"action_url", "button_label", "hidden_inputs", "confirm_error", "confirm_invalid_attr", "request_key"}
ROW = {"node_key", "node_label", "role_label", "state", "state_label", "dependency_keys", "dependency_labels", "attempt_number",
       "max_attempts", "last_result", "last_result_label", "lease_deadline", "next_attempt_at", "blocked_by_label",
       "failure_reason_label", "task_id", "artifact_url"}
SERVED: dict[str, set[str]] = {
    "director_plan.html": {"body", "proposal_id", "proposal_title", "approved_version", "approval_id", "digest", "ceiling_tokens",
                           "lifetime_minutes", "attempt_limit", "lease_seconds", "versions", "node_rows", "notice", "ceiling_value",
                           "ceiling_error", "ceiling_invalid_attr", "ceiling_form", "grant_link", "authorize_form", "confirm_error",
                           "confirm_invalid_attr", "receipt_url"},
    "director_grant.html": {"body", "grant_id", "grant_state", "grant_state_label", "proposal_title", "approval_id", "approved_version",
                            "actor_label", "issued_at", "expires_at", "ceiling_tokens", "attempt_limit", "digest", "run_link",
                            "start_form", "revoke_form", "revoke_note", "receipt_url"},
    "director_run.html": {"body", "run_id", "grant_id", "grant_url", "proposal_id", "approved_version", "status", "status_label",
                          "created_at", "finished_at", "progress_done", "progress_total", "next_wake", "refresh_after", "cancel_form",
                          "close_reason", "run_notice", "node_rows", "artifact_rows", "audit_rows", "audit_range", "audit_start_url", "audit_prev_url",
                          "audit_next_url", "rerun_url", "tariff", "settled_tokens", "reserved_tokens", "used_tokens", "ceiling_percent",
                          "ceiling_tokens", "unknown_attempts", "estimate_label", "estimated_microusd", "estimated_usd", "actual_usd",
                          "usage_rows"},
    "director_notice.html": {"body", "notice_kind", "notice_text", "receipt_url", "retry_form"},
    "director_authorize_form.html": FORM | {"version", "approval", "ceiling", "digest"}, "director_start_form.html": FORM,
    "director_cancel_form.html": FORM, "director_revoke_form.html": FORM,
    "director_node_row.html": ROW | {"role", "operation", "parents", "schema"},  # plan rows also carry the plan node
    "director_artifact.html": {"node_key", "node_label", "generation", "digest", "format", "synthetic_label", "text", "raw_json",
                               "inputs_html", "task_id"},
    "director_event.html": {"seq", "at", "actor", "actor_label", "event_label", "node_label", "generation"},
    "director_usage_row.html": {"node_key", "node_label", "generation", "status", "status_label", "reserved", "charged",
                                "estimated_microusd", "unknown", "input_tokens", "output_tokens", "input_text", "output_text",
                                "charged_text", "estimate_text", "result_chip"},
    "director_chip.html": {"state", "label"},
    "execution_item.html": {"grant_id", "grant_state", "grant_state_label", "run_id", "status_label", "grant_url", "run_url", "run_link"},
}
MODEL_OF = {"director_plan.html": "plan", "director_grant.html": "grant", "director_run.html": "run", "director_notice.html": "notice"}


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
            self.approved = dict(db.execute("SELECT id, version FROM approval WHERE proposal_id=1").fetchone())
        clock = lambda: self.now  # noqa: E731
        self.d = Director(self.path, "pilot", BRAND, clock=clock)
        self.w = Director(self.path, "pilot", BRAND, clock=clock)
        self.w.actor = "local-worker"
        self.n = 0

    def key(self) -> str:
        self.n += 1
        return f"{self.n:032x}"

    def tick(self, seconds: int):
        self.now += seconds
        return self

    def grant(self, ceiling=100_000) -> int:
        digest = self.d.preview(1, self.approved["version"], self.approved["id"], ceiling)["digest"]
        return self.d.authorize(1, self.approved["version"], self.approved["id"], digest, self.key(), ceiling)["grant_id"]

    def start(self, grant: int) -> int:
        return self.d.start(grant, self.key())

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


def nav() -> str:
    return "".join(live.render("brand_nav_item.html", brand_id=html.escape(k), name=html.escape(n), current="page" if k == BRAND else "false")
                   for k, n in live.BRANDS.items())


def headings_ok(doc: str) -> bool:
    """Exactly one h1 (page.html's view title), and no two headings on the page share a text."""
    text = lambda h: " ".join(re.sub(r"<[^>]+>", " ", h).split())  # noqa: E731
    h1 = re.findall(r"<h1[^>]*>(.*?)</h1>", doc, re.S)
    every = [text(h) for h in re.findall(r"<(h[1-6])[^>]*>(.*?)</\1>", doc, re.S) for h in [h[1]]]
    return len(h1) == 1 and len(every) == len(set(every))


# #12's English shell (server.render at a449d45 translates these trusted shell strings when serving English).
ENGLISH_SHELL = (('lang="ar" dir="rtl"', 'lang="en" dir="ltr"'), ("مساحة التسويق", "Marketing workspace"),
                 ("تخطَّ إلى المحتوى", "Skip to content"), ("وضع البيانات", "Data mode"),
                 ("بيئة تطوير محلية — بيانات تجريبية، ليست نتائج فعلية", "Local development · synthetic data"),
                 ("تبديل البراند", "Switch brand"), ("البراند:", "Brand:"))


def document(lang: str, title: str, body: str, status: int = 200) -> str:
    shell = live.page(title, "\x00BODY\x00", status, "\x00NAV\x00")
    if lang == "en":
        for arabic, english in ENGLISH_SHELL:   # shell markup only, before the body and brand names go in
            shell = shell.replace(arabic, english)
    return shell.replace("\x00BODY\x00", body, 1).replace("\x00NAV\x00", nav(), 1)


def main(out: Path) -> int:
    failures: list[str] = []
    passes = 0

    def check(ok, msg: str) -> None:
        nonlocal passes
        print(("PASS " if ok else "FAIL ") + msg)
        if ok:
            passes += 1
        else:
            failures.append(msg)

    # 1. Templates against #12's served slots, and labels.
    on_disk = {p.name for p in UI.glob("director_*.html")} | {"execution_item.html"}
    check(on_disk == set(SERVED), f"WP5 template set == #12's named templates (extra={sorted(on_disk - set(SERVED))}, missing={sorted(set(SERVED) - on_disk)})")
    ar, en = dv.load_labels("ar", server.LABELS), dv.load_labels("en")
    ar_l, en_l = dv.label_fields(ar), dv.label_fields(en)
    used_l: set[str] = set()
    for name in sorted(on_disk & set(SERVED)):
        src = (UI / name).read_text(encoding="utf-8")
        ids = set(Template(src).get_identifiers())
        slots, labels = {i for i in ids if not i.startswith("l_")}, {i for i in ids if i.startswith("l_")}
        used_l |= labels
        check(slots <= SERVED[name], f"{name}: binds only slots #12 serves (unserved: {sorted(slots - SERVED[name])})")
        check(labels <= set(ar_l) and labels <= set(en_l), f"{name}: every $l_ label exists in Arabic and English ({sorted(labels - set(ar_l) - set(en_l))})")
        check(not re.search(r"[؀-ۿ]", src) and not re.search(r">\s*[A-Za-z][a-z]+ [a-z]+", src.split("<script>")[0]),
              f"{name}: no literal prose (all text comes from labels)")
        check("button_label" not in slots, f"{name}: button text comes from labels, not #12's Arabic button_label")
    check('name="confirm"' not in (UI / "director_authorize_form.html").read_text(encoding="utf-8"),
          "authorize form posts only #12's fields (the confirmation checkbox is required but unnamed)")
    wp5_keys = set(en) - {"actor.fixture-pilot-operator", "actor.fixture-sample-operator"}
    check(wp5_keys <= set(ar), f"every WP5 key has Arabic ({sorted(wp5_keys - set(ar))[:5]})")
    d_ar, d_en = {k for k in ar if k.startswith("director.")}, {k for k in en if k.startswith("director.")}
    check(d_ar == d_en, f"director.* labels: Arabic and English have the same {len(d_ar)} keys")
    presenter_keys = {k for k in d_en if k.startswith(("director.usage.", "director.button.", "director.link.", "director.notice.text.",
                                                        "director.error.", "director.art.synthetic_label", "director.list_sep",
                                                        "director.cost.actual_value", "director.page_title",
                                                        "director.run.failed_detail", "director.run.failed_budget",
                                                        "director.run.failed_after_budget", "director.plan.title", "director.grant.title",
                                                        "director.run.title", "director.notice.title"))}
    unused = {k for k in d_en if "l_" + k[9:].replace(".", "_").replace("-", "_") not in used_l} - presenter_keys
    check(not unused, f"every template label is used by a template ({sorted(unused)[:6]})")
    check(all(re.search(r"[؀-ۿ]", ar[k]) or ar[k] in ("#", "$0", "—") for k in wp5_keys), "Arabic WP5 labels are Arabic")
    check(all(not re.search(r"[؀-ۿ]", v) for v in en.values()), "English labels contain no Arabic")
    check(set(json.loads((UI / "labels.json").read_text(encoding="utf-8"))) >= live.LABEL_KEYS, "labels.json still has the A-series field codes")
    for group, values in (("ns", ("waiting", "ready", "running", "retry_wait", "succeeded", "failed", "skipped", "cancelled")),
                          ("rs", ("running", "succeeded", "failed", "cancelled")), ("grant", ("active", "used", "revoked", "expired")),
                          ("as", ("running", "success", "transient", "deadline", "invalid_input", "invalid_output", "denied", "cancelled",
                                  "revoked", "expired", "approval_changed", "plan_changed"))):
        check(all(f"{group}.{v}" in ar and f"{group}.{v}" in en for v in values), f"model labels {group}.* complete in both catalogs")

    # 2. Scenarios on the real service.
    root = Path(tempfile.mkdtemp(prefix="wp5-"))
    pages: dict[str, tuple[int, dict]] = {}
    titles = {"plan": "director.plan.title", "grant": "director.grant.title", "run": "director.run.title", "notice": "director.notice.title"}
    models: dict[str, list[dict]] = {k: [] for k in ("plan", "grant", "run", "notice")}
    states: dict[str, dict] = {}
    P = {"ar": dv.Presenter(template_render, ar), "en": dv.Presenter(template_render, en)}

    def add(name, status, build, kind=None):
        bodies = {}
        for lang, p in P.items():
            model = build(p)
            if kind:
                models[kind].append(model)
            bodies[lang] = p.present(model) if kind else model
        pages[name] = (status, bodies)

    ws = Workspace(root, "plan")

    def plan(p, raw="100000", prior=None, w=ws):
        return p.plan_model(w.d, 1, w.approved, raw, request_key="a" * 32, prior=prior)[0]
    add("plan-preview", 200, lambda p: plan(p), "plan")
    add("plan-400-ceiling", 400, lambda p: plan(p, "١٠٠ ألف"), "plan")
    add("plan-400-zero", 400, lambda p: plan(p, "0"), "plan")
    add("plan-arabic-digits", 200, lambda p: plan(p, "٢٠٠٠٠"), "plan")
    stale = ws.d.preview(1, 1, ws.approved["id"], 50_000)["digest"]
    try:
        ws.d.authorize(1, 1, ws.approved["id"], stale, ws.key(), 100_000)
        refused = None
    except Refusal as r:
        refused = (r.status, str(r.reason))
    check(refused == (409, "stale_preview"), f"service: a stale preview is refused 409 stale_preview ({refused})")
    add("notice-409-stale", 409, lambda p: p.notice_model("stale", f"/brands/{BRAND}/proposals/1"), "notice")
    g_active = ws.grant()
    add("plan-authorized", 200, lambda p: plan(p, prior=g_active), "plan")
    ws.tick(60)
    add("grant-active", 200, lambda p: p.grant_model(ws.d, g_active, "b" * 32, "c" * 32), "grant")
    grant_url = f"/brands/{BRAND}/execution-grants/{g_active}"
    start_url = grant_url + "/runs"
    add("notice-503-start", 503, lambda p: p.notice_model("unavailable", grant_url, start_url, {"request_key": "b" * 32}), "notice")
    add("notice-409-closed", 409, lambda p: p.notice_model("closed", grant_url), "notice")
    add("notice-409-key-conflict", 409, lambda p: p.notice_model("key_conflict", grant_url), "notice")

    wr = Workspace(root, "revoked-grant")
    gr = wr.grant()
    wr.tick(30).d.revoke(gr, wr.key())
    add("grant-revoked", 200, lambda p: p.grant_model(wr.d, gr), "grant")
    we = Workspace(root, "expired-grant")
    ge = we.grant()
    we.tick(3700)
    try:
        we.d.start(ge, we.key())
        refused = None
    except Refusal as r:
        refused = (r.status, str(r.reason))
    check(refused == (409, "expired"), f"service: starting an expired grant is refused 409 expired ({refused})")
    add("grant-expired", 200, lambda p: p.grant_model(we.d, ge), "grant")

    def run_page(name, w, run, cursor=0, limit=50):
        states[name] = w.d.inspect(run, cursor, limit)
        add(name, 200, lambda p: p.run_model(w.d, run, cursor, limit), "run")

    w = Workspace(root, "running"); g = w.grant(); r = w.start(g)
    w.ok(r, 2); w.hang(r); w.tick(5)
    run_page("run-running", w, r)
    add("grant-used-running", 200, lambda p, w=w, g=g: p.grant_model(w.d, g), "grant")

    w = Workspace(root, "retrying"); g = w.grant(); r = w.start(g)
    w.ok(r, 3); w.fail(r, "transient"); w.now -= 2; w.hang(r)
    run_page("run-retrying", w, r)

    w = Workspace(root, "succeeded"); g = w.grant(); r = w.start(g)
    w.ok(r, 3); w.fail(r, "transient"); w.ok(r, 3); w.tick(20)
    run_page("run-succeeded-partial", w, r)
    run_page("run-audit-first", w, r, 0, 8)
    run_page("run-audit-middle", w, r, 8, 8)
    total = len(w.d.inspect(r, 0, 100)["events"])
    run_page("run-audit-last", w, r, (total - 1) // 8 * 8, 8)
    add("proposal-executions", 200, lambda p, w=w: p.history(w.d, 1))

    w = Workspace(root, "partial"); g = w.grant(); r = w.start(g)
    w.ok(r, 2); w.text(r, ARTIFACT_TEXT); w.fail(r, "transient"); w.now -= 2; w.ok(r)
    w.tick(1); w.fail(r, "transient"); w.tick(2); w.fail(r, "invalid_output"); w.tick(20)
    run_page("run-partial-failure", w, r)

    m = Workspace(root, "measure"); g = m.grant(); r = m.start(g); m.ok(r); m.hang(r)
    at = m.d.inspect(r)["attempts"]
    w = Workspace(root, "budget"); g = w.grant(at[0]["charged"] + at[1]["reserved"] - 1); r = w.start(g)
    w.ok(r, 2); w.tick(10)
    run_page("run-budget", w, r)

    w = Workspace(root, "cancelled"); g = w.grant(); r = w.start(g)
    w.ok(r, 2); w.hang(r); w.tick(6); w.d.cancel(r, w.key()); w.tick(10)
    run_page("run-cancelled", w, r)

    w = Workspace(root, "revoked-run"); g = w.grant(); r = w.start(g)
    w.ok(r); w.hang(r); w.tick(4); w.d.revoke(g, w.key()); w.tick(10)
    run_page("run-revoked", w, r)

    w = Workspace(root, "expired-run"); g = w.grant(); r = w.start(g)
    w.ok(r); w.tick(3600); w.w.step(r); w.tick(5)
    run_page("run-expired", w, r)

    # 3. The mirror's models carry exactly #12's keys (so the templates see what the server will pass).
    for tpl, kind in MODEL_OF.items():
        served = SERVED[tpl] - {"body"}
        check(all(set(m) == served for m in models[kind]), f"{kind} models carry exactly #12's keys ({len(models[kind])} models)")

    # 4. Content checks.
    body = {(n, lang): b for n, (_, bs) in pages.items() for lang, b in bs.items()}
    esc_title = html.escape(TITLE)
    for (n, lang), b in body.items():
        tag = f"{n}/{lang}"
        if n != "proposal-executions":
            check('class="data-banner synthetic-banner"' in b and html.escape(P[lang].L["director.synthetic.title"]) in b, f"{tag}: synthetic-mode banner")
            check("<h1" not in b and "view-title" not in b, f"{tag}: the body adds no h1 and no second view title (the server's h1 is the view title)")
        if n.startswith(("plan", "grant")):
            check(esc_title in b and TITLE not in b, f"{tag}: proposal title escaped once")
        check("&amp;amp;" not in b and "&amp;lt;" not in b, f"{tag}: nothing escaped twice")
        check(b.count("data-focus") == (1 if n.startswith("notice") else 0), f"{tag}: focus target only on notice pages (PR12-01)")
        if lang == "en":
            stripped = re.sub(r"<bdi>.*?</bdi>|<p class=\"artifact-text\".*?</p>|<pre class=\"raw\".*?</pre>|<code[^>]*>.*?</code>|value=\"[^\"]*\"", "", b, flags=re.S)
            check(not re.search(r"[؀-ۿ]", stripped), f"{tag}: English page has no Arabic outside user data")
    for n, st in states.items():
        for lang in ("ar", "en"):
            b = body[(n, lang)]
            check(all(e["correlation"] not in b for e in st["events"]) and all(a["request_hash"] not in b for a in st["attempts"]),
                  f"{n}/{lang}: no correlation tokens or request hashes")
    E = lambda n: body[(n, "en")]  # noqa: E731
    L = en

    b = E("plan-preview")
    check('method="post" action="/brands/royal-fit-hub/proposals/1/execution-grants"' in b and 'name="request_key" value="' + "a" * 32 in b
          and 'name="digest"' in b and 'id="auth-confirm" required' in b, "plan: authorize form posts the request key and digest; confirmation required")
    check('<form method="get" class="ceiling-form"' in b and 'name="version" value="1"' in b and "aria-invalid" not in b.split('id="ceiling"')[1].split(">")[0],
          "plan: ceiling is a GET form on the same URL with version and approval")
    check(b.count('<tr data-node="') == 6 and 'data-node="video" data-needs="brief copy design"' in b, "plan: six steps with their dependencies")
    b = E("plan-400-ceiling")
    check('value="١٠٠ ألف"' in b and re.search(r'id="ceiling"[^>]*aria-invalid="true"', b) and L["director.error.invalid_ceiling"] in b
          and "auth-form" not in b, "invalid ceiling: typed value kept, field invalid with its message, no authorize form")
    b = E("plan-arabic-digits")
    check('<span class="num">20000</span>' in b and "auth-form" in b, "Arabic-Indic ceiling digits are accepted")
    b = E("plan-authorized")
    check(f'href="{grant_url}"' in b and "auth-form" not in b, "authorized plan: links to its receipt, no second form")
    b = E("grant-active")
    check('data-grant-state="active"' in b and '/runs"' in b and '/revoke"' in b and '<details class="confirm-step">' in b,
          "active receipt: start, and revoke behind a confirmation step")
    b = E("notice-503-start")
    check('data-notice="unavailable"' in b and 'value="' + "b" * 32 in b and f'action="{start_url}"' in b and "data-focus" in b,
          "503: focused notice, same request key in the retry form, link to the current state")
    b = E("grant-used-running")
    check('data-grant-state="used"' in b and '/runs"' not in b and '/revoke"' in b and "/execution-runs/" in b,
          "used receipt: run linked, revoke still offered while it runs")
    for n, s in (("grant-revoked", "revoked"), ("grant-expired", "expired")):
        b = E(n)
        check(f'data-grant-state="{s}"' in b and '/runs"' not in b and '/revoke"' not in b, f"{n}: no start or revoke offered")
    b = E("run-retrying")
    check('data-node="design" data-needs="brief" data-state="retry_wait"' in b and re.search(r'Next attempt <time dir="ltr">\d{4}-', b),
          "retrying: design waits with its next attempt time")
    check('data-node="voice" data-needs="brief copy" data-state="running"' in b and re.search(r'times out at <time dir="ltr">\d{4}-', b),
          "retrying: voice running with its lease deadline")
    check(re.search(r'data-refresh-after="\d+"', b) and "/cancel" in b, "running: refresh scheduled and cancel offered")
    b = E("run-running")
    usage_html = b.split('class="table usage-table"')[1].split("</table>")[0]
    check(">—<" in usage_html and ">Unknown<" not in usage_html and 'data-unknown="false" data-state="running"' in usage_html
          and '<span class="chip" data-state="running">Running</span>' in usage_html,
          "running attempt: — for usage (not Unknown), status chip, reservation shown (PR12-03)")
    b = E("run-succeeded-partial")
    check(L["director.usage.partial"] in b and 'data-refresh-after=""' in b and "/cancel" not in b, "succeeded with a transient attempt: partial estimate, no refresh, no cancel")
    usage_html = b.split('class="table usage-table"')[1].split("</table>")[0]
    unknown_row = re.search(r'<tr data-unknown="true".*?</tr>', usage_html, re.S).group(0)
    check(unknown_row.count(">Unknown<") == 3 and ">0<" not in unknown_row,
          "unknown usage shows Unknown (tokens and estimate), never 0, and the row is marked")
    check(all(f"<bdi>{P['en'].L['node.' + k]}</bdi>" in usage_html for k in ("brief", "copy")), "attempt rows name the step, not only its key")
    check(re.search(r'data-status="succeeded"[^>]*data-close-reason=""', b) and '<p class="rn-detail"></p>' in b, "succeeded run: no closure reason, no failure detail")
    b = E("run-partial-failure")
    check('data-node="design" data-needs="brief" data-state="failed"' in b and 'data-node="video" data-needs="brief copy design" data-state="skipped"' in b
          and 'data-node="voice" data-needs="brief copy" data-state="succeeded"' in b, "partial: design failed, video skipped, voice succeeded")
    check("Skipped because this step failed: <bdi>Design</bdi>" in b, "partial: skipped step names its failed prerequisite")
    check(re.search(r'<p class="rn-detail">“Design” failed after \d attempts\.</p>', b), "failed run: the notice names the failed step and its attempts")
    check(html.escape(ARTIFACT_TEXT) in b and ARTIFACT_TEXT not in b and 'class="artifact-text" dir="auto"' in b and "<script>alert" not in b,
          "artifact text escaped once, inert, dir=auto")
    check('href="#artifact-copy"' in b and 'id="artifact-copy"' in b, "artifacts reachable from the steps table and from their consumers' inputs")
    check('href="/brands/royal-fit-hub/proposals/1/execution-plan">' + L["director.run.rerun_go"] in b, "failed run offers a new plan, not a retry")
    b = E("run-budget")
    check(re.search(r'data-node="brief"[^>]*data-state="failed"', b) and "Step refused: over the token ceiling" in b
          and all(re.search(f'data-node="{k}"[^>]*data-state="skipped"', b) for k in ("copy", "design", "video", "voice")),
          "budget: refused step shows the budget reason without an attempt; dependents skipped (WP5-02)")
    check(re.search(r'<p class="rn-detail">.*refused before its first attempt: over the token ceiling\.</p>', b)
          and re.search(r'<p class="rn-detail">رُفضت «.+» قبل المحاولة الأولى', body[("run-budget", "ar")]), "budget: the notice says the step was refused before any attempt (AR/EN)")
    for n, reason in (("run-cancelled", "cancelled"), ("run-revoked", "revoked"), ("run-expired", "expired")):
        check(f'data-close-reason="{reason}"' in E(n), f"{n}: closure reason bound for its notice")
    b = E("run-cancelled")
    check("System (local worker)" in b and "Pilot workspace operator" in b, "audit: worker and human actors are distinct")
    check(all('data-actor="local-worker"' in row for row in re.findall(r"<tr data-seq.*?</tr>", b, re.S) if "Attempt started" in row),
          "audit: attempts are credited to the worker")
    seqs = {n: [int(s) for s in re.findall(r'<tr data-seq="(\d+)"', E(n))] for n in ("run-audit-first", "run-audit-middle", "run-audit-last")}
    check(seqs["run-audit-first"] == list(range(1, 9)) and seqs["run-audit-middle"] == list(range(9, 17)) and seqs["run-audit-last"][-1] == total,
          "audit: contiguous ascending pages ending at the last event")
    b = E("run-audit-first")
    check('id="audit-start" href=""' in b and 'id="audit-prev" href=""' in b and re.search(r'id="audit-next" href="[^"]*cursor=8&amp;limit=8#audit"', b),
          "audit first page: next only")
    b = E("run-audit-middle")
    check(re.search(r'id="audit-start" href="[^"]*cursor=0&amp;', b) and re.search(r'id="audit-prev" href="[^"]*cursor=0&amp;', b)
          and re.search(r'id="audit-next" href="[^"]*cursor=16&amp;', b), "audit middle: start, previous and next (WP5-03)")
    b = E("run-audit-last")
    check('id="audit-next" href=""' in b and re.search(r'id="audit-prev" href="[^"]*cursor=', b), "audit last page: caught up, previous offered")
    b = body[("proposal-executions", "ar")]
    check(b.count('class="execution-item"') == 1 and "/execution-plan" in b and 'data-grant-state="used"' in b, "proposal history: grant item, run link and plan link")

    # 5. Write documents.
    for lang in ("ar", "en"):
        (out / lang).mkdir(parents=True, exist_ok=True)
    count = 0
    for n, (status, bodies) in pages.items():
        for lang, b in bodies.items():
            if n == "proposal-executions":
                b = f'<div class="page">{b}</div>'
            # The view title stands in for the page-title binding asked of #12 (it sends a fixed "مدير التسويق" today).
            title = TITLE if n == "proposal-executions" else P[lang].L[titles[n.split("-")[0]]]
            doc = document(lang, title, b, status)
            check(headings_ok(doc), f"{n}/{lang}: one h1 ({title[:30]}), no repeated heading")
            (out / lang / f"{n}.html").write_text(doc, encoding="utf-8")
            count += 1
    print(f"\nrendered {count} WP5 pages ({len(pages)} scenarios) to {out}/{{ar,en}} with #12 @ {BACKEND_SHA[:7]} bindings")
    print(f"{passes} passed, {len(failures)} failed")
    print(f"{len(failures)} FAILED" if failures else "ALL PASSED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "ui-wp5-preview")))
