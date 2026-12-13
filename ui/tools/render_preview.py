"""Reference renderer and contract checks for the server templates (proposal A1–A7).

Renders ui/templates with synthetic fixtures exactly as the server is expected to:
string.Template.substitute (strict), every scalar HTML-escaped, fragments composed
from other ui/ templates, UI copy read from ui/templates/labels.ar.json. It then
asserts the contract properties the UI depends on and writes static previews.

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
TPL = UI / "templates"
LABELS = json.loads((TPL / "labels.ar.json").read_text(encoding="utf-8"))
CSS_START = "/* inline-css:start"
CSS_END = "/* inline-css:end */"

# Proposed binding contract (see ui/docs/integration.md §2). F = rendered fragment, S = escaped scalar,
# K = application-controlled slug or fixed token (not user text).
SPEC: dict[str, dict[str, str]] = {
    "page.html": {"title": "S", "brand_nav": "F", "body": "F"},
    "brands.html": {"cards": "F"},
    "card.html": {"brand_id": "K", "name": "S"},
    "brand_nav.html": {"items": "F"},
    "brand_nav_item.html": {"brand_id": "K", "name": "S", "current": "K"},
    "brand.html": {
        "brand_id": "K", "name": "S", "proposals": "F", "form_errors": "F",
        "title_value": "S", "brief_value": "S", "title_error": "S", "brief_error": "S",
        "title_invalid": "K", "brief_invalid": "K",
    },
    "proposal.html": {"title": "S", "brief": "S"},
    "proposals_empty.html": {},
    "form_errors.html": {},
    "error_400.html": {},
    "error_403.html": {},
    "error_404.html": {},
}

# ---- Synthetic fixtures (invented; not live data) ----
BRANDS = [
    {"id": "royal-fit-hub", "name": "Royal Fit Hub"},
    {"id": "maktab-almotakhasis", "name": "مكتب المتخصص"},
]
OTHER_TENANT_BRAND = {"id": "sample-studio", "name": "Synthetic Studio"}  # must never appear for the pilot
PROPOSALS = {
    "royal-fit-hub": [
        {"title": "حملة العودة للتمرين — January", "brief": "الهدف: رفع مبيعات الحزم.\nالقنوات: Instagram و TikTok.\n<b>ليس وسمًا</b>"},
        {"title": "إطلاق خط الملابس الرياضية", "brief": "محتوى مع مدربين."},
    ],
    "maktab-almotakhasis": [],
}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def render(template: str, /, **values: str) -> str:
    return Template((TPL / template).read_text(encoding="utf-8")).substitute(values)


def brand_nav(current_id: str | None) -> str:
    items = "".join(
        render("brand_nav_item.html", brand_id=b["id"], name=esc(b["name"]),
               current="page" if b["id"] == current_id else "false")
        for b in BRANDS
    )
    return render("brand_nav.html", items=items)


def page(title: str, body: str, nav: str = "") -> str:
    return render("page.html", title=esc(title), brand_nav=nav, body=body)


def brands_page() -> str:
    cards = "".join(render("card.html", brand_id=b["id"], name=esc(b["name"])) for b in BRANDS)
    return page(LABELS["page_titles"]["brands"], render("brands.html", cards=cards))


def brand_page(brand: dict, errors: dict[str, str] | None = None, values: dict[str, str] | None = None) -> str:
    """errors maps field -> error code (A2); values are the submitted (untrimmed) strings (A1)."""
    errors, values = errors or {}, values or {}
    rows = "".join(render("proposal.html", title=esc(p["title"]), brief=esc(p["brief"])) for p in PROPOSALS[brand["id"]])
    msg = {f: LABELS["field_errors"][code] for f, code in errors.items()}
    body = render(
        "brand.html",
        brand_id=brand["id"], name=esc(brand["name"]),
        proposals=rows or render("proposals_empty.html"),
        form_errors=render("form_errors.html") if errors else "",
        title_value=esc(values.get("title", "")), brief_value=esc(values.get("brief", "")),
        title_error=esc(msg.get("title", "")), brief_error=esc(msg.get("brief", "")),
        title_invalid="true" if "title" in errors else "false",
        brief_invalid="true" if "brief" in errors else "false",
    )
    title = brand["name"] if not errors else f'{LABELS["page_titles"]["form_error_prefix"]} · {brand["name"]}'
    return page(title, body, brand_nav(brand["id"]))


def error_page(code: int) -> str:
    """No bindings and no brand nav: the body cannot carry brand or request data."""
    return page(LABELS["page_titles"][f"error_{code}"], render(f"error_{code}.html"))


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

    # 1. Binding spec matches the templates exactly.
    on_disk = {p.name for p in TPL.glob("*.html")}
    check(on_disk == set(SPEC), f"template files match spec (extra={sorted(on_disk - set(SPEC))}, missing={sorted(set(SPEC) - on_disk)})")
    for name, fields in SPEC.items():
        if name in on_disk:
            ids = set(Template((TPL / name).read_text(encoding="utf-8")).get_identifiers())
            check(ids == set(fields), f"{name} bindings == {sorted(fields)}" + ("" if ids == set(fields) else f" (found {sorted(ids)})"))

    # 2. Inline CSS is in sync and contains nothing string.Template would substitute.
    css = inline_css()
    check("$" not in css, "static CSS contains no '$'")
    check(page_css_block((TPL / "page.html").read_text(encoding="utf-8")) == css, "page.html inline CSS in sync (run --write-css)")

    # 3. Scenarios.
    rfh, mkt = BRANDS
    long_title = "عنوان " * 25  # 150 chars, over the 120 limit
    kept_brief = "موجز طويل يجب ألا يضيع <script>alert(1)</script> & \"quoted\" Royal Fit Hub"
    pages = {
        "brands.html": brands_page(),
        "brand-drafts.html": brand_page(rfh),
        "brand-empty.html": brand_page(mkt),
        "brand-400-title.html": brand_page(rfh, {"title": "title_too_long"}, {"title": long_title, "brief": kept_brief}),
        "brand-400-both.html": brand_page(mkt, {"title": "title_required", "brief": "brief_required"}, {"title": "   ", "brief": ""}),
        "error-404-unknown.html": error_page(404),
        "error-404-inaccessible.html": error_page(404),
        "error-403.html": error_page(403),
        "error-400.html": error_page(400),
    }
    for name, doc in pages.items():
        check(not re.search(r"\$\{?[A-Za-z_]", doc.replace(css, "")), f"{name}: no unresolved placeholders")
        check(doc.count("<h1") == 1, f"{name}: exactly one h1")

    # A1/A2: preserved input and field errors
    p400 = pages["brand-400-title.html"]
    check(esc(kept_brief) in p400 and "<script>alert(1)" not in p400, "A1 brief preserved and escaped")
    check(f'value="{esc(long_title)}"' in p400, "A1 title preserved (untrimmed, as submitted)")
    check('aria-invalid="true" aria-describedby="title-error' in p400 and 'aria-invalid="false" aria-describedby="brief-error' in p400, "A2 only the failing field is marked invalid")
    check(LABELS["field_errors"]["title_too_long"] in p400 and 'id="form-errors"' in p400, "A2 field message and error summary rendered")
    check("<title>" + esc(LABELS["page_titles"]["form_error_prefix"]) in p400, "A1 page title announces the error")
    both = pages["brand-400-both.html"]
    check(both.replace(css, "").count('aria-invalid="true"') == 2, "A2 both fields marked when both fail")
    check('id="form-errors"' not in pages["brand-drafts.html"], "no error summary on a clean render")

    # F-03 / max_num_fields=2: the form submits exactly title and brief.
    for name in ("brand-drafts.html", "brand-400-title.html"):
        form = re.search(r"<form.*?</form>", pages[name], re.S).group(0)
        names = re.findall(r'\sname="([^"]+)"', form)
        check(sorted(names) == ["brief", "title"], f"{name}: form fields are exactly title, brief (got {names})")

    # A3: error pages — 404 identical for unknown/inaccessible; denial pages free of brand data.
    check(pages["error-404-unknown.html"] == pages["error-404-inaccessible.html"], "A3 unknown and inaccessible 404 are byte-identical")
    brand_markers = [b[k] for b in BRANDS + [OTHER_TENANT_BRAND] for k in ("id", "name")] + ["/brands/"]
    for name in ("error-404-unknown.html", "error-403.html", "error-400.html"):
        leaked = [m for m in brand_markers if m in pages[name]]
        check(not leaked, f"A3 {name} contains no brand data" + (f" (found {leaked})" if leaked else ""))
        check('lang="ar" dir="rtl"' in pages[name], f"A3 {name} is Arabic RTL")
        check('class="brand-nav"' not in pages[name], f"A3 {name} has no brand navigation")

    # A4: empty state comes from the template.
    check("لا توجد مسودات بعد" in pages["brand-empty.html"], "A4 empty state rendered from proposals_empty.html")

    # A5: brand navigation and brand name.
    nav = pages["brand-drafts.html"]
    check('href="/brands/royal-fit-hub" aria-current="page"' in nav and 'href="/brands/maktab-almotakhasis" aria-current="false"' in nav, "A5 brand nav marks the current brand")
    check(OTHER_TENANT_BRAND["name"] not in nav, "A5 brand nav lists only this tenant's brands")
    check('<li aria-current="page"><bdi>Royal Fit Hub</bdi></li>' in nav, "A5 breadcrumb shows the brand name")
    check('class="brand-nav"' not in pages["brands.html"], "A5 brand list page has no redundant brand nav")

    # F-09: mixed-direction text isolated
    check('<h3 dir="auto">' in nav and '<p class="proposal-brief" dir="auto">' in nav, "F-09 user text has dir=auto")

    out.mkdir(parents=True, exist_ok=True)
    for name, doc in pages.items():
        (out / name).write_text(doc, encoding="utf-8")
    print(f"\nrendered {len(pages)} pages to {out}")
    print(f"{len(failures)} FAILED" if failures else "ALL PASSED")
    return 1 if failures else 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--write-css"]:
        write_css()
        sys.exit(0)
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "ui-preview")))
