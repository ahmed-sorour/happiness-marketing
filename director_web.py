"""Scoped application views and commands for the local deterministic Director."""
from contextvars import ContextVar
import json
import re
import secrets
from datetime import datetime, timezone
from html import escape
from urllib.parse import parse_qsl

from director import Director, Refusal, require

ROUTE = re.compile(r"/brands/([a-z-]+)/(proposals|execution-grants|execution-runs)/([1-9][0-9]{0,17})(?:/(execution-plan|execution-grants|runs|cancel|revoke))?")
ACTIONS = {("GET","proposals","execution-plan"): "plan", ("POST","proposals","execution-grants"): "authorize",
           ("GET","execution-grants",None): "grant", ("POST","execution-grants","runs"): "start",
           ("POST","execution-grants","revoke"): "revoke", ("GET","execution-runs",None): "run",
           ("POST","execution-runs","cancel"): "cancel"}


# Default Arabic strings from Claude's synthetic binding agreement. The UI catalog overrides them.
LABELS = {
    "node.analyst": "محلل السوق والأداء",
    "node.brief": "المدير الإبداعي",
    "node.copy": "النصوص",
    "node.design": "التصميم",
    "node.video": "الفيديو",
    "node.voice": "التعليق الصوتي",
    "role.marketing-director": "مدير التسويق",
    "role.analyst": "محلل السوق والأداء",
    "role.creative-director": "المدير الإبداعي",
    "role.copy-specialist": "أخصائي النصوص",
    "role.design-specialist": "أخصائي التصميم",
    "role.video-specialist": "أخصائي الفيديو",
    "role.voice-specialist": "أخصائي التعليق الصوتي",
    "role.media-buying": "الشراء الإعلامي والنشر",
    "ns.waiting": "بانتظار المدخلات",
    "ns.ready": "جاهزة",
    "ns.running": "قيد التشغيل",
    "ns.retry_wait": "بانتظار إعادة المحاولة",
    "ns.succeeded": "نجحت",
    "ns.failed": "فشلت",
    "ns.skipped": "تخطّيت",
    "ns.cancelled": "أُلغيت",
    "rs.running": "قيد التشغيل",
    "rs.succeeded": "اكتمل",
    "rs.failed": "انتهى بفشل",
    "rs.cancelled": "متوقف",
    "as.running": "جارية",
    "as.success": "نجحت",
    "as.transient": "خلل مؤقت",
    "as.deadline": "انتهت المهلة",
    "as.invalid_input": "مدخل غير صالح",
    "as.invalid_output": "مخرج غير صالح",
    "as.denied": "مرفوضة",
    "as.cancelled": "أُلغيت",
    "as.revoked": "سُحب التفويض",
    "as.expired": "انتهت الصلاحية",
    "as.approval_changed": "تغيّر الاعتماد",
    "as.plan_changed": "تغيّرت الخطة",
    "ev.authorize.accepted": "فُوِّضت الخطة",
    "ev.authorize.replay": "أُعيد إرسال التفويض (نفس الإيصال)",
    "ev.start.running": "بدأ التشغيل",
    "ev.start.accepted": "سُجّل طلب البدء",
    "ev.start.replay": "أُعيد إرسال طلب البدء (نفس الإيصال)",
    "ev.claim.leased": "بدأت محاولة",
    "ev.settle.success": "نجحت المحاولة وحُفظ المخرج",
    "ev.retry.transient": "خلل مؤقت — ستُعاد المحاولة",
    "ev.retry.deadline": "انتهت المهلة — ستُعاد المحاولة",
    "ev.settle.transient": "خلل مؤقت — استُنفدت المحاولات",
    "ev.settle.deadline": "انتهت المهلة — استُنفدت المحاولات",
    "ev.settle.invalid_output": "رُفض مخرج غير صالح",
    "ev.settle.invalid_input": "رُفض مدخل غير صالح",
    "ev.settle.denied": "رُفضت المحاولة",
    "ev.deny.budget": "رُفضت المحاولة: تتجاوز السقف",
    "ev.discard.stale_completion": "تُجوهلت نتيجة متأخرة",
    "ev.close.cancelled": "توقّف التشغيل: إلغاء",
    "ev.close.revoked": "توقّف التشغيل: سحب التفويض",
    "ev.close.expired": "توقّف التشغيل: انتهاء الصلاحية",
    "ev.close.approval_changed": "توقّف التشغيل: تغيّر الاعتماد",
    "ev.close.plan_changed": "توقّف التشغيل: تغيّر الخطة",
    "ev.cancel.accepted": "سُجّل طلب الإلغاء",
    "ev.revoke.accepted": "سُجّل سحب التفويض",
    "ev.finish.succeeded": "اكتمل التشغيل",
    "ev.finish.failed": "انتهى التشغيل بفشل",
    "ev.unknown": "حدث: {op} / {reason}",
    "actor.fixture-pilot-operator": "مشغّل التجربة (بيانات تجريبية)",
    "actor.local-worker": "النظام (عامل محلي)",
    "grant.active": "نشط",
    "grant.used": "مستخدم",
    "grant.revoked": "مسحوب",
    "grant.expired": "منتهي",
    "actor.fixture-sample-operator": "مشغّل العينة"
}


catalog = ContextVar("director_catalog", default=LABELS)


def copy(key, default):
    return catalog.get().get("director." + key, default)


def label(group, key):
    lookup = group + "." + key if key else ""
    return copy(lookup, catalog.get().get(lookup, "غير محدد")) if key else ""


def utc(value):
    return datetime.fromtimestamp(value, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if value else ""


def number(value, low=0, high=2**63-1):
    require(re.fullmatch(r"[0-9]{1,19}", str(value)) and low <= int(value) <= high, 400, "invalid_number")
    return int(value)


def query(raw, allowed):
    require(len(raw) <= 1024 and not re.search(r"%(?![0-9a-fA-F]{2})", raw),400,"invalid_query")
    pairs = parse_qsl(raw, strict_parsing=True, keep_blank_values=True, errors="strict", max_num_fields=5)
    values = dict(pairs)
    require(len(values)==len(pairs) and values.keys() <= allowed,400,"invalid_query")
    return values


def link(url, label):
    return f'<a href="{escape(url,quote=True)}">{escape(str(label))}</a>' if url else ""


def form(url, label, fields):
    from server import render

    inputs = ''.join(f'<input type="hidden" name="{escape(k)}" value="{escape(str(v))}">' for k,v in fields.items())
    name={"execution-grants":"authorize","runs":"start","cancel":"cancel","revoke":"revoke"}[url.partition("?")[0].rsplit("/",1)[-1]]
    return render("director_"+name+"_form",action_url=escape(url),button_label=escape(label),hidden_inputs=inputs,
                  confirm_error="",confirm_invalid_attr="",**{k:escape(str(v)) for k,v in fields.items()})


def intent():
    return {"request_key":secrets.token_hex(16)}


def approval(db, brand, proposal):
    row = db.execute("""SELECT a.id,a.version FROM proposal p LEFT JOIN approval a ON a.proposal_id=p.id
        WHERE p.brand_id=? AND p.id=? ORDER BY a.version DESC LIMIT 1""",(brand,proposal)).fetchone()
    require(row,404,"unknown")
    require(row["id"],403,"approval_required")
    return row


def grant_data(d, db, key):
    grant = d.grant(db,key)
    plan = json.loads(grant["plan"])
    run = db.execute("SELECT id,status FROM execution_run WHERE grant_id=?",(key,)).fetchone()
    reason = d.validity(db,grant,plan)
    state = reason if reason in ("revoked","expired") else "used" if run else "active"
    return grant,plan,run,state,reason


def attempt_usage(attempt):
    running = attempt["status"] == "running"
    missing = "—" if running else copy("usage.unknown", "غير معروف")
    def measured(column):
        value = attempt[column]
        return missing if value is None else value
    status_label = label("as", attempt["status"])
    estimate = attempt["estimated_microusd"]
    return dict(node_key=attempt["node"], node_label=label("node", attempt["node"]),
                generation=attempt["generation"], status=attempt["status"], status_label=status_label,
                reserved=attempt["reserved"], charged=attempt["charged"], estimated_microusd=estimate,
                unknown=not running and attempt["input_tokens"] is None,
                input_tokens=measured("input_tokens"), output_tokens=measured("output_tokens"),
                input_text=measured("input_tokens"), output_text=measured("output_tokens"),
                charged_text=attempt["reserved"] if running else attempt["charged"],
                estimate_text=missing if estimate is None else f"{estimate} µUSD")


def terminal_notice(status, close_reason, rows, reasons):
    if close_reason:
        return label("ev", "close." + close_reason)
    if status != "failed":
        return ""
    summaries = []
    for row in rows:
        if row["state"] == "failed":
            template = copy("run.failed_detail", "فشلت «{step}» بعد {n} محاولات.")
            if row["attempt_number"] == 0:
                template = copy("run.failed_budget", "رُفضت «{step}» قبل المحاولة الأولى لتجاوز سقف الرموز.")
            elif reasons.get(row["node_key"]) == "budget":
                template = copy("run.failed_after_budget", "رُفضت المحاولة التالية للخطوة «{step}» لتجاوز سقف الرموز بعد {n} محاولات.")
            summaries.append(template.format(step=row["node_label"], n=row["attempt_number"]))
    return " ".join(summaries)


def usage(attempts, ceiling, estimate):
    reserved = sum(a["reserved"] for a in attempts if a["status"]=="running")
    settled = sum(a["charged"] for a in attempts)
    unknown = sum(a["status"]!="running" and a["input_tokens"] is None for a in attempts)
    return dict(settled_tokens=settled,reserved_tokens=reserved,used_tokens=settled+reserved,
                ceiling_percent=100*(settled+reserved)//ceiling,ceiling_tokens=ceiling,
                unknown_attempts=unknown,estimate_label=copy("usage.partial","تقدير جزئي") if unknown else copy("usage.estimate","التكلفة التقديرية"),
                estimated_microusd=estimate,estimated_usd=f"{estimate//1000000}.{estimate%1000000:06d}",
                actual_usd="$0",usage_rows=[attempt_usage(a) for a in attempts])


def run_view(d, key, cursor, limit):
    with d.transaction("present",write=False) as db:
        data = d.inspect_snapshot(db,key,cursor,limit)
        run = data["run"]
        _,grant,plan=d.context(db,key)
        reasons = dict(db.execute("""SELECT node,reason FROM execution_event WHERE run=?
            AND operation IN ('deny','close') ORDER BY seq""",(key,)))
    base=f"/brands/{d.brand}"
    url=f"{base}/execution-runs/{key}"
    active=run["status"]=="running"
    artifacts={a["node"]:a for a in data["artifacts"]}
    nodes={n["name"]:n for n in data["nodes"]}
    def ancestor(name):
        for parent in plan["nodes"][name]["parents"]:
            if nodes[parent]["status"]=="failed":
                return parent
            if nodes[parent]["status"]=="skipped":
                found=ancestor(parent)
                if found:
                    return found
        return ""
    rows=[]
    for name,n in nodes.items():
        spec=plan["nodes"][name]
        attempts=[a for a in data["attempts"] if a["node"]==name]
        last=attempts[-1] if attempts else {}
        result=last.get("status","")
        rows.append(dict(node_key=name,node_label=label("node",name),role_label=label("role",spec["role"]),state=n["status"],
            state_label=label("ns",n["status"]),dependency_keys=" ".join(spec["parents"]),dependency_labels=", ".join(label("node",p) for p in spec["parents"]),
            attempt_number=n["generation"],max_attempts=plan["policy"]["attempts"],last_result=result,last_result_label=label("as",result),
            lease_deadline=utc(last.get("deadline")) if result=="running" else "",next_attempt_at=utc(n["available"]) if n["status"]=="retry_wait" else "",
            blocked_by_label=label("node",ancestor(name)) if n["status"]=="skipped" else "",
            failure_reason_label=(label("ev","deny.budget") if reasons.get(name)=="budget" else label("as",result)) if n["status"]=="failed" else "",task_id=n["task_id"],
            artifact_url="#artifact-"+name if name in artifacts else ""))
    items=[]
    for name,a in artifacts.items():
        payload=json.loads(a["content"])
        items.append(dict(node_key=name,node_label=label("node",name),generation=a["generation"],digest=a["digest"],
            format=payload["format"],synthetic_label="اصطناعي",text=payload["text"],raw_json=a["content"],
            inputs_html=" ".join(link("#artifact-"+p,p) for p in plan["nodes"][name]["parents"] if p in artifacts),
            task_id=nodes[name]["task_id"]))
    events=[dict(seq=e["seq"],at=utc(e["at"]),actor=e["actor"],actor_label=label("actor",e["actor"]),event_label=label("ev",e["operation"]+"."+e["reason"]),
            node_label=label("node",e["node"]),generation=e["generation"]) for e in data["events"]]
    def page(c):
        return f"{url}?cursor={c}&limit={limit}#audit"
    return dict(run_id=key,grant_id=grant["id"],grant_url=f"{base}/execution-grants/{grant['id']}",
        proposal_id=plan["proposal"],approved_version=plan["version"],status=run["status"],status_label=label("rs",run["status"]),
        created_at=utc(run["created"]),finished_at=utc(run["finished"]),progress_done=sum(n["state"]=="succeeded" for n in rows),
        progress_total=len(rows),next_wake=utc(data["next_wake"]),refresh_after=max(0,data["next_wake"]-int(d.clock())) if active else "",
        cancel_form=form(url+"/cancel",f"إلغاء التشغيل {key}: "+", ".join(n["node_key"] for n in rows if n["state"] in ("waiting","ready","running","retry_wait")),intent()) if active else "",
        close_reason=reasons.get(None,""),run_notice=terminal_notice(run["status"],reasons.get(None,""),rows,reasons),node_rows=rows,artifact_rows=items,audit_rows=events,
        audit_range=f'{events[0]["seq"]}–{events[-1]["seq"]}' if events else "",audit_start_url=page(0) if cursor else "",
        audit_prev_url=page(max(0,cursor-limit)) if cursor else "",audit_next_url=page(data["next_cursor"]) if len(events)==limit else "",
        rerun_url=f"{base}/proposals/{plan['proposal']}/execution-plan" if not active else "",tariff=data["tariff"],
        **usage(data["attempts"],plan["ceiling"],data["estimated_microusd"]))


def history(db,d,proposal,cursor=0,limit=50):
    records=db.execute("""SELECT g.id FROM execution_grant g JOIN approval a ON a.id=g.approval_id
        JOIN proposal p ON p.id=a.proposal_id WHERE p.id=? AND p.brand_id=? AND g.brand=p.brand_id AND g.tenant=?
        AND (?=0 OR g.id<?) ORDER BY g.id DESC LIMIT ?""",(proposal,d.brand,d.tenant,cursor,cursor,limit+1)).fetchall()
    base=f"/brands/{d.brand}"
    rows=[]
    for (gid,) in records[:limit]:
        _,_,run,state,_=grant_data(d,db,gid)
        rows.append(dict(grant_id=gid,grant_state=state,grant_state_label=label("grant",state),
            run_id=run["id"] if run else "",status_label=label("rs",run["status"]) if run else "",
            grant_url=f"{base}/execution-grants/{gid}",run_url=f"{base}/execution-runs/{run['id']}" if run else ""))
    more=f"{base}/proposals/{proposal}?cursor={records[limit-1][0]}" if len(records)>limit else ""
    return rows,more


def present(handler,brand,brands,model,status=200):
    if handler.wants_json():
        return handler.json_response(model,status)
    def value(key):
        return escape(str(model.get(key,"")))
    def section(key,title,html):
        return f'<section id="{key}"><h2>{title}</h2>{html}</section>'
    notice=model.get("notice_text") or model.get("notice") or model.get("run_notice")
    body=f'<p role="alert" tabindex="-1" data-focus>{escape(notice)}</p>' if notice else ""
    if "notice_kind" in model:
        body+=model["retry_form"]+link(model["receipt_url"],"عرض الإيصال")
    elif "authorize_form" in model:
        body+=f'<h2>{value("proposal_title")}</h2><p>الإصدار {value("approved_version")} · التفويض {value("approval_id")}</p>'
        body+=f'<p>بصمة الخطة <bdi style="overflow-wrap:anywhere">{value("digest")}</bdi> · مدة التفويض {value("lifetime_minutes")} دقيقة · حد المحاولات {value("attempt_limit")}</p>'
        body+=model["ceiling_form"]+"<ol>"+ "".join(f'<li><bdi>{escape(n["node_key"])}</bdi> · {escape(n["role"])} · {escape(", ".join(n["parents"]))}</li>' for n in model["node_rows"])+"</ol>"
        body+=model["authorize_form"]+model["grant_link"]
    elif "grant_state" in model:
        body+=f'<h2>تفويض {value("grant_id")}</h2><p>{value("proposal_title")} · {value("grant_state_label")}</p>'
        body+=f'<p>سقف الرموز {value("ceiling_tokens")} · ينتهي <time dir="ltr">{value("expires_at")}</time></p>'
        body+=model["run_link"]+model["start_form"]+value("revoke_note")+model["revoke_form"]
    else:
        body+=f'<p>التشغيل {value("run_id")} · {value("status_label")} · {value("progress_done")} / {value("progress_total")}</p>'
        body+=link(model["grant_url"],"التفويض")+" "+link(handler.path,"تحديث")
        headings={"steps":"الخطوات","graph":"الاعتماديات","artifacts":"المخرجات","audit":"سجل التدقيق","usage":"الاستهلاك"}
        body+="<nav>"+" · ".join(link("#"+k,v) for k,v in headings.items())+"</nav>"
        rows=model["node_rows"]
        body+=section("steps",headings["steps"],"".join(f'<p><bdi>{escape(n["node_label"])}</bdi> · {escape(n["state_label"])} · {n["attempt_number"]}/{n["max_attempts"]} {escape(n["failure_reason_label"])} {escape(n["blocked_by_label"])} <time dir="ltr">{n["next_attempt_at"]}</time></p>' for n in rows))
        body+=section("graph",headings["graph"],"".join(f'<p>{escape(n["node_label"])} · {escape(n["dependency_labels"])}</p>' for n in rows))
        body+=section("artifacts",headings["artifacts"],"".join(f'<details id="artifact-{escape(a["node_key"])}"><summary>{escape(a["node_label"])}</summary><p dir="auto">{escape(a["text"])}</p><pre dir="auto" style="white-space:pre-wrap;overflow-wrap:anywhere">{escape(a["raw_json"])}</pre>{a["inputs_html"]}</details>' for a in model["artifact_rows"]))
        audit="".join(f'<p>{e["seq"]} · <time dir="ltr">{e["at"]}</time> · {escape(e["actor_label"])} · {escape(e["event_label"])}</p>' for e in model["audit_rows"])
        body+=section("audit",headings["audit"],audit+link(model["audit_start_url"],"البداية")+" "+link(model["audit_prev_url"],"السابق")+" "+link(model["audit_next_url"],"التالي"))
        measured="".join(f'<p>{escape(a["node_key"])} · {a["input_tokens"]} / {a["output_tokens"]}</p>' for a in model["usage_rows"])
        body+=section("usage",headings["usage"],f'<p>المحجوز {value("reserved_tokens")} · المسوّى {value("settled_tokens")} · {value("estimate_label")} <bdi>{value("estimated_usd")} USD</bdi> · الفعلي <bdi>$0</bdi></p>'+measured)
        body+=model["cancel_form"]+link(model["rerun_url"],"معاينة خطة جديدة")
    from server import render
    template=("director_notice" if "notice_kind" in model else "director_plan" if "authorize_form" in model
              else "director_grant" if "grant_state" in model else "director_run")
    fragments={"cancel_form","start_form","revoke_form","authorize_form","grant_link","run_link","ceiling_form",
               "retry_form","inputs_html","ceiling_invalid_attr","confirm_invalid_attr"}
    partials={"node_rows":"director_node_row","artifact_rows":"director_artifact","audit_rows":"director_event",
              "usage_rows":"director_usage_row"}
    def bindings(row):
        return {k:v if k in fragments else escape(str(v if v is not None else "")) for k,v in row.items()}
    slots=bindings(model)
    for name,partial in partials.items():
        if name in model:
            rows = []
            for row in model[name]:
                fields = bindings(row)
                if name == "usage_rows":
                    fields["unknown"] = str(row["unknown"]).lower()
                    fields["result_chip"] = render("director_chip", state=fields["status"], label=fields["status_label"])
                rows.append(render(partial, **fields))
            slots[name] = "".join(rows)
    body=render(template,body=body,**slots)
    view_name=template.removeprefix("director_")
    title=copy(view_name+".title", {"plan":"خطة التنفيذ","grant":"إيصال التفويض","run":"التشغيل","notice":"إشعار"}[view_name])
    return handler.page(title,body,status,handler.brand_nav(brand,brands))


def command_fields(handler, action):
    names = ("request_key","version","approval","ceiling","digest") if action=="authorize" else ("request_key",)
    fields = handler.read_form(names)
    require(set(fields)==set(names) and re.fullmatch("[a-f0-9]{32}",fields["request_key"]),400,"invalid_form")
    return fields


def unavailable(handler):
    """Keep a valid submitted intent recoverable even if opening the workspace fails."""
    match=ROUTE.fullmatch(handler.path.partition("?")[0])
    if handler.command=="POST" and match:
        action=ACTIONS.get(("POST",match[2],match[4]))
        if action:
            try:
                fields=command_fields(handler,action)
            except (ValueError,Refusal):
                fields={}
            return present(handler,match[1],{},dict(notice_kind="unavailable",notice_text="المساحة غير متاحة",
                receipt_url=f"/brands/{match[1]}/{match[2]}/{match[3]}",
                retry_form=form(handler.path,"إعادة المحاولة",fields) if fields else ""),503)
    return handler.error_page(503)


def handle(handler, db, match, action, brands, raw):
    brand,resource,identifier,_=match.groups()
    key=int(identifier)
    d=Director(handler.server.db_path,handler.server.tenant,brand)
    base=f"/brands/{brand}"
    url=f"{base}/{resource}/{key}"
    fields={}
    receipt=url
    try:
        with d.transaction("scope",write=False) as scoped:
            if resource=="proposals":
                approved=approval(scoped,brand,key)
            elif resource=="execution-grants":
                grant,plan,run,state,reason=grant_data(d,scoped,key)
            else:
                d.context(scoped,key)
        if action=="run":
            params=query(raw,{"cursor","limit"})
            model=run_view(d,key,number(params.get("cursor",0)),number(params.get("limit",50),1,100))
        elif action=="plan":
            params=query(raw,{"version","approval","ceiling"})
            value=params.get("ceiling","100000")
            ceiling_error=""
            try:
                ceiling=number(value.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩","0123456789")),1,1000000)
            except Refusal:
                ceiling_error=copy("error.invalid_ceiling","أدخل قيمة بين 1 و1000000")
                ceiling=100000
            version=number(params.get("version",approved["version"]))
            aid=number(params.get("approval",approved["id"]),1)
            preview=d.preview(key,version,aid,ceiling)
            plan=preview["plan"]
            fields=dict(**intent(),version=version,approval=aid,ceiling=ceiling,digest=preview["digest"])
            prior=db.execute("""SELECT id FROM execution_grant g WHERE tenant=? AND brand=? AND digest=?
                AND expires>? AND NOT EXISTS (SELECT 1 FROM grant_revocation WHERE grant_id=g.id)
                AND NOT EXISTS (SELECT 1 FROM execution_run WHERE grant_id=g.id AND status!='running')
                ORDER BY id DESC LIMIT 1""",(d.tenant,brand,preview["digest"],int(d.clock()))).fetchone()
            invalid=' aria-invalid="true" aria-describedby="ceiling-error"' if ceiling_error else ""
            model=dict(proposal_id=key,proposal_title=plan["snapshot"]["title"],approved_version=version,
                approval_id=aid,digest=preview["digest"],ceiling_tokens=ceiling,lifetime_minutes=plan["ttl"]//60,
                attempt_limit=plan["policy"]["attempts"],lease_seconds=plan["policy"]["lease"],versions=plan["policy"],
                node_rows=[dict(node_key=name,node_label=label("node",name),role_label=label("role",spec["role"]),dependency_keys=" ".join(spec["parents"]),dependency_labels=", ".join(label("node",p) for p in spec["parents"]),state="",state_label="",attempt_number=0,max_attempts=plan["policy"]["attempts"],last_result="",last_result_label="",lease_deadline="",next_attempt_at="",blocked_by_label="",failure_reason_label="",artifact_url="",**spec) for name,spec in plan["nodes"].items()],notice=ceiling_error,
                ceiling_value=value,ceiling_error=ceiling_error,ceiling_invalid_attr=invalid,
                ceiling_form=f'<form><label>سقف الرموز<input name="ceiling" value="{escape(value)}"{invalid}></label><span id="ceiling-error">{ceiling_error}</span><button>معاينة</button></form>',
                grant_link=link(f"{base}/execution-grants/{prior[0]}",copy("link.grant","عرض التفويض")) if prior else "",
                authorize_form="" if ceiling_error or prior else form(url+"/execution-grants","تفويض تشغيل محلي",fields),
                confirm_error="",confirm_invalid_attr="",receipt_url=url)
            return present(handler,brand,brands,model,400 if ceiling_error else 200)
        elif action=="grant":
            query(raw,set())
            model=dict(grant_id=key,grant_state=state,grant_state_label=label("grant",state),proposal_title=plan["snapshot"]["title"],
                approval_id=plan["approval"],approved_version=plan["version"],actor_label=label("actor",grant["actor"]),
                issued_at=utc(grant["issued"]),expires_at=utc(grant["expires"]),ceiling_tokens=plan["ceiling"],
                attempt_limit=plan["policy"]["attempts"],digest=grant["digest"],
                run_link=link(f"{base}/execution-runs/{run['id']}",copy("link.run","تشغيل {id} · {status}").format(id=run["id"],status=label("rs",run["status"]))) if run else "",
                start_form=form(url+"/runs","بدء التشغيل",intent()) if not reason and not run else "",
                revoke_form=form(url+"/revoke","سحب التفويض",intent()) if not reason and (not run or run["status"]=="running") else "",
                revoke_note=f"سيتوقف التشغيل {run['id']}" if run and run["status"]=="running" else "",receipt_url=url)
        else:
            query(raw,set())
            fields=command_fields(handler,action)
            token=fields["request_key"]
            if action=="authorize":
                require(re.fullmatch("[a-f0-9]{64}",fields["digest"]),400,"invalid_digest")
                gid=d.authorize(key,number(fields["version"]),number(fields["approval"],1),fields["digest"],token,
                                number(fields["ceiling"],1,1000000))["grant_id"]
                receipt=f"{base}/execution-grants/{gid}"
            elif action=="start":
                receipt=f"{base}/execution-runs/{d.start(key,token)}"
            elif action=="revoke":
                d.revoke(key,token)
            else:
                d.cancel(key,token)
            handler.send_response(303)
            handler.send_header("Location",receipt)
            handler.end_headers()
            return
        return present(handler,brand,brands,model)
    except (ValueError,Refusal) as exc:
        status=exc.status if isinstance(exc,Refusal) else 400
        if status==503 and handler.command=="POST" and not fields:
            return unavailable(handler)
        if status in (404,400):
            return handler.error_page(status)
        kind={"stale_preview":"stale","approval_mismatch":"stale","key_conflict":"key_conflict"}.get(
            str(exc),{403:"denied",409:"closed",503:"unavailable"}[status])
        notice={"stale":"حدّث الخطة","key_conflict":"تعارض الطلب","closed":"مغلق","denied":"غير مسموح","unavailable":"المساحة غير متاحة"}[kind]
        return present(handler,brand,brands,dict(notice_kind=kind,notice_text=notice,
            receipt_url=receipt,retry_form=form(handler.path,"إعادة المحاولة",fields) if status==503 and fields else ""),status)
