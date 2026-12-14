import argparse
import json
import re
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from string import Template
from urllib.parse import parse_qs

import research_execution_web
import director_web
from director_worker import Worker
from page_locale import SHELL
import research
import lifecycle
import proposal_view
import store

ROOT = Path(__file__).resolve().parent
UI = ROOT / "ui"
DEFAULTS = {
    **proposal_view.DEFAULTS,
    **{name:"$body" for name in ("director_plan","director_grant","director_run","director_notice")},
    **{"director_"+name+"_form": '<form method="post" action="$action_url">$hidden_inputs<button>$button_label</button></form>'
       for name in ("authorize","start","cancel","revoke")},
    "director_node_row": "<p>$node_label · $state_label</p>",
    "director_event": "<p>$seq · $event_label</p>",
    "director_artifact": '<details id="artifact-$node_key"><summary>$node_label</summary><pre dir="auto">$raw_json</pre></details>',
    "director_chip": '<span data-state="$state">$label</span>',
    "director_usage_row": "<p>$node_key · $input_tokens / $output_tokens</p>",
    "execution_item": '<p><a href="$grant_url">تفويض $grant_id · $grant_state_label</a> $run_link</p>',
    "error": "<p role='alert'>$status_code — $heading</p><p>$message</p>",
    "form_errors": "<p role='alert'>$title_error $brief_error</p>",
    "proposals_empty": "<p>لا توجد مقترحات بعد.</p>",
    "brand_nav_item": '<a href="/brands/$brand_id" aria-current="$current">$name</a> ',
}
LABELS = {
    **proposal_view.LABELS,
    "title_required": "أدخل العنوان.",
    "brief_required": "أدخل الموجز.",
    "title_too_long": "الحد الأقصى للعنوان 120 حرفًا.",
    "brief_too_long": "الحد الأقصى للموجز 3000 حرف.",
}
if (UI / "labels.json").exists():
    LABELS.update(json.loads((UI / "labels.json").read_text(encoding="utf-8")))


director_web.LABELS.update(LABELS)


def render(template_name, **fields):
    if template_name.startswith("director_") or template_name == "execution_item":
        labels = {"l_" + k[9:].replace(".", "_").replace("-", "_"): escape(v)
                  for k,v in director_web.catalog.get().items() if k.startswith("director.")}
        fields = {**labels, **fields}
    path = UI / f"{template_name}.html"
    source = path.read_text(encoding="utf-8") if path.exists() else DEFAULTS[template_name]
    # Supply slots missing from the original flat templates until #4 lands.
    slots = Template(source).get_identifiers()
    if template_name == "proposal_page" and "execution_items" not in slots:
        source += "$execution_items"
    if template_name == "brand" and "title_value" not in slots:
        source = "$form_errors" + source.replace(
            '<input name="title"', '<input name="title" value="$title_value"'
        ).replace("</textarea>", "$brief_value</textarea>")
    if template_name == "page" and "brand_nav" not in slots:
        source = source.replace("<main>", "<main>$brand_nav")
    if template_name == "proposal" and "status_label" not in slots:
        # PR #4's card hardcodes draft. Supply the lifecycle card until C2 lands.
        source = ('<article class="proposal-item"><h3><a href="$detail_url"><bdi>$title</bdi></a></h3>'
                  '<p><bdi>$brief</bdi></p><span data-status="$status">$status_label · $version</span></article>')
    return Template(source).substitute(fields)


class WorkspaceServer(ThreadingHTTPServer):
    def __init__(self, address, db_path, tenant, *, lang="ar"):
        if lang not in ("ar","en"):
            raise ValueError("Unsupported workspace language")
        self.lang = lang
        self.catalog = director_web.LABELS
        if lang == "en":
            self.catalog = json.loads((UI / "labels.en.json").read_text(encoding="utf-8"))
            self.catalog.setdefault("director.run.failed_after_budget", "“{step}” was refused another attempt after {n} attempts: over the token ceiling.")
        self.db_path = db_path
        self.tenant = tenant
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    server: WorkspaceServer

    def page(self, title, body, status=200, nav=""):
        data = render("page", **SHELL[self.server.lang], title=escape(title), body=body, brand_nav=nav).encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def error_page(self, status):
        heading = {400: "طلب غير صالح", 403: "طلب غير مسموح", 404: "الصفحة غير موجودة",
                   409: "تعارض في الإصدار", 503: "المساحة غير متاحة"}[status]
        body = render("error", status_code=status, heading=heading, message="يمكنك العودة إلى الصفحة الرئيسية.")
        self.page(heading, body, status)

    def allowed(self):
        port = self.server.server_port
        host = self.headers.get("Host")
        if self.headers.get_all("Host") != [host] or host not in {f"localhost:{port}", f"127.0.0.1:{port}"}:
            return False
        return self.command == "GET" or (
            self.headers.get_all("Origin") == [f"http://{host}"]
            and self.headers.get_all("Sec-Fetch-Site") in (None, ["same-origin"], ["none"])
            and len(self.headers.get_all("Content-Type", [])) == 1
            and self.headers.get_content_type() == "application/x-www-form-urlencoded"
        )

    def read_form(self, names=("title", "brief"), *, allow_empty=False):
        sizes = self.headers.get_all("Content-Length", [])
        if "Transfer-Encoding" in self.headers or len(sizes) != 1 or not re.fullmatch("[0-9]+", sizes[0]):
            raise ValueError
        size = int(sizes[0])
        if not 0 <= size <= 50000 or (not size and not allow_empty):
            raise ValueError
        raw = self.rfile.read(size)
        if len(raw) != size or re.search(rb"%(?![0-9a-fA-F]{2})", raw):
            raise ValueError
        fields = parse_qs(raw.decode(), keep_blank_values=True, strict_parsing=True,
                          max_num_fields=len(names), errors="strict")
        if fields.keys() - set(names) or any(len(v) != 1 for v in fields.values()):
            raise ValueError
        return {key: values[0] for key, values in fields.items()}

    def brand_nav(self, brand, brands):
        return "".join(render("brand_nav_item", brand_id=escape(key), name=escape(name),
                             current="page" if key == brand else "false")
                      for key, name in brands.items())

    def brand_page(self, db, brand, brands, title="", brief="", errors=None):
        errors = errors or {}
        messages = {key + "_error": escape(LABELS[errors[key]]) if key in errors else ""
                    for key in ("title", "brief")}
        rows = "".join(render("proposal", **proposal_view.scalars(row), proposal_id=row["id"],
                              status_label=escape(LABELS["status." + row["status"]]),
                              detail_url=f"/brands/{brand}/proposals/{row['id']}")
                       for row in store.proposals(db, brand))
        body = render("brand", brand_id=escape(brand), name=escape(brands[brand]),
                      proposals=rows or render("proposals_empty"),
                      title_value=escape(title), brief_value=escape(brief),
                      title_invalid=str("title" in errors).lower(),
                      brief_invalid=str("brief" in errors).lower(),
                      form_errors=render("form_errors", **messages) if errors else "", **messages)
        self.page(brands[brand], body, 400 if errors else 200, self.brand_nav(brand, brands))

    def wants_json(self):
        return any(part.strip().lower() == "application/json"
                   for part in self.headers.get("Accept", "").split(","))

    def json_response(self, result, status=200):
        data = json.dumps(result).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def proposal_page(self, db, brand, proposal_id, brands, status=200, feedback=None):
        model = proposal_view.detail(db, brand, proposal_id)
        if model is None:
            return self.error_page(404)
        if feedback and self.wants_json():
            current = model["versions"][0]["version"] if model["versions"] else 0
            return self.json_response(dict(feedback, version=current, current_version=current,
                                           status=model["proposal"]["status"]), status)
        if model["proposal"]["status"] == "approved":
            try:
                params = director_web.query(self.path.partition("?")[2], {"cursor"})
                cursor = director_web.number(params.get("cursor", 0))
            except (ValueError, director_web.Refusal):
                return self.error_page(400)
            director = director_web.Director(self.server.db_path, self.server.tenant, brand)
            plan_url = f"/brands/{brand}/proposals/{proposal_id}/execution-plan"
            items,more = director_web.history(db, director, proposal_id, cursor)
            if self.wants_json():
                return self.json_response(dict(proposal=dict(model["proposal"]),execution_items=items,
                                               execution_plan_url=plan_url,execution_next_url=more))
            model["execution_items"] = director_web.link(plan_url,director_web.copy("link.plan","معاينة خطة التنفيذ")) + "".join(
                render("execution_item", **proposal_view.scalars(item),
                       run_link=director_web.link(item["run_url"],director_web.copy("link.run","تشغيل {id} · {status}").format(id=item["run_id"],status=item["status_label"])))
                for item in items) + director_web.link(more,director_web.copy("link.more","المزيد"))
        body = proposal_view.render_detail(model, feedback or {}, render, LABELS)
        return self.page(model["proposal"]["title"], body, status, self.brand_nav(brand, brands))

    def lifecycle_write(self, db, match, brands):
        brand, proposal_id, version, action, kind = match.groups()
        if not db.execute("SELECT 1 FROM proposal WHERE id=? AND brand_id=?", (proposal_id, brand)).fetchone():
            return self.error_page(404)
        fields_for_action = {"resubmit": ("title", "brief"), "request-changes": ("comment",)}
        names = ("status",) if kind else fields_for_action.get(action, ())
        try:
            fields = self.read_form(names, allow_empty=True)
            if kind and "status" not in fields:
                raise ValueError
            for name in names:
                fields.setdefault(name, "")
                store.validate_characters(name, fields[name])
        except ValueError:
            return self.error_page(400)
        feedback = dict(values=fields, field_errors={}, conflict="")
        try:
            result = lifecycle.transition(db, self.server.tenant, brand, int(proposal_id),
                                          int(version), action, fields, kind)
        except LookupError:
            return self.error_page(404)
        except lifecycle.Conflict as exc:
            status = 409
            feedback.update(conflict=str(exc), notice="conflict." + str(exc))
        except store.FieldErrors as exc:
            status = 400
            feedback.update(field_errors=exc.errors, notice="invalid_fields")
        except ValueError:
            return self.error_page(400)
        except store.sqlite3.DatabaseError:
            status = 503
            feedback.update(notice="failure", action=action)
        else:
            if self.wants_json():
                return self.json_response(result)
            self.send_response(303)
            self.send_header("Location", f"/brands/{brand}/proposals/{proposal_id}")
            self.end_headers()
            return
        return self.proposal_page(db, brand, proposal_id, brands, status, feedback)

    def do_GET(self):
        self.dispatch()

    def do_POST(self):
        self.dispatch()

    def dispatch(self):
        token = director_web.catalog.set(self.server.catalog)
        try:
            self.dispatch_localized()
        finally:
            director_web.catalog.reset(token)

    def dispatch_localized(self):
        if not self.allowed():
            return self.error_page(403)
        try:
            self.workspace_request()
        except store.sqlite3.DatabaseError:
            director_web.unavailable(self)

    def workspace_request(self):
        path = self.path.partition("?")[0]
        with store.database(self.server.db_path) as db:
            try:
                store.verify_identity(db, self.server.tenant)
            except ValueError:
                return director_web.unavailable(self)
            brands = dict(store.brands(db))
            route = re.fullmatch(r"/brands/([a-z-]+)/research/(catalog|briefs/("+research.SLUG+
                                 r")(?:/revisions/([1-9][0-9]{0,17})/preview)?|sources/("+research.SLUG+
                                 r")/revisions/([1-9][0-9]{0,17}))",path)
            if route:
                brand, resource, brief, revision, source_id, source_revision = route.groups()
                if brand not in brands:
                    return self.error_page(404)
                try:
                    if "?" in self.path:
                        return self.error_page(400)
                    if self.command == "GET" and resource == "catalog":
                        result = research.catalog(db,self.server.tenant,brand)
                    elif self.command == "GET" and source_id:
                        result = research.citation(db,self.server.tenant,brand,source_id,int(source_revision))
                    elif self.command == "GET" and revision:
                        result = research.preview(db,self.server.tenant,brand,brief,int(revision))
                    elif self.command == "POST" and brief and not revision:
                        fields = self.read_form(("expected_revision","document"))
                        if not re.fullmatch(r"[0-9]{1,18}",fields.get("expected_revision","")):
                            return self.error_page(400)
                        result = research.save(db,self.server.tenant,brand,brief,int(fields["expected_revision"]),
                                               research.parse_document(fields.get("document","")))
                    else:
                        return self.error_page(404)
                except director_web.Refusal as exc:
                    db.rollback()
                    return self.error_page(exc.status)
                except (ValueError, RecursionError):
                    db.rollback()
                    return self.error_page(400)
                db.commit()
                return self.json_response(result)
            match = director_web.ROUTE.fullmatch(path)
            if match:
                route = director_web.ACTIONS.get((self.command, match[2], match[4]))
                if route:
                    if match[1] not in brands:
                        return self.error_page(404)
                    return director_web.handle(self, db, match, route, brands, self.path.partition("?")[2])
            execution = research_execution_web.ROUTE.fullmatch(path)
            if execution:
                return research_execution_web.handle(self, execution, brands)
            if self.command == "GET" and path == "/":
                cards = "".join(render("card", brand_id=escape(key), name=escape(name))
                                for key, name in brands.items())
                return self.page("البراندات", cards)
            if self.command == "GET":
                detail = re.fullmatch(r"/brands/([a-z-]+)/proposals/([1-9][0-9]{0,17})", path)
                if detail and detail[1] in brands:
                    return self.proposal_page(db, detail[1], detail[2], brands)
            if self.command == "POST":
                route = re.fullmatch(
                    r"/brands/([a-z-]+)/proposals/([1-9][0-9]{0,17})/versions/(0|[1-9][0-9]{0,17})/"
                    r"(submit|resubmit|approve|request-changes|tasks/(copy|design|video|voice)/advance)", path)
                if route:
                    if route[1] not in brands:
                        return self.error_page(404)
                    return self.lifecycle_write(db, route, brands)
            suffix = "/proposals" if self.command == "POST" else ""
            match = re.fullmatch(r"/brands/([a-z-]+)" + suffix, path)
            if not match or match[1] not in brands:
                return self.error_page(404)
            brand = match[1]
            if self.command == "GET":
                return self.brand_page(db, brand, brands)
            try:
                fields = self.read_form()
                title, brief = fields.get("title", ""), fields.get("brief", "")
                store.create_draft(db, brand, title, brief)
            except store.FieldErrors as exc:
                return self.brand_page(db, brand, brands, title, brief, exc.errors)
            except ValueError:
                return self.error_page(400)
        self.send_response(303)
        self.send_header("Location", f"/brands/{brand}")
        self.end_headers()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db")
    parser.add_argument("--tenant", choices=store.FIXTURES, default="pilot")
    parser.add_argument("--lang", choices=("ar","en"), default="ar")
    parser.add_argument("--port", type=int, default=3000)
    args = parser.parse_args()
    filename = "marketing.sqlite3" if args.tenant == "pilot" else f"{args.tenant}.sqlite3"
    args.db = args.db or str(ROOT / ".local" / filename)
    store.initialize(args.db, args.tenant)
    server = WorkspaceServer(("127.0.0.1", args.port), args.db, args.tenant, lang=args.lang)
    worker = Worker(args.db, args.tenant)
    worker.start()
    try:
        server.serve_forever()
    finally:
        worker.stopped.set()
        worker.join()
        server.server_close()
