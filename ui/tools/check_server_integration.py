"""Run this branch's ui/ templates against a real server checkout, without modifying it.

Copies SERVER_CHECKOUT (e.g. a worktree of foundation/tenant-workspaces) to a temp dir,
overlays this branch's ui/*.html and ui/labels.json onto its ui/,
runs the server's own test suite there, then starts server.py and checks the rendered
pages over HTTP. Pages are saved to OUT_DIR for screenshots/axe (check_prototype.cjs).

With --direct, nothing is copied or overlaid: the suite and server.py run in SERVER_CHECKOUT
itself (the integrated tree), with the server's database in a temp dir.

Usage: python3 ui/tools/check_server_integration.py [--direct] SERVER_CHECKOUT OUT_DIR
"""
from __future__ import annotations

import http.client
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

UI = Path(__file__).resolve().parent.parent


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main(checkout: Path, out: Path, direct: bool = False) -> int:
    failures: list[str] = []

    def check(ok: bool, msg: str) -> None:
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            failures.append(msg)

    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        if direct:
            work = checkout.resolve()
            print(f"direct: running in {work} (no copy, no template overlay)")
        else:
            work = Path(tmp) / "srv"
            shutil.copytree(checkout, work, ignore=shutil.ignore_patterns(".git", ".local", "__pycache__"))
            for f in UI.glob("*.html"):
                shutil.copy(f, work / "ui" / f.name)
            shutil.copy(UI / "labels.json", work / "ui" / "labels.json")
        import json
        served = json.loads((work / "ui" / "labels.json").read_text(encoding="utf-8"))
        check(served == json.loads((UI / "labels.json").read_text(encoding="utf-8")), "server reads this branch's ui/labels.json")
        for name in ("page", "card", "brand", "proposal", "proposals_empty", "form_errors", "error", "brand_nav_item"):
            check((work / "ui" / f"{name}.html").read_bytes() == (UI / f"{name}.html").read_bytes(), f"server reads this branch's ui/{name}.html")

        tests = subprocess.run([sys.executable, "-m", "unittest"], cwd=work, capture_output=True, text=True)
        summary = [line for line in tests.stderr.splitlines() if line.startswith(("Ran ", "OK", "FAILED"))]
        check(tests.returncode == 0, "server test suite passes with ui/ templates: " + " / ".join(summary))

        port = free_port()
        host = f"127.0.0.1:{port}"
        proc = subprocess.Popen([sys.executable, "server.py", "--db", str(Path(tmp) / "w.sqlite3"), "--port", str(port)],
                                cwd=work, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(50):
                try:
                    socket.create_connection(("127.0.0.1", port), 0.2).close()
                    break
                except OSError:
                    time.sleep(0.1)

            def get(path: str, method: str = "GET", body: str | None = None, **headers: str) -> tuple[int, str]:
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                conn.request(method, path, body, {"Host": host, **headers})
                r = conn.getresponse()
                return r.status, r.read().decode("utf-8")

            form = {"Origin": f"http://{host}", "Content-Type": "application/x-www-form-urlencoded"}
            from urllib.parse import urlencode
            kept = "موجز <keep> & \"q\""
            pages = {
                "brands": get("/"),
                "brand": get("/brands/royal-fit-hub"),
                "brand-400": get("/brands/royal-fit-hub/proposals", "POST", urlencode({"title": " ", "brief": kept}), **form),
                "404-unknown": get("/brands/nope"),
                "404-inaccessible": get("/brands/sample-studio"),
                "403": get("/brands/royal-fit-hub/proposals", "POST", "title=a&brief=b", Origin="http://evil.example",
                           **{"Content-Type": form["Content-Type"]}),
                "400-malformed": get("/brands/royal-fit-hub/proposals", "POST", "title=a&brief=b&x=c", **form),
            }
            status = {"brands": 200, "brand": 200, "brand-400": 400, "404-unknown": 404, "404-inaccessible": 404, "403": 403, "400-malformed": 400}
            for name, (code, doc) in pages.items():
                check(code == status[name], f"{name}: HTTP {code} (expected {status[name]})")
                body = re.sub(r"<style>.*?</style>", "", doc, flags=re.S)
                check("inline-css:start" in doc, f"{name}: served through ui/page.html")
                check(body.count("<h1") == 1, f"{name}: exactly one h1")
                check(not re.search(r"<header[^>]*>(?:(?!<ul).)*<li", body, re.S), f"{name}: nav items inside a list")
                (out / f"srv-{name}.html").write_text(doc, encoding="utf-8")

            b400 = pages["brand-400"][1]
            check("موجز &lt;keep&gt; &amp; &quot;q&quot;" in b400, "A1 submitted brief preserved and escaped")
            check('id="form-errors"' in b400 and b400.count('aria-invalid="true"') == 2, "A1/A2 summary + only title marked invalid (css selector counts once)")
            import json
            labels = json.loads((UI / "labels.json").read_text(encoding="utf-8"))
            check(labels["title_required"] in b400, "A2 title_required message rendered")
            long400 = get("/brands/royal-fit-hub/proposals", "POST", urlencode({"title": "ع" * 121, "brief": "x"}), **form)[1]
            check(labels["title_too_long"] in long400, "A2 title_too_long message comes from ui/labels.json (differs from server default)")
            check(pages["404-unknown"] == pages["404-inaccessible"], "A3 unknown and inaccessible 404 identical")
            for name in ("404-unknown", "403", "400-malformed"):
                body = re.sub(r"<style>.*?</style>", "", pages[name][1], flags=re.S)
                leaked = [m for m in ("royal-fit-hub", "Royal Fit Hub", "maktab-almotakhasis", "مكتب المتخصص", "sample-studio", "Synthetic Studio", "/brands/") if m in body]
                check(not leaked, f"A3 {name} free of brand data" + (f" (found {leaked})" if leaked else ""))
                check('class="state"' in body, f"A3 {name} uses ui/error.html (not the server fallback)")
            check("لا توجد مقترحات بعد" in get("/brands/maktab-almotakhasis")[1], "A4 empty state from ui/proposals_empty.html")
            check('aria-current="page"><bdi>Royal Fit Hub' in pages["brand"][1], "A5 nav marks current brand")
        finally:
            proc.terminate()
            proc.wait(5)
    print(f"\n{len(failures)} FAILED" if failures else "\nALL PASSED")
    return 1 if failures else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    direct = "--direct" in args
    args = [a for a in args if a != "--direct"]
    if len(args) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(Path(args[0]), Path(args[1]), direct))
