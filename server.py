import argparse
import json
import re
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from string import Template
from urllib.parse import parse_qs

import store

ROOT = Path(__file__).resolve().parent
UI = ROOT / "ui"
DEFAULTS = {
    "error": "<p role='alert'>$status_code — $heading</p><p>$message</p>",
    "form_errors": "<p role='alert'>$title_error $brief_error</p>",
    "proposals_empty": "<p>لا توجد مقترحات بعد.</p>",
    "brand_nav_item": '<a href="/brands/$brand_id" aria-current="$current">$name</a> ',
}
LABELS = {
    "title_required": "أدخل العنوان.",
    "brief_required": "أدخل الموجز.",
    "title_too_long": "الحد الأقصى للعنوان 120 حرفًا.",
    "brief_too_long": "الحد الأقصى للموجز 3000 حرف.",
}
if (UI / "labels.json").exists():
    LABELS.update(json.loads((UI / "labels.json").read_text()))


def render(template_name, **fields):
    path = UI / f"{template_name}.html"
    source = path.read_text() if path.exists() else DEFAULTS[template_name]
    # Supply slots missing from the original flat templates until #4 lands.
    slots = Template(source).get_identifiers()
    if template_name == "brand" and "title_value" not in slots:
        source = "$form_errors" + source.replace(
            '<input name="title"', '<input name="title" value="$title_value"'
        ).replace("</textarea>", "$brief_value</textarea>")
    if template_name == "page" and "brand_nav" not in slots:
        source = source.replace("<main>", "<main>$brand_nav")
    return Template(source).substitute(fields)


class WorkspaceServer(ThreadingHTTPServer):
    def __init__(self, address, db_path, tenant):
        self.db_path = db_path
        self.tenant = tenant
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    server: WorkspaceServer

    def page(self, title, body, status=200, nav=""):
        data = render("page", title=escape(title), body=body, brand_nav=nav).encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def error_page(self, status):
        heading = {400: "طلب غير صالح", 403: "طلب غير مسموح", 404: "الصفحة غير موجودة",
                   503: "المساحة غير متاحة"}[status]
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

    def read_form(self):
        sizes = self.headers.get_all("Content-Length", [])
        if "Transfer-Encoding" in self.headers or len(sizes) != 1 or not re.fullmatch("[0-9]+", sizes[0]):
            raise ValueError
        size = int(sizes[0])
        if not 1 <= size <= 50000:
            raise ValueError
        raw = self.rfile.read(size)
        if len(raw) != size or re.search(rb"%(?![0-9a-fA-F]{2})", raw):
            raise ValueError
        fields = parse_qs(raw.decode(), keep_blank_values=True, strict_parsing=True,
                          max_num_fields=2, errors="strict")
        if fields.keys() - {"title", "brief"} or any(len(v) != 1 for v in fields.values()):
            raise ValueError
        return fields.get("title", [""])[0], fields.get("brief", [""])[0]

    def brand_page(self, db, brand, brands, title="", brief="", errors=None):
        errors = errors or {}
        messages = {key + "_error": escape(LABELS[errors[key]]) if key in errors else ""
                    for key in ("title", "brief")}
        nav = "".join(render("brand_nav_item", brand_id=escape(key), name=escape(name),
                             current="page" if key == brand else "false")
                      for key, name in brands.items())
        rows = "".join(render("proposal", title=escape(row["title"]), brief=escape(row["brief"]))
                       for row in store.proposals(db, brand))
        body = render("brand", brand_id=escape(brand), name=escape(brands[brand]),
                      proposals=rows or render("proposals_empty"),
                      title_value=escape(title), brief_value=escape(brief),
                      title_invalid=str("title" in errors).lower(),
                      brief_invalid=str("brief" in errors).lower(),
                      form_errors=render("form_errors", **messages) if errors else "", **messages)
        self.page(brands[brand], body, 400 if errors else 200, nav)

    def do_GET(self):
        self.dispatch()

    def do_POST(self):
        self.dispatch()

    def dispatch(self):
        if not self.allowed():
            return self.error_page(403)
        path = self.path.partition("?")[0]
        with store.database(self.server.db_path) as db:
            try:
                store.verify_identity(db, self.server.tenant)
            except (ValueError, store.sqlite3.DatabaseError):
                return self.error_page(503)
            brands = dict(store.brands(db))
            if self.command == "GET" and path == "/":
                cards = "".join(render("card", brand_id=escape(key), name=escape(name))
                                for key, name in brands.items())
                return self.page("البراندات", cards)
            suffix = "/proposals" if self.command == "POST" else ""
            match = re.fullmatch(r"/brands/([a-z-]+)" + suffix, path)
            if not match or match[1] not in brands:
                return self.error_page(404)
            brand = match[1]
            if self.command == "GET":
                return self.brand_page(db, brand, brands)
            try:
                title, brief = self.read_form()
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
    parser.add_argument("--port", type=int, default=3000)
    args = parser.parse_args()
    filename = "marketing.sqlite3" if args.tenant == "pilot" else f"{args.tenant}.sqlite3"
    args.db = args.db or str(ROOT / ".local" / filename)
    store.initialize(args.db, args.tenant)
    server = WorkspaceServer(("127.0.0.1", args.port), args.db, args.tenant)
    server.serve_forever()
