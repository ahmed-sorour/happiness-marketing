"""Scoped read model and default bindings for the WP3 frontend handoff."""
from html import escape

LABELS = {
    "field.comment": "سبب التعديل", "field.title": "العنوان", "field.brief": "الموجز",
    "cr_status.open": "مفتوح", "cr_status.resolved": "تم الحل",
    "action.submit": "إرسال للمراجعة", "action.approve": "اعتماد الإصدار {version}",
    "action.request-changes": "طلب تعديل", "action.resubmit": "إعادة الإرسال",
    "advance.in_progress": "ابدأ مهمة {kind}", "advance.done": "أكمل مهمة {kind}",
    "advance.retry": "أعد محاولة تحديث مهمة {kind}",
    "actor.fixture-pilot-operator": "مشغّل مساحة التجربة",
    "actor.fixture-sample-operator": "مشغّل مساحة العينة",
    "status.draft": "مسودة", "status.in_review": "قيد المراجعة",
    "status.changes_requested": "طُلب تعديل", "status.approved": "معتمد",
    "task_status.todo": "لم تبدأ", "task_status.in_progress": "قيد التنفيذ", "task_status.done": "مكتمل",
    "kind.copy": "نص", "kind.design": "تصميم", "kind.video": "فيديو", "kind.voice": "صوت",
    "conflict.stale_version": "وصلت نسخة أحدث. راجع الإصدار الحالي.",
    "conflict.invalid_transition": "لم يعد هذا الإجراء متاحًا.",
    "retry": "أعد المحاولة", "failure": "لم يُحفظ. لم يتغيّر شيء.", "comment_required": "أدخل سبب التعديل.",
    "comment_too_long": "الحد الأقصى للتعليق 3000 حرف.", "invalid_fields": "تحقق من الحقول.",
}
DEFAULTS = {
    "proposal_page": """<p><bdi>$brief</bdi></p><p>$status_label · الإصدار $version ($version_count)</p>
        $notice<section>$actions</section><section>$versions</section><section>$change_requests</section>
        <p>$approval_id $approved_version $approver_label $approved_at</p><section>$tasks</section>""",
    "version_item": "<article>$version <bdi>$title</bdi><p><bdi>$brief</bdi></p>$created_by_label $created_at</article>",
    "change_request_item": "<article>$version <bdi>$comment</bdi> $requested_by_label $status_label $created_at</article>",
    "task_item": "<article>$kind_label · $owner_label · $task_status_label $advance_form</article>",
    "task_advance": ('<form method="post" action="$advance_url">'
                     '<button name="status" value="$next_status">$advance_label</button></form>'),
    "notice": '<section role="alert" tabindex="-1" autofocus data-conflict="$conflict">$message ($current_version) $retained</section>',
    "actions_submit": '<form method="post" action="$action_base/submit"><button>$submit_label</button></form>',
    "actions_review": """<form method="post" action="$action_base/approve"><button>$approve_label</button></form>
        <form method="post" action="$action_base/request-changes"><label>سبب التعديل
        <textarea name="comment" aria-invalid="$comment_invalid" aria-describedby="comment-error">$comment_value</textarea></label><span id="comment-error">$comment_error</span><button>$request_changes_label</button></form>""",
    "actions_resubmit": """<form method="post" action="$action_base/resubmit"><label>العنوان
        <input name="title" aria-invalid="$title_invalid" aria-describedby="title-error" value="$title_value"></label><span id="title-error">$title_error</span><label>الموجز
        <textarea name="brief" aria-invalid="$brief_invalid" aria-describedby="brief-error">$brief_value</textarea></label><span id="brief-error">$brief_error</span><button>$resubmit_label</button></form>""",
}


def detail(db, brand, proposal_id):
    db.execute("BEGIN")
    proposal = db.execute("SELECT * FROM proposal WHERE brand_id=? AND id=?", (brand, proposal_id)).fetchone()
    if proposal is None:
        return None
    key = (proposal_id,)
    versions = db.execute("SELECT * FROM proposal_version WHERE proposal_id=? ORDER BY version DESC", key).fetchall()
    requests = db.execute("SELECT * FROM change_request WHERE proposal_id=? ORDER BY version DESC", key).fetchall()
    approval = db.execute("SELECT * FROM approval WHERE proposal_id=?", key).fetchone()
    tasks = db.execute("SELECT * FROM production_task WHERE approval_id=? ORDER BY id",
                       (approval["id"],)).fetchall() if approval else []
    return dict(proposal=proposal, versions=versions, requests=requests, approval=approval, tasks=tasks)


def scalars(fields):
    return {k: escape(str(v)) if v is not None else "" for k, v in dict(fields).items()}


def utc_timestamp(value):
    # SQLite CURRENT_TIMESTAMP is UTC at second precision.
    return escape(value.replace(" ", "T") + "Z") if value else ""


def render_detail(model, feedback, render, labels):
    p = model["proposal"]
    version = model["versions"][0]["version"] if model["versions"] else 0
    url = f"/brands/{p['brand_id']}/proposals/{p['id']}"
    base = f"{url}/versions/{version}"
    retry = feedback.get("action") if feedback.get("notice") == "failure" else None
    fields = dict(scalars(p), proposal_id=p["id"], version=version, version_count=len(model["versions"]),
                  detail_url=url, status_label=escape(labels["status." + p["status"]]))
    def item_fields(row, actor):
        values = scalars(row)
        values[actor + "_label"] = escape(labels.get("actor." + row[actor], row[actor]))
        if "created_at" in values:
            values["created_at"] = utc_timestamp(row["created_at"])
        return values

    fields["versions"] = "".join(render("version_item", **item_fields(row, "created_by"))
                                 for row in model["versions"])
    fields["change_requests"] = "".join(
        render("change_request_item", **item_fields(row, "requested_by"),
               status_label=escape(labels["cr_status." + row["status"]]))
        for row in model["requests"])
    app = model["approval"]
    for name, column in (("approval_id", "id"), ("approved_version", "version"),
                         ("approver", "approver"), ("approved_at", "approved_at")):
        fields[name] = escape(str(app[column])) if app else ""
    fields["approved_at"] = utc_timestamp(app["approved_at"]) if app else ""
    fields["approver_label"] = escape(labels.get("actor." + app["approver"], app["approver"])) if app else ""
    items = []
    for row in model["tasks"]:
        kind, status = row["kind"], row["status"]
        next_status = {"todo": "in_progress", "in_progress": "done", "done": ""}[status]
        advance_url = f"{base}/tasks/{kind}/advance" if next_status else ""
        controls = dict(advance_url=advance_url, next_status=next_status,
                        next_status_label=escape(labels["task_status." + next_status]) if next_status else "",
                        kind_label=escape(labels["kind." + kind]), advance_label="")
        if next_status:
            key = "retry" if retry == f"tasks/{kind}/advance" else next_status
            controls["advance_label"] = escape(labels["advance." + key].replace("{kind}", labels["kind." + kind]))
        form = render("task_advance", **controls) if next_status else ""
        items.append(render("task_item", **item_fields(row, "owner"), **controls, task_status=status,
                            task_status_label=escape(labels["task_status." + status]), advance_form=form))
    fields["tasks"] = "".join(items)
    values = feedback.get("values", {})
    errors = feedback.get("field_errors", {})
    action = {"draft": "submit", "in_review": "review", "changes_requested": "resubmit"}.get(p["status"])
    bindings = {"action_base": base, "version": version}
    for name in ("submit", "approve", "request-changes", "resubmit"):
        caption = labels["retry"] if retry == name else labels["action." + name].replace("{version}", str(version))
        bindings[name.replace("-", "_") + "_label"] = escape(caption)
    for name in ("comment", "title", "brief"):
        bindings[name + "_invalid"] = str(name in errors).lower()
        bindings[name + "_value"] = escape(values.get(name, p[name] if name in ("title", "brief") else ""))
        bindings[name + "_error"] = escape(labels[errors[name]]) if name in errors else ""
    fields["actions"] = render("actions_" + action, **bindings) if action else ""
    fields["notice"] = ""
    if feedback:
        editable = {"resubmit": {"title", "brief"}, "review": {"comment"}}.get(action, set())
        retained = "".join(
            f'<textarea readonly dir="auto" aria-label="{escape(labels["field." + key])}">{escape(value)}</textarea>'
            for key, value in values.items() if key in ("title", "brief", "comment") and key not in editable)
        fields["notice"] = render("notice", conflict=feedback["conflict"], current_version=version,
                                  message=escape(labels[feedback["notice"]]), retained=retained)
    return render("proposal_page", execution_items=model.get("execution_items",""), **fields)
