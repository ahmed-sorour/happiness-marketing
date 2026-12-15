"""Reference slot builder for the WP6 Increment 2 execution views (owner: Claude, ui/).

The executable form of ui/docs/wp6-execution-templates.md. It turns the JSON that the Increment 2 API returns
(docs/WP6_RESEARCH_EXECUTION.md: execution-plan, grants, runs) into the slots of the four named views

    research_execution_plan · research_grant_receipt · research_run · research_grant_history

and renders them with string.Template exactly as server.render does. It reuses research_view's rules: scalars are
escaped once here, only FRAGMENTS slots and *_attr slots pass through, and every "research.<a>.<b>" label binds as
"$l_<a>_<b>".

Bindings agreed with Codex on #23 (comment 7728344711):
* refusals are D04 {"error": code, "field": name|null}; confirm and budget are form fields, the rest are page notices;
* every command form carries a server-minted opaque `key` (>=128 bits) in a hidden field, so a browser retry replays
  the same rendered form and the same key; success answers 303 to the receipt or run page;
* issued, expires, created, finished, available, deadline, next_wake and at are UTC epoch seconds;
* artifact `content` is a JSON string in the stable format research-observations-v1, parsed here and escaped once.

It reads no database and opens no socket; server.py stays the only HTTP owner.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from html import escape

import research_view as rv
from research_view import ATTRS, known, render, text

EXEC_FRAGMENTS = {
    "research_execution_plan": {"notice", "form_errors", "evidence", "nodes", "grant_form"},
    "research_grant_receipt": {"notice", "issued", "expires", "run_link", "start_form", "revoke_form"},
    "research_grant_history": {"notice", "grants", "grants_pager"},
    "research_grants_table": {"rows"},
    "research_grant_row": {"issued", "expires", "run_cell"},
    "research_run": {"notice", "created", "finished", "next_wake", "cancel_form", "node_rows", "artifacts", "attempt_rows",
                     "event_rows", "audit_pager"},
    "research_run_node_row": {"available", "task_text"},
    "research_attempt_row": {"deadline", "input_text", "output_text"},
    "research_event_row": {"at", "node_text"},
    "research_artifact": {"gap_notice", "citations"},
    "research_citations": {"items"},
    "research_command_errors": {"items"},
}
rv.FRAGMENTS.update(EXEC_FRAGMENTS)

ARTIFACT_FORMAT = "research-observations-v1"
BUDGET = (1, 10000)
RUN_LIMIT, HISTORY_LIMIT = 100, 50  # server defaults for runs/{id}?limit and briefs/{b}/grants?limit
# D04 field pairs agreed for execution. The server sends "field"; this table is the fallback for a head that does
# not yet (the reviewed #20 head c687a71 returns {"error"} alone).
FIELD_OF = {"confirmation_required": "confirm", "invalid_budget": "budget"}
FORM_FIELDS = ("budget", "confirm")
# Refusal codes shown as page notices; grant-validity codes all read as "closed".
CLOSED = {"closed", "revoked", "expired", "brief_changed", "plan_changed", "used"}
NOTICE_TONE = {"authorized": "success", "started": "success", "revoked": "success", "cancelled": "success",
               "finished": "info", "stale_preview": "warning", "key_conflict": "warning", "closed": "warning",
               "human_required": "danger", "command_refused": "danger"}
GRANT_STATES = ("active", "used", "revoked", "expired", "brief_changed", "plan_changed")
CANCELLABLE = {"running"}


def exec_urls(brand):
    base = f"/brands/{brand}/research"
    return {"list": f"{base}/briefs", "brief": lambda b: f"{base}/briefs/{b}",
            "revision": lambda b, n: f"{base}/briefs/{b}/revisions/{n}",
            "plan": lambda b, n: f"{base}/briefs/{b}/revisions/{n}/execution-plan",
            "grants_post": lambda b, n: f"{base}/briefs/{b}/revisions/{n}/grants",
            "history": lambda b: f"{base}/briefs/{b}/grants",
            "grant": lambda g: f"{base}/grants/{g}", "start": lambda g: f"{base}/grants/{g}/runs",
            "revoke": lambda g: f"{base}/grants/{g}/revoke", "run": lambda r: f"{base}/runs/{r}",
            "cancel": lambda r: f"{base}/runs/{r}/cancel", "source": lambda s, n: f"{base}/sources/{s}/revisions/{n}"}


# ---------- value helpers ----------
def utc(epoch):
    """UTC epoch seconds → (datetime attribute, display text)."""
    t = datetime.fromtimestamp(epoch, tz=timezone.utc)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ"), t.strftime("%Y-%m-%d %H:%M UTC")


def when(cat, epoch):
    """A <time> fragment, or the escaped "not available" text for null."""
    if epoch is None:
        return escape(text(cat, "unknown"))
    iso, shown = utc(epoch)
    return render(cat, "research_time", datetime=iso, display=shown)


def usd(micro):
    """Integer micro-USD → "$d.dddddd" by integer arithmetic (no floats)."""
    return f"${micro // 1_000_000}.{micro % 1_000_000:06d}"


def actual(micro):
    """Actual spend: "$0" when zero (it always is here), else exact micro-USD."""
    return "$0" if micro == 0 else usd(micro)


def label_or_code(cat, group, code):
    return known(cat, group, code) or code


def chip(cat, group, state):
    return render(cat, "research_chip", state=state, label=label_or_code(cat, group, state))


def node_label(cat, name):
    return known(cat, "product", name) or name


def exec_errors(refusal):
    """JSON {error, field} → ({field: code}, notice kind or None). Accepts a refusal without "field"."""
    code = refusal.get("error")
    field = refusal.get("field", FIELD_OF.get(code))
    if field in FORM_FIELDS:
        return {field: code}, None
    if code in ("stale_preview", "invalid_digest"):
        return {}, "stale_preview"
    if code == "key_conflict":
        return {}, "key_conflict"
    if code in CLOSED:
        return {}, "closed"
    if code == "human_required":
        return {}, "human_required"
    return {}, "command_refused"


def exec_notice(cat, kind, action_url=None):
    action = ""
    if kind == "stale_preview" and action_url:
        action = render(cat, "research_notice_action", action_url=action_url, action_label=text(cat, "notice.stale_preview_action"))
    return render(cat, "research_notice", tone=NOTICE_TONE[kind], notice_code=kind, heading=text(cat, f"notice.{kind}_title"),
                  message=text(cat, f"notice.{kind}_body"), action=action)


def field_error(cat, field, code):
    if not code:
        return ""
    msg = cat.get(f"research.error.{field}.{code}") or cat.get(f"research.error.{code}") or text(cat, "error.required")
    return msg


def form_errors(cat, errors):
    order = [f for f in FORM_FIELDS if f in errors]
    if not order:
        return ""
    items = "".join(render(cat, "research_error_item", field_id=f,
                           message=text(cat, "form.error_item", field=cat.get(f"research.field.{f}", f),
                                        message=field_error(cat, f, errors[f]))) for f in order)
    return render(cat, "research_command_errors", items=items)


# ---------- views ----------
def plan_view(cat, brand, response, key, catalog=None, budget_value=None, errors=None, note=None):
    """response: GET .../revisions/{n}/execution-plan JSON {plan, digest}; key: server-minted grant key;
    catalog: optional discovery catalog for freshness (else sources read "not checked here"); errors: {field: code}."""
    u, plan, errors = exec_urls(brand), response["plan"], dict(errors or {})
    b, lim = plan["brief"], plan["limits"]
    srcs = (catalog or {}).get("sources") or plan["sources"]
    evaluated_at = (catalog or {}).get("evaluated_at")
    evidence = (render(cat, "research_evidence_table", rows=rv.source_rows(cat, brand, plan["sources"], srcs, evaluated_at))
                if plan["sources"] else render(cat, "research_evidence_gap"))
    nodes = "".join(render(cat, "research_node", position=i + 1, node_label=node_label(cat, g["node"]), capability=g["capability"],
                           actor_label=known(cat, "actor", g["actor_role"]) or g["actor_role"],
                           parents_label=text(cat, "node.parents", parents=", ".join(g["parents"])) if g["parents"] else text(cat, "node.parents_none"))
                    for i, g in enumerate(plan["graph"]))
    budget = lim["max_tokens"]
    confirm_code = errors.get("confirm")
    grant_form = render(cat, "research_grant_form", action_url=u["grants_post"](b["brief_id"], b["revision"]), digest=response["digest"],
                        budget=budget, key=key, confirm_hint=text(cat, "field.confirm_hint"),
                        confirm_error=field_error(cat, "confirm", confirm_code), confirm_invalid_attr=ATTRS["invalid_attr"][bool(confirm_code)])
    budget_code = errors.get("budget")
    body = render(cat, "research_execution_plan", revision=b["revision"], list_url=u["list"], brief_url=u["revision"](b["brief_id"], b["revision"]),
                  brief_id=b["brief_id"], notice=note or "", form_errors=form_errors(cat, errors), question=b["question"],
                  digest=response["digest"], brief_digest=plan["brief_digest"], manifest_digest=plan["manifest_digest"],
                  registry_revision=plan["registry_revision"], adapter_revision=plan["adapter_revision"],
                  budget_display=f"{budget:,}", ttl_minutes=lim["ttl_seconds"] // 60, max_attempts=lim["max_attempts"],
                  retry_policy=lim["retry_policy"], lease_seconds=lim["lease_seconds"], output_tokens=f"{lim['output_tokens']:,}",
                  tariff=lim["tariff"], actual_spend=actual(lim["actual_spend_microusd"]), provenance_mode=plan["provenance_mode"],
                  plan_url=u["plan"](b["brief_id"], b["revision"]), budget_hint=text(cat, "field.budget_hint", min=BUDGET[0], max=BUDGET[1]),
                  budget_value=budget if budget_value is None else budget_value, budget_error=field_error(cat, "budget", budget_code),
                  budget_invalid_attr=ATTRS["invalid_attr"][bool(budget_code)], evidence=evidence, nodes=nodes, grant_form=grant_form,
                  history_url=u["history"](b["brief_id"]))
    return text(cat, "title.plan", brief_id=b["brief_id"], revision=b["revision"]), body


def grant_view(cat, brand, grant, keys=None, note=None):
    """grant: GET grants/{id} JSON; keys: {"start": k, "revoke": k} server-minted per rendered form."""
    u, keys, g = exec_urls(brand), dict(keys or {}), grant
    state, run = g["state"], g.get("run")
    run_link = (render(cat, "research_run_link", run_url=u["run"](run["id"]), run_id=run["id"], status=run["status"],
                       status_label=label_or_code(cat, "run_status", run["status"])) if run else escape(text(cat, "grant.no_run")))
    start = (render(cat, "research_start_form", action_url=u["start"](g["grant_id"]), key=keys["start"])
             if state == "active" and not run and "start" in keys else "")
    revocable = state == "active" or (state == "used" and run and run["status"] in CANCELLABLE)
    revoke = (render(cat, "research_command_form", command="revoke", action_url=u["revoke"](g["grant_id"]), key=keys["revoke"],
                     open_label=text(cat, "grant.revoke_open"), note=text(cat, "grant.revoke_note"), confirm_label=text(cat, "grant.revoke_confirm"))
              if revocable and "revoke" in keys else "")
    body = render(cat, "research_grant_receipt", state=state, list_url=u["list"], brief_url=u["brief"](g["brief_id"]), brief_id=g["brief_id"],
                  history_url=u["history"](g["brief_id"]), grant_id=g["grant_id"], notice=note or "", state_label=label_or_code(cat, "state", state),
                  state_note=known(cat, "state_note", state), revision_url=u["revision"](g["brief_id"], g["revision"]), revision=g["revision"],
                  plan_url=u["plan"](g["brief_id"], g["revision"]),
                  actor=g["actor"], issued=when(cat, g["issued"]), expires=when(cat, g["expires"]), budget=f"{g['budget']:,}",
                  digest=g["digest"], manifest_digest=g["manifest_digest"], provenance_mode=g["provenance_mode"], run_link=run_link,
                  start_form=start, revoke_form=revoke)
    return text(cat, "title.grant", grant_id=g["grant_id"]), body


def history_view(cat, brand, brief_id, listing, revision, before=0, note=None):
    """listing: GET briefs/{b}/grants[?before=] JSON {items, next_before}; revision: the brief's current revision."""
    u = exec_urls(brand)
    items = listing["items"]
    if items:
        rows = "".join(render(cat, "research_grant_row", grant_id=r["grant_id"], grant_url=u["grant"](r["grant_id"]), revision=r["revision"],
                              issued=when(cat, r["issued"]), expires=when(cat, r["expires"]), digest=r["digest"], digest_short=r["digest"][:12],
                              run_cell=(render(cat, "research_run_link", run_url=u["run"](r["run_id"]), run_id=r["run_id"], status=r["status"],
                                               status_label=label_or_code(cat, "run_status", r["status"]))
                                        if r.get("run_id") else escape(text(cat, "grant.no_run")))) for r in items)
        grants = render(cat, "research_grants_table", rows=rows)
    else:
        grants = render(cat, "research_grants_empty", plan_url=u["plan"](brief_id, revision))
    pager = ""
    if before or listing.get("next_before"):
        nb = listing.get("next_before")
        pager = render(cat, "research_cursor_pager", pager_label=text(cat, "grants.pager"), first_url=u["history"](brief_id),
                       prev_attr=ATTRS["prev_attr"][not before], first_label=text(cat, "grants.newest"),
                       range_label=text(cat, "grants.range", count=len(items)),
                       next_url=f"{u['history'](brief_id)}?before={nb or ''}", next_attr=ATTRS["next_attr"][not nb],
                       next_label=text(cat, "grants.older"))
    body = render(cat, "research_grant_history", list_url=u["list"], brief_url=u["brief"](brief_id), brief_id=brief_id, notice=note or "",
                  plan_url=u["plan"](brief_id, revision), grants=grants, grants_pager=pager)
    return text(cat, "title.grants", brief_id=brief_id), body


def artifact_html(cat, brand, a):
    """One artifact. Content that is not research-observations-v1 JSON fails closed: only its digest is shown."""
    u = exec_urls(brand)
    try:
        c = json.loads(a["content"])
        ok = isinstance(c, dict) and c.get("format") == ARTIFACT_FORMAT and isinstance(c.get("citations"), list)
    except (TypeError, ValueError):
        ok = False
    if not ok:
        return render(cat, "research_artifact_unreadable", node=a["node"], node_label=node_label(cat, a["node"]),
                      generation=a["generation"], digest=a["digest"])
    items = "".join(render(cat, "research_citation", source_id=x["source_id"], revision=x["revision"],
                           citation_url=u["source"](x["source_id"], x["revision"]), locator=x["locator"], excerpt=x["excerpt"],
                           digest=x["digest"]) for x in c["citations"])
    gap = bool(c.get("evidence_gap"))
    review = c.get("review_state", "unreviewed")
    return render(cat, "research_artifact", node=a["node"], generation=a["generation"], review_state=review, gap="true" if gap else "false",
                  node_label=node_label(cat, a["node"]), review_label=label_or_code(cat, "art", review),
                  gap_notice=render(cat, "research_artifact_gap") if gap else "", capability=c.get("capability", ""),
                  format=c["format"], provenance_mode=c.get("provenance_mode", ""), digest=a["digest"],
                  citations=render(cat, "research_citations", items=items) if items else "")


def run_view(cat, brand, data, grant, cancel_key=None, cursor=0, limit=RUN_LIMIT, note=None):
    """data: GET runs/{id}[?cursor=&limit=] JSON; grant: GET grants/{grant_id} JSON (brief link); cancel_key: minted."""
    u, r = exec_urls(brand), data["run"]
    unknown = escape(text(cat, "usage.unknown"))
    node_rows = "".join(render(cat, "research_run_node_row", node=n["name"], status=n["status"], node_label=node_label(cat, n["name"]),
                               status_label=label_or_code(cat, "node_status", n["status"]), generation=n["generation"],
                               available=when(cat, n.get("available")),
                               task_text=escape(str(n["task_id"])) if n.get("task_id") is not None else escape(text(cat, "no_task")))
                        for n in data["nodes"])
    attempt_rows = "".join(render(cat, "research_attempt_row", node=a["node"], node_label=node_label(cat, a["node"]), generation=a["generation"],
                                  status=a["status"], status_label=label_or_code(cat, "attempt_status", a["status"]),
                                  unknown="true" if a["input_tokens"] is None and a["status"] != "running" else "false",
                                  deadline=when(cat, a["deadline"]),
                                  input_text=escape(f"{a['input_tokens']:,}") if a["input_tokens"] is not None else unknown,
                                  output_text=escape(f"{a['output_tokens']:,}") if a["output_tokens"] is not None else unknown,
                                  reserved=f"{a['reserved']:,}", charged=f"{a['charged']:,}", estimate_text=usd(a["estimated_microusd"] or 0))
                           for a in data["attempts"]) or render(cat, "research_table_empty", colspan=8, message=text(cat, "usage.no_attempts"))
    artifacts = "".join(artifact_html(cat, brand, a) for a in data["artifacts"]) or render(cat, "research_artifacts_empty")
    events = data["events"]
    event_rows = "".join(render(cat, "research_event_row", seq=e["seq"], at=when(cat, e["at"]), actor=e["actor"],
                                operation_label=label_or_code(cat, "op", e["operation"]), reason=e["reason"],
                                node_text=escape(f"{node_label(cat, e['node'])} · {e['generation']}") if e.get("node") else "—")
                         for e in events) or render(cat, "research_table_empty", colspan=5, message=text(cat, "audit.empty"))
    more = len(events) >= limit
    audit_pager = ""
    if cursor or more:
        base = u["run"](r["id"])
        rng = text(cat, "audit.range", first=events[0]["seq"], last=events[-1]["seq"]) if events else text(cat, "audit.empty")
        audit_pager = render(cat, "research_cursor_pager", pager_label=text(cat, "audit.pager"), first_url=base + "#audit",
                             prev_attr=ATTRS["prev_attr"][not cursor], first_label=text(cat, "audit.start"), range_label=rng,
                             next_url=f"{base}?cursor={data['next_cursor']}#audit", next_attr=ATTRS["next_attr"][not more],
                             next_label=text(cat, "audit.next"))
    used = data["settled_tokens"] + data["reserved_tokens"]
    ceiling = data["ceiling"]
    cancel = (render(cat, "research_command_form", command="cancel", action_url=u["cancel"](r["id"]), key=cancel_key,
                     open_label=text(cat, "run.cancel_open"), note=text(cat, "run.cancel_note"), confirm_label=text(cat, "run.cancel_confirm"))
              if r["status"] in CANCELLABLE and cancel_key else "")
    body = render(cat, "research_run", status=r["status"], list_url=u["list"], brief_url=u["brief"](grant["brief_id"]), brief_id=grant["brief_id"],
                  grant_url=u["grant"](r["grant_id"]), grant_id=r["grant_id"], run_id=r["id"], notice=note or "",
                  status_label=label_or_code(cat, "run_status", r["status"]), status_note=known(cat, "run_note", r["status"]),
                  created=when(cat, r["created"]), finished=when(cat, r.get("finished")), next_wake=when(cat, data.get("next_wake")),
                  provenance_mode=data["provenance_mode"], refresh_url=u["run"](r["id"]), cancel_form=cancel, node_rows=node_rows,
                  artifacts=artifacts, estimate_label=text(cat, "usage.estimate", tariff=data["tariff"]),
                  estimated_usd=usd(data["estimated_microusd"]), estimated_microusd=f"{data['estimated_microusd']:,}",
                  actual_spend=actual(data["actual_microusd"]), ceiling_percent=min(100, used * 100 // ceiling) if ceiling else 0,
                  used_tokens=f"{used:,}", ceiling=f"{ceiling:,}", settled_tokens=f"{data['settled_tokens']:,}",
                  reserved_tokens=f"{data['reserved_tokens']:,}", unknown_attempts=data["unknown_attempts"], attempt_rows=attempt_rows,
                  event_rows=event_rows, audit_pager=audit_pager)
    return text(cat, "title.run", run_id=r["id"]), body


def active_execution_panel(cat, brand, brief_id, revision):
    """The Increment 2 panel for the brief page once execution is wired (replaces research_execution, which is inert)."""
    u = exec_urls(brand)
    return render(cat, "research_execution_active", plan_url=u["plan"](brief_id, revision), history_url=u["history"](brief_id))


VIEWS = {"plan": plan_view, "grant": grant_view, "run": run_view, "history": history_view}


def view_state(cat, brand, view, state):
    """Render a view from a state: optional "refusal" (JSON {error, field}) and "note" (a notice kind after a 303)."""
    kw = dict(state)
    refusal, kind = kw.pop("refusal", None), kw.pop("note", None)
    errors = {}
    if refusal:
        errors, refused = exec_errors(refusal)
        kind = refused or kind
    action = None
    if view == "plan":
        b = kw["response"]["plan"]["brief"]
        action = exec_urls(brand)["plan"](b["brief_id"], b["revision"])
        kw["errors"] = errors
    elif errors:
        raise ValueError(f"{view} has no form fields for {errors}")
    if kind:
        kw["note"] = exec_notice(cat, kind, action)
    return VIEWS[view](cat, brand, **kw)
