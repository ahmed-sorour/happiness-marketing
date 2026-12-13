"""Reference presenter for the WP5 Director templates (frontend fixture tool, not served).

Maps the merged WP4 service outputs (director.py at main 22e83f2: preview(), authorize(), inspect()) and
the grant/run rows to the flat ui/director_*.html templates, following the binding agreement on #10
(comment 7673168796) and ui/docs/wp5-templates.md. Codex owns the served presenter; this module shows the
exact bindings the templates expect, so the served one can adopt or replace it. It only formats data:
it never writes, never calls step(), and escapes every scalar exactly once.

Every template also receives the director labels for the request language as l_* bindings:
"director.plan.title" -> $l_plan_title (dots and hyphens become underscores).
"""
from __future__ import annotations

import json
import time
from html import escape
from pathlib import Path

UI = Path(__file__).resolve().parents[1]
STATES_DONE = ("succeeded", "failed", "skipped", "cancelled")
NODE_ORDER = ("analyst", "brief", "copy", "design", "video", "voice")  # director_fixture.REGISTRY, sorted
TARIFF_MICROUSD_PER_MTOK = (100_000, 200_000)  # fixture-usd-v1: input, output (director_fixture.estimate)


def load_labels(lang: str, served: dict | None = None) -> dict:
    """Arabic: the served server.LABELS (ui/labels.json over backend defaults). English: ui/labels.en.json."""
    if lang == "ar":
        return dict(served) if served is not None else json.loads((UI / "labels.json").read_text(encoding="utf-8"))
    return json.loads((UI / "labels.en.json").read_text(encoding="utf-8"))


def label_fields(labels: dict) -> dict:
    return {"l_" + k[len("director."):].replace(".", "_").replace("-", "_"): escape(v)
            for k, v in labels.items() if k.startswith("director.")}


class View:
    """Formatting helpers bound to one request language."""

    def __init__(self, render, labels: dict, lang: str):
        self.render_raw, self.labels, self.lang = render, labels, lang
        self.lf = label_fields(labels)
        self.sep = "، " if lang == "ar" else ", "

    def render(self, name: str, **fields) -> str:
        return self.render_raw(name, **self.lf, **fields)

    def t(self, key: str, **values) -> str:
        """Escaped label; {placeholders} take values that are already escaped (fragments or numbers)."""
        text = escape(self.labels["director." + key] if "director." + key in self.labels else self.labels[key])
        for k, v in values.items():
            text = text.replace("{" + k + "}", str(v))
        return text

    def actor(self, actor: str) -> str:
        return escape(self.labels.get("actor." + actor, actor))

    def node(self, key: str) -> str:
        return self.t("node." + key)

    def names(self, keys) -> str:
        return escape(self.sep.join(self.labels["director.node." + k] for k in keys))

    def event(self, operation: str, reason: str) -> str:
        key = f"director.ev.{operation}.{reason}"
        if key in self.labels:
            return escape(self.labels[key])
        return self.t("ev.unknown", op=escape(operation), reason=escape(reason))


def num(value: int) -> str:
    return f"{value:,}"  # Latin digits pending D-004


def iso(epoch) -> str:
    """Epoch seconds -> UTC ISO (WP5-02). Empty for None or 0 (available=0 means 'now')."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch)) if epoch else ""


def usd(microusd: int) -> str:
    return f"${microusd // 1_000_000}.{microusd % 1_000_000:06d}"


def short(digest: str) -> str:
    return escape(digest[:16]) + "…"


def urls(brand: str, proposal_id: int, version: int, approval_id: int, ceiling: int | None = None) -> dict:
    base = f"/brands/{brand}"
    plan = f"{base}/proposals/{proposal_id}/execution-plan"
    query = f"?version={version}&approval={approval_id}" + (f"&ceiling={ceiling}" if ceiling else "")
    return dict(proposal_url=f"{base}/proposals/{proposal_id}", plan_url=plan, plan_link=plan + query,
                authorize_url=f"{base}/proposals/{proposal_id}/execution-grants",
                grant=lambda g: f"{base}/execution-grants/{g}", run=lambda r: f"{base}/execution-runs/{r}")


def synthetic(v: View, policy: dict) -> str:
    return v.render("director_synthetic", adapter=escape(policy["adapter"]), catalog=escape(policy["catalog"]))


def notice(v: View, kind: str, action_html: str = "") -> str:
    """kind: stale_preview | approval_mismatch | closed | key_conflict | expired | revoked | unavailable."""
    tone = "warning" if kind in ("closed", "expired", "revoked") else "danger"
    return v.render("director_notice", notice_kind=kind, tone=tone, notice_text=v.t("notice." + kind), notice_action=action_html)


def link(v: View, href: str, text: str, link_id: str = "", cls: str = "") -> str:
    return v.render("director_link", href=escape(href), text=text, link_id=link_id, link_class=cls)


# ---------- plan ----------
def plan_body(v: View, preview: dict, ctx: dict, *, request_key: str, ceiling_input: str | None = None,
              ceiling_error: str = "", confirm_error: str = "", notice_html: str = "", grant: dict | None = None,
              grant_note: str = "") -> str:
    """preview: Director.preview() result. ctx: brand, proposal_title. grant: existing grant for this plan
    (id, state) when one was already issued, which replaces the authorize form with a link to its receipt."""
    plan, digest = preview["plan"], preview["digest"]
    u = urls(ctx["brand"], plan["proposal"], plan["version"], plan["approval"])
    steps = []
    for i, key in enumerate(NODE_ORDER, 1):
        n = plan["nodes"][key]
        needs = v.t("plan.needs", list=v.names(n["parents"])) if n["parents"] else v.t("plan.needs_none")
        task = v.t("plan.task", id=n["task_id"]) if n["task_id"] else v.t("plan.run_only")
        steps.append(v.render("director_plan_step", node_key=key, step_number=i, node_label=v.node(key),
                              role_label=v.t("role." + n["role"]), capability_label=v.t("cap." + n["operation"]),
                              schema=escape(n["schema"]), needs_text=needs, task_text=task))
    ceiling_form = "" if grant else v.render(
        "director_ceiling_form", plan_url=u["plan_url"], approved_version=plan["version"], approval_id=plan["approval"],
        ceiling_value=escape(ceiling_input if ceiling_input is not None else str(plan["ceiling"])),
        ceiling_error=escape(ceiling_error), ceiling_invalid=str(bool(ceiling_error)).lower())
    if grant:
        panel = v.render("director_grant_link", grant_done=v.t("grant.done", id=grant["id"]), grant_state=grant["state"],
                         grant_state_label=v.t("grant_state." + grant["state"]), grant_url=u["grant"](grant["id"]),
                         grant_note=grant_note)
    else:
        panel = v.render("director_authorize_form", authorize_url=u["authorize_url"], request_key=escape(request_key),
                         approved_version=plan["version"], approval_id=plan["approval"], ceiling=plan["ceiling"],
                         digest=escape(digest), allow_limits=v.t("auth.a3", n=plan["policy"]["attempts"], c=num(plan["ceiling"])),
                         confirm_error=escape(confirm_error), confirm_invalid=str(bool(confirm_error)).lower())
    rate = max(TARIFF_MICROUSD_PER_MTOK)
    bound = (plan["ceiling"] * rate + 999_999) // 1_000_000
    cost = v.render("director_plan_cost", estimate_max_usd=usd(bound), actual_usd=usd(0), tariff=escape(plan["policy"]["tariff"]))
    p = plan["policy"]
    return v.render("director_plan", synthetic=synthetic(v, p), proposal_url=u["proposal_url"],
                    proposal_title=escape(ctx["proposal_title"]), notice=notice_html,
                    approved_version=plan["version"], approval_id=plan["approval"], digest=escape(digest), digest_short=short(digest),
                    lifetime_minutes=plan["ttl"] // 60, attempt_limit=p["attempts"], lease_seconds=p["lease"],
                    ceiling_tokens=num(plan["ceiling"]),
                    versions=escape(" · ".join(p[k] for k in ("registry", "graph", "adapter", "catalog", "tariff"))),
                    ceiling_form=ceiling_form, plan_steps="".join(steps), cost=cost, authorize_panel=panel)


# ---------- grant ----------
def grant_state(grant: dict, run: dict | None, now: int) -> str:
    if grant["revoked"]:
        return "revoked"
    if run:
        return "used"
    return "expired" if now >= grant["expires"] else "active"


def grant_body(v: View, grant: dict, run: dict | None, ctx: dict, now: int, *, start_key: str, revoke_key: str,
               notice_html: str = "") -> str:
    """grant: execution_grant row (id, actor, issued, expires, digest, revoked) with its parsed plan.
    run: execution_run row for this grant, or None."""
    plan = grant["plan"]
    u = urls(ctx["brand"], plan["proposal"], plan["version"], plan["approval"])
    state = grant_state(grant, run, now)
    alert = ""
    if state == "revoked":
        alert = v.render("director_grant_alert", tone="warning", text=v.t("grant.revoked_note"))
    elif state == "expired":
        alert = v.render("director_grant_alert", tone="warning", text=v.t("grant.expired_note"))
    run_link = v.t("grant.run_none")
    if run:
        run_link = v.render("director_run_link", run_url=u["run"](run["id"]), run_text=v.t("exec.run", id=run["id"]),
                            status=run["status"], status_label=v.t("rs." + run["status"]))
    start = v.render("director_start_form", start_url=u["grant"](grant["id"]) + "/runs", request_key=escape(start_key)) if state == "active" else ""
    can_revoke = state == "active" or (state == "used" and run["status"] == "running")
    note = v.t("revoke.note_running", id=run["id"]) if run and run["status"] == "running" else v.t("revoke.note")
    revoke = v.render("director_revoke_form", revoke_url=u["grant"](grant["id"]) + "/revoke", request_key=escape(revoke_key),
                      revoke_note=note) if can_revoke else ""
    left = max(0, (grant["expires"] - now) // 60)
    return v.render("director_grant", synthetic=synthetic(v, plan["policy"]), proposal_url=u["proposal_url"], plan_url=u["plan_link"],
                    proposal_title=escape(ctx["proposal_title"]), notice=notice_html, grant_id=grant["id"],
                    grant_state=state, grant_state_label=v.t("grant_state." + state), grant_alert=alert,
                    approval_id=plan["approval"], approved_version=plan["version"], actor_label=v.actor(grant["actor"]),
                    issued_at=iso(grant["issued"]), expires_at=iso(grant["expires"]),
                    expires_hint=v.t("grant.left", n=left) if state == "active" else "",
                    ceiling_tokens=num(plan["ceiling"]), attempt_limit=plan["policy"]["attempts"],
                    digest=escape(grant["digest"]), digest_short=short(grant["digest"]), run_link=run_link,
                    start_form=start, revoke_form=revoke)


# ---------- run ----------
def failed_ancestor(nodes: dict, plan_nodes: dict, key: str):
    queue, seen = list(plan_nodes[key]["parents"]), set()
    while queue:
        p = queue.pop(0)
        if p in seen:
            continue
        seen.add(p)
        if nodes[p]["status"] == "failed":
            return p
        queue.extend(plan_nodes[p]["parents"])
    return None


def run_body(v: View, state: dict, grant: dict, ctx: dict, now: int, *, cursor: int, limit: int, cancel_key: str,
             notice_html: str = "") -> str:
    """state: Director.inspect(run, cursor, limit). grant: as for grant_body."""
    plan, run = grant["plan"], state["run"]
    u = urls(ctx["brand"], plan["proposal"], plan["version"], plan["approval"])
    run_url = u["run"](run["id"])
    nodes = {n["name"]: n for n in state["nodes"]}
    attempts = state["attempts"]
    last = {}
    for a in attempts:
        last[a["node"]] = a  # ordered by node, generation
    denied = {e["node"] for e in state["events"] if e["operation"] == "deny" and e["reason"] == "budget"}
    # A budget denial can sit on an earlier audit page; the node table needs it regardless of the cursor.
    denied |= {k for k, n in nodes.items() if n["status"] == "failed" and n["generation"] == 0}
    limit_n = plan["policy"]["attempts"]
    artifacts = {a["node"]: a for a in state["artifacts"]}

    rows = []
    for key in NODE_ORDER:
        n, pn, a = nodes[key], plan["nodes"][key], last.get(key)
        name = v.node(key)
        node_name = link(v, f"#artifact-{key}", name) if key in artifacts else name
        last_html, detail = "—", ""
        if a:
            last_html = v.render("director_chip", state=a["status"], label=v.t("as." + a["status"]))
            if a["status"] == "running":
                detail = v.render("director_time_note", label=v.t("node.lease"), at=iso(a["deadline"]))
        if n["status"] == "retry_wait":
            detail = v.render("director_time_note", label=v.t("node.next"), at=iso(n["available"]))
        if n["status"] == "failed" and key in denied and not a:
            last_html = v.render("director_chip", state="denied", label=v.t("as.budget"))
        if n["status"] == "skipped":
            cause = failed_ancestor(nodes, plan["nodes"], key)
            if cause:
                detail = v.render("director_text_note", note_class="cell-sub", text=v.t("node.blocked_by", step=v.node(cause)))
        rows.append(v.render("director_node_row", node_key=key, node_name=node_name, dependency_keys=" ".join(pn["parents"]),
                             dependency_labels=v.names(pn["parents"]) if pn["parents"] else "—",
                             role_label=v.t("role." + pn["role"]), state=n["status"], state_label=v.t("ns." + n["status"]),
                             attempt_text=v.t("node.attempt_of", g=n["generation"], n=limit_n) if n["generation"] else "—",
                             last_result=last_html, detail=detail,
                             task_text=f"#{n['task_id']}" if n["task_id"] else v.t("node.run_only")))

    # run notice
    rerun = v.render("director_rerun", rerun_url=u["plan_link"]) if run["status"] in ("failed", "cancelled") else ""
    run_notice = ""
    if run["status"] == "failed":
        f = next(k for k in NODE_ORDER if nodes[k]["status"] == "failed")
        text = (v.t("run.failed_detail", step=v.node(f), n=nodes[f]["generation"]) if nodes[f]["generation"]
                else v.t("run.failed_budget", step=v.node(f)))
        run_notice = v.render("director_run_notice", tone="danger", kind="failed", title=v.t("run.failed"), text=text, rerun=rerun)
    elif run["status"] == "cancelled":
        closes = [e["reason"] for e in state["events"] if e["operation"] == "close"]
        reason = closes[-1] if closes else ("revoked" if grant["revoked"] else "cancelled")
        run_notice = v.render("director_run_notice", tone="warning", kind=reason, title=v.t("run.closed." + reason),
                              text=v.t("run.closed_after"), rerun=rerun)
    elif run["status"] == "succeeded":
        run_notice = v.render("director_run_notice", tone="success", kind="succeeded", title=v.t("run.succeeded"),
                              text=v.t("run.closed_after"), rerun="")
    else:
        waiting = [k for k in NODE_ORDER if nodes[k]["status"] == "retry_wait"]
        if waiting:
            k = waiting[0]
            run_notice = v.render("director_run_notice", tone="warning", kind="retrying", title="",
                                  text=v.t("run.retrying", step=v.node(k), g=nodes[k]["generation"] + 1, n=limit_n), rerun="")

    unfinished = [k for k in NODE_ORDER if nodes[k]["status"] not in STATES_DONE]
    cancel = v.render("director_cancel_form", cancel_url=run_url + "/cancel", request_key=escape(cancel_key),
                      cancel_note=v.t("run.cancel_note", id=run["id"], list=v.names(unfinished))) if run["status"] == "running" else ""

    # artifacts
    arts = []
    for key in NODE_ORDER:
        if key not in artifacts:
            continue
        a, pn = artifacts[key], plan["nodes"][key]
        content = json.loads(a["content"])
        inputs = v.sep.join(link(v, f"#artifact-{p}", v.node(p)) for p in pn["parents"]) or v.t("art.none_inputs")
        arts.append(v.render("director_artifact", node_key=key, node_label=v.node(key), format=escape(content["format"]),
                             text=escape(content["text"]), raw_json=escape(json.dumps(content, ensure_ascii=False, indent=2, sort_keys=True)),
                             role_label=v.t("role." + pn["role"]), generation_text=v.t("node.attempt_of", g=a["generation"], n=limit_n),
                             task_text=f"#{pn['task_id']}" if pn["task_id"] else v.t("node.run_only"),
                             inputs_html=inputs, digest=escape(a["digest"])))
    artifacts_html = "".join(arts) or v.render("director_empty", text=v.t("art.none"))

    # usage (WP5-02: unknown counts finished attempts only; reserved counts running attempts only)
    reserved = sum(a["reserved"] for a in attempts if a["status"] == "running")
    settled = sum(a["charged"] for a in attempts if a["status"] != "running")
    unknown = sum(1 for a in attempts if a["status"] != "running" and a["input_tokens"] is None)
    used = settled + reserved
    unknown_label = v.t("usage.unknown")
    usage_rows = []
    for a in attempts:
        running, unk = a["status"] == "running", a["status"] != "running" and a["input_tokens"] is None
        blank = v.t("usage.running") if running else unknown_label
        usage_rows.append(v.render(
            "director_usage_row", unknown=str(unk).lower(), node_label=v.node(a["node"]), generation=a["generation"],
            result_chip=v.render("director_chip", state=a["status"], label=v.t("as." + a["status"])),
            input_text=num(a["input_tokens"]) if a["input_tokens"] is not None else blank,
            output_text=num(a["output_tokens"]) if a["output_tokens"] is not None else blank,
            charged_text=num(a["reserved"] if running else a["charged"]),
            estimate_text=(f"{num(a['estimated_microusd'])} " + v.t("unit.micro")) if a["estimated_microusd"] is not None else blank))
    if not usage_rows:
        usage_rows.append(v.render("director_empty_row", columns=7, text=v.t("usage.none")))
    ceiling = plan["ceiling"]
    pct = used * 100 / ceiling
    est = state["estimated_microusd"]

    # audit page (inspect pages ascending; previous is computable because ordinals are contiguous; WP5-03)
    events = state["events"]
    rows_a = [v.render("director_event", seq=e["seq"], at=iso(e["at"]), actor_label=v.actor(e["actor"]),
                       event_label=v.event(e["operation"], e["reason"]), node_label=v.node(e["node"]) if e["node"] else "—",
                       generation_text=v.t("node.attempt_of", g=e["generation"], n=limit_n) if e["generation"] else "")
              for e in events]
    audit_url = lambda c: f"{run_url}?cursor={c}&limit={limit}#audit"
    start = link(v, audit_url(0), v.t("audit.start"), "audit-start", "btn btn-sm btn-ghost") if cursor > 0 else ""
    prev = link(v, audit_url(max(0, cursor - limit)), v.t("audit.prev"), "audit-prev", "btn btn-sm") if cursor > 0 else ""
    full = len(events) == limit
    nxt = (link(v, audit_url(state["next_cursor"]), v.t("audit.next"), "audit-next", "btn btn-sm") if full
           else v.render("director_text_note", note_class="small muted audit-end", text=v.t("audit.caught_up")))
    if not rows_a:
        rows_a = [v.render("director_empty_row", columns=5, text=v.t("audit.empty"))]
    audit_range = v.t("audit.range", a=events[0]["seq"], b=events[-1]["seq"]) if events else v.t("audit.caught_up")

    wake = state["next_wake"] if run["status"] == "running" else None
    done = sum(1 for k in NODE_ORDER if nodes[k]["status"] in STATES_DONE)
    return v.render(
        "director_run", synthetic=synthetic(v, plan["policy"]), proposal_url=u["proposal_url"], plan_url=u["plan_link"],
        proposal_title=escape(ctx["proposal_title"]), notice=notice_html, run_id=run["id"], run_url=run_url,
        grant_id=run["grant_id"], grant_url=u["grant"](run["grant_id"]), status=run["status"], status_label=v.t("rs." + run["status"]),
        refresh_after=max(1, wake - now) if wake else "", progress_percent=round(100 * done / len(NODE_ORDER)),
        progress_text=v.t("run.progress", d=done, n=len(NODE_ORDER)), created_at=iso(run["created"]), finished_at=iso(run["finished"]),
        next_wake=iso(wake), cancel_form=cancel, run_notice=run_notice, node_rows="".join(rows), artifacts=artifacts_html,
        estimate_partial=str(unknown > 0).lower(), estimate_label=v.t("usage.partial" if unknown else "usage.estimate"),
        estimated_usd=usd(est), estimated_microusd=num(est), actual_usd=usd(state["actual_microusd"]),
        partial_note=v.render("director_text_note", note_class="small partial-note", text=v.t("usage.partial_note")) if unknown else "",
        ceiling_percent=(f"{pct:.1f}%" if pct < 10 else f"{round(pct)}%"), ceiling_bar=min(100, max(1 if used else 0, round(pct))),
        ceiling_text=v.t("usage.ceiling_v", u=num(used), c=num(ceiling)), settled_tokens=num(settled), reserved_tokens=num(reserved),
        unknown_attempts=unknown, used_tokens=num(used), usage_rows="".join(usage_rows),
        unknown_note=v.render("director_grant_alert", tone="warning", text=v.t("usage.unknown_note")) if unknown else "",
        formula_text=v.t("usage.formula_body", i=num(TARIFF_MICROUSD_PER_MTOK[0]), o=num(TARIFF_MICROUSD_PER_MTOK[1]), t=escape(state["tariff"])),
        audit_range=audit_range, audit_rows="".join(rows_a), audit_start=start, audit_prev=prev, audit_next=nxt)


# ---------- proposal page section ----------
def executions_section(v: View, items: list, ctx: dict, *, approved: dict | None, more_url: str = "") -> str:
    """items: newest first, each {grant: {id, revoked, expires}, run: {id, status} | None}.
    approved: {version, approval_id} for the current approved version, or None (no plan link)."""
    base = f"/brands/{ctx['brand']}"
    lis = []
    for it in items:
        g, r = it["grant"], it["run"]
        state = grant_state(g, r, ctx["now"])
        run_link = (v.render("director_run_link", run_url=f"{base}/execution-runs/{r['id']}", run_text=v.t("exec.run", id=r["id"]),
                             status=r["status"], status_label=v.t("rs." + r["status"])) if r else v.t("grant.run_none"))
        lis.append(v.render("execution_item", grant_state=state, grant_state_label=v.t("grant_state." + state),
                            grant_url=f"{base}/execution-grants/{g['id']}", grant_text=v.t("exec.grant", id=g["id"]), run_link=run_link))
    if not lis:
        lis = [v.render("director_list_empty", text=v.t("exec.none"))]
    plan_link = ""
    if approved:
        u = urls(ctx["brand"], ctx["proposal_id"], approved["version"], approved["approval_id"])
        plan_link = link(v, u["plan_link"], v.t("exec.plan"), "exec-plan", "btn btn-sm btn-primary")
    more = link(v, more_url, v.t("exec.more"), "exec-more", "btn btn-sm btn-ghost") if more_url else ""
    return v.render("director_executions", plan_link=plan_link, execution_items="".join(lis), more_link=more)
