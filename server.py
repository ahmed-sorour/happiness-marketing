import argparse
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
from string import Template
from urllib.parse import parse_qs, urlsplit

import store

ROOT = Path(__file__).resolve().parent


def render(template_name, **fields):
    return Template((ROOT / "ui" / f"{template_name}.html").read_text()).substitute(fields)


class Handler(BaseHTTPRequestHandler):
    def page(self, title, body, status=200):
        data = render("page", title=escape(title), body=body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        with store.database(self.server.db_path) as db:
            if path == "/":
                cards = [render("card", brand_id=b["id"], name=escape(b["name"])) for b in store.brands(db)]
                return self.page("البراندات", "".join(cards))
            match = re.fullmatch(r"/brands/([a-z-]+)", path)
            brand = match and db.execute("SELECT * FROM brand WHERE id=?", match.groups()).fetchone()
            if not brand:
                return self.send_error(404)
            rows = [render("proposal", title=escape(p["title"]), brief=escape(p["brief"]))
                    for p in store.proposals(db, brand["id"])]
            self.page(brand["name"], render("brand", brand_id=brand["id"],
                      proposals="".join(rows) or "<p>لا توجد مقترحات بعد.</p>"))

    def do_POST(self):
        local_host = f"127.0.0.1:{self.server.server_port}"
        allowed_hosts = {local_host, f"localhost:{self.server.server_port}"}
        if self.headers.get("Host") not in allowed_hosts:
            return self.send_error(403)
        origin = self.headers.get("Origin")
        if origin and origin != f"http://{self.headers['Host']}":
            return self.send_error(403)
        match = re.fullmatch(r"/brands/([a-z-]+)/proposals", urlsplit(self.path).path)
        with store.database(self.server.db_path) as db:
            if not match or not db.execute("SELECT 1 FROM brand WHERE id=?", match.groups()).fetchone():
                return self.send_error(404)
            brand_id = match[1]
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 50000:
                    return self.send_error(400)
                fields = parse_qs(self.rfile.read(length).decode(), max_num_fields=2)
                store.create_draft(db, brand_id, fields.get("title", [""])[0], fields.get("brief", [""])[0])
            except ValueError:
                return self.page("تعذر حفظ المسودة", "<p>تحقق من العنوان والموجز وطولهما.</p>", 400)
        self.send_response(303)
        self.send_header("Location", f"/brands/{brand_id}")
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
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.db_path = args.db
    server.serve_forever()
