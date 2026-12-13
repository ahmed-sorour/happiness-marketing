"""Run the WP3 screens on the real server, as integrated on main (no template overlay).

Copies SERVER_CHECKOUT (normally this repository, ".") to a temp dir as it is, so the server's database
stays out of the tree, checks that the copy serves this branch's ui/ templates and labels, runs the
server's own suite there, then starts server.py and drives one synthetic proposal through the whole
lifecycle over HTTP: draft, submit, 400 comment, request changes, 409 invalid, 400 resubmit, resubmit,
409 stale, approve, approval retry, task advance, invalid task step, unknown proposal. It asserts each
response is rendered by the ui/ templates (not the backend defaults) with the state the UI needs,
and saves the pages to OUT_DIR for check_pages.cjs.

Usage: python3 ui/tools/check_wp3_server.py SERVER_CHECKOUT OUT_DIR
"""
from __future__ import annotations

import html
import http.client
import json
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlencode

UI = Path(__file__).resolve().parent.parent
OPERATOR = "fixture-pilot-operator"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main(checkout: Path, out: Path) -> int:
    failures: list[str] = []

    def check(ok: bool, msg: str) -> None:
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            failures.append(msg)

    labels = json.loads((UI / "labels.json").read_text(encoding="utf-8"))
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "srv"
        shutil.copytree(checkout, work, ignore=shutil.ignore_patterns(".git", ".local", "__pycache__"))
        served = sorted(p.name for p in (work / "ui").glob("*.html"))
        check(served == sorted(p.name for p in UI.glob("*.html"))
              and all((work / "ui" / n).read_bytes() == (UI / n).read_bytes() for n in served)
              and (work / "ui" / "labels.json").read_bytes() == (UI / "labels.json").read_bytes(),
              f"checkout serves this branch's ui/ templates and labels as they are ({len(served)} templates)")

        tests = subprocess.run([sys.executable, "-m", "unittest"], cwd=work, capture_output=True, text=True)
        summary = [line for line in tests.stderr.splitlines() if line.startswith(("Ran ", "OK", "FAILED"))]
        check(tests.returncode == 0, "server suite passes with the ui/ templates and labels: " + " / ".join(summary))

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

            def req(path: str, form: dict | None = None) -> tuple[int, str, str]:
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                headers = {"Host": host}
                body = None
                if form is not None:
                    body = urlencode(form)
                    headers.update({"Origin": f"http://{host}", "Content-Type": "application/x-www-form-urlencoded"})
                conn.request("POST" if form is not None else "GET", path, body, headers)
                r = conn.getresponse()
                return r.status, r.getheader("Location") or "", r.read().decode("utf-8")

            def save(name: str, doc: str) -> str:
                (out / f"wp3srv-{name}.html").write_text(doc, encoding="utf-8")
                return re.sub(r"<style>.*?</style>", "", doc, flags=re.S)

            def staged(doc: str) -> bool:
                return 'class="row proposal-meta"' in doc and "autofocus" not in doc

            typed = "أعد صياغة الرسالة <script>alert(1)</script> & \"Ramadan\" للجمهور"
            brand = "/brands/royal-fit-hub"
            code, loc, _ = req(brand + "/proposals", {"title": "حملة العودة للتمرين — January", "brief": "الهدف: رفع مبيعات الحزم.\n<b>ليس وسمًا</b>"})
            check(code == 303, f"create draft: 303 ({code})")
            listing = save("brand", req(brand)[2])
            m = re.search(r'<a href="(/brands/royal-fit-hub/proposals/(\d+))"><bdi>', listing)
            check(bool(m) and 'class="chip" data-status="draft"' in listing, "C2 brand list uses the staged item: detail link + status chip")
            detail = m.group(1) if m else brand + "/proposals/1"
            v = lambda n: f"{detail}/versions/{n}"  # noqa: E731

            d = save("draft", req(detail)[2])
            check(staged(d) and f'action="{v(0)}/submit"' in d and "النسخة 0 من 0" in d, "draft: staged page, submit at version 0")
            check("&lt;b&gt;ليس وسمًا&lt;/b&gt;" in d and "<b>ليس" not in d, "brief escaped once")

            code, loc, _ = req(v(0) + "/submit", {})
            check(code == 303 and loc == detail, f"submit: 303 to detail ({code} {loc})")
            r = save("in-review", req(detail)[2])
            check(staged(r) and 'data-status="in_review"' in r and f'action="{v(1)}/approve"' in r and labels["action.approve"].replace("{version}", "1") in r, "in review: approve version 1 offered")
            op = labels["actor." + OPERATOR]
            check(f'<bdi>{op}</bdi>' in r and f'<bdi>{OPERATOR}</bdi>' not in r and "<tbody></tbody>" in r,
                  "history shows the operator's display name (C9); no tasks before approval")
            check('href="/brands/royal-fit-hub" aria-current="page"' in r, "detail page has the scoped brand nav, brand current (M4)")

            code, _, b = req(v(1) + "/request-changes", {"comment": "   "})
            b = save("400-comment", b)
            check(code == 400 and staged(b) and 'data-conflict=""' in b and labels["comment_required"] in b and labels["invalid_fields"] in b,
                  "400 empty comment: staged notice + ui/labels.json messages")
            check('name="comment" dir="auto" required maxlength="3000" aria-invalid="true" aria-describedby="comment-error' in b, "400 comment: aria-invalid=true (M1)")

            code, loc, _ = req(v(1) + "/request-changes", {"comment": "أضف Snapchat ووضّح أن النسبة تقدير."})
            check(code == 303, f"request changes: 303 ({code})")
            c = save("changes-requested", req(detail)[2])
            check('data-status="changes_requested"' in c and f'action="{v(1)}/resubmit"' in c and 'class="chip" data-status="open"' in c, "changes requested: resubmit offered, request open")
            check(re.search(r'<li class="list-item">.*?datetime="\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z"', c, re.S) is not None, "new change request carries a UTC ISO timestamp (M6)")
            check(labels["cr_status.open"] in c, "change request status label from cr_status.open (M5)")

            code, _, b = req(v(1) + "/approve", {})
            b = save("409-invalid", b)
            check(code == 409 and 'data-conflict="invalid_transition"' in b and labels["conflict.invalid_transition"] in b and f'action="{v(1)}/resubmit"' in b,
                  "409 invalid transition: staged notice, page shows actual status")

            code, _, b = req(v(1) + "/resubmit", {"title": "عنوان " * 25, "brief": typed})
            b = save("400-resubmit", b)
            check(code == 400 and labels["title_too_long"] in b and f">{html.escape(typed)}</textarea>" in b and "<script>alert(1)" not in b, "400 resubmit: input kept and escaped, label message")
            check('aria-invalid="true" aria-describedby="title-error' in b and 'aria-invalid="false" aria-describedby="brief-error' in b, "400 resubmit: only the title is aria-invalid (M1)")

            code, loc, _ = req(v(1) + "/resubmit", {"title": "حملة العودة للتمرين — January (v2)", "brief": "الهدف: رفع مبيعات الحزم 15٪ (تقدير)."})
            check(code == 303, f"resubmit: 303 ({code})")
            r2 = save("in-review-v2", req(detail)[2])
            check("النسخة 2 من 2" in r2 and 'class="chip" data-status="resolved"' in r2 and f'action="{v(2)}/approve"' in r2, "v2 in review: request resolved, decisions on v2")
            check(labels["cr_status.resolved"] in r2, "resolved request labelled from cr_status.resolved (M5)")

            code, _, b = req(v(1) + "/request-changes", {"comment": typed})
            b = save("409-stale", b)
            check(code == 409 and 'data-conflict="stale_version"' in b and labels["conflict.stale_version"] in b, "409 stale: staged notice")
            check(f'action="{v(2)}/approve"' in b and f'action="{v(1)}/' not in b, "409 stale: decisions only for current version 2")
            check(f'name="comment" dir="auto" required maxlength="3000" aria-invalid="false" aria-describedby="comment-error comment-hint">{html.escape(typed)}</textarea>' in b,
                  "409 stale: typed comment kept in the editable field, escaped")

            code, loc, _ = req(v(2) + "/approve", {})
            check(code == 303, f"approve v2: 303 ({code})")
            code, loc, _ = req(v(2) + "/approve", {})
            check(code == 303, f"approval retry: 303 ({code})")
            a = save("approved", req(detail)[2])
            check('<div class="review" data-status="approved">' in a and "اعتُمدت النسخة <span class=\"num\">2</span>" in a, "approved: staged approval block")
            check(a.count("<tr data-task-status=\"todo\">") == 4, "approval + retry: exactly four todo tasks")
            check(all(f'{v(2)}/tasks/{k}/advance' in a for k in ("copy", "design", "video", "voice")), "each task offers its next step on the approved version")
            check(all(labels["advance.in_progress"].replace("{kind}", labels["kind." + k]) in a for k in ("copy", "design", "video", "voice")),
                  "task buttons name the action and the kind (M2 task_advance)")
            check(re.search(r'اعتُمدت النسخة.*?<time[^>]*datetime="\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z"', a, re.S) is not None,
                  "approval time is UTC ISO (M6)")

            code, loc, _ = req(v(2) + "/tasks/copy/advance", {"status": "in_progress"})
            check(code == 303, f"advance copy: 303 ({code})")
            code, _, b = req(v(2) + "/tasks/video/advance", {"status": "done"})
            b = save("409-task", b)
            check(code == 409 and 'data-conflict="invalid_transition"' in b, "skipping a task step: 409 invalid transition")
            t = save("tasks", req(detail)[2])
            check('<tr data-task-status="in_progress">' in t and t.count('<tr data-task-status="todo">') == 3, "task progress shown")

            nf = req(brand + "/proposals/999")[2]
            check(nf == req("/brands/nope")[2] and "/brands/royal-fit-hub" not in re.sub(r"<style>.*?</style>", "", nf, flags=re.S), "unknown proposal: same generic 404 as an unknown brand, no brand data")
            save("404", nf)
        finally:
            proc.terminate()
            proc.wait(5)
    print(f"\n{len(failures)} FAILED" if failures else "\nALL PASSED")
    return 1 if failures else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
