"""Scoped read model and default bindings for the WP3 frontend handoff."""
from html import escape

LABELS = {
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
        <p>$approval_id $approved_version $approver $approved_at</p><section>$tasks</section>""",
    "version_item": "<article>$version <bdi>$title</bdi><p><bdi>$brief</bdi></p>$created_by $created_at</article>",
    "change_request_item": "<article>$version <bdi>$comment</bdi> $requested_by $status $created_at</article>",
    "task_item": "<article>$kind_label · $owner · $task_status_label $advance_form</article>",
    "notice": '<section role="alert" tabindex="-1" autofocus data-conflict="$conflict">$message ($current_version) $retained</section>',
    "actions_submit": '<form method="post" action="$action_base/submit"><button>$submit_label</button></form>',
    "actions_review": """<form method="post" action="$action_base/approve"><button>$approve_label</button></form>
        <form method="post" action="$action_base/request-changes"><label>سبب التعديل
        <textarea name="comment">$comment_value</textarea></label>$comment_error<button>$request_changes_label</button></form>""",
    "actions_resubmit": """<form method="post" action="$action_base/resubmit"><label>العنوان
        <input name="title" value="$title_value"></label>$title_error<label>الموجز
        <textarea name="brief">$brief_value</textarea></label>$brief_error<button>$resubmit_label</button></form>""",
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


def render_detail(model, feedback, render, labels):
    p = model["proposal"]
    version = model["versions"][0]["version"] if model["versions"] else 0
    url = f"/brands/{p['brand_id']}/proposals/{p['id']}"
    base = f"{url}/versions/{version}"
    retry = feedback.get("action") if feedback.get("notice") == "failure" else None
    fields = dict(scalars(p), proposal_id=p["id"], version=version, version_count=len(model["versions"]),
                  detail_url=url, status_label=escape(labels["status." + p["status"]]))
    for slot, rows, template in (("versions", model["versions"], "version_item"),
                                 ("change_requests", model["requests"], "change_request_item")):
        fields[slot] = "".join(render(template, **scalars(row)) for row in rows)
    app = model["approval"]
    for name, column in (("approval_id", "id"), ("approved_version", "version"),
                         ("approver", "approver"), ("approved_at", "approved_at")):
        fields[name] = escape(str(app[column])) if app else ""
    items = []
    for row in model["tasks"]:
        kind, status = row["kind"], row["status"]
        next_status = {"todo": "in_progress", "in_progress": "done", "done": ""}[status]
        form = ""
        if next_status:
            button_label = labels["retry"] if retry == f"tasks/{kind}/advance" else labels["task_status." + next_status]
            form = (f'<form method="post" action="{base}/tasks/{kind}/advance">'
                    f'<button name="status" value="{next_status}">{escape(button_label)}</button></form>')
        items.append(render("task_item", **scalars(row), task_status=status, next_status=next_status,
                            kind_label=escape(labels["kind." + kind]), task_status_label=escape(labels["task_status." + status]),
                            advance_form=form))
    fields["tasks"] = "".join(items)
    values = feedback.get("values", {})
    errors = feedback.get("field_errors", {})
    action = {"draft": "submit", "in_review": "review", "changes_requested": "resubmit"}.get(p["status"])
    bindings = {"action_base": base, "version": version}
    for name, caption in (("submit", "إرسال للمراجعة"), ("approve", f"اعتماد الإصدار {version}"),
                          ("request-changes", "طلب تعديل"), ("resubmit", "إعادة الإرسال")):
        bindings[name.replace("-", "_") + "_label"] = escape(labels["retry"] if retry == name else caption)
    for name in ("comment", "title", "brief"):
        bindings[name + "_value"] = escape(values.get(name, p[name] if name in ("title", "brief") else ""))
        bindings[name + "_error"] = escape(labels[errors[name]]) if name in errors else ""
    fields["actions"] = render("actions_" + action, **bindings) if action else ""
    fields["notice"] = ""
    if feedback:
        editable = {"resubmit": {"title", "brief"}, "review": {"comment"}}.get(action, set())
        retained = "".join(f'<textarea readonly aria-label="{key}">{escape(value)}</textarea>' for key, value in values.items() if key not in editable)
        fields["notice"] = render("notice", conflict=feedback["conflict"], current_version=version,
                                  message=escape(labels[feedback["notice"]]), retained=retained)
    return render("proposal_page", **fields)
