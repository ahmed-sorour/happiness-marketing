"""Real-HTTP binding check for the WP6 research templates (owner: Claude, ui/).

    python3 ui/tools/check_wp6_http.py SERVER_CHECKOUT OUT_DIR

Starts SERVER_CHECKOUT/server.py unchanged on loopback, in Arabic and in English, each with a fresh temporary
database. It drives the JSON API that the integration candidate serves (WP6-D04 listing and the {error, field}
refusals, WP6-D05 vocabulary), then renders every research page state from those live responses. The rendering
uses ui/tools/research_view.py and this branch's ui/research_*.html templates. Error pages are built from the
server's actual refusals, not from hand-written codes. Pages are written to OUT_DIR/{ar,en}/*.html for
check_wp6_pages.cjs.

It also reports how the candidate answers Accept: text/html today: its interim slot set, or this branch's templates.
"""
from __future__ import annotations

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
ROOT = HERE.parents[1]
CHECKOUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 2 else ROOT
sys.path.insert(0, str(HERE))
import research_view as rv  # noqa: E402

BRAND, OTHER = "royal-fit-hub", "maktab-almotakhasis"
passed, failed = 0, []


def check(ok, msg):
    global passed
    if ok:
        passed += 1
    else:
        failed.append(msg)
        print("FAIL " + msg)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Server:
    def __init__(self, lang):
        self.port, self.dir = free_port(), tempfile.mkdtemp(prefix="wp6-http-")
        self.base = f"http://127.0.0.1:{self.port}"
        self.proc = subprocess.Popen([sys.executable, "server.py", "--db", os.path.join(self.dir, "w.db"), "--lang", lang, "--port", str(self.port)],
                                     cwd=CHECKOUT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for _ in range(100):
            try:
                urllib.request.urlopen(self.base + "/", timeout=1).read()
                return
            except OSError:
                time.sleep(0.1)
        raise SystemExit("server did not start: " + self.proc.stderr.read().decode()[-2000:])

    def request(self, method, path, data=None, accept=None):
        headers = {"Origin": self.base, "Content-Type": "application/x-www-form-urlencoded"} if data is not None else {}
        if accept:
            headers["Accept"] = accept
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, r.headers.get("Content-Type", ""), r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Content-Type", ""), e.read().decode()

    def json(self, path):
        status, ctype, body = self.request("GET", path, accept="application/json")
        check(status == 200 and ctype.startswith("application/json"), f"GET {path} returns JSON 200 ({status} {ctype})")
        return json.loads(body)

    def save(self, brief, expected, doc):
        data = urllib.parse.urlencode({"expected_revision": str(expected), "document": json.dumps(doc, ensure_ascii=False)}).encode()
        status, ctype, body = self.request("POST", f"/brands/{BRAND}/research/briefs/{brief}", data, accept="application/json")
        return status, ctype, (json.loads(body) if ctype.startswith("application/json") else body)

    def close(self):
        self.proc.terminate()
        self.proc.wait(5)


V = {"vocabulary_revision": 1}
AR_DOC = {**V, "question": "ما الأدلة على عرض «Pack 6» في دبي؟ <b>x</b> & $total", "intended_use": "pre_proposal",
          "market": "AE", "language": "ar-AE", "dialect": "gulf", "register": "mixed", "observed_from": "2026-11-01",
          "observed_to": "2026-12-01", "products": ["competitors", "brand"],
          "sources": [{"source_id": "catalog", "revision": 2}, {"source_id": "guide", "revision": 1}]}
EN_DOC = {**V, "question": "Which synthetic offer should we compare for the Dubai spring pack?", "intended_use": "proposal_support",
          "market": "AE", "language": "en-AE", "dialect": "none", "register": "formal", "observed_from": "2026-12-01",
          "observed_to": "2026-12-02", "products": ["competitors", "market"],
          "sources": [{"source_id": "catalog", "revision": 2}, {"source_id": "season", "revision": 1}]}
GAP_DOC = {**V, "question": "How do residents describe weekend training?", "intended_use": "discovery", "market": "AE", "language": "ar-AE",
           "dialect": "other", "dialect_custom": "Emirati <i>youth</i> slang", "register": "colloquial", "observed_from": "2026-11-01",
           "observed_to": "2026-12-01", "products": ["audience"], "sources": []}
# Refusals the candidate must report against one field (WP6-D04 {error, field}); each renders as a form state.
REFUSALS = {
    "brief-new-errors": (dict(AR_DOC, language="en-AE"), "invalid_dialect", "dialect"),
    "brief-new-custom": (dict(AR_DOC, intended_use="other"), "invalid_intended_use_custom", "intended_use_custom"),
    "brief-new-future": (dict(AR_DOC, observed_to="2026-12-31"), "future_observation", "observed_to"),
    "brief-new-superseded": (dict(AR_DOC, sources=[{"source_id": "catalog", "revision": 1}]), "superseded_source", "sources"),
    "brief-new-language": (dict(AR_DOC, language="arabic"), "invalid_language", "language"),
}


def form_values(doc, brief_id=None):
    """A document as the browser form would resubmit it (sources as id@revision)."""
    v = {k: x for k, x in doc.items() if k != "sources"}
    v["sources"] = [f"{s['source_id']}@{s['revision']}" for s in doc["sources"]]
    if brief_id:
        v["brief_id"] = brief_id
    return v


def nav(cat, lang, current):
    names = {BRAND: "Royal Fit Hub", OTHER: "Maktab Al-Motakhasis"}
    from string import Template
    from html import escape
    tpl = Template((rv.UI / "brand_nav_item.html").read_text(encoding="utf-8"))
    return "".join(tpl.substitute(brand_id=b, name=escape(n), current="page" if b == current else "false") for b, n in names.items())


def run(lang, out):
    srv = Server(lang)
    cat = rv.catalog_for(lang)
    pages = {}
    base = f"/brands/{BRAND}/research"
    try:
        catalog = srv.json(f"{base}/catalog")
        check(catalog["provenance_mode"] == "synthetic_fixture" and len(catalog["sources"]) >= 4, f"{lang}: catalog is synthetic with sources")
        vocab = catalog.get("vocabulary")
        if not vocab or "evaluated_at" not in catalog:
            raise SystemExit(f"{CHECKOUT}: the catalog has no WP6-D05 vocabulary or evaluated_at; run against the integration candidate")
        check({o["key"] for o in vocab["options"]["dialect"]} >= {"none", "gulf", "other"} and
              all(set(o["labels"]) == {"en", "ar"} for f in rv.VOCABULARY for o in vocab["options"][f]), f"{lang}: vocabulary options carry en/ar labels")
        # Writes through the JSON API (preserved by WP6-D04).
        s1 = srv.save("rb-ar", 0, AR_DOC)
        check(s1[0] == 200 and s1[1].startswith("application/json"), f"{lang}: create rb-ar r1 → JSON receipt")
        check(srv.save("rb-ar", 0, AR_DOC)[2] == s1[2], f"{lang}: identical retry returns the original receipt")
        rev2 = dict(AR_DOC, question=AR_DOC["question"] + " (مراجعة)", intended_use="other", intended_use_custom="مقارنة <i>داخلية</i> & $x",
                    sources=AR_DOC["sources"] + [{"source_id": "season", "revision": 1}])
        check(srv.save("rb-ar", 1, rev2)[0] == 200, f"{lang}: revise rb-ar to r2 with a custom intended use")
        conflict = srv.save("rb-ar", 1, dict(AR_DOC, question="سؤال متعارض"))
        check(conflict[0] == 409 and conflict[2] == {"error": "revision_conflict", "field": "expected_revision"}, f"{lang}: stale expected_revision → 409 {conflict[2]}")
        refusals = {}
        for name, (doc, code, field) in REFUSALS.items():
            got = srv.save("rb-new", 0, doc)
            check(got[0] == 400 and got[2] == {"error": code, "field": field}, f"{lang}: {name} → 400 {{error: {code}, field: {field}}} (got {got[0]} {got[2]})")
            refusals[name] = (doc, got[2])
        check(srv.save("rb-en", 0, EN_DOC)[0] == 200 and srv.save("rb-gap", 0, GAP_DOC)[0] == 200, f"{lang}: create rb-en and rb-gap (custom dialect, no evidence)")
        previews = {(b, r): srv.json(f"{base}/briefs/{b}/revisions/{r}/preview") for b, r in (("rb-ar", 1), ("rb-ar", 2), ("rb-en", 1), ("rb-gap", 1))}
        check(all(p["evaluated_at"] == catalog["evaluated_at"] for p in previews.values()), f"{lang}: previews report the catalog evaluation date")
        check(previews[("rb-gap", 1)]["plan"]["sources"] == [], f"{lang}: empty sources preview has no evidence")
        check(previews[("rb-ar", 2)]["plan"]["brief"]["intended_use_custom"] == rev2["intended_use_custom"], f"{lang}: custom text round-trips unchanged")
        listing = srv.json(f"{base}/briefs")
        check([r["brief_id"] for r in listing["items"]] == ["rb-gap", "rb-en", "rb-ar"] and listing["page"] == 1 and listing["next_page"] is None,
              f"{lang}: listing holds the latest revisions, newest first")
        check(all(r["saved_at"] and r["saved_at"].endswith("Z") for r in listing["items"]), f"{lang}: listing rows carry UTC saved_at")
        history = {b: srv.json(f"{base}/briefs/{b}") for b in ("rb-ar", "rb-en", "rb-gap")}
        check([r["revision"] for r in history["rb-ar"]["items"]] == [2, 1], f"{lang}: revision history, newest first")
        # Scoped not-found stays identical for unknown and cross-brand, in both representations.
        a = srv.request("GET", f"{base}/sources/nope/revisions/1")
        b = srv.request("GET", f"/brands/{OTHER}/research/briefs/rb-ar/revisions/1/preview")
        c = srv.request("GET", f"/brands/{OTHER}/research/briefs/rb-ar", accept="application/json")
        check(a[0] == b[0] == c[0] == 404 and a[2] == b[2] == c[2], f"{lang}: unknown and cross-brand reads give an identical 404")
        # How does the candidate answer a browser today?
        html_list = srv.request("GET", f"{base}/briefs", accept="text/html")
        served = "this branch's research_briefs slots" if 'data-view="briefs"' in html_list[2] else "its interim slot set"
        print(f"info {lang}: Accept: text/html on the brief list → {html_list[0]}, rendered with {served}")
        sources = {(s["source_id"], s["revision"]): s for s in catalog["sources"]}
        for key in sources:
            got = srv.json(sources[key]["citation_url"])
            check(got["digest"] == sources[key]["digest"], f"{lang}: citation {key} resolves to the catalog revision")
        u = rv.urls(BRAND)

        # ---- page states ----
        pages["briefs"] = rv.briefs_view(cat, BRAND, listing)
        pages["briefs-empty"] = rv.briefs_view(cat, OTHER, srv.json(f"/brands/{OTHER}/research/briefs"))
        current = [f"{s['source_id']}@{s['revision']}" for s in catalog["sources"] if rv.freshness(s, catalog["sources"]) != "superseded"]
        pages["brief-new"] = rv.form_view(cat, BRAND, catalog, values={"language": "ar-AE", "register": "mixed", "sources": current})
        for name, (doc, refusal) in refusals.items():
            errors, kind = rv.errors_from(refusal)
            check(kind is None and len(errors) == 1, f"{lang}: {name} maps to one form field")
            pages[name] = rv.form_view(cat, BRAND, catalog, values=form_values(doc, "rb-new"), errors=errors)
        cur = previews[("rb-ar", 2)]["plan"]["brief"]
        pages["brief-revise"] = rv.form_view(cat, BRAND, catalog, values=form_values(rev2), current_revision=2, brief_id="rb-ar")
        errors, kind = rv.errors_from(conflict[2])
        check(kind == "conflict" and not errors, f"{lang}: 409 maps to the conflict notice")
        pages["brief-revise-conflict"] = rv.form_view(cat, BRAND, catalog, values=form_values(dict(AR_DOC, question="سؤال متعارض")), current_revision=1,
                                                      brief_id="rb-ar", note=rv.notice(cat, kind, revision=2, current_url=u["revision"]("rb-ar", 2)))
        pages["brief-unavailable"] = rv.form_view(cat, BRAND, catalog, values=form_values(rev2), current_revision=2, brief_id="rb-ar", note=rv.notice(cat, "unavailable"))
        pages["brief"] = rv.brief_view(cat, BRAND, previews[("rb-ar", 2)], history["rb-ar"], catalog, note=rv.notice(cat, "saved", revision=2))
        pages["brief-r1"] = rv.brief_view(cat, BRAND, previews[("rb-ar", 1)], history["rb-ar"], catalog)
        pages["brief-en"] = rv.brief_view(cat, BRAND, previews[("rb-en", 1)], history["rb-en"], catalog)
        pages["brief-gap"] = rv.brief_view(cat, BRAND, previews[("rb-gap", 1)], history["rb-gap"], catalog)
        pages["source"] = rv.source_view(cat, BRAND, srv.json(sources[("catalog", 2)]["citation_url"]), catalog, back=("rb-ar", u["revision"]("rb-ar", 2)))
        pages["source-superseded"] = rv.source_view(cat, BRAND, srv.json(sources[("catalog", 1)]["citation_url"]), catalog)
        pages["source-fresh"] = rv.source_view(cat, BRAND, srv.json(sources[("guide", 1)]["citation_url"]), catalog)
        # Real paging: 26 latest briefs → page 2 has a previous link and no next.
        for i in range(23):
            srv.save(f"rb-p{i:02d}", 0, dict(EN_DOC, question=f"Synthetic paging brief {i}"))
        first, second = srv.json(f"{base}/briefs"), srv.json(f"{base}/briefs?page=2")
        check(len(first["items"]) == 25 and first["next_page"] == 2 and second["page"] == 2 and second["next_page"] is None and len(second["items"]) == 1,
              f"{lang}: 26 briefs page as 25 + 1")
        pages["briefs-paged"] = rv.briefs_view(cat, BRAND, second)
    finally:
        srv.close()
    d = out / lang
    d.mkdir(parents=True, exist_ok=True)
    for name, (title, body) in pages.items():
        (d / f"{name}.html").write_text(rv.page(lang, title, body, nav(cat, lang, BRAND)), encoding="utf-8")
    check(len(pages) == STATES, f"{lang}: {STATES} page states rendered ({len(pages)})")
    return pages


STATES = 19


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python3 ui/tools/check_wp6_http.py SERVER_CHECKOUT OUT_DIR")
    out = Path(sys.argv[2])
    for lang in ("ar", "en"):
        run(lang, out)
    print(f"{passed} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)
