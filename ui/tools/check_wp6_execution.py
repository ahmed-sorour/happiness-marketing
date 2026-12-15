"""Binding checks for the WP6 Increment 2 execution views (owner: Claude, ui/). No server, no network.

    python3 ui/tools/check_wp6_execution.py

Renders every synthetic state of research_execution_plan, research_grant_receipt, research_run and
research_grant_history in both languages through research_exec_view and asserts the agreed bindings: label parity,
slot table, escaping once, D04 {error, field} mapping, server-minted keys in every command form, UTC epoch times,
research-observations-v1 artifacts (fail closed), $0 actual spend, no self-refresh and no commands in closed states.
"""
import copy
import json
import re
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import research_exec_fixtures as fx  # noqa: E402
import research_exec_view as xv  # noqa: E402
import research_view as rv  # noqa: E402

UI = HERE.parent
passed, failed = 0, []


def check(ok, msg):
    global passed
    if ok:
        passed += 1
    else:
        failed.append(msg)
        print("FAIL", msg)


VIEWS = ("research_execution_plan", "research_grant_receipt", "research_run", "research_grant_history")
PARTIALS = ("research_grant_form", "research_start_form", "research_command_form", "research_chip", "research_run_link",
            "research_grants_table", "research_grant_row", "research_grants_empty", "research_cursor_pager", "research_run_node_row",
            "research_attempt_row", "research_event_row", "research_artifact", "research_artifact_gap", "research_citations",
            "research_citation", "research_artifact_unreadable", "research_artifacts_empty", "research_table_empty",
            "research_execution_active", "research_command_errors")
IDENT = re.compile(r"\$(?:\{(\w+)\}|(\w+))")

# 1. labels: same keys, no two keys bind the same slot name
ar, en = rv.catalog_for("ar"), rv.catalog_for("en")
R = lambda c: {k for k in c if k.startswith("research.")}
check(R(ar) == R(en), f"research labels parity ({sorted(R(ar) ^ R(en))[:5]})")
slots = {}
for k in en:
    if k.startswith("research."):
        slots.setdefault("l_" + k[9:].replace(".", "_").replace("-", "_"), []).append(k)
dup = {s: ks for s, ks in slots.items() if len(ks) > 1}
check(not dup, f"no label slot collisions ({dup})")
check(all(v.strip() for k, v in ar.items() if k.startswith("research.")), "no empty Arabic research labels")

# 2. slot table: every template exists; every fragment slot is used; every identifier is a label, fragment, attr or scalar
for name in VIEWS + PARTIALS:
    p = UI / f"{name}.html"
    check(p.exists(), f"{name}.html exists")
    if not p.exists():
        continue
    ids = {a or b for a, b in IDENT.findall(p.read_text(encoding="utf-8"))}
    labels = {i for i in ids if i.startswith("l_")}
    check(labels <= set(slots), f"{name}: labels defined ({sorted(labels - set(slots))})")
    for frag in rv.FRAGMENTS.get(name, ()):
        check(frag in ids, f"{name}: fragment slot ${frag} used")
    for a in (i for i in ids if i.endswith("_attr")):
        check(("invalid_attr" if a.endswith("_invalid_attr") else a) in rv.ATTRS, f"{name}: ${a} is a closed-set attribute slot")
    src = p.read_text(encoding="utf-8")
    check("<script" not in src and "http-equiv" not in src, f"{name}: no script and no self-refresh")

# 3. every state renders in both languages with nothing left unresolved
STATES = fx.states()
pages = {}
for lang, cat in (("ar", ar), ("en", en)):
    for n, (view, state) in STATES.items():
        try:
            title, body = xv.view_state(cat, fx.BRAND, view, state)
        except Exception as exc:  # noqa: BLE001
            check(False, f"{lang} {n}: renders ({exc!r})")
            continue
        pages[lang, n] = body
        left = [m for m in re.findall(r"\$[a-z_][a-z0-9_]*", body) if m not in ("$0",)]
        check(not left, f"{lang} {n}: no unresolved slots ({left[:3]})")
        check('class="data-banner synthetic-banner"' in body, f"{lang} {n}: synthetic banner")
        check(title and "{" not in title, f"{lang} {n}: title filled ({title})")
check(len(pages) == 2 * len(STATES), f"{len(STATES)} states × 2 languages rendered")

# 4. D04 refusal mapping (with the agreed field, and the reviewed #20 head's {error} alone)
cases = {("confirmation_required", "confirm"): ({"confirm": "confirmation_required"}, None),
         ("confirmation_required", ...): ({"confirm": "confirmation_required"}, None),
         ("invalid_budget", "budget"): ({"budget": "invalid_budget"}, None),
         ("invalid_budget", ...): ({"budget": "invalid_budget"}, None),
         ("stale_preview", None): ({}, "stale_preview"), ("invalid_digest", None): ({}, "stale_preview"),
         ("key_conflict", None): ({}, "key_conflict"), ("closed", None): ({}, "closed"), ("revoked", None): ({}, "closed"),
         ("expired", ...): ({}, "closed"), ("brief_changed", None): ({}, "closed"), ("plan_changed", None): ({}, "closed"),
         ("human_required", None): ({}, "human_required"), ("worker_required", None): ({}, "command_refused"),
         ("pagination", None): ({}, "command_refused")}
for (code, field), want in cases.items():
    ref = {"error": code} if field is ... else {"error": code, "field": field}
    check(xv.exec_errors(ref) == want, f"refusal {ref} → {want} ({xv.exec_errors(ref)})")
for lang in ("ar", "en"):
    for n, fid in (("plan-confirm", "confirm"), ("plan-confirm-nofield", "confirm"), ("plan-budget", "budget")):
        b = pages[lang, n]
        check(b.count('aria-invalid="true"') == 1 and re.search(rf'id="{fid}"[^>]*aria-invalid="true"', b),
              f"{lang} {n}: only #{fid} invalid")
        check(f'href="#{fid}"' in b and 'id="form-errors"' in b, f"{lang} {n}: summary links to #{fid}")
        check(rv.text(rv.catalog_for(lang), "cmd.errors_title") in b, f"{lang} {n}: command summary wording")
    check('value="0"' in pages[lang, "plan-budget"], f"{lang} plan-budget: submitted budget retained")
    check('data-notice="stale_preview"' in pages[lang, "plan-stale"] and "/execution-plan\"" in pages[lang, "plan-stale"],
          f"{lang} plan-stale: notice links to the current plan")
    check('data-notice="key_conflict"' in pages[lang, "plan-key-conflict"], f"{lang} key_conflict notice")
    check('data-notice="closed"' in pages[lang, "grant-closed"], f"{lang} grant-closed notice")
    check('data-notice="finished"' in pages[lang, "run-finished"], f"{lang} cancel on a finished run reads as finished")
    check(" checked" not in pages[lang, "plan-confirm"], f"{lang}: confirm never pre-checked")

# 5. commands: server-minted keys, bound digest and budget, POST only for commands, none in closed states
for lang in ("ar", "en"):
    plan = pages[lang, "plan"]
    forms = re.findall(r'<form method="(\w+)" action="([^"]+)"', plan)
    check(forms and all(m == "get" for m, a in forms if a.endswith("/execution-plan")), f"{lang} plan: budget form is GET")
    check(f'name="digest" value="{fx.BASE_PLAN["digest"]}"' in plan, f"{lang} plan: digest bound from this plan")
    check(f'name="budget" value="{fx.BASE_PLAN["plan"]["limits"]["max_tokens"]}"' in plan, f"{lang} plan: budget bound from this plan")
    check(f'name="key" value="{fx.KEYS["grant"]}"' in plan, f"{lang} plan: grant key")
    check('name="confirm" value="authorize"' in plan, f"{lang} plan: separate confirm=authorize")
    for n, want in (("grant-active", {"start", "revoke"}), ("grant-used-running", {"revoke"}), ("grant-used", set()),
                    ("grant-revoked", set()), ("grant-expired", set()), ("grant-brief-changed", set()), ("grant-plan-changed", set()),
                    ("run-running", {"cancel"}), ("run", set()), ("run-failed", set()), ("run-cancelled", set())):
        b = pages[lang, n]
        got = {c for c in ("start", "revoke", "cancel") if f'value="{fx.KEYS[c]}"' in b}
        check(got == want, f"{lang} {n}: commands {sorted(want)} ({sorted(got)})")
        posts = re.findall(r'<form method="post"', b)
        check(len(posts) == len(want), f"{lang} {n}: one POST form per command")
    check("/briefs/rb-x/revisions/1/execution-plan" in pages[lang, "grant-revoked"], f"{lang} receipt: links its execution plan")
    check("/runs/1/cancel" in pages[lang, "run-running"], f"{lang} run-running: cancel action")

# 6. times, money, artifacts
check(xv.utc(0) == ("1970-01-01T00:00:00Z", "1970-01-01 00:00 UTC"), "utc epoch 0")
check(xv.utc(1797322886)[1] == "2026-12-15 08:21 UTC", "utc display")
check(xv.usd(49) == "$0.000049" and xv.usd(1_234_567) == "$1.234567" and xv.actual(0) == "$0", "money by integer arithmetic")
for lang in ("ar", "en"):
    b = pages[lang, "run"]
    check('<time dir="ltr" class="num" datetime="2026-12-15T08:21:26Z">2026-12-15 08:21 UTC</time>' in b, f"{lang} run: <time> from epoch")
    check('<span class="metric-value num" dir="ltr">$0</span>' in b, f"{lang} run: actual spend $0")
    check("fixture-usd-v1" in b and "$0.000049" in b, f"{lang} run: estimate labelled with the tariff")
    check('href="/brands/royal-fit-hub/research/sources/guide/revisions/1"' in b, f"{lang} run: citation links to the source revision")
    check('data-review="unreviewed"' in b and rv.text(rv.catalog_for(lang), "art.unreviewed") in b, f"{lang} run: unreviewed label")
    live = pages[lang, "run-running"]
    check('data-gap="true"' in live and 'data-review="unreadable"' in live, f"{lang} run-running: evidence gap and fail-closed artifact")
    check('data-unknown="true"' in live and rv.text(rv.catalog_for(lang), "usage.unknown") in live, f"{lang} run-running: unknown usage marked")
    check('role="status"' in live and 'id="run-refresh"' in live, f"{lang} run-running: polite status region and manual refresh")
    check("cursor=20#audit" in live and 'id="audit-start"' not in live, f"{lang} run-running: audit next page by next_cursor")
    check(re.search(r'href="/brands/royal-fit-hub/research/runs/1#audit" hidden', live), f"{lang} run-running: no 'start' on page 1")
    p2 = pages[lang, "run-audit-next"]
    check(re.search(r'href="/brands/royal-fit-hub/research/runs/1#audit">', p2) and re.search(r'cursor=25#audit" rel="next" hidden', p2),
          f"{lang} run-audit-next: start shown, next hidden on a short page")
    check("?before=1" in pages[lang, "grants-paged"] and re.search(r'/grants" hidden', pages[lang, "grants-paged"]),
          f"{lang} grants-paged: older by next_before, newest hidden")
    check(re.search(r'/grants">', pages[lang, "grants-older"]) and re.search(r'before=" rel="next" hidden', pages[lang, "grants-older"]),
          f"{lang} grants-older: newest shown, older hidden")
    check('class="pager"' not in pages[lang, "grants"], f"{lang} grants: no pager for one page")
    check("execution-plan" in pages[lang, "grants-empty"], f"{lang} grants-empty: links to the plan")
for content in ("not-json", "[]", json.dumps({"format": "other-v2", "citations": []}), json.dumps({"format": xv.ARTIFACT_FORMAT}), None):
    html = xv.artifact_html(en, fx.BRAND, {"node": "brand", "generation": 1, "content": content, "digest": "c" * 64})
    check('data-review="unreadable"' in html and "c" * 64 in html, f"artifact {str(content)[:30]!r} fails closed")

# 7. hostile text escaped exactly once
H = '<b x="1">&amp;'
ONCE = escape(H)
hp = copy.deepcopy(fx.BASE_PLAN)
hp["plan"]["brief"]["question"] = H
hp["plan"]["limits"]["tariff"] = H
hg = dict(fx.BASE_GRANT, actor=H)
hr = copy.deepcopy(fx.BASE_RUN)
art = json.loads(hr["artifacts"][0]["content"])
art["citations"][0].update(excerpt=H, locator=H)
art["capability"] = H
hr["artifacts"][0]["content"] = json.dumps(art)
hr["events"][0].update(reason=H, actor=H)
hr["tariff"] = H
for lang, cat in (("ar", ar), ("en", en)):
    out = xv.plan_view(cat, fx.BRAND, hp, H)[1] + xv.grant_view(cat, fx.BRAND, hg, {"start": H, "revoke": H})[1]
    out += xv.run_view(cat, fx.BRAND, hr, hg, H)[1]
    check("<b x=" not in out, f"{lang}: hostile text never raw")
    check(ONCE in out and escape(ONCE) not in out, f"{lang}: hostile text escaped exactly once")

# 8. brief page panel: the inert Increment 1 panel is unchanged; the active panel links the plan and history
for lang, cat in (("ar", ar), ("en", en)):
    inert = rv.render(cat, "research_execution")
    check("disabled" in inert, f"{lang}: inert panel kept for #23")
    act = xv.active_execution_panel(cat, fx.BRAND, "rb-x", 1)
    check("/briefs/rb-x/revisions/1/execution-plan" in act and "/briefs/rb-x/grants" in act and "disabled" not in act,
          f"{lang}: active panel links plan and grant history")

print(f"{passed} passed, {len(failed)} failed")
sys.exit(1 if failed else 0)
