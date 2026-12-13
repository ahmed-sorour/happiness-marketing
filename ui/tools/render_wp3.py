"""WP3 proposal-lifecycle screens on synthetic fixtures, composed as the canonical C1-C8 contract and the M1-M7/C9 wiring agreement do.

Renders the staged templates in ui/templates/wp3/ through the live ui/page.html exactly as
proposal_view.render_detail() and Handler.brand_page() compose them in draft PR #5 at CONTRACT_SHA
(docs/FRONTEND_CONTRACTS.md "C1-C8 proposal reads and browser writes" and "Frontend wiring agreement for M1-M7 and C9"): string.Template.substitute,
scalars escaped once, task_advance forms, server-built retained-input fragments, scoped brand nav, ui/labels.json over the
backend's Arabic defaults. No server is involved and all data is invented.

Usage: python3 ui/tools/render_wp3.py OUT_DIR    render + check (exit 1 on failure)
"""
from __future__ import annotations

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
CONTRACT_SHA = "6a7116649a54120809be19343f3f9a0b54c113ca"
OPERATOR = "fixture-pilot-operator"  # store.FIXTURES["pilot"][0]: the only actor in the local fixture
KINDS = ("copy", "design", "video", "voice")

# proposal_view.LABELS at CONTRACT_SHA (backend defaults), then ui/labels.json over them, as server.py does.
BACKEND_LABELS = {
    "field.comment": "سبب التعديل", "field.title": "العنوان", "field.brief": "الموجز",
    "cr_status.open": "مفتوح", "cr_status.resolved": "تم الحل",
    "action.submit": "إرسال للمراجعة", "action.approve": "اعتماد الإصدار {version}",
    "action.request-changes": "طلب تعديل", "action.resubmit": "إعادة الإرسال",
    "advance.in_progress": "ابدأ مهمة {kind}", "advance.done": "أكمل مهمة {kind}", "advance.retry": "أعد محاولة تحديث مهمة {kind}",
    "actor.fixture-pilot-operator": "مشغّل مساحة التجربة", "actor.fixture-sample-operator": "مشغّل مساحة العينة",
    "status.draft": "مسودة", "status.in_review": "قيد المراجعة", "status.changes_requested": "طُلب تعديل", "status.approved": "معتمد",
    "task_status.todo": "لم تبدأ", "task_status.in_progress": "قيد التنفيذ", "task_status.done": "مكتمل",
    "kind.copy": "نص", "kind.design": "تصميم", "kind.video": "فيديو", "kind.voice": "صوت",
    "conflict.stale_version": "وصلت نسخة أحدث. راجع الإصدار الحالي.", "conflict.invalid_transition": "لم يعد هذا الإجراء متاحًا.",
    "retry": "أعد المحاولة", "failure": "لم يُحفظ. لم يتغيّر شيء.", "comment_required": "أدخل سبب التعديل.",
    "comment_too_long": "الحد الأقصى للتعليق 3000 حرف.", "invalid_fields": "تحقق من الحقول.",
}
UI_LABELS = json.loads((WP3 / "labels.json").read_text(encoding="utf-8"))
LABELS = {**BACKEND_LABELS, **UI_LABELS}
LABEL_KEYS = live.LABEL_KEYS | set(BACKEND_LABELS)

# Bindings each template receives at CONTRACT_SHA. Row templates get every column of their row
# (proposal_view.scalars) plus the listed extras. K = controlled token, S = escaped scalar, F = fragment.
ADVANCE = {"advance_url": "K", "next_status": "K", "next_status_label": "S", "kind_label": "S", "advance_label": "S"}
PROPOSAL_COLS = {"id": "K", "brand_id": "K", "title": "S", "brief": "S", "status": "K"}
CONTRACT: dict[str, dict[str, str]] = {
    "proposal.html": {**PROPOSAL_COLS, "proposal_id": "K", "status_label": "S", "version": "K", "detail_url": "K"},
    "proposal_page.html": {
        **PROPOSAL_COLS, "proposal_id": "K", "version": "K", "version_count": "K", "detail_url": "K", "status_label": "S",
        "versions": "F", "change_requests": "F", "approval_id": "K", "approved_version": "K", "approver": "S", "approver_label": "S", "approved_at": "K",
        "tasks": "F", "actions": "F", "notice": "F",
    },
    "version_item.html": {"proposal_id": "K", "version": "K", "title": "S", "brief": "S", "created_by": "S", "created_by_label": "S", "created_at": "K"},
    "change_request_item.html": {"proposal_id": "K", "version": "K", "comment": "S", "requested_by": "S", "requested_by_label": "S",
                                 "status": "K", "status_label": "S", "created_at": "K"},
    "task_item.html": {"id": "K", "approval_id": "K", "kind": "K", "owner": "S", "owner_label": "S", "status": "K", "task_status": "K",
                       "kind_label": "S", "task_status_label": "S", "advance_form": "F", **{k: v for k, v in ADVANCE.items() if k != "kind_label"}},
    "task_advance.html": dict(ADVANCE),
    "notice.html": {"conflict": "K", "current_version": "K", "message": "S", "retained": "F"},
}
ACTION_BINDINGS = {"action_base": "K", "version": "K", "submit_label": "S", "approve_label": "S", "request_changes_label": "S",
                   "resubmit_label": "S", "comment_value": "S", "title_value": "S", "brief_value": "S",
                   "comment_error": "S", "title_error": "S", "brief_error": "S",
                   "comment_invalid": "K", "title_invalid": "K", "brief_invalid": "K"}
for _name in ("actions_submit.html", "actions_review.html", "actions_resubmit.html"):
    CONTRACT[_name] = dict(ACTION_BINDINGS)
# Bindings the staged design depends on (a subset; unused extras are allowed by substitute()).
REQUIRED = {
    "proposal.html": {"detail_url", "title", "brief", "status", "status_label", "version"},
    "proposal_page.html": {"status", "status_label", "version", "version_count", "brief", "versions", "change_requests", "tasks",
                           "actions", "notice", "approval_id", "approved_version", "approver_label", "approved_at"},
    "version_item.html": {"version", "title", "brief", "created_by_label", "created_at"},
    "change_request_item.html": {"version", "comment", "requested_by_label", "status", "status_label", "created_at"},
    "task_item.html": {"kind_label", "owner_label", "task_status", "task_status_label", "advance_form"},
    "task_advance.html": {"advance_url", "next_status", "advance_label"},
    "notice.html": {"conflict", "current_version", "message", "retained"},
    "actions_submit.html": {"action_base", "submit_label"},
    "actions_review.html": {"action_base", "version", "approve_label", "request_changes_label", "comment_value", "comment_error", "comment_invalid"},
    "actions_resubmit.html": {"action_base", "version", "resubmit_label", "title_value", "brief_value", "title_error", "brief_error",
                              "title_invalid", "brief_invalid"},
}


def render(name: str, /, **fields: object) -> str:
    return Template((WP3 / f"{name}.html").read_text(encoding="utf-8")).substitute(fields)


def escape(value: object) -> str:
    return html.escape(str(value))


def scalars(row: dict) -> dict:
    return {k: escape(v) if v is not None else "" for k, v in row.items()}


# ---------- synthetic fixtures (invented; not live data), shaped as the SQLite rows ----------
TITLE1, BRIEF1 = "حملة العودة للتمرين — January", "الهدف: رفع مبيعات الحزم.\nالقنوات: Instagram و TikTok.\n<b>ليس وسمًا</b>"
TITLE2, BRIEF2 = "حملة العودة للتمرين — January (v2)", "الهدف: رفع مبيعات الحزم 15٪ (تقدير).\nالقنوات: Instagram و TikTok و Snapchat."
V1 = {"proposal_id": 7, "version": 1, "title": TITLE1, "brief": BRIEF1, "created_by": OPERATOR, "created_at": "2026-12-08 09:00:00"}
V2 = {"proposal_id": 7, "version": 2, "title": TITLE2, "brief": BRIEF2, "created_by": OPERATOR, "created_at": "2026-12-10 09:00:00"}
CR1 = {"proposal_id": 7, "version": 1, "comment": "أضف Snapchat ووضّح أن النسبة تقدير وليست نتيجة فعلية.", "requested_by": OPERATOR, "created_at": "2026-12-09 11:30:00"}
APPROVAL = {"id": 3, "proposal_id": 7, "version": 2, "approver": OPERATOR, "approved_at": "2026-12-11 14:05:00"}


def model(status: str, versions: list, requests: list = (), approval: dict | None = None, tasks: dict | None = None, pid: int = 7) -> dict:
    title, brief = (versions[-1]["title"], versions[-1]["brief"]) if versions else (TITLE1, BRIEF1)
    rows = [{"id": i + 1, "approval_id": approval["id"], "kind": k, "owner": OPERATOR, "status": tasks[k]} for i, k in enumerate(KINDS)] if approval else []
    return {"proposal": {"id": pid, "brand_id": "royal-fit-hub", "title": title, "brief": brief, "status": status},
            "versions": list(reversed(versions)), "requests": list(reversed(requests)), "approval": approval, "tasks": rows}


MODELS = {
    "draft": model("draft", []),
    "in-review-v1": model("in_review", [V1]),
    "changes-requested": model("changes_requested", [V1], [dict(CR1, status="open")]),
    "in-review-v2": model("in_review", [V1, V2], [dict(CR1, status="resolved", created_at="")]),  # legacy request: unknown timestamp
    "approved": model("approved", [V1, V2], [dict(CR1, status="resolved")], APPROVAL,
                      {"copy": "done", "design": "in_progress", "video": "todo", "voice": "todo"}),
    "approved-all-done": model("approved", [V1, V2], [dict(CR1, status="resolved")], APPROVAL, dict.fromkeys(KINDS, "done")),
}


def utc_timestamp(value: str | None) -> str:
    return escape(value.replace(" ", "T") + "Z") if value else ""


# ---------- proposal_view.render_detail() at CONTRACT_SHA, line by line ----------
def render_detail(m: dict, feedback: dict) -> str:
    p = m["proposal"]
    version = m["versions"][0]["version"] if m["versions"] else 0
    url = f"/brands/{p['brand_id']}/proposals/{p['id']}"
    base = f"{url}/versions/{version}"
    retry = feedback.get("action") if feedback.get("notice") == "failure" else None
    fields = dict(scalars(p), proposal_id=p["id"], version=version, version_count=len(m["versions"]),
                  detail_url=url, status_label=escape(LABELS["status." + p["status"]]))

    def item_fields(row: dict, actor: str) -> dict:
        values = scalars(row)
        values[actor + "_label"] = escape(LABELS.get("actor." + row[actor], row[actor]))
        if "created_at" in values:
            values["created_at"] = utc_timestamp(row["created_at"])
        return values

    fields["versions"] = "".join(render("version_item", **item_fields(row, "created_by")) for row in m["versions"])
    fields["change_requests"] = "".join(render("change_request_item", **item_fields(row, "requested_by"),
                                               status_label=escape(LABELS["cr_status." + row["status"]])) for row in m["requests"])
    app = m["approval"]
    for name, column in (("approval_id", "id"), ("approved_version", "version"), ("approver", "approver"), ("approved_at", "approved_at")):
        fields[name] = escape(app[column]) if app else ""
    fields["approved_at"] = utc_timestamp(app["approved_at"]) if app else ""
    fields["approver_label"] = escape(LABELS.get("actor." + app["approver"], app["approver"])) if app else ""
    items = []
    for row in m["tasks"]:
        kind, status = row["kind"], row["status"]
        next_status = {"todo": "in_progress", "in_progress": "done", "done": ""}[status]
        controls = dict(advance_url=f"{base}/tasks/{kind}/advance" if next_status else "", next_status=next_status,
                        next_status_label=escape(LABELS["task_status." + next_status]) if next_status else "",
                        kind_label=escape(LABELS["kind." + kind]), advance_label="")
        if next_status:
            key = "retry" if retry == f"tasks/{kind}/advance" else next_status
            controls["advance_label"] = escape(LABELS["advance." + key].replace("{kind}", LABELS["kind." + kind]))
        form = render("task_advance", **controls) if next_status else ""
        items.append(render("task_item", **item_fields(row, "owner"), **controls, task_status=status,
                            task_status_label=escape(LABELS["task_status." + status]), advance_form=form))
    fields["tasks"] = "".join(items)
    values = feedback.get("values", {})
    errors = feedback.get("field_errors", {})
    action = {"draft": "submit", "in_review": "review", "changes_requested": "resubmit"}.get(p["status"])
    bindings: dict[str, object] = {"action_base": base, "version": version}
    for name in ("submit", "approve", "request-changes", "resubmit"):
        caption = LABELS["retry"] if retry == name else LABELS["action." + name].replace("{version}", str(version))
        bindings[name.replace("-", "_") + "_label"] = escape(caption)
    for name in ("comment", "title", "brief"):
        bindings[name + "_invalid"] = str(name in errors).lower()
        bindings[name + "_value"] = escape(values.get(name, p[name] if name in ("title", "brief") else ""))
        bindings[name + "_error"] = escape(LABELS[errors[name]]) if name in errors else ""
    fields["actions"] = render("actions_" + action, **bindings) if action else ""
    fields["notice"] = ""
    if feedback:
        editable = {"resubmit": {"title", "brief"}, "review": {"comment"}}.get(action, set())
        retained = "".join(f'<textarea readonly dir="auto" aria-label="{escape(LABELS["field." + key])}">{escape(value)}</textarea>'
                           for key, value in values.items() if key in ("title", "brief", "comment") and key not in editable)
        fields["notice"] = render("notice", conflict=feedback["conflict"], current_version=version,
                                  message=escape(LABELS[feedback["notice"]]), retained=retained)
    return render("proposal_page", **fields)


def proposal_page(m: dict, feedback: dict | None = None, status: int = 200) -> tuple[int, str]:
    # Handler.proposal_page() at CONTRACT_SHA passes the scoped brand switcher (M4).
    return status, live.page(m["proposal"]["title"], render_detail(m, feedback or {}), status, nav())


def nav() -> str:
    return "".join(live.render("brand_nav_item.html", brand_id=escape(k), name=escape(n), current="page" if k == "royal-fit-hub" else "false")
                   for k, n in live.BRANDS.items())


def feedback(kind: str, values: dict, **extra) -> dict:
    """lifecycle_write() feedback: 409 conflict, 400 field errors or 503 failure."""
    fb = dict(values=values, field_errors={}, conflict="")
    if kind in ("stale_version", "invalid_transition"):
        fb.update(conflict=kind, notice="conflict." + kind)
    elif kind == "fields":
        fb.update(field_errors=extra["errors"], notice="invalid_fields")
    else:
        fb.update(notice="failure", action=extra["action"])
    return fb


def brand_list() -> str:
    """Handler.brand_page() at CONTRACT_SHA: every proposal, newest first, with status and detail link."""
    rows_in = [MODELS["approved"]["proposal"], dict(MODELS["changes-requested"]["proposal"], id=6),
               dict(MODELS["in-review-v2"]["proposal"], id=5), dict(MODELS["draft"]["proposal"], id=4, title="إطلاق خط الملابس الرياضية", brief="محتوى مع مدربين.")]
    versions = {7: 2, 6: 1, 5: 2, 4: 0}
    rows = "".join(render("proposal", **scalars(dict(r, version=versions[r["id"]])), proposal_id=r["id"],
                               status_label=escape(LABELS["status." + r["status"]]), detail_url=f"/brands/royal-fit-hub/proposals/{r['id']}")
                   for r in rows_in)
    body = live.render("brand.html", brand_id="royal-fit-hub", name=escape(live.BRANDS["royal-fit-hub"]), proposals=rows,
                       title_value="", brief_value="", title_invalid="false", brief_invalid="false", form_errors="", title_error="", brief_error="")
    return live.page(live.BRANDS["royal-fit-hub"], body, 200, nav())


TYPED = "أعد صياغة الرسالة <script>alert(1)</script> & \"Ramadan\" للجمهور"
LONG_TITLE = "عنوان " * 25


def scenarios() -> dict[str, tuple[int, str]]:
    return {
        "p-draft.html": proposal_page(MODELS["draft"]),
        "p-in-review-v1.html": proposal_page(MODELS["in-review-v1"]),
        "p-changes-requested.html": proposal_page(MODELS["changes-requested"]),
        "p-in-review-v2.html": proposal_page(MODELS["in-review-v2"]),
        "p-approved.html": proposal_page(MODELS["approved"]),
        "p-approved-all-done.html": proposal_page(MODELS["approved-all-done"]),
        # 409 stale: the comment was typed against v1; v2 is current and still in review -> comment stays editable.
        "p-409-stale-comment.html": proposal_page(MODELS["in-review-v2"], feedback("stale_version", {"comment": TYPED}), 409),
        # 409 stale: a revision typed against v1 after v2 was already approved -> kept read-only in the notice.
        "p-409-stale-resubmit.html": proposal_page(MODELS["approved"], feedback("stale_version", {"title": "حملة v2", "brief": TYPED}), 409),
        "p-409-invalid.html": proposal_page(MODELS["changes-requested"], feedback("invalid_transition", {}), 409),
        "p-400-comment.html": proposal_page(MODELS["in-review-v1"], feedback("fields", {"comment": "   "}, errors={"comment": "comment_required"}), 400),
        "p-400-resubmit.html": proposal_page(MODELS["changes-requested"], feedback("fields", {"title": LONG_TITLE, "brief": TYPED}, errors={"title": "title_too_long"}), 400),
        "p-503-approve.html": proposal_page(MODELS["in-review-v2"], feedback("failure", {}, action="approve"), 503),
        "p-503-resubmit.html": proposal_page(MODELS["changes-requested"], feedback("failure", {"title": "حملة v2", "brief": TYPED}, action="resubmit"), 503),
        "p-503-task.html": proposal_page(MODELS["approved"], feedback("failure", {"status": "in_progress"}, action="tasks/video/advance"), 503),
        "brand-lifecycle.html": (200, brand_list()),
        "p-404.html": (404, live.error_page(404)),
    }


def main(out: Path) -> int:
    failures: list[str] = []

    def check(ok: bool, msg: str) -> None:
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            failures.append(msg)

    # 1. Templates: canonical names, only canonical bindings, the ones the design needs; labels.
    on_disk = {p.name for p in WP3.glob("*.html")}
    check(on_disk == set(CONTRACT), f"wp3 templates == canonical set (extra={sorted(on_disk - set(CONTRACT))}, missing={sorted(set(CONTRACT) - on_disk)})")
    for name in sorted(on_disk & set(CONTRACT)):
        ids = set(Template((WP3 / name).read_text(encoding="utf-8")).get_identifiers())
        check(ids <= set(CONTRACT[name]), f"{name} uses only canonical bindings (extra {sorted(ids - set(CONTRACT[name]))})")
        check(REQUIRED[name] <= ids, f"{name} uses the bindings the design needs (missing {sorted(REQUIRED[name] - ids)})")
    check(set(UI_LABELS) == LABEL_KEYS, f"wp3 labels.json overrides every backend label + the live codes (diff {sorted(set(UI_LABELS) ^ LABEL_KEYS)})")
    live_labels = json.loads((UI / "labels.json").read_text(encoding="utf-8"))
    check(all(UI_LABELS[k] == v for k, v in live_labels.items()), "wp3 labels.json keeps the live field messages unchanged")
    check(live.page_css_block((UI / "page.html").read_text(encoding="utf-8")) == live.inline_css(), "live page.html inline CSS in sync")

    pages = scenarios()
    css = live.inline_css()
    body = {k: doc.replace(css, "") for k, (_, doc) in pages.items()}
    forms = {k: re.findall(r'<form method="post" action="([^"]+)"[^>]*>(.*?)</form>', b, re.S) for k, b in body.items()}
    acts = {k: [a for a, _ in v] for k, v in forms.items()}

    def fields_of(name: str, suffix: str) -> list[list[str]]:
        return [sorted(re.findall(r'\sname="([^"]+)"', f)) for a, f in forms[name] if a.endswith(suffix)]

    # 2. Every page.
    for name, b in body.items():
        check(not re.search(r"\$\{?[A-Za-z_]", b), f"{name}: no unresolved placeholders")
        check(b.count("<h1") == 1 and 'lang="ar" dir="rtl"' in b, f"{name}: one h1, Arabic RTL")
        check(len(re.findall(r"\sdata-focus[\s>]", b)) <= 1, f"{name}: at most one focus target")
        check("<script>alert(1)" not in b and "<b>ليس" not in b, f"{name}: user markup escaped")
        check(not re.search(r"<h[1-3][^>]*>(?:(?!<bdi>|</h).)*(Royal Fit|January|إطلاق خط)", b, re.S), f"{name}: headings with user text use <bdi>")

    # 3. Status -> actions, all on the current version with the contract's fields.
    base = "/brands/royal-fit-hub/proposals/7/versions/"
    check(acts["p-draft.html"] == [base + "0/submit"] and fields_of("p-draft.html", "submit") == [[]], "draft: submit at version 0, no fields")
    check(acts["p-in-review-v1.html"] == [base + "1/approve", base + "1/request-changes"], "in review v1: approve + request changes on v1")
    check(fields_of("p-in-review-v1.html", "approve") == [[]] and fields_of("p-in-review-v1.html", "request-changes") == [["comment"]], "approve: no fields; request-changes: exactly comment")
    check(LABELS["action.approve"].replace("{version}", "1") in body["p-in-review-v1.html"], "approve button names the version (M7 action.approve)")
    check(acts["p-changes-requested.html"] == [base + "1/resubmit"] and fields_of("p-changes-requested.html", "resubmit") == [["brief", "title"]], "changes requested: only resubmit (title, brief)")
    check(f'value="{escape(TITLE1)}"' in body["p-changes-requested.html"], "resubmit form starts from the current text")
    check(acts["p-in-review-v2.html"] == [base + "2/approve", base + "2/request-changes"] and "النسخة 2 من 2" in body["p-in-review-v2.html"], "in review v2: decisions on v2, version N of M")
    check('data-status="resolved"' in body["p-in-review-v2.html"] and 'data-status="open"' in body["p-changes-requested.html"], "change requests carry open / resolved")
    check('datetime=""></time>' in body["p-in-review-v2.html"], "legacy change request: empty timestamp renders as an empty (hidden) <time>")
    ap = body["p-approved.html"]
    check(not [a for a in acts["p-approved.html"] if not "/tasks/" in a], "approved: no decision forms")
    check('<div class="review" data-status="approved">' in ap and "رقم الاعتماد <span class=\"num\">3</span>" in ap, "approved: approval block shown with its id")
    check('<div class="review" data-status="in_review">' in body["p-in-review-v1.html"], "not approved: approval block and task table hidden by status")
    adv = [(a, f) for a, f in forms["p-approved.html"] if "/tasks/" in a]
    check([a.rsplit("/", 2)[1] for a, _ in adv] == ["design", "video", "voice"] and all(a.startswith(base + "2/tasks/") for a, _ in adv), "tasks: one advance per unfinished kind, on the approved version")
    check([re.search(r'value="([^"]+)"', f).group(1) for _, f in adv] == ["done", "in_progress", "in_progress"], "tasks: only the next step")
    OP = LABELS["actor." + OPERATOR]
    check(ap.count('<th scope="row">') == 4 and ap.count(f"<bdi>{OP}</bdi>") >= 4 and f"<bdi>{OPERATOR}</bdi>" not in ap, "tasks: four kinds, each owner by display name (C9)")
    for _, f in adv:
        k = re.search(r'value="([^"]+)"', f).group(1)
        check(any(LABELS["advance." + k].replace("{kind}", LABELS["kind." + kind]) in f for kind in KINDS), f"task button names action + kind (M2): {k}")
    check(f"<bdi>{OP}</bdi>" in body["p-in-review-v2.html"] and f"بواسطة <bdi>{OP}</bdi>" in ap, "history, requests and approval show the actor display name (C9)")
    check('datetime="2026-12-11T14:05:00Z">2026-12-11T14:05:00Z</time>' in ap, "timestamps render as UTC ISO with Z (M6)")
    check(LABELS["cr_status.resolved"] in body["p-in-review-v2.html"] and LABELS["cr_status.open"] in body["p-changes-requested.html"], "change-request status from cr_status.* (M5)")
    check(not [a for a in acts["p-approved-all-done.html"] if "/tasks/" in a], "all done: no advance forms")
    check("<tbody></tbody>" in body["p-in-review-v1.html"], "before approval: empty task list (pending state shown by status)")
    check('<ol class="timeline"></ol>' in body["p-draft.html"] and '<ul class="list cr-list"></ul>' in body["p-draft.html"], "draft: empty history and requests (empty notes shown by CSS)")

    # 4. 409s.
    st = body["p-409-stale-comment.html"]
    check(pages["p-409-stale-comment.html"][0] == 409 and 'data-conflict="stale_version"' in st and "data-focus" in st, "409 stale: focused conflict notice")
    check(acts["p-409-stale-comment.html"] == [base + "2/approve", base + "2/request-changes"], "409 stale: decisions only for current v2")
    check(f">{escape(TYPED)}</textarea>" in st and 'readonly' not in st.split('id="notice"')[1].split("</div>")[0], "409 stale: typed comment kept in the editable field")
    sr = body["p-409-stale-resubmit.html"]
    check(f'<textarea readonly dir="auto" aria-label="{LABELS["field.brief"]}">' + escape(TYPED) in sr and not [a for a in acts["p-409-stale-resubmit.html"] if "resubmit" in a], "409 stale after approval: revision kept read-only, no resubmit offered")
    inv = body["p-409-invalid.html"]
    check('data-conflict="invalid_transition"' in inv and LABELS["conflict.invalid_transition"] in inv and acts["p-409-invalid.html"] == [base + "1/resubmit"], "409 invalid: says so; page reflects actual status")

    # 5. 400 / 503.
    c400 = body["p-400-comment.html"]
    check('aria-invalid="true" aria-describedby="comment-error' in c400, "400 comment: field marked aria-invalid (M1)")
    check(pages["p-400-comment.html"][0] == 400 and LABELS["comment_required"] in c400 and 'data-conflict=""' in c400, "400 comment: message from labels, field-error notice")
    r400 = body["p-400-resubmit.html"]
    check(LABELS["title_too_long"] in r400 and f'value="{escape(LONG_TITLE)}"' in r400 and f">{escape(TYPED)}</textarea>" in r400, "400 resubmit: both inputs kept, escaped")
    check('value="' + escape(LONG_TITLE) + '" aria-invalid="true"' in r400 and 'aria-invalid="false" aria-describedby="brief-error' in r400, "400 resubmit: only title aria-invalid (M1)")
    check('<span id="title-error" class="error">' + LABELS["title_too_long"] in r400 and '<span id="brief-error" class="error"></span>' in r400, "400 resubmit: only the title has an error")
    a503 = body["p-503-approve.html"]
    check(pages["p-503-approve.html"][0] == 503 and LABELS["failure"] in a503 and f'approve" class="actions">\n  <button type="submit" class="btn btn-primary">{LABELS["retry"]}' in a503, "503 approve: failure notice; approve button reads retry")
    check(f">{escape(TYPED)}</textarea>" in body["p-503-resubmit.html"] and LABELS["retry"] in body["p-503-resubmit.html"], "503 resubmit: input kept, retry")
    check(all("احتفظنا بما كتبته" not in body[n] for n in body), "failure notice makes no claim about kept input (Gemini WP3-M3)")
    check('class="retained"></div>' in a503, "503 approve: no retained input, so the retained caption is hidden by CSS")
    t503 = body["p-503-task.html"]
    check(f'value="in_progress">{LABELS["advance.retry"].replace("{kind}", LABELS["kind.video"])}</button>' in t503, "503 task: that task's button reads retry with its kind")
    check("status" not in t503.split('id="notice"')[1].split("</div>")[0] or "in_progress" not in t503.split('id="notice"')[1].split("</div>")[0], "503 task: machine status not echoed in the notice (M3)")

    for name in ("p-approved.html", "p-409-stale-comment.html", "p-503-task.html"):
        check('href="/brands/royal-fit-hub" aria-current="page"' in body[name] or 'aria-current="page" href="/brands/royal-fit-hub"' in body[name], f"{name}: scoped brand nav marks the brand current (M4)")
    # 6. Brand list (C2) and generic 404.
    bl = body["brand-lifecycle.html"]
    check(all(f'data-status="{s}"' in bl for s in ("draft", "in_review", "changes_requested", "approved")), "brand list shows every status")
    check(len(re.findall(r'<a href="/brands/royal-fit-hub/proposals/\d+">', bl)) == 4, "brand list links each proposal (detail_url)")
    check(body["p-404.html"] == live.error_page(404).replace(css, "") and "/brands/" not in body["p-404.html"], "unknown proposal: generic A3 404")

    out.mkdir(parents=True, exist_ok=True)
    for name, (_, doc) in pages.items():
        (out / name).write_text(doc, encoding="utf-8")
    print(f"\nrendered {len(pages)} WP3 fixture pages to {out} (canonical C1-C8 @ {CONTRACT_SHA[:7]})")
    print(f"{len(failures)} FAILED" if failures else "ALL PASSED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "ui-wp3-preview")))
