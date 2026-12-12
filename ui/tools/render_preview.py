"""Render ui/templates with synthetic fixtures into static HTML for visual review.

This is a UI preview tool, not a server: it shows the exact substitution contract
the server is expected to follow (string.Template, every value HTML-escaped,
partials composed as pre-rendered fragments). It fails loudly if a template
references a variable the contract does not provide.

Usage:  python3 ui/tools/render_preview.py OUT_DIR
"""
from __future__ import annotations

import html
import json
import shutil
import sys
from pathlib import Path
from string import Template

UI = Path(__file__).resolve().parent.parent
TPL = UI / "templates"
LABELS = json.loads((TPL / "labels.ar.json").read_text(encoding="utf-8"))

# Synthetic fixtures — not live data.
BRANDS = [
    {"id": "royal-fit-hub", "name": "Royal Fit Hub"},
    {"id": "maktab-almotakhasis", "name": "مكتب المتخصص للضرائب والمحاسبة"},
]
PROPOSALS = {
    "royal-fit-hub": [
        {"id": 2, "title": "حملة العودة للتمرين — يناير", "brief": "رفع المبيعات لفئة المكملات بعروض حزم موجهة للمشتركين الجدد في الصالات.", "status": "draft"},
        {"id": 1, "title": "إطلاق خط الملابس الرياضية", "brief": "تعريف الجمهور بالخط الجديد عبر إنستغرام وتيك توك مع محتوى من مدربين.", "status": "draft"},
    ],
    "maktab-almotakhasis": [],
}


def render(name: str, **values: str) -> str:
    return Template((TPL / name).read_text(encoding="utf-8")).substitute(values)


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def count_label(n: int) -> str:
    c = LABELS["count"]
    if n == 0:
        return c["proposals_zero"]
    if n == 1:
        return c["proposals_one"]
    if n == 2:
        return c["proposals_two"]
    return (c["proposals_few"] if 3 <= n % 100 <= 10 else c["proposals_many"]).format(n=n)


def page(title: str, content: str, brand: dict | None = None) -> str:
    ctx = render("partials/brand_context.html", brand_name=esc(brand["name"])) if brand else ""
    return render(
        "base.html",
        page_title=esc(title),
        env_banner=render("partials/env_banner.html"),
        brand_context=ctx,
        content=content,
    )


def index_page() -> str:
    cards = "".join(
        render(
            "partials/brand_card.html",
            brand_id=esc(b["id"]),
            brand_name=esc(b["name"]),
            brand_initial=esc(b["name"][:1]),
            proposal_count_label=esc(count_label(len(PROPOSALS[b["id"]]))),
        )
        for b in BRANDS
    )
    body = render("partials/brand_grid.html", items=cards) if cards else render("partials/empty_brands.html")
    return page("البراندات", render("index.html", brand_cards=body))


def brand_page(brand: dict, errors: dict | None = None, values: dict | None = None) -> str:
    errors, values = errors or {}, values or {}
    rows = "".join(
        render(
            "partials/proposal_row.html",
            title=esc(p["title"]),
            brief_excerpt=esc(p["brief"][:160] + ("…" if len(p["brief"]) > 160 else "")),
            status=esc(p["status"]),
            status_label=esc(LABELS["proposal_status"][p["status"]]),
        )
        for p in PROPOSALS[brand["id"]]
    )
    content = render(
        "brand.html",
        brand_id=esc(brand["id"]),
        brand_name=esc(brand["name"]),
        proposal_count=esc(len(PROPOSALS[brand["id"]])),
        proposal_list=render("partials/proposal_list.html", items=rows) if rows else render("partials/empty_proposals.html"),
        form_error_summary=render("partials/form_error_summary.html") if errors else "",
        title_value=esc(values.get("title", "")),
        brief_value=esc(values.get("brief", "")),
        title_error=esc(errors.get("title", "")),
        brief_error=esc(errors.get("brief", "")),
        title_invalid="true" if "title" in errors else "false",
        brief_invalid="true" if "brief" in errors else "false",
    )
    return page(brand["name"], content, brand)


def error_page(code: int) -> str:
    e = LABELS["errors"]
    key = "not_found" if code == 404 else "bad_request"
    content = render(
        "error.html",
        status_code=esc(code),
        error_title=esc(e[f"{key}_title"]),
        error_message=esc(e[f"{key}_message"]),
    )
    return page(e[f"{key}_title"], content)


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(UI / "static", out / "static", dirs_exist_ok=True)
    pages = {
        "index.html": index_page(),
        "brand-royal-fit-hub.html": brand_page(BRANDS[0]),
        "brand-empty.html": brand_page(BRANDS[1]),
        "brand-400.html": brand_page(
            BRANDS[0],
            errors={"title": LABELS["errors"]["title_required"]},
            values={"brief": "موجز محفوظ بعد خطأ التحقق <script>"},
        ),
        "error-404.html": error_page(404),
    }
    for name, doc in pages.items():
        assert "${" not in doc, f"unresolved placeholder in {name}"
        # Preview files live at OUT/; point the stylesheet at the copied static dir.
        (out / name).write_text(doc.replace('href="/static/', 'href="static/'), encoding="utf-8")
    print(f"rendered {len(pages)} pages to {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "ui-preview"))
