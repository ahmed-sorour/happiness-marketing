"""Reference fixture presenter for the WP5 Director templates (not served).

Mirrors the models and the template binding of Draft #12's director_web.py at 955b230 (plan, grant, run,
notice, execution history, forms, present()), field for field, on the merged WP4 service (director.py at
22e83f2). It differs from #12 only where #12 is asked to change (ui/docs/wp5-templates.md §4):

- every Director template render receives the label fields $l_* (director.* keys of the chosen catalog);
- strings #12 hard-codes in Arabic in its models come from labels (director.usage.*, director.button.*,
  director.link.*, director.notice.text.*, director.art.synthetic_label, director.list_sep,
  director.error.invalid_ceiling), so the same models work in English;
- running attempts show "—" for unreported tokens and only finished ones show "Unknown" (PR12-03).

Fixture rendering only: render_wp5.py drives the real Director with it. Served pages are checked by
check_wp5_server.py against a checkout that contains director_web.py.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from html import escape
from pathlib import Path

UI = Path(__file__).resolve().parents[1]
FRAGMENTS = {"cancel_form", "start_form", "revoke_form", "authorize_form", "grant_link", "run_link", "ceiling_form",
             "retry_form", "inputs_html", "ceiling_invalid_attr", "confirm_invalid_attr", "hidden_inputs"}
PARTIALS = {"node_rows": "director_node_row", "artifact_rows": "director_artifact", "audit_rows": "director_event",
            "usage_rows": "director_usage_row"}


def load_labels(lang: str, served: dict | None = None) -> dict:
    """Arabic: the labels the server serves (proposal_view.LABELS overlaid by ui/labels.json). English: ui/labels.en.json."""
    if lang == "ar":
        return dict(served) if served is not None else json.loads((UI / "labels.json").read_text(encoding="utf-8"))
    return json.loads((UI / "labels.en.json").read_text(encoding="utf-8"))


def label_fields(labels: dict) -> dict:
    """director.plan.title -> l_plan_title, escaped once (labels are plain text)."""
    return {"l_" + k[len("director."):].replace(".", "_").replace("-", "_"): escape(v)
            for k, v in labels.items() if k.startswith("director.")}


def with_labels(render, labels: dict):
    """The requested binding: every Director template render also receives the label fields."""
    fields = label_fields(labels)
    return lambda name, **slots: render(name, **{**fields, **slots})


def utc(value):
    return datetime.fromtimestamp(value, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if value else ""


class Presenter:
    keys = 0

    def __init__(self, render, labels: dict):
        self.L = labels
        self.render = with_labels(render, labels)

    def key(self, op):
        """Stands in for #12's secrets.token_hex(16): deterministic 32-hex keys keep fixture pages stable."""
        Presenter.keys += 1
        return f"{Presenter.keys:032x}"

    def label(self, group, key):
        # As director_web.label() at 955b230: a director.-prefixed key wins over the unprefixed one.
        return self.L.get("director." + group + "." + key, self.L.get(group + "." + key, key)) if key else ""

    def text(self, key, **values):
        out = self.L[key]
        for k, v in values.items():
            out = out.replace("{" + k + "}", str(v))
        return out

    def link(self, url, text):
        return f'<a href="{escape(url, quote=True)}">{escape(str(text))}</a>' if url else ""

    def form(self, url, label, fields):
        inputs = "".join(f'<input type="hidden" name="{escape(k)}" value="{escape(str(v))}">' for k, v in fields.items())
        name = {"execution-grants": "authorize", "runs": "start", "cancel": "cancel", "revoke": "revoke"}[url.partition("?")[0].rsplit("/", 1)[-1]]
        return self.render("director_" + name + "_form", action_url=escape(url), button_label=escape(label), hidden_inputs=inputs,
                           confirm_error="", confirm_invalid_attr="", **{k: escape(str(v)) for k, v in fields.items()})

    # ---- models (field names as in #12) ----
    def grant_data(self, d, db, key):
        grant = d.grant(db, key)
        plan = json.loads(grant["plan"])
        run = db.execute("SELECT id,status FROM execution_run WHERE grant_id=?", (key,)).fetchone()
        reason = d.validity(db, grant, plan)
        state = reason if reason in ("revoked", "expired") else "used" if run else "active"
        return grant, plan, run, state, reason

    def usage(self, attempts, ceiling, estimate):
        reserved = sum(a["reserved"] for a in attempts if a["status"] == "running")
        settled = sum(a["charged"] for a in attempts)
        unknown = sum(a["status"] != "running" and a["input_tokens"] is None for a in attempts)

        def attempt(a):
            running = a["status"] == "running"
            missing = "—" if running else self.L["director.usage.unknown"]

            def measured(column):
                return missing if a[column] is None else a[column]
            estimate = a["estimated_microusd"]
            return dict(node_key=a["node"], node_label=self.label("node", a["node"]), generation=a["generation"],
                        status=a["status"], status_label=self.label("as", a["status"]), reserved=a["reserved"],
                        charged=a["charged"], estimated_microusd=estimate, unknown=not running and a["input_tokens"] is None,
                        input_tokens=measured("input_tokens"), output_tokens=measured("output_tokens"),
                        input_text=measured("input_tokens"), output_text=measured("output_tokens"),
                        charged_text=a["reserved"] if running else a["charged"],
                        estimate_text=missing if estimate is None else f"{estimate} µUSD")
        return dict(settled_tokens=settled, reserved_tokens=reserved, used_tokens=settled + reserved,
                    ceiling_percent=100 * (settled + reserved) // ceiling, ceiling_tokens=ceiling, unknown_attempts=unknown,
                    estimate_label=self.L["director.usage.partial" if unknown else "director.usage.estimate"],
                    estimated_microusd=estimate, estimated_usd=f"{estimate // 1000000}.{estimate % 1000000:06d}",
                    actual_usd=self.L["director.cost.actual_value"],
                    usage_rows=[attempt(a) for a in attempts])

    def terminal_notice(self, status, close_reason, rows, reasons):
        """As director_web.terminal_notice() at a449d45."""
        if close_reason:
            return self.label("ev", "close." + close_reason)
        if status != "failed":
            return ""
        out = []
        for row in rows:
            if row["state"] == "failed":
                key = ("director.run.failed_budget" if row["attempt_number"] == 0 else "director.run.failed_after_budget"
                       if reasons.get(row["node_key"]) == "budget" else "director.run.failed_detail")
                out.append(self.L[key].format(step=row["node_label"], n=row["attempt_number"]))
        return " ".join(out)

    def run_model(self, d, key, cursor=0, limit=50):
        data = d.inspect(key, cursor, limit)
        with d.transaction("present", write=False) as db:
            _, grant, plan = d.context(db, key)
            reasons = dict(db.execute("""SELECT node,reason FROM execution_event WHERE run=?
                AND operation IN ('deny','close') ORDER BY seq""", (key,)))
        run = data["run"]
        base = f"/brands/{d.brand}"
        url = f"{base}/execution-runs/{key}"
        active = run["status"] == "running"
        artifacts = {a["node"]: a for a in data["artifacts"]}
        nodes = {n["name"]: n for n in data["nodes"]}
        sep = self.L["director.list_sep"]

        def ancestor(name):
            for parent in plan["nodes"][name]["parents"]:
                if nodes[parent]["status"] == "failed":
                    return parent
                if nodes[parent]["status"] == "skipped":
                    found = ancestor(parent)
                    if found:
                        return found
            return ""
        rows = []
        for name, n in nodes.items():
            spec = plan["nodes"][name]
            attempts = [a for a in data["attempts"] if a["node"] == name]
            last = attempts[-1] if attempts else {}
            result = last.get("status", "")
            rows.append(dict(node_key=name, node_label=self.label("node", name), role_label=self.label("role", spec["role"]),
                state=n["status"], state_label=self.label("ns", n["status"]), dependency_keys=" ".join(spec["parents"]),
                dependency_labels=sep.join(self.label("node", p) for p in spec["parents"]),
                attempt_number=n["generation"], max_attempts=plan["policy"]["attempts"], last_result=result,
                last_result_label=self.label("as", result),
                lease_deadline=utc(last.get("deadline")) if result == "running" else "",
                next_attempt_at=utc(n["available"]) if n["status"] == "retry_wait" else "",
                blocked_by_label=self.label("node", ancestor(name)) if n["status"] == "skipped" else "",
                failure_reason_label=(self.label("ev", "deny.budget") if reasons.get(name) == "budget" else self.label("as", result))
                if n["status"] == "failed" else "",
                task_id=n["task_id"], artifact_url="#artifact-" + name if name in artifacts else ""))
        items = []
        for name, a in artifacts.items():
            payload = json.loads(a["content"])
            items.append(dict(node_key=name, node_label=self.label("node", name), generation=a["generation"], digest=a["digest"],
                format=payload["format"], synthetic_label=self.L["director.art.synthetic_label"], text=payload["text"],
                raw_json=a["content"],
                inputs_html=" ".join(self.link("#artifact-" + p, self.label("node", p)) for p in plan["nodes"][name]["parents"] if p in artifacts),
                task_id=nodes[name]["task_id"]))
        events = [dict(seq=e["seq"], at=utc(e["at"]), actor=e["actor"], actor_label=self.label("actor", e["actor"]),
                       event_label=self.L.get(f"ev.{e['operation']}.{e['reason']}") or self.text("ev.unknown", op=e["operation"], reason=e["reason"]),
                       node_label=self.label("node", e["node"]), generation=e["generation"]) for e in data["events"]]

        def page(c):
            return f"{url}?cursor={c}&limit={limit}#audit"
        return dict(run_id=key, grant_id=grant["id"], grant_url=f"{base}/execution-grants/{grant['id']}",
            proposal_id=plan["proposal"], approved_version=plan["version"], status=run["status"], status_label=self.label("rs", run["status"]),
            created_at=utc(run["created"]), finished_at=utc(run["finished"]),
            progress_done=sum(r["state"] == "succeeded" for r in rows), progress_total=len(rows),
            next_wake=utc(data["next_wake"]), refresh_after=max(0, data["next_wake"] - int(d.clock())) if active else "",
            cancel_form=self.form(url + "/cancel", self.text("director.button.cancel", id=key), {"request_key": self.key("cancel")}) if active else "",
            close_reason=reasons.get(None, ""), run_notice=self.terminal_notice(run["status"], reasons.get(None, ""), rows, reasons), node_rows=rows, artifact_rows=items, audit_rows=events,
            audit_range=f'{events[0]["seq"]}–{events[-1]["seq"]}' if events else "", audit_start_url=page(0) if cursor else "",
            audit_prev_url=page(max(0, cursor - limit)) if cursor else "", audit_next_url=page(data["next_cursor"]) if len(events) == limit else "",
            rerun_url=f"{base}/proposals/{plan['proposal']}/execution-plan" if not active else "", tariff=data["tariff"],
            **self.usage(data["attempts"], plan["ceiling"], data["estimated_microusd"]))

    def plan_model(self, d, proposal, approved, raw_ceiling="100000", request_key="", prior=None):
        """approved: the proposal's latest approval (id, version). prior: an unused, unexpired grant for this digest."""
        base = f"/brands/{d.brand}"
        url = f"{base}/proposals/{proposal}"
        error = ""
        digits = raw_ceiling.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
        if digits.isascii() and digits.isdigit() and len(digits) <= 19 and 1 <= int(digits) <= 1_000_000:
            ceiling = int(digits)
        else:
            error, ceiling = self.L["director.error.invalid_ceiling"], 100000
        preview = d.preview(proposal, approved["version"], approved["id"], ceiling)
        plan = preview["plan"]
        fields = dict(request_key=request_key or self.key("authorize"), version=approved["version"], approval=approved["id"],
                      ceiling=ceiling, digest=preview["digest"])
        invalid = ' aria-invalid="true" aria-describedby="ceiling-error"' if error else ""
        sep = self.L["director.list_sep"]
        rows = [dict(node_key=name, node_label=self.label("node", name), role_label=self.label("role", spec["role"]),
                     dependency_keys=" ".join(spec["parents"]), dependency_labels=sep.join(self.label("node", p) for p in spec["parents"]),
                     state="", state_label="", attempt_number=0, max_attempts=plan["policy"]["attempts"], last_result="",
                     last_result_label="", lease_deadline="", next_attempt_at="", blocked_by_label="", failure_reason_label="",
                     artifact_url="", **spec)
                for name, spec in plan["nodes"].items()]
        model = dict(proposal_id=proposal, proposal_title=plan["snapshot"]["title"], approved_version=approved["version"],
            approval_id=approved["id"], digest=preview["digest"], ceiling_tokens=ceiling, lifetime_minutes=plan["ttl"] // 60,
            attempt_limit=plan["policy"]["attempts"], lease_seconds=plan["policy"]["lease"], versions=plan["policy"],
            node_rows=rows, notice=error, ceiling_value=raw_ceiling, ceiling_error=error, ceiling_invalid_attr=invalid, ceiling_form="",
            grant_link=self.link(f"{base}/execution-grants/{prior}", self.L["director.link.grant"]) if prior else "",
            authorize_form="" if error or prior else self.form(url + "/execution-grants", self.L["director.button.authorize"], fields),
            confirm_error="", confirm_invalid_attr="", receipt_url=url)
        return model, (400 if error else 200), fields

    def grant_model(self, d, key, start_key="", revoke_key=""):
        base = f"/brands/{d.brand}"
        url = f"{base}/execution-grants/{key}"
        with d.transaction("present", write=False) as db:
            grant, plan, run, state, reason = self.grant_data(d, db, key)
        run_link = self.link(f"{base}/execution-runs/{run['id']}",
                             self.text("director.link.run", id=run["id"], status=self.label("rs", run["status"]))) if run else ""
        return dict(grant_id=key, grant_state=state, grant_state_label=self.label("grant", state), proposal_title=plan["snapshot"]["title"],
            approval_id=plan["approval"], approved_version=plan["version"], actor_label=self.label("actor", grant["actor"]),
            issued_at=utc(grant["issued"]), expires_at=utc(grant["expires"]), ceiling_tokens=plan["ceiling"],
            attempt_limit=plan["policy"]["attempts"], digest=grant["digest"], run_link=run_link,
            start_form=self.form(url + "/runs", self.L["director.button.start"], {"request_key": start_key or self.key("start")})
            if not reason and not run else "",
            revoke_form=self.form(url + "/revoke", self.text("director.button.revoke", id=key), {"request_key": revoke_key or self.key("revoke")})
            if not reason and (not run or run["status"] == "running") else "",
            revoke_note="", receipt_url=url)

    def notice_model(self, kind, receipt_url, retry_url="", fields=None):
        return dict(notice_kind=kind, notice_text=self.L["director.notice.text." + kind], receipt_url=receipt_url,
                    retry_form=self.form(retry_url, self.L["director.button.retry"], fields) if fields else "")

    def history(self, d, proposal):
        """The proposal page's execution_items fragment, as #12's server.py builds it."""
        base = f"/brands/{d.brand}"
        with d.transaction("present", write=False) as db:
            ids = [r[0] for r in db.execute("""SELECT g.id FROM execution_grant g JOIN approval a ON a.id=g.approval_id
                JOIN proposal p ON p.id=a.proposal_id WHERE p.id=? AND p.brand_id=? AND g.brand=p.brand_id AND g.tenant=?
                ORDER BY g.id DESC LIMIT 50""", (proposal, d.brand, d.tenant))]
            rows = []
            for gid in ids:
                _, _, run, state, _ = self.grant_data(d, db, gid)
                rows.append(dict(grant_id=gid, grant_state=state, grant_state_label=self.label("grant", state),
                                 run_id=run["id"] if run else "", status_label=self.label("rs", run["status"]) if run else "",
                                 grant_url=f"{base}/execution-grants/{gid}", run_url=f"{base}/execution-runs/{run['id']}" if run else ""))
        plan_url = f"{base}/proposals/{proposal}/execution-plan"
        return self.link(plan_url, self.L["director.link.plan"]) + "".join(
            self.render("execution_item", **{k: escape(str(v)) for k, v in item.items()},
                        run_link=self.link(item["run_url"], self.text("director.link.run", id=item["run_id"], status=item["status_label"])))
            for item in rows)

    # ---- binding (as #12's present(), plus the label fields) ----
    def present(self, model):
        template = ("director_notice" if "notice_kind" in model else "director_plan" if "authorize_form" in model
                    else "director_grant" if "grant_state" in model else "director_run")

        def bindings(row):
            return {k: v if k in FRAGMENTS else escape(str(v if v is not None else "")) for k, v in row.items()}
        slots = bindings(model)
        for name, partial in PARTIALS.items():
            if name in model:
                rows = []
                for row in model[name]:
                    fields = bindings(row)
                    if name == "usage_rows":
                        fields["unknown"] = str(row["unknown"]).lower()
                        fields["result_chip"] = self.render("director_chip", state=fields["status"], label=fields["status_label"])
                    rows.append(self.render(partial, **fields))
                slots[name] = "".join(rows)
        return self.render(template, body="", **slots)
