"""Reference renderer and contract checks for the server templates (A1–A7).

Mirrors the canonical contract and server composition on draft PR #1 at
b839f47f8cb9744065e00b8f34bfaee69c61f956 (docs/FRONTEND_CONTRACTS.md, server.py):
string.Template.substitute (strict), scalars escaped once, fragments composed from
ui/ templates, field messages from ui/labels.json. It renders the live templates in
ui/ with synthetic fixtures, asserts the properties the UI relies on, and
writes static previews.

Usage:
  python3 ui/tools/render_preview.py OUT_DIR       render + check (exit 1 on failure)
  python3 ui/tools/render_preview.py --write-css   refresh the inline CSS in page.html
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path
from string import Template

UI = Path(__file__).resolve().parent.parent
TPL = UI  # live server templates: ui/{name}.html and ui/labels.json
LABELS = json.loads((TPL / "labels.json").read_text(encoding="utf-8"))
CSS_START = "/* inline-css:start"
CSS_END = "/* inline-css:end */"
CONTRACT_SHA = "8f1c5829511f04fca1ebe4c23d323614f10e206b"  # main after PR #5 (A1-A7 + C2 brand list)

# Bindings the server passes per template at CONTRACT_SHA. F = trusted fragment, S = escaped scalar,
# K = controlled slug / fixed token / server constant. A template may use a subset (extras are ignored
# by substitute()), never anything outside this set.
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from page_locale import SHELL

CONTRACT: dict[str, dict[str, str]] = {
    "page.html": {**dict.fromkeys(SHELL["ar"], "K"), "title": "S", "body": "F", "brand_nav": "F"},
    "card.html": {"brand_id": "K", "name": "S"},
    "brand_nav_item.html": {"brand_id": "K", "name": "S", "current": "K"},
    "brand.html": {
        "brand_id": "K", "name": "S", "proposals": "F", "form_errors": "F",
        "title_value": "S", "brief_value": "S", "title_error": "S", "brief_error": "S",
        "title_invalid": "K", "brief_invalid": "K",
    },
    # C2 brand list item (proposal_view.scalars(row) + extras, server.py brand_page on main).
    "proposal.html": {"id": "K", "brand_id": "K", "title": "S", "brief": "S", "status": "K", "version": "K",
                      "proposal_id": "K", "status_label": "S", "detail_url": "K"},
    "proposals_empty.html": {},
    "form_errors.html": {"title_error": "S", "brief_error": "S"},
    "error.html": {"status_code": "K", "heading": "K", "message": "K"},
}
# Bindings the UI must use for the page to work (subset of CONTRACT).
REQUIRED: dict[str, set[str]] = {
    "page.html": {"title", "body", "brand_nav"},
    "card.html": {"brand_id", "name"},
    "brand_nav_item.html": {"brand_id", "name", "current"},
    "brand.html": set(CONTRACT["brand.html"]),
    "proposal.html": {"title", "brief", "status", "status_label", "version", "detail_url"},
    "error.html": {"status_code", "message"},
}
LABEL_KEYS = {"title_required", "title_too_long", "brief_required", "brief_too_long"}
# WP3 proposal-detail templates; their bindings and labels are checked by render_wp3.py.
WP3_TEMPLATES = {"proposal_page.html", "version_item.html", "change_request_item.html", "task_item.html", "task_advance.html",
                 "notice.html", "actions_submit.html", "actions_review.html", "actions_resubmit.html"}
# WP5 Director templates (director_*.html and execution_item.html); bindings, labels and pages: render_wp5.py.
WP5_TEMPLATES = {p.name for p in Path(__file__).resolve().parents[1].glob("director_*.html")} | {"execution_item.html"}
WP6_TEMPLATES = {p.name for p in Path(__file__).resolve().parents[1].glob("research_*.html")}  # slot table: ui/docs/wp6-templates.md

# Server constants at CONTRACT_SHA (copy owned by server.py today; see integration.md §3).
PAGE_TITLE_BRANDS = "البراندات"
ERROR_HEADINGS = {400: "طلب غير صالح", 403: "طلب غير مسموح", 404: "الصفحة غير موجودة", 503: "المساحة غير متاحة"}
ERROR_MESSAGE = "يمكنك العودة إلى الصفحة الرئيسية."

# ---- Synthetic fixtures (invented; not live data) ----
BRANDS = {"royal-fit-hub": "Royal Fit Hub", "maktab-almotakhasis": "مكتب المتخصص"}
OTHER_TENANT_BRAND = ("sample-studio", "Synthetic Studio")  # must never appear for the pilot
PROPOSALS = {
    "royal-fit-hub": [
        {"id": 2, "title": "حملة العودة للتمرين — January", "brief": "الهدف: رفع مبيعات الحزم.\nالقنوات: Instagram و TikTok.\n<b>ليس وسمًا</b>",
         "status": "in_review", "version": 1},
        {"id": 1, "title": "إطلاق خط الملابس الرياضية", "brief": "محتوى مع مدربين.", "status": "draft", "version": 0},
    ],
    "maktab-almotakhasis": [],
}


def render(template: str, /, **fields: object) -> str:
    return Template((TPL / template).read_text(encoding="utf-8")).substitute(fields)


def page(title: str, body: str, status: int = 200, nav: str = "", lang: str = "ar") -> str:
    return render("page.html", **SHELL[lang], title=html.escape(title), body=body, brand_nav=nav)


def brands_page() -> str:
    cards = "".join(render("card.html", brand_id=html.escape(k), name=html.escape(n)) for k, n in BRANDS.items())
    return page(PAGE_TITLE_BRANDS, cards)


def brand_page(brand: str, title: str = "", brief: str = "", errors: dict[str, str] | None = None) -> str:
    """Same composition as Handler.brand_page at CONTRACT_SHA."""
    errors = errors or {}
    messages = {k + "_error": html.escape(LABELS[errors[k]]) if k in errors else "" for k in ("title", "brief")}
    nav = "".join(render("brand_nav_item.html", brand_id=html.escape(k), name=html.escape(n),
                         current="page" if k == brand else "false") for k, n in BRANDS.items())
    rows = "".join(render("proposal.html", **{k: html.escape(str(v)) for k, v in dict(p, brand_id=brand).items()}, proposal_id=p["id"],
                          status_label=html.escape(LABELS["status." + p["status"]]), detail_url=f"/brands/{brand}/proposals/{p['id']}")
                   for p in PROPOSALS[brand])
    body = render("brand.html", brand_id=html.escape(brand), name=html.escape(BRANDS[brand]),
                  proposals=rows or render("proposals_empty.html"),
                  title_value=html.escape(title), brief_value=html.escape(brief),
                  title_invalid=str("title" in errors).lower(), brief_invalid=str("brief" in errors).lower(),
                  form_errors=render("form_errors.html", **messages) if errors else "", **messages)
    return page(BRANDS[brand], body, 400 if errors else 200, nav)


def error_page(status: int) -> str:
    body = render("error.html", status_code=status, heading=ERROR_HEADINGS[status], message=ERROR_MESSAGE)
    return page(ERROR_HEADINGS[status], body, status)


def inline_css() -> str:
    tokens = (UI / "static" / "tokens.css").read_text(encoding="utf-8")
    app = (UI / "static" / "app.css").read_text(encoding="utf-8")
    app = re.sub(r'^@import url\("tokens.css"\);\n', "", app, flags=re.M)
    return tokens.strip() + "\n" + app.strip() + "\n"


def page_css_block(text: str) -> str:
    start = text.index("\n", text.index(CSS_START)) + 1
    return text[start:text.index(CSS_END)]


def write_css() -> None:
    p = TPL / "page.html"
    text = p.read_text(encoding="utf-8")
    start = text.index("\n", text.index(CSS_START)) + 1
    p.write_text(text[:start] + inline_css() + text[text.index(CSS_END):], encoding="utf-8")
    print("page.html inline CSS refreshed")


def main(out: Path) -> int:
    failures: list[str] = []

    def check(ok: bool, msg: str) -> None:
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            failures.append(msg)

    # 1. Templates use only contract bindings, and every binding they need.
    on_disk = {p.name for p in TPL.glob("*.html")}
    expected = set(CONTRACT) | WP3_TEMPLATES | WP5_TEMPLATES | WP6_TEMPLATES
    check(on_disk == expected, f"template files == A1-A7 + C2 contract + WP3 + WP5 + WP6 sets (extra={sorted(on_disk - expected)}, missing={sorted(expected - on_disk)})")
    for name in sorted(on_disk & set(CONTRACT)):
        ids = set(Template((TPL / name).read_text(encoding="utf-8")).get_identifiers())
        check(ids <= set(CONTRACT[name]), f"{name} uses only contract bindings {sorted(CONTRACT[name])} (found {sorted(ids)})")
        check(REQUIRED.get(name, set()) <= ids, f"{name} uses required bindings {sorted(REQUIRED.get(name, set()))}")
    check(LABEL_KEYS <= set(LABELS) and all(isinstance(v, str) for v in LABELS.values()), "labels.json is flat and has the four field codes (lifecycle keys: render_wp3.py)")

    # 2. Inline CSS in sync and free of '$'.
    css = inline_css()
    check("$" not in css, "static CSS contains no '$'")
    check(page_css_block((TPL / "page.html").read_text(encoding="utf-8")) == css, "page.html inline CSS in sync (run --write-css)")

    # 3. Scenarios, composed exactly as server.py at CONTRACT_SHA.
    long_title = "عنوان " * 25
    kept_brief = "موجز طويل يجب ألا يضيع <script>alert(1)</script> & \"quoted\" Royal Fit Hub"
    pages = {
        "brands.html": brands_page(),
        "brand-drafts.html": brand_page("royal-fit-hub"),
        "brand-empty.html": brand_page("maktab-almotakhasis"),
        "brand-400-title.html": brand_page("royal-fit-hub", long_title, kept_brief, {"title": "title_too_long"}),
        "brand-400-both.html": brand_page("maktab-almotakhasis", "   ", "", {"title": "title_required", "brief": "brief_required"}),
        "error-404-unknown.html": error_page(404),
        "error-404-inaccessible.html": error_page(404),
        "error-403.html": error_page(403),
        "error-400.html": error_page(400),
        "error-503.html": error_page(503),
    }
    body_only = {k: v.replace(css, "") for k, v in pages.items()}
    for name, doc in body_only.items():
        check(not re.search(r"\$\{?[A-Za-z_]", doc), f"{name}: no unresolved placeholders")
        check(doc.count("<h1") == 1, f"{name}: exactly one h1")
        check(not re.search(r"</ul>\s*<li|<header[^>]*>(?:(?!<ul).)*<li", doc, re.S), f"{name}: nav items sit inside a list")

    # A1/A2: preserved input and field errors.
    p400 = body_only["brand-400-title.html"]
    check(html.escape(kept_brief) in p400 and "<script>alert(1)" not in p400, "A1 brief preserved and escaped")
    check(f'value="{html.escape(long_title)}"' in p400, "A1 title preserved as submitted")
    check('aria-invalid="true" aria-describedby="title-error' in p400 and 'aria-invalid="false" aria-describedby="brief-error' in p400, "A2 only the failing field is marked invalid")
    check(LABELS["title_too_long"] in p400 and 'id="form-errors"' in p400, "A2 labels.json message and focusable error summary rendered")
    check(body_only["brand-400-both.html"].count('aria-invalid="true"') == 2, "A2 both fields marked when both fail")
    check('id="form-errors"' not in body_only["brand-drafts.html"], "no error summary on a clean render")
    for name in ("brand-drafts.html", "brand-400-title.html"):
        form = re.search(r"<form.*?</form>", pages[name], re.S).group(0)
        names = re.findall(r'\sname="([^"]+)"', form)
        check(sorted(names) == ["brief", "title"], f"{name}: form submits exactly title, brief (got {names})")

    # A3: generic errors — identical 404s, no brand data, no navigation, Arabic RTL.
    check(pages["error-404-unknown.html"] == pages["error-404-inaccessible.html"], "A3 unknown and inaccessible 404 are byte-identical")
    markers = list(BRANDS) + list(BRANDS.values()) + list(OTHER_TENANT_BRAND) + ["/brands/"]
    for name in ("error-404-unknown.html", "error-403.html", "error-400.html", "error-503.html"):
        leaked = [m for m in markers if m in body_only[name]]
        check(not leaked, f"A3 {name} contains no brand data" + (f" (found {leaked})" if leaked else ""))
        check('lang="ar" dir="rtl"' in pages[name], f"A3 {name} is Arabic RTL")
        check("<ul></ul>" in body_only[name], f"A3 {name} renders an empty (hidden) brand nav")

    # A4 / A5
    check("لا توجد مقترحات بعد" in body_only["brand-empty.html"], "A4 empty state from proposals_empty.html")
    nav = body_only["brand-drafts.html"]
    check('href="/brands/royal-fit-hub" aria-current="page"' in nav and 'href="/brands/maktab-almotakhasis" aria-current="false"' in nav, "A5 nav marks the current brand")
    check(OTHER_TENANT_BRAND[1] not in nav, "A5 nav lists only this tenant's brands")
    check("<ul></ul>" in body_only["brands.html"], "A5 brand list page renders no brand nav")
    check('<h1><bdi>Royal Fit Hub</bdi></h1>' in nav, "A5 brand name is the page heading")
    check(re.search(r'<h3><a href="[^"]+"><bdi>', nav) is not None and '<p class="proposal-brief"><bdi>' in nav and 'name="title" type="text" dir="auto"' in nav, "F-09 user text isolated (bdi in blocks, dir=auto in fields)")

    out.mkdir(parents=True, exist_ok=True)
    for name, doc in pages.items():
        (out / name).write_text(doc, encoding="utf-8")
    print(f"\nrendered {len(pages)} pages to {out} (contract {CONTRACT_SHA[:7]})")
    print(f"{len(failures)} FAILED" if failures else "ALL PASSED")
    return 1 if failures else 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--write-css"]:
        write_css()
        sys.exit(0)
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "ui-preview")))
