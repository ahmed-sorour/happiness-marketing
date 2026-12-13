"""Run the WP5 Director templates on the served application (a checkout that contains director_web.py, Draft #12).

Copies REPO (without .git and local databases) to a temporary directory, overlays this branch's ui/ when --ui is given,
then runs, in that copy:
  1. the backend's whole unittest suite;
  2. #12's served-state matrix (test_director_web.ApplicationTest.test_served_browser_states), which writes the served
     pages (preview, invalid ceiling, active grant, 503, running, retrying, partial estimate, audit pages, budget denial,
     cancelled, partial failure, expired, revoked, stale) to OUT/ar;
and checks every served page: one h1, no leftover $slot, synthetic banner, no #12 fallback body, focus only on notices.

--label-fields stands in for the one binding the overlay asks of #12 (ui/docs/wp5-templates.md §4, item 1): every
director_* and execution_item render receives the $l_* label fields of ui/labels.json. Without it, the overlay's label
slots are unbound and the server cannot render the pages. Nothing here edits the backend.

Usage: python3 ui/tools/check_wp5_server.py REPO OUT [--ui UI_DIR] [--label-fields]   -> exit 1 on failure
Then:  node ui/tools/check_wp5_pages.cjs OUT shots axe.min.js   and   node ui/tools/check_pages.cjs OUT/ar shots axe.min.js
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SHIM = r'''
import atexit, json, os, sys, unittest
from html import escape
import server
_render = server.render
_labels = {"l_" + k[9:].replace(".", "_").replace("-", "_"): escape(v)
           for k, v in json.loads((server.UI / "labels.json").read_text(encoding="utf-8")).items() if k.startswith("director.")}
_seen = {}
_inject = os.environ.get("WP5_LABEL_FIELDS") == "1"
def render(template_name, **fields):
    if template_name.startswith("director_") or template_name == "execution_item":
        _seen.setdefault(template_name, set(k for k in fields if not k.startswith("l_"))).update(k for k in fields if not k.startswith("l_"))
        if _inject:
            fields = {**_labels, **fields}
    return _render(template_name, **fields)
server.render = render
if os.environ.get("WP5_SLOTS"):
    atexit.register(lambda: open(os.environ["WP5_SLOTS"], "w").write(json.dumps({k: sorted(v) for k, v in _seen.items()})))
sys.exit(not unittest.main(module=None, argv=["shim"] + sys.argv[1:], exit=False).result.wasSuccessful())
'''


def headings_ok(doc: str) -> bool:
    """Exactly one h1 (page.html's view title), and no two headings on the page share a text."""
    text = lambda h: " ".join(re.sub(r"<[^>]+>", " ", h).split())  # noqa: E731
    h1 = re.findall(r"<h1[^>]*>(.*?)</h1>", doc, re.S)
    every = [text(h) for h in re.findall(r"<(h[1-6])[^>]*>(.*?)</\1>", doc, re.S) for h in [h[1]]]
    return len(h1) == 1 and len(every) == len(set(every))


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) < 2:
        print(__doc__)
        return 2
    repo, out = Path(args[0]).resolve(), Path(args[1]).resolve()
    ui = Path(sys.argv[sys.argv.index("--ui") + 1]).resolve() if "--ui" in sys.argv else None
    shim = "--label-fields" in sys.argv
    failures: list[str] = []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            failures.append(msg)

    with tempfile.TemporaryDirectory(prefix="wp5-server-") as tmp:
        work = Path(tmp) / "repo"
        shutil.copytree(repo, work, ignore=shutil.ignore_patterns(".git", ".local", "node_modules", "*.sqlite3", "*.db", "__pycache__", "node_modules"))
        if ui:
            shutil.rmtree(work / "ui")
            shutil.copytree(ui, work / "ui", ignore=shutil.ignore_patterns("__pycache__", "node_modules"))
        check((work / "director_web.py").exists(), "checkout contains the WP5 application (director_web.py)")
        if failures:
            return 1
        (work / "wp5_label_shim.py").write_text(SHIM, encoding="utf-8")
        # The shim records the fields the server passes to each template (slot parity); it adds labels only with --label-fields.
        runner = [sys.executable, "-B", "wp5_label_shim.py"]
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", WP5_SLOTS=str(work / "slots.json"), WP5_LABEL_FIELDS="1" if shim else "0")
        suite = subprocess.run(runner + ["discover"], cwd=work, env=env,
                               capture_output=True, text=True, timeout=600)
        tail = (suite.stdout + suite.stderr).strip().splitlines()[-3:]
        check(suite.returncode == 0, f"backend suite with the overlay: {' / '.join(tail)}")
        if (work / "slots.json").exists():
            # The slots #12 passes, recorded over its whole suite, against the table the fixtures and templates use.
            sys.path.insert(0, str(Path(__file__).parent))
            from render_wp5 import SERVED
            seen = json.loads((work / "slots.json").read_text(encoding="utf-8"))
            for name, fields in sorted(seen.items()):
                want = SERVED.get(name + ".html")
                check(want is not None and set(fields) == want,
                      f"{name}: render_wp5.SERVED matches the slots #12 passes" + ("" if want is None or set(fields) == want else
                      f" (missing {sorted(set(fields) - want)}, extra {sorted(want - set(fields))})"))
            check(set(n + ".html" for n in seen) == set(SERVED), f"every template in SERVED is rendered by #12's suite ({sorted(set(SERVED) - set(n + '.html' for n in seen))})")
        pages = out / "ar"
        shutil.rmtree(pages, ignore_errors=True)
        env["WP5_BROWSER_PAGES"] = str(pages)
        matrix = subprocess.run(runner + ["test_director_web.ApplicationTest.test_served_browser_states"], cwd=work, env=env,
                                capture_output=True, text=True, timeout=600)
        err = (matrix.stdout + matrix.stderr).strip().splitlines()
        check(matrix.returncode == 0, "served-state matrix: " + (err[-1] if err else "") +
              ("" if matrix.returncode == 0 else " | " + " | ".join(l for l in err if "Error" in l or "error" in l)[:400]))
        served = sorted(pages.glob("*.html")) if pages.exists() else []
        check(len(served) >= 15, f"served pages written: {len(served)}")
        for p in served:
            doc = p.read_text(encoding="utf-8")
            body = re.sub(r"<style>.*?</style>|<script>.*?</script>", "", doc, flags=re.S)
            name = p.name
            check(headings_ok(body), f"{name}: one h1 (the view title), no repeated heading")
            check(not re.search(r"\$[a-z_]+", body), f"{name}: no unbound $slot")
            check('class="data-banner synthetic-banner"' in body, f"{name}: synthetic-mode banner from the overlay")
            check("مدير التسويق</h1>" not in body, f"{name}: overlay template used, not #12's fallback body")
            check(body.count("data-focus") == (1 if 'data-view="notice"' in body else 0), f"{name}: focus target only on notice pages")
    print(f"\n{len(failures)} FAILED" if failures else "\nALL PASSED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
