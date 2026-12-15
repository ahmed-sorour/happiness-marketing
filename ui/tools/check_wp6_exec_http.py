"""Live HTTP check for the WP6 Increment 2 execution views (owner: Claude, ui/).

    python3 ui/tools/check_wp6_exec_http.py SERVER_CHECKOUT OUT

Starts SERVER_CHECKOUT/server.py (#20 c687a71, or the combined WP6-D07 candidate) on a temporary synthetic database,
drives the execution JSON API over real HTTP (plan, refusals, grant, replay, key conflict, start, run, history, cancel,
revoke) and renders every execution view state from the live responses into OUT/{ar,en}/<state>.html for
check_wp6_exec_pages.cjs. Only synthetic data; nothing external is contacted. It reports whether refusals already carry
the agreed D04 "field"; the rendered pages are correct either way (research_exec_view.FIELD_OF).
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import research_exec_fixtures as fx  # noqa: E402
import research_exec_view as xv  # noqa: E402
import research_view as rv  # noqa: E402

if len(sys.argv) != 3:
    raise SystemExit("usage: python3 ui/tools/check_wp6_exec_http.py SERVER_CHECKOUT OUT")
CHECKOUT, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
BRAND = fx.BRAND
passed, failed = 0, []


def check(ok, msg):
    global passed
    if ok:
        passed += 1
    else:
        failed.append(msg)
        print("FAIL " + msg)


with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    PORT = s.getsockname()[1]
TMP = tempfile.mkdtemp(prefix="wp6-exec-")
B = f"http://127.0.0.1:{PORT}"
proc = subprocess.Popen([sys.executable, "server.py", "--db", os.path.join(TMP, "w.db"), "--port", str(PORT), "--lang", "en"],
                        cwd=CHECKOUT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
for _ in range(100):
    try:
        urllib.request.urlopen(B + "/", timeout=1).read()
        break
    except OSError:
        time.sleep(0.1)
else:
    raise SystemExit("server did not start: " + proc.stderr.read().decode()[-2000:])


def req(method, path, data=None):
    h = {"Accept": "application/json"}
    if data is not None:
        h.update({"Origin": B, "Content-Type": "application/x-www-form-urlencoded"})
        data = urllib.parse.urlencode(data).encode()
    r = urllib.request.Request(f"{B}/brands/{BRAND}/research/{path}", data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=10) as x:
            return x.status, json.loads(x.read())
    except urllib.error.HTTPError as e:
        body = e.read()
        try:
            return e.code, json.loads(body)
        except ValueError:
            return e.code, None


refusals = {}


def refused(name, got, status, code):
    st, body = got
    refusals[name] = body
    check(st == status and isinstance(body, dict) and body.get("error") == code, f"{name}: {status} {code} ({st} {body})")


try:
    doc = {"question": "Which synthetic refill offer leads in Dubai?", "intended_use": "discovery", "market": "AE", "language": "en-AE",
           "dialect": "none", "register": "formal", "observed_from": "2026-12-01", "observed_to": "2026-12-02", "products": ["brand"],
           "sources": [{"source_id": "guide", "revision": 1}]}
    st, saved = req("POST", "briefs/rb-exec", {"expected_revision": "0", "document": json.dumps(dict(doc, vocabulary_revision=1))})
    if st != 200:  # a head without D05 vocabulary
        st, saved = req("POST", "briefs/rb-exec", {"expected_revision": "0", "document": json.dumps(doc)})
    check(st == 200, f"synthetic brief saved ({st} {saved})")
    st, plan = req("GET", "briefs/rb-exec/revisions/1/execution-plan?budget=5000")
    check(st == 200 and len(plan.get("digest", "")) == 64 and plan["plan"]["limits"]["max_tokens"] == 5000, "plan: digest and budget")
    check(plan["plan"]["limits"]["actual_spend_microusd"] == 0 and plan["plan"]["requires_human_authorization"], "plan: $0 and human authorization")
    dg = plan["digest"]
    g = "briefs/rb-exec/revisions/1/grants"
    refused("no confirm", req("POST", g, {"digest": dg, "budget": "5000", "key": "k-grant"}), 400, "confirmation_required")
    refused("stale digest", req("POST", g, {"digest": "0" * 64, "budget": "5000", "key": "k-grant", "confirm": "authorize"}), 409, "stale_preview")
    refused("budget 0", req("POST", g, {"digest": dg, "budget": "0", "key": "k-grant", "confirm": "authorize"}), 400, "invalid_budget")
    refused("plan budget", req("GET", "briefs/rb-exec/revisions/1/execution-plan?budget=10001"), 400, "invalid_budget")
    st, grant = req("POST", g, {"digest": dg, "budget": "5000", "key": "k-grant", "confirm": "authorize"})
    check(st == 200 and grant["state"] == "active" and grant["run"] is None, "grant: active receipt, no run")
    check(req("POST", g, {"digest": dg, "budget": "5000", "key": "k-grant", "confirm": "authorize"})[1].get("grant_id") == grant["grant_id"],
          "grant: identical replay returns the same grant")
    refused("key conflict", req("POST", g, {"digest": dg, "budget": "4000", "key": "k-grant", "confirm": "authorize"}), 409, "key_conflict")
    gid = grant["grant_id"]
    st, start = req("POST", f"grants/{gid}/runs", {"key": "k-start"})
    check(st == 200 and start.get("run_id"), f"start: run id ({st} {start})")
    rid = start["run_id"]
    check(req("POST", f"grants/{gid}/runs", {"key": "k-start"})[1].get("run_id") == rid, "start: replay returns the same run")
    run = None
    for _ in range(60):
        st, run = req("GET", f"runs/{rid}")
        if run["run"]["status"] != "running":
            break
        time.sleep(0.5)
    check(run["run"]["status"] == "succeeded", f"run: worker finished it ({run['run']['status']})")
    check(run["actual_microusd"] == 0 and run["tariff"] and run["provenance_mode"] == "synthetic_fixture", "run: $0, tariff, synthetic")
    for a in run["artifacts"]:
        c = json.loads(a["content"])
        check(c["format"] == xv.ARTIFACT_FORMAT and c["review_state"] == "unreviewed", "artifact: research-observations-v1, unreviewed")
    check(all(type(e["at"]) is int for e in run["events"]) and type(run["run"]["created"]) is int, "times are epoch seconds")
    page = req("GET", f"runs/{rid}?limit=2")[1]
    check(len(page["events"]) == 2 and page["next_cursor"] == page["events"][-1]["seq"], "audit: limit and next_cursor")
    rest = req("GET", f"runs/{rid}?cursor={page['next_cursor']}")[1]
    check(rest["events"] and rest["events"][0]["seq"] == page["next_cursor"] + 1, "audit: cursor continues after next_cursor")
    st, done = req("POST", f"runs/{rid}/cancel", {"key": "k-cancel"})
    check(st == 200 and done.get("status") == "succeeded", f"cancel on a finished run: 200 with its final status ({st} {done})")
    used = req("GET", f"grants/{gid}")[1]
    check(used["state"] == "used" and used["run"] == {"id": rid, "status": "succeeded"}, f"grant: used, linked run ({used['state']})")
    dg2 = req("GET", "briefs/rb-exec/revisions/1/execution-plan?budget=100")[1]["digest"]
    g2 = req("POST", g, {"digest": dg2, "budget": "100", "key": "k-grant-2", "confirm": "authorize"})[1]
    st, rv_ = req("POST", f"grants/{g2['grant_id']}/revoke", {"key": "k-revoke"})
    check(st == 200 and rv_["state"] == "revoked", "revoke: receipt state revoked")
    st, body = req("POST", f"grants/{g2['grant_id']}/runs", {"key": "k-start-2"})
    refusals["start revoked"] = body
    check(st == 409 and xv.exec_errors(body)[1] == "closed", f"start on a revoked grant reads as closed ({st} {body})")
    history = req("GET", "briefs/rb-exec/grants")[1]
    check([i["grant_id"] for i in history["items"]] == [g2["grant_id"], gid], "history: newest first")
    check(history["items"][0]["run_id"] is None and history["items"][1]["run_id"] == rid, "history: linked runs")
    one = req("GET", "briefs/rb-exec/grants?limit=1")[1]
    check(one["next_before"] == g2["grant_id"] and req("GET", f"briefs/rb-exec/grants?before={one['next_before']}")[1]["items"][0]["grant_id"] == gid,
          "history: next_before pages to older grants")
    check(req("GET", "grants/999999")[0] == 404 and req("GET", "runs/999999")[0] == 404, "unknown grant and run: 404")

    with_field = sorted(n for n, b in refusals.items() if isinstance(b, dict) and "field" in b)
    print(f"refusals with D04 field: {len(with_field)}/{len(refusals)} {with_field}")
    for n, b in refusals.items():
        if isinstance(b, dict):
            fields, kind = xv.exec_errors(b)
            check(bool(fields) != bool(kind), f"{n}: maps to exactly one field or one notice ({fields}, {kind})")

    states = fx.states(plan, used, history, run)
    for lang in ("ar", "en"):
        cat = rv.catalog_for(lang)
        d = OUT / lang
        d.mkdir(parents=True, exist_ok=True)
        for name, (view, state) in states.items():
            title, body = xv.view_state(cat, BRAND, view, state)
            (d / f"{name}.html").write_text(rv.page(lang, title, body), encoding="utf-8")
        check(len(list(d.glob("*.html"))) == len(states), f"{lang}: {len(states)} pages written")
finally:
    proc.terminate()
    proc.wait(5)

print(f"{passed} passed, {len(failed)} failed")
sys.exit(1 if failed else 0)
