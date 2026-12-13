"""WP3 proposal-lifecycle screens on synthetic fixtures (proposed bindings, not yet a contract).

Renders the staged templates in ui/templates/wp3/ through the live ui/page.html, the same way
server.py composes the A1-A7 pages (string.Template.substitute, scalars escaped once, fragments
composed from templates), using the bindings proposed in ui/docs/wp3-wiring.md (C1-C8) against
the lifecycle in draft PR #5 @ f382c4d. Nothing here talks to a server; all data is invented.

Usage: python3 ui/tools/render_wp3.py OUT_DIR    render + check (exit 1 on failure)
"""
from __future__ import annotations

import copy
import html
import json
import re
import sys
from pathlib import Path
from string import Template

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_preview as live  # noqa: E402  (live page.html, nav, generic error page)

UI = live.UI
WP3 = UI / "templates" / "wp3"
LABELS = json.loads((WP3 / "labels.json").read_text(encoding="utf-8"))
LIFECYCLE_SHA = "f382c4d830788bd52462a007a49de99aa5110b1f"
OPERATOR = "fixture-pilot-operator"  # store.FIXTURES["pilot"][0]: the only actor in the local fixture
KINDS = ("copy", "design", "video", "voice")
NEXT = {"todo": "in_progress", "in_progress": "done"}

# Proposed bindings (ui/docs/wp3-wiring.md C1-C8). K = controlled token, S = escaped scalar, F = fragment.
CONTRACT: dict[str, dict[str, str]] = {
    "proposal_page.html": {
        "brand_id": "K", "status": "K", "status_label": "S", "version": "K",
        "version_count": "K", "brief": "S", "notice": "F", "actions": "F",
        "versions": "F", "change_requests": "F", "approval": "F", "tasks": "F",
    },
    "proposal.html": {"brand_id": "K", "proposal_id": "K", "status": "K", "status_label": "S", "version": "K", "title": "S", "brief": "S"},
    "version_item.html": {"version": "K", "title": "S", "brief": "S", "created_by": "S", "created_at": "K", "current": "K"},
    "change_request_item.html": {"version": "K", "comment": "S", "requested_by": "S", "cr_status": "K", "cr_status_label": "S", "created_at": "K"},
    "change_requests_empty.html": {},
    "approval.html": {"approval_id": "K", "approved_version": "K", "approver": "S", "approved_at": "K"},
    "tasks_pending.html": {},
    "tasks.html": {"approved_version": "K", "task_rows": "F"},
    "task_item.html": {"kind_label": "S", "owner": "S", "task_status": "K", "task_status_label": "S", "advance": "F"},
    "task_advance.html": {"brand_id": "K", "proposal_id": "K", "version": "K", "kind": "K", "kind_label": "S", "next_status": "K", "next_status_label": "S"},
    "task_final.html": {},
    "actions_submit.html": {"brand_id": "K", "proposal_id": "K", "version": "K"},
    "actions_review.html": {"brand_id": "K", "proposal_id": "K", "version": "K", "comment_value": "S", "comment_error": "S", "comment_invalid": "K"},
    "actions_resubmit.html": {
        "brand_id": "K", "proposal_id": "K", "version": "K", "next_version": "K", "title_value": "S", "brief_value": "S",
        "title_error": "S", "brief_error": "S", "title_invalid": "K", "brief_invalid": "K",
    },
    "notice_stale.html": {"current_version": "K", "attempted_version": "K"},
    "notice_invalid.html": {"status_label": "S"},
    "notice_failed.html": {},
    "notice_fields.html": {},
}
LABEL_KEYS = live.LABEL_KEYS | {"comment_required", "comment_too_long"} | {f"status.{s}" for s in ("draft", "in_review", "changes_requested", "approved")} \
    | {"cr_status.open", "cr_status.resolved"} | {f"task_status.{s}" for s in ("todo", "in_progress", "done")} | {f"kind.{k}" for k in KINDS}


def render(template: str, /, **fields: object) -> str:
    return Template((WP3 / template).read_text(encoding="utf-8")).substitute(fields)


def esc(value: object) -> str:
    return html.escape(str(value))


# ---------- synthetic fixtures (invented; not live data) ----------
def snapshot(n: int, title: str, brief: str, day: int) -> dict:
    return {"version": n, "title": title, "brief": brief, "created_by": OPERATOR, "created_at": f"2026-12-{day:02d}T09:00:00Z"}


BASE = {"brand": "royal-fit-hub", "id": 7, "title": "حملة العودة للتمرين — January",
        "brief": "الهدف: رفع مبيعات الحزم.\nالقنوات: Instagram و TikTok.\n<b>ليس وسمًا</b>",
        "versions": [], "requests": [], "approval": None, "tasks": {}}
V1 = snapshot(1, BASE["title"], BASE["brief"], 8)
V2 = snapshot(2, "حملة العودة للتمرين — January (v2)", "الهدف: رفع مبيعات الحزم 15٪ (تقدير).\nالقنوات: Instagram و TikTok و Snapchat.", 10)
CR1 = {"version": 1, "comment": "أضف Snapchat ووضّح أن النسبة تقدير وليست نتيجة فعلية.", "requested_by": OPERATOR, "created_at": "2026-12-09T11:30:00Z"}


def fixture(status: str, versions: list, requests: list = (), approval: dict | None = None, tasks: dict | None = None) -> dict:
    p = copy.deepcopy(BASE)
    p.update(status=status, versions=copy.deepcopy(list(versions)), requests=copy.deepcopy(list(requests)), approval=approval, tasks=tasks or {})
    if versions:
        p["title"], p["brief"] = versions[-1]["title"], versions[-1]["brief"]
    return p


PROPOSALS = {
    "draft": fixture("draft", []),
    "in-review-v1": fixture("in_review", [V1]),
    "changes-requested-v1": fixture("changes_requested", [V1], [dict(CR1, status="open")]),
    "in-review-v2": fixture("in_review", [V1, V2], [dict(CR1, status="resolved")]),
    "approved-v2": fixture("approved", [V1, V2], [dict(CR1, status="resolved")],
                           {"id": 3, "version": 2, "approver": OPERATOR, "approved_at": "2026-12-11T14:05:00Z"},
                           {"copy": "done", "design": "in_progress", "video": "todo", "voice": "todo"}),
    "approved-all-done": fixture("approved", [V1, V2], [dict(CR1, status="resolved")],
                                 {"id": 3, "version": 2, "approver": OPERATOR, "approved_at": "2026-12-11T14:05:00Z"},
                                 dict.fromkeys(KINDS, "done")),
}


# ---------- composition (as server.py would, with the proposed bindings) ----------
def current(p: dict) -> int:
    return p["versions"][-1]["version"] if p["versions"] else 0


def actions(p: dict, form: dict, errors: dict) -> str:
    keys = dict(brand_id=esc(p["brand"]), proposal_id=p["id"], version=current(p))
    if p["status"] == "draft":
        return render("actions_submit.html", **keys)
    if p["status"] == "in_review":
        return render("actions_review.html", **keys, comment_value=esc(form.get("comment", "")),
                      comment_error=esc(LABELS[errors["comment"]]) if "comment" in errors else "",
                      comment_invalid=str("comment" in errors).lower())
    if p["status"] == "changes_requested":
        fields = {f: form.get(f, p[f]) for f in ("title", "brief")}
        return render("actions_resubmit.html", **keys, next_version=current(p) + 1,
                      **{f + "_value": esc(v) for f, v in fields.items()},
                      **{f + "_error": esc(LABELS[errors[f]]) if f in errors else "" for f in ("title", "brief")},
                      **{f + "_invalid": str(f in errors).lower() for f in ("title", "brief")})
    return ""


def tasks(p: dict) -> str:
    if not p["approval"]:
        return render("tasks_pending.html")
    rows = []
    for kind in KINDS:
        status = p["tasks"][kind]
        nxt = NEXT.get(status)
        advance = render("task_advance.html", brand_id=esc(p["brand"]), proposal_id=p["id"], version=p["approval"]["version"],
                         kind=kind, kind_label=esc(LABELS[f"kind.{kind}"]), next_status=nxt,
                         next_status_label=esc(LABELS[f"task_status.{nxt}"])) if nxt else render("task_final.html")
        rows.append(render("task_item.html", kind_label=esc(LABELS[f"kind.{kind}"]), owner=esc(OPERATOR),
                           task_status=status, task_status_label=esc(LABELS[f"task_status.{status}"]), advance=advance))
    return render("tasks.html", approved_version=p["approval"]["version"], task_rows="".join(rows))


def proposal_page(p: dict, notice: str = "", form: dict | None = None, errors: dict | None = None, status: int = 200) -> tuple[int, str]:
    form, errors = form or {}, errors or {}
    if errors:
        notice = render("notice_fields.html")
    versions = "".join(render("version_item.html", version=v["version"], title=esc(v["title"]), brief=esc(v["brief"]),
                              created_by=esc(v["created_by"]), created_at=v["created_at"],
                              current=str(v["version"] == current(p)).lower()) for v in reversed(p["versions"]))
    requests = "".join(render("change_request_item.html", version=r["version"], comment=esc(r["comment"]), requested_by=esc(r["requested_by"]),
                              cr_status=r["status"], cr_status_label=esc(LABELS[f"cr_status.{r['status']}"]), created_at=r["created_at"])
                       for r in reversed(p["requests"]))
    approval = render("approval.html", approval_id=p["approval"]["id"], approved_version=p["approval"]["version"],
                      approver=esc(p["approval"]["approver"]), approved_at=p["approval"]["approved_at"]) if p["approval"] else ""
    # The proposal title is the page h1 (page.html `title`), as the brand name is on the brand page.
    body = render("proposal_page.html", brand_id=esc(p["brand"]), status=p["status"],
                  status_label=esc(LABELS[f"status.{p['status']}"]), version=current(p), version_count=len(p["versions"]),
                  brief=esc(p["brief"]), notice=notice, actions=actions(p, form, errors),
                  versions=versions or '<li class="muted small">لم تُرسل أي نسخة بعد.</li>',
                  change_requests=requests or render("change_requests_empty.html"), approval=approval, tasks=tasks(p))
    return status, live.page(p["title"], body, status, nav(p["brand"]))


def nav(brand: str) -> str:
    return "".join(live.render("brand_nav_item.html", brand_id=esc(k), name=esc(n), current="page" if k == brand else "false")
                   for k, n in live.BRANDS.items())


def brand_list() -> str:
    """C2: the brand page lists every proposal with its status and a link to C1 (form unchanged)."""
    items = [PROPOSALS["approved-v2"], dict(PROPOSALS["changes-requested-v1"], id=6), dict(PROPOSALS["in-review-v2"], id=5),
             dict(PROPOSALS["draft"], id=4, title="إطلاق خط الملابس الرياضية", brief="محتوى مع مدربين.")]
    rows = "".join(render("proposal.html", brand_id=esc(p["brand"]), proposal_id=p["id"], status=p["status"],
                          status_label=esc(LABELS[f"status.{p['status']}"]), version=current(p), title=esc(p["title"]), brief=esc(p["brief"]))
                   for p in items)
    body = live.render("brand.html", brand_id="royal-fit-hub", name=esc(live.BRANDS["royal-fit-hub"]), proposals=rows,
                       title_value="", brief_value="", title_invalid="false", brief_invalid="false", form_errors="",
                       title_error="", brief_error="")
    return live.page(live.BRANDS["royal-fit-hub"], body, 200, nav("royal-fit-hub"))


def scenarios() -> dict[str, tuple[int, str]]:
    typed = "أعد صياغة الرسالة <script>alert(1)</script> & \"Ramadan\" للجمهور"
    long_title = "عنوان " * 25
    return {
        "p-draft.html": proposal_page(PROPOSALS["draft"]),
        "p-in-review-v1.html": proposal_page(PROPOSALS["in-review-v1"]),
        "p-changes-requested.html": proposal_page(PROPOSALS["changes-requested-v1"]),
        "p-in-review-v2.html": proposal_page(PROPOSALS["in-review-v2"]),
        "p-approved.html": proposal_page(PROPOSALS["approved-v2"]),
        "p-approved-all-done.html": proposal_page(PROPOSALS["approved-all-done"]),
        # 409 stale: the user read v1 and tried to decide on it after v2 was submitted.
        "p-409-stale-approve.html": proposal_page(PROPOSALS["in-review-v2"], render("notice_stale.html", current_version=2, attempted_version=1), status=409),
        "p-409-stale-comment.html": proposal_page(PROPOSALS["in-review-v2"], render("notice_stale.html", current_version=2, attempted_version=1),
                                                  {"comment": typed}, status=409),
        # 409 invalid transition: right version, but changes were already requested.
        "p-409-invalid.html": proposal_page(PROPOSALS["changes-requested-v1"], render("notice_invalid.html", status_label=esc(LABELS["status.changes_requested"])), status=409),
        "p-400-comment.html": proposal_page(PROPOSALS["in-review-v1"], form={"comment": "   "}, errors={"comment": "comment_required"}, status=400),
        "p-400-resubmit.html": proposal_page(PROPOSALS["changes-requested-v1"], form={"title": long_title, "brief": typed}, errors={"title": "title_too_long"}, status=400),
        "p-503-approve.html": proposal_page(PROPOSALS["in-review-v2"], render("notice_failed.html"), status=503),
        "p-503-resubmit.html": proposal_page(PROPOSALS["changes-requested-v1"], render("notice_failed.html"), {"title": "حملة v2", "brief": typed}, status=503),
        "brand-lifecycle.html": (200, brand_list()),
        "p-404.html": (404, live.error_page(404)),
    }


def main(out: Path) -> int:
    failures: list[str] = []

    def check(ok: bool, msg: str) -> None:
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            failures.append(msg)

    # 1. Templates match the proposed binding set exactly; labels complete.
    on_disk = {p.name for p in WP3.glob("*.html")}
    check(on_disk == set(CONTRACT), f"wp3 template files == proposed set (extra={sorted(on_disk - set(CONTRACT))}, missing={sorted(set(CONTRACT) - on_disk)})")
    for name in sorted(on_disk & set(CONTRACT)):
        ids = set(Template((WP3 / name).read_text(encoding="utf-8")).get_identifiers())
        check(ids == set(CONTRACT[name]), f"{name} uses exactly its proposed bindings {sorted(CONTRACT[name])} (found {sorted(ids)})")
    check(set(LABELS) == LABEL_KEYS, f"wp3 labels.json has exactly the live codes + lifecycle keys (diff {sorted(set(LABELS) ^ LABEL_KEYS)})")
    live_labels = json.loads((UI / "labels.json").read_text(encoding="utf-8"))
    check(all(LABELS[k] == v for k, v in live_labels.items()), "wp3 labels.json keeps the live field messages unchanged")
    check(live.page_css_block((UI / "page.html").read_text(encoding="utf-8")) == live.inline_css(), "live page.html inline CSS in sync (run render_preview.py --write-css)")

    pages = scenarios()
    css = live.inline_css()
    body = {k: doc.replace(css, "") for k, (_, doc) in pages.items()}
    forms = {k: re.findall(r'<form method="post" action="([^"]+)"[^>]*>(.*?)</form>', b, re.S) for k, b in body.items()}

    def actions_of(name: str) -> list[str]:
        return [a for a, _ in forms[name]]

    def fields_of(name: str, suffix: str) -> list[str]:
        return [sorted(re.findall(r'\sname="([^"]+)"', f)) for a, f in forms[name] if a.endswith(suffix)]

    # 2. Every page: resolved, one h1, Arabic RTL, user text isolated, at most one focus target.
    for name, b in body.items():
        check(not re.search(r"\$\{?[A-Za-z_]", b), f"{name}: no unresolved placeholders")
        check(b.count("<h1") == 1 and 'lang="ar" dir="rtl"' in b, f"{name}: one h1, Arabic RTL")
        check(len(re.findall(r"\sdata-focus[\s>]", b)) <= 1, f"{name}: at most one focus target")
        check("<script>alert(1)" not in b, f"{name}: no unescaped user markup")
        check(not re.search(r"<h[1-3][^>]*>(?:(?!<bdi>|</h).)*(Royal Fit|January|إطلاق خط)", b, re.S), f"{name}: headings with user text use <bdi>")

    # 3. Actions offered per status, posting to the current version with the contract's fields.
    base = "/brands/royal-fit-hub/proposals/7/versions/"
    check(actions_of("p-draft.html") == [base + "0/submit"] and fields_of("p-draft.html", "submit") == [[]], "draft: only submit, at version 0, no fields")
    check(actions_of("p-in-review-v1.html") == [base + "1/approve", base + "1/request-changes"], "in_review v1: approve + request changes on version 1")
    check(fields_of("p-in-review-v1.html", "approve") == [[]] and fields_of("p-in-review-v1.html", "request-changes") == [["comment"]], "approve sends no fields; request-changes sends exactly comment")
    check("اعتماد النسخة <span class=\"num\">1</span>" in body["p-in-review-v1.html"], "approve button names the version")
    check(actions_of("p-changes-requested.html") == [base + "1/resubmit"] and fields_of("p-changes-requested.html", "resubmit") == [["brief", "title"]], "changes_requested: only resubmit (title, brief) on version 1; no approve")
    check("إرسال النسخة <span class=\"num\">2</span>" in body["p-changes-requested.html"], "resubmit names the next version")
    check(actions_of("p-in-review-v2.html") == [base + "2/approve", base + "2/request-changes"], "in_review v2: decisions on version 2 only")
    check("النسخة 2 من 2" in body["p-in-review-v2.html"] and body["p-in-review-v2.html"].count('data-current="true"') == 1, "version N of M and one current marker in history")
    check('data-status="resolved"' in body["p-in-review-v2.html"] and 'data-status="open"' in body["p-changes-requested.html"], "change requests show open / resolved")
    approved = body["p-approved.html"]
    check(not any(a.endswith(("approve", "request-changes", "resubmit", "submit")) for a in actions_of("p-approved.html")), "approved: no decision forms")
    check("اعتُمدت النسخة <span class=\"num\">2</span>" in approved and "رقم الاعتماد <span class=\"num\">3</span>" in approved, "approved: approval names version and approval id")
    adv = [(a, f) for a, f in forms["p-approved.html"] if "/tasks/" in a]
    check([a.rsplit("/", 2)[1] for a, _ in adv] == ["design", "video", "voice"], "tasks: one advance form per unfinished kind (copy is done)")
    check(all(a.startswith(base + "2/tasks/") for a, _ in adv), "tasks advance under the approved version")
    check([re.search(r'value="([^"]+)"', f).group(1) for _, f in adv] == ["done", "in_progress", "in_progress"], "tasks: only the single next step is offered")
    check(approved.count('<th scope="row">') == 4 and approved.count(f"<bdi>{OPERATOR}</bdi>") >= 4, "tasks: four kinds, each with its owner")
    check(not [a for a in actions_of("p-approved-all-done.html") if "/tasks/" in a] and body["p-approved-all-done.html"].count("لا خطوات أخرى") == 4, "all tasks done: no advance forms")
    check('data-state="pending"' in body["p-in-review-v1.html"] and "<table" not in body["p-in-review-v1.html"], "before approval: tasks pending state, no table")

    # 4. 409 stale: nothing for the old version, the current one shown, typed text kept, notice focused.
    for name in ("p-409-stale-approve.html", "p-409-stale-comment.html"):
        b = body[name]
        check(pages[name][0] == 409 and 'id="notice"' in b and 'role="alert"' in b and "data-focus" in b, f"{name}: 409 with focused alert notice")
        check(all("/versions/2/" in a for a in actions_of(name)) and not any("/versions/1/" in a for a in actions_of(name)), f"{name}: decisions only for current version 2")
        check("النسخة 2 من 2" in b and "وصلت نسخة أحدث (النسخة <span class=\"num\">2</span>)" in b, f"{name}: names the newer version")
    typed = "أعد صياغة الرسالة <script>alert(1)</script> & \"Ramadan\" للجمهور"
    check(html.escape(typed) in body["p-409-stale-comment.html"], "409 stale: typed comment preserved, escaped")
    check('aria-invalid="false"' in body["p-409-stale-comment.html"], "409 stale: kept text is not marked invalid")
    inv = body["p-409-invalid.html"]
    check(pages["p-409-invalid.html"][0] == 409 and "لم يعد هذا الإجراء متاحًا" in inv and "«مطلوب تعديل»" in inv, "409 invalid: says the action is no longer available and the actual status")
    check(actions_of("p-409-invalid.html") == [base + "1/resubmit"], "409 invalid: page reflects actual status (resubmit only)")

    # 5. 400 field errors and 503 failed writes: input kept, only the failing field invalid.
    c400 = body["p-400-comment.html"]
    check(pages["p-400-comment.html"][0] == 400 and LABELS["comment_required"] in c400 and 'aria-invalid="true" aria-describedby="comment-error' in c400, "400 comment: message from labels, field invalid")
    r400 = body["p-400-resubmit.html"]
    check(LABELS["title_too_long"] in r400 and html.escape(typed) in r400 and f'value="{html.escape("عنوان " * 25)}"' in r400, "400 resubmit: both inputs kept, escaped")
    check('aria-invalid="true" aria-describedby="title-error' in r400 and 'aria-invalid="false" aria-describedby="brief-error' in r400, "400 resubmit: only title invalid")
    for name in ("p-503-approve.html", "p-503-resubmit.html"):
        check(pages[name][0] == 503 and "لم يُحفظ." in body[name] and 'data-tone="danger"' in body[name], f"{name}: 503 with failure notice")
    check(actions_of("p-503-approve.html")[0] == base + "2/approve", "503 approve: same approve form offered again (safe retry)")
    check(html.escape(typed) in body["p-503-resubmit.html"] and 'value="حملة v2"' in body["p-503-resubmit.html"], "503 resubmit: input kept for retry")
    check("<b>ليس وسمًا</b>" not in body["p-draft.html"] and "&lt;b&gt;ليس وسمًا&lt;/b&gt;" in body["p-draft.html"], "proposal brief escaped")

    # 6. C2 brand list and generic 404.
    bl = body["brand-lifecycle.html"]
    check(all(f'data-status="{s}"' in bl for s in ("draft", "in_review", "changes_requested", "approved")), "brand list shows every status, not only drafts")
    check(len(re.findall(r'href="/brands/royal-fit-hub/proposals/\d+"', bl)) == 4, "brand list links each proposal to its page")
    check(body["p-404.html"] == live.error_page(404).replace(css, "") and "/brands/" not in body["p-404.html"], "unknown proposal uses the generic A3 404 without brand data")

    out.mkdir(parents=True, exist_ok=True)
    for name, (_, doc) in pages.items():
        (out / name).write_text(doc, encoding="utf-8")
    print(f"\nrendered {len(pages)} WP3 fixture pages to {out} (proposed bindings; lifecycle {LIFECYCLE_SHA[:7]})")
    print(f"{len(failures)} FAILED" if failures else "ALL PASSED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "ui-wp3-preview")))
