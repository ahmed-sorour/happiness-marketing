"""Drive the WP5 Director workflows over HTTP on the real server, in Arabic and in English.

Copies a combined checkout (Draft #12's backend with this ui/ overlay) to a temp dir and starts its
WorkspaceServer and local Worker thread, exactly as server.py's __main__ does, through a launcher that adds:
  - with --stand-ins only: the R1 label fields and the R2 English shell, for backend heads that lack them;
  - test controls, read from files in a control directory: pause the worker, shift the clock (expiry),
    and make the next start fail with 503 once (recovery). They change no backend file.

The workflows post the forms the pages render (action plus hidden inputs, as a browser sends them):
plan preview, 400 ceiling, Arabic-Indic digits, authorize, replay, 409 key conflict, 409 stale, grant receipt,
503 start with same-key retry, start replay, monitoring to success, audit pagination, artifact inspection,
cancel (with replay and 409 closed), revoke, budget denial, expiry, proposal history, 404.
Then a live keyboard pass in Chromium: authorize, start and cancel using only the keyboard.

Each served page is saved to OUT/<lang>/ for check_wp5_pages.cjs and check_pages.cjs.

Usage: python3 ui/tools/check_wp5_http.py COMBINED_CHECKOUT OUT [--lang ar|en|both] [--stand-ins]

Since #12 a449d45 the server binds the labels and serves the locale itself (WorkspaceServer(lang=...)); the R1/R2
stand-ins are used only with --stand-ins, for older backend heads.
"""
from __future__ import annotations

import html
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urlencode

UI = Path(__file__).resolve().parent.parent
BRAND = "/brands/royal-fit-hub"
PROPOSAL = BRAND + "/proposals/1"
PLAN = PROPOSAL + "/execution-plan"
TITLES = {"ar": 'إطلاق سيدار <b>«تجريبي»</b> & "Cedar"', "en": 'Cedar <b>launch</b> & "fixture"'}

LAUNCHER = r'''
import inspect, json, os, sys, threading, time
from html import escape
from pathlib import Path
CTL = Path(os.environ["WP5_CTL"])
_real = time.time
def _now():
    f = CTL / "offset"
    return _real() + (float(f.read_text()) if f.exists() else 0.0)
time.time = _now                      # before director is imported: Director's default clock is time.time
import director, director_web, director_worker, lifecycle, server, store
LANG, DB, PORT = os.environ["WP5_LANG"], os.environ["WP5_DB"], int(os.environ["WP5_PORT"])
catalog = json.loads((server.UI / ("labels.en.json" if LANG == "en" else "labels.json")).read_text(encoding="utf-8"))
NATIVE = "lang" in inspect.signature(server.WorkspaceServer.__init__).parameters   # #12 serves the locale itself (a449d45+)
STAND_INS = os.environ.get("WP5_STAND_INS") == "1"
if LANG == "en" and STAND_INS:
    director_web.LABELS.update(catalog)          # R2/R3 stand-in: English model labels
fields = {"l_" + k[9:].replace(".", "_").replace("-", "_"): escape(v) for k, v in catalog.items() if k.startswith("director.")}
_render = server.render
def render(template_name, /, **f):
    name = template_name
    if os.environ.get("WP5_LABEL_FIELDS") == "1" and (name.startswith("director_") or name == "execution_item"):
        f = {**fields, **f}                       # R1 stand-in
    out = _render(name, **f)
    if name == "page" and LANG == "en" and STAND_INS:
        out = out.replace('<html lang="ar" dir="rtl">', '<html lang="en" dir="ltr">', 1)   # R2 stand-in
    return out
server.render = render
_tick = director_worker.tick
def tick(path, tenant):
    return 1 if (CTL / "pause").exists() else _tick(path, tenant)
director_worker.tick = tick
_start = director.Director.start
def start(self, *a, **k):
    f = CTL / "fail-start"
    if f.exists():
        f.unlink()
        raise director.Refusal(503, "storage_unavailable")
    return _start(self, *a, **k)
director.Director.start = start
# Synthetic approved proposal, as Draft #12's own tests seed it.
store.initialize(DB, "pilot")
with store.database(DB) as db:
    store.create_draft(db, "royal-fit-hub", os.environ["WP5_TITLE"], "Synthetic fixture brief. <i>Data, not markup.</i>")
    db.commit()
    lifecycle.transition(db, "pilot", "royal-fit-hub", 1, 0, "submit", {})
    lifecycle.transition(db, "pilot", "royal-fit-hub", 1, 1, "approve", {})
# As server.py __main__ (at 955b230).
srv = server.WorkspaceServer(("127.0.0.1", PORT), DB, "pilot", **({"lang": LANG} if NATIVE else {}))
worker = director_worker.Worker(DB, "pilot")
worker.start()
try:
    srv.serve_forever()
finally:
    worker.stopped.set()
    worker.join()
'''


class Forms(HTMLParser):
    """Collect each <form>'s method, action and named inputs, as a browser would submit them."""

    def __init__(self, doc: str):
        super().__init__()
        self.forms: list[dict] = []
        self.feed(doc)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self.forms.append({"method": (a.get("method") or "get").lower(), "action": a.get("action"), "fields": {}})
        elif tag == "input" and self.forms and a.get("name"):
            self.forms[-1]["fields"][a["name"]] = a.get("value") or ""


def headings_ok(doc: str) -> bool:
    """Exactly one h1 (page.html's view title), and no two headings on the page share a text."""
    text = lambda h: " ".join(re.sub(r"<[^>]+>", " ", h).split())  # noqa: E731
    h1 = re.findall(r"<h1[^>]*>(.*?)</h1>", doc, re.S)
    every = [text(h) for h in re.findall(r"<(h[1-6])[^>]*>(.*?)</\1>", doc, re.S) for h in [h[1]]]
    return len(h1) == 1 and len(every) == len(set(every))


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) < 2:
        print(__doc__)
        return 2
    checkout, out = Path(args[0]).resolve(), Path(args[1]).resolve()
    langs = {"both": ["ar", "en"], "ar": ["ar"], "en": ["en"]}[sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "both"]
    stand_ins = "--stand-ins" in sys.argv
    failures: list[str] = []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            failures.append(msg)

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "srv"
        shutil.copytree(checkout, work, ignore=shutil.ignore_patterns(".git", ".local", "__pycache__", "*.sqlite3", "*.db"))
        check((work / "director_web.py").exists() and (work / "ui" / "director_run.html").exists(),
              "checkout combines the WP5 backend (director_web.py) and the template overlay (ui/director_run.html)")
        (work / "wp5_launch.py").write_text(LAUNCHER, encoding="utf-8")
        for lang in langs:
            shipped_entry_point(lang, work, Path(tmp) / ("entry-" + lang), check)
            run_language(lang, work, Path(tmp) / lang, out / lang, stand_ins, check)
    print(f"\n{'ALL PASSED' if not failures else str(len(failures)) + ' FAILED'}")
    return 1 if failures else 0


def shipped_entry_point(lang, work, tmp, check):
    """Start server.py exactly as an operator does and fetch the brand page: catches __main__ wiring the suite does not run."""
    tmp.mkdir(parents=True)
    port = free_port()
    args = [sys.executable, "-B", "server.py", "--db", str(tmp / "e.sqlite3"), "--port", str(port)]
    if "--lang" in (work / "server.py").read_text(encoding="utf-8"):
        args += ["--lang", lang]
    proc = subprocess.Popen(args, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    code, detail = 0, ""
    try:
        for _ in range(100):
            if proc.poll() is not None:
                detail = (proc.stdout.read() or "").strip().splitlines()[-1:]
                break
            try:
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                conn.request("GET", BRAND, headers={"Host": f"127.0.0.1:{port}"})
                r = conn.getresponse()
                code, doc = r.status, r.read().decode("utf-8")
                detail = re.search(r'<html lang="(\w+)" dir="(\w+)"', doc).groups()
                break
            except OSError:
                time.sleep(0.1)
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(10)
    check(code == 200 and tuple(detail) == ((lang, "rtl" if lang == "ar" else "ltr")),
          f"{lang}: shipped entry point `python3 server.py{' --lang ' + lang if '--lang' in args else ''}` starts and serves the workspace ({code} {detail})")


def run_language(lang, work, tmp, out, stand_ins, check):
    print(f"\n== {lang}: direct HTTP workflows on the served application")
    tmp.mkdir(parents=True)
    ctl = tmp / "ctl"
    ctl.mkdir()
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    catalog = json.loads((UI / ("labels.en.json" if lang == "en" else "labels.json")).read_text(encoding="utf-8"))
    L = lambda k: catalog[k]  # noqa: E731
    port = free_port()
    host = f"127.0.0.1:{port}"
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", WP5_CTL=str(ctl), WP5_LANG=lang, WP5_DB=str(tmp / "w.sqlite3"),
               WP5_PORT=str(port), WP5_TITLE=TITLES[lang], WP5_LABEL_FIELDS="1" if stand_ins else "0", WP5_STAND_INS="1" if stand_ins else "0")
    log = open(tmp / "server.log", "w")
    proc = subprocess.Popen([sys.executable, "-B", "wp5_launch.py"], cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), 0.2).close()
                break
            except OSError:
                time.sleep(0.1)

        def req(path, form=None):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            headers = {"Host": host, "Accept": "text/html"}
            body = None
            if form is not None:
                body = urlencode(form)
                headers.update({"Origin": f"http://{host}", "Content-Type": "application/x-www-form-urlencoded"})
            try:
                conn.request("POST" if form is not None else "GET", path, body, headers)
                r = conn.getresponse()
                return r.status, r.getheader("Location") or "", r.read().decode("utf-8")
            except (ConnectionError, http.client.HTTPException) as exc:
                return 0, "", f"<connection closed: {exc}>"
            finally:
                conn.close()

        saved = {}

        def save(name, doc):
            (out / f"{name}.html").write_text(doc, encoding="utf-8")
            body = re.sub(r"<style>.*?</style>|<script>.*?</script>", "", doc, flags=re.S)
            saved[name] = body
            return body

        def form_for(doc, suffix):
            return next((f for f in Forms(doc).forms if f["method"] == "post" and (f["action"] or "").endswith(suffix)), None)

        def post(doc, suffix, **override):
            f = form_for(doc, suffix)
            if f is None:
                return 0, "", f"<no form ending {suffix}>"
            return req(html.unescape(f["action"]), {**f["fields"], **override})

        def ctl_set(name, value=None):
            p = ctl / name
            if value is None:
                p.unlink(missing_ok=True)
            else:
                p.write_text(str(value))

        def poll(url, done, seconds=60):
            end = time.time() + seconds
            doc = ""
            while time.time() < end:
                doc = req(url)[2]
                m = re.search(r'id="run-live" data-status="(\w+)"', doc)
                if m and done(m.group(1)):
                    return doc
                time.sleep(0.25)
            return doc

        def status(doc):
            m = re.search(r'id="run-live" data-status="(\w+)"[^>]*data-close-reason="(\w*)"', doc)
            return m.groups() if m else ("", "")

        def authorize(query=""):
            plan = req(PLAN + query)[2]
            code, loc, _ = post(plan, "/execution-grants")
            return code, loc, plan

        # 1. Plan preview, invalid ceiling, Arabic-Indic digits.
        code, _, doc = req(PLAN)
        if code == 0 or "KeyError" in doc:
            check(False, f"{lang}: plan page renders ({code}); see the server log")
            print((tmp / "server.log").read_text()[-1500:])
            return
        b = save("plan-preview", doc)
        check(code == 200 and 'data-view="plan"' in b and form_for(doc, "/execution-grants") is not None,
              f"{lang} plan: 200, overlay template, authorization form")
        check(html.escape(TITLES[lang]) in b and TITLES[lang] not in b, f"{lang} plan: proposal title escaped once")
        check('id="auth-confirm" required' in b and 'name="confirm"' not in b, f"{lang} plan: confirmation is required and unnamed (posts only the server's fields)")
        code, _, doc = req(PLAN + "?ceiling=abc")
        b = save("plan-400-ceiling", doc)
        check(code == 400 and re.search(r'id="ceiling"[^>]*aria-invalid="true"', b) and form_for(doc, "/execution-grants") is None,
              f"{lang} plan: 400 for a non-numeric ceiling, field marked invalid, nothing to authorize")
        code, _, doc = req(PLAN + "?ceiling=" + quote("٥٠٠٠٠"))
        check(code == 200 and re.search(r"<dd[^>]*>\s*(<[^>]+>)*50000", doc), f"{lang} plan: Arabic-Indic digits accepted as 50000")

        # 2. Authorize, replay, key conflict, stale.
        plan = req(PLAN)[2]
        f = form_for(plan, "/execution-grants")
        code, grant1, _ = req(html.unescape(f["action"]), f["fields"])
        check(code == 303 and "/execution-grants/" in grant1, f"{lang} authorize: 303 to the grant receipt ({code} {grant1})")
        code, again, _ = req(html.unescape(f["action"]), f["fields"])
        check(code == 303 and again == grant1, f"{lang} authorize replay with the same key: same receipt")
        other = form_for(req(PLAN + "?ceiling=50000")[2], "/execution-grants")
        code, _, doc = req(html.unescape(other["action"]), {**other["fields"], "request_key": f["fields"]["request_key"]})
        b = save("notice-409-key-conflict", doc)
        check(code == 409 and 'data-notice="key_conflict"' in b, f"{lang} same key, different content: 409 key-conflict notice")
        code, _, doc = req(html.unescape(other["action"]), {**other["fields"], "digest": "0" * 64})
        b = save("notice-409-stale", doc)
        check(code == 409 and 'data-notice="stale"' in b and re.search(r'<a class="btn" href="/brands/royal-fit-hub/[^"]+">', b),
              f"{lang} stale digest: 409 stale notice with a link to the current state")
        b = save("plan-authorized", req(PLAN)[2])
        check(form_for(b, "/execution-grants") is None and f'href="{grant1}"' in b, f"{lang} plan after authorizing: receipt link, no second form")

        # 3. Receipt, 503 on start with same-key retry, start replay.
        doc = req(grant1)[2]
        b = save("grant-active", doc)
        check('data-grant-state="active"' in b and form_for(doc, "/runs") and form_for(doc, "/revoke"),
              f"{lang} receipt: active, start and revoke offered")
        ctl_set("pause", 1)
        ctl_set("fail-start", 1)
        code, _, doc = post(doc, "/runs")
        b = save("notice-503-start", doc)
        retry = form_for(doc, "/runs")
        start_key = form_for(req(grant1)[2], "/runs")["fields"]["request_key"] if retry is None else retry["fields"]["request_key"]
        check(code == 503 and 'data-notice="unavailable"' in b and retry is not None and 'data-focus' in b,
              f"{lang} start while the workspace is unavailable: 503 notice, focused, with a retry form")
        code, run1, _ = req(html.unescape(retry["action"]), retry["fields"]) if retry else (0, "", "")
        check(code == 303 and "/execution-runs/" in run1, f"{lang} retry resends the same key: 303 to the run")
        code, again, _ = req(html.unescape(retry["action"]), retry["fields"]) if retry else (0, "", "")
        check(code == 303 and again == run1, f"{lang} start replay: same run (key {start_key[:6]}…)")
        b = save("grant-used-running", req(grant1)[2])
        check('data-grant-state="used"' in b and f'href="{run1}"' in b and form_for(b, "/revoke") and not form_for(b, "/runs"),
              f"{lang} receipt while its run runs: used, run linked, revoke still offered, no second start")

        # 4. Monitoring to success.
        doc = req(run1)[2]
        b = save("run-running", doc)
        st = status(b)
        check(st == ("running", "") and re.search(r'data-refresh-after="\d+"', b) and form_for(doc, "/cancel"),
              f"{lang} run: running, refresh scheduled, cancel offered")
        ctl_set("pause")
        doc = poll(run1, lambda s: s != "running")
        b = save("run-succeeded", doc)
        arts = re.findall(r'<details[^>]*id="artifact-(\w+)"', b)
        check(status(b) == ("succeeded", "") and 'data-refresh-after=""' in b and not form_for(doc, "/cancel"),
              f"{lang} run: the local worker finished it; no refresh, no cancel ({status(b)})")
        check(re.search(r'<progress[^>]*max="6" value="6"', b) and len(arts) == 6, f"{lang} run: 6/6 steps, 6 artifacts")
        estimate = re.search(r'<span class="small">([^<]*)</span><span class="metric-value', b)
        check(">$0<" in b and estimate and estimate.group(1) in (html.escape(L("director.usage.estimate")), html.escape(catalog_ar("director.usage.estimate"))) and len(re.findall(r'<tr data-unknown="false" data-state="success"', b)) == 6,
              f"{lang} usage: actual $0, full estimate, six measured attempts")
        check('<p class="rn-detail"></p>' in b and f'href="{PLAN}"' in b, f"{lang} run: success notice without failure detail, new-plan link")
        check(all(f'href="#artifact-{k}"' in b for k in arts), f"{lang} artifacts: each step links to its artifact")
        # Audit pagination, following the rendered links.
        seqs, url, pages = [], run1 + "?limit=4", 0
        while url and pages < 20:
            doc = req(url)[2]
            pages += 1
            seqs += [int(s) for s in re.findall(r'<tr data-seq="(\d+)"', doc)]
            if pages == 1:
                save("run-audit-first", doc)
            m = re.search(r'id="audit-next" href="([^"]*)"', doc)
            url = html.unescape(m.group(1)).split("#")[0] if m and m.group(1) else ""
        save("run-audit-last", doc)
        check(seqs == list(range(1, len(seqs) + 1)) and pages >= 3 and 'id="audit-next" href=""' in doc,
              f"{lang} audit: {pages} pages of 4 follow next links to the end, {len(seqs)} events contiguous from 1")
        check(re.search(r'id="audit-prev" href="[^"]+"', doc) and re.search(r'id="audit-start" href="[^"]+"', doc),
              f"{lang} audit last page: start and previous offered")

        # 5. Cancel, replay, closed.
        ctl_set("pause", 1)
        code, grant2, _ = authorize()
        doc = req(grant2)[2]
        code, run2, _ = post(doc, "/runs")
        doc = req(run2)[2]
        cancel = form_for(doc, "/cancel")
        code, loc, _ = req(html.unescape(cancel["action"]), cancel["fields"])
        b = save("run-cancelled", req(run2)[2])
        check(code == 303 and loc == run2 and status(b) == ("cancelled", "cancelled") and not form_for(b, "/cancel"),
              f"{lang} cancel: 303 back to the run, closed as cancelled, no cancel offered")
        code, loc, _ = req(html.unescape(cancel["action"]), cancel["fields"])
        check(code == 303 and loc == run2, f"{lang} cancel replay: same receipt")
        code, loc, _ = req(html.unescape(cancel["action"]), {**cancel["fields"], "request_key": "a" * 32})
        check(code == 303 and loc == run2 and status(req(run2)[2]) == ("cancelled", "cancelled"),
              f"{lang} cancel an already closed run with a new key: no-op, back to the run")

        # 6. Revoke while running.
        code, grant3, _ = authorize()
        doc = req(grant3)[2]
        code, run3, _ = post(doc, "/runs")
        code, loc, _ = post(req(grant3)[2], "/revoke")
        b = save("grant-revoked", req(grant3)[2])
        check(code == 303 and 'data-grant-state="revoked"' in b and not form_for(b, "/runs") and not form_for(b, "/revoke"),
              f"{lang} revoke: receipt revoked, nothing more offered")
        b = save("run-revoked", req(run3)[2])
        check(status(b) == ("cancelled", "revoked"), f"{lang} revoke stops its run (closure reason revoked)")
        code, _, doc = req(grant3 + "/runs", {"request_key": "b" * 32})
        b = save("notice-409-closed", doc)
        check(code == 409 and 'data-notice="closed"' in b, f"{lang} start on a revoked authorization: 409 closed notice")

        # 7. Budget denial.
        ctl_set("pause")
        code, grant4, _ = authorize("?ceiling=40")
        code, run4, _ = post(req(grant4)[2], "/runs")
        b = save("run-budget", poll(run4, lambda s: s != "running"))
        detail = re.search(r'<p class="rn-detail">([^<]*)</p>', b)
        check(status(b)[0] == "failed" and detail and detail.group(1)
              and html.escape(L("director.run.failed_budget").split("{step}")[-1].strip(), quote=False) in detail.group(1),
              f"{lang} budget: run failed, notice says the step was refused before its first attempt ({detail.group(1)[:60] if detail else ''})")

        # 8. Expiry: shift the clock past the grant lifetime while the run waits.
        ctl_set("pause", 1)
        code, grant5, _ = authorize()
        code, run5, _ = post(req(grant5)[2], "/runs")
        ctl_set("offset", 7 * 24 * 3600)
        ctl_set("pause")
        b = save("run-expired", poll(run5, lambda s: s != "running"))
        check(status(b) == ("cancelled", "expired"), f"{lang} expiry: the worker closes the run as expired ({status(b)})")
        b = save("grant-expired", req(grant5)[2])
        check('data-grant-state="expired"' in b and not form_for(b, "/runs"), f"{lang} expired receipt: nothing to start")

        # 9. Proposal history and 404.
        doc = req(PROPOSAL)[2]
        b = save("proposal-executions", doc)
        check(b.count('class="execution-item"') == 5 and all(f'href="{g}"' in b for g in (grant1, grant2, grant3, grant4, grant5)),
              f"{lang} proposal page: one history item per authorization, linked")
        code, _, _ = req(BRAND + "/execution-runs/999")
        check(code == 404, f"{lang} unknown run: 404")

        # 10. Every served WP5 page.
        for name, b in saved.items():
            if name == "proposal-executions":
                continue
            check(headings_ok(b) and not re.search(r"\$[a-z_]", b)
                  and 'class="data-banner synthetic-banner"' in b and ("data-focus" in b) == name.startswith("notice-"),
                  f"{lang} {name}: one h1, no repeated heading, no unbound slot, synthetic banner, focus only on notices")
        if lang == "en":
            known = {html.escape(catalog_ar(k), quote=False) for k in R3_STRINGS}
            leaks = set()
            for name, b in saved.items():
                part = b.split('class="page director"', 1)[-1] if name != "proposal-executions" else b.split('class="execution-item"', 1)[-1]
                text = re.sub(r"<[^>]+>", "\n", re.sub(r'value="[^"]*"', "", part))
                leaks |= {t.strip() for t in text.split("\n") if re.search("[؀-ۿ]", t)}
            unknown = {t for t in leaks if not any(k in t for k in known | R3_LITERALS) and not re.fullmatch(R3_RUN_LINK, t)}
            check(not unknown, f"en: Director content is English except strings #12 still hard-codes (R3): {sorted(leaks)[:8]}"
                  + (f" — unexpected: {sorted(unknown)[:5]}" if unknown else ""))

        # 11. Live keyboard pass in Chromium on this server.
        ctl_set("pause", 1)
        live = subprocess.run(["node", str(UI / "tools" / "check_wp5_live.cjs"), f"http://{host}", PLAN, lang],
                              capture_output=True, text=True, timeout=180)
        for line in live.stdout.splitlines():
            if line.startswith(("PASS", "FAIL")):
                check(line.startswith("PASS"), line[5:])
        check(live.returncode == 0, f"{lang} live keyboard pass ran" + ("" if live.returncode == 0 else ": " + live.stderr[-300:]))
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()


# Arabic strings #12 still builds into its models (R3), allowed on English pages until R3 lands.
R3_STRINGS = ("director.usage.estimate", "director.usage.partial", "director.usage.unknown")
R3_LITERALS = {"عرض التفويض", "عرض التشغيل", "أدخل قيمة بين 1 و1000000"}
R3_RUN_LINK = r"تشغيل \d+ · .+"  # proposal history run link, built in #12's proposal_view


def catalog_ar(key):
    return json.loads((UI / "labels.json").read_text(encoding="utf-8"))[key]


if __name__ == "__main__":
    sys.exit(main())
