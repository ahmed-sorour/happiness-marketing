"""Binding-compatibility checks for the WP6 research templates (no server needed).

    python3 ui/tools/check_wp6_templates.py

1. The slot table in ui/docs/wp6-templates.md §6 equals the identifiers in ui/research_*.html, and its fragment and
   attribute columns equal research_view.FRAGMENTS and the *_attr slots.
2. research.* label keys: identical sets in labels.json (ar) and labels.en.json (en); Arabic values contain Arabic;
   every $l_* slot in a research template resolves in both catalogs; {placeholders} match across languages.
3. Escaping: hostile text in every scalar renders escaped exactly once; nothing hostile survives as markup.
4. Every view renders in both languages from API-shaped fixtures (string.Template.substitute raises on a missing slot).
"""
from __future__ import annotations

import copy
import glob
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import research_view as rv  # noqa: E402
import research_exec_view  # noqa: E402,F401  (registers the execution views' fragment slots)

UI = HERE.parent
passed, failed = 0, []


def check(ok, msg):
    global passed
    if ok:
        passed += 1
    else:
        failed.append(msg)
        print("FAIL " + msg)


def ids(path):
    return set(re.findall(r"\$\{?([a-z_][a-z0-9_]*)", Path(path).read_text(encoding="utf-8")))


# 1. slot table ⇄ templates
# Increment 1 slots live in wp6-templates.md §6; the Increment 2 execution views in wp6-execution-templates.md §3.
doc = "".join(p.read_text(encoding="utf-8") for p in (UI / "docs" / "wp6-templates.md", UI / "docs" / "wp6-execution-templates.md") if p.exists())
table = {}
for m in re.finditer(r"^\| `(research_[a-z_]+)` \| (.*?) \| (.*?) \| (.*?) \|$", doc, re.M):
    cols = [set(re.findall(r"`([a-z_0-9]+)`", c)) for c in m.groups()[1:]]
    table[m.group(1)] = cols
templates = {Path(f).stem: f for f in glob.glob(str(UI / "research_*.html"))}
check(set(table) == set(templates), f"slot table lists every research template (missing: {sorted(set(templates) - set(table))}; extra: {sorted(set(table) - set(templates))})")
for name, path in sorted(templates.items()):
    slots = {i for i in ids(path) if not i.startswith("l_")}
    scal, frag, attr = table.get(name, (set(), set(), set()))
    check(scal | frag | attr == slots, f"{name}: documented slots equal template slots (undocumented {sorted(slots - (scal | frag | attr))}, unused {sorted((scal | frag | attr) - slots)})")
    check(frag == rv.FRAGMENTS.get(name, set()), f"{name}: fragment slots match the renderer")
    check(attr == {s for s in slots if s.endswith("_attr")}, f"{name}: attribute slots are exactly the *_attr slots")

# 2. labels
cats = {lang: rv.catalog_for(lang) for lang in ("ar", "en")}
rk = {lang: {k for k in c if k.startswith("research.")} for lang, c in cats.items()}
check(rk["ar"] == rk["en"], f"research.* keys identical in ar and en (only ar: {sorted(rk['ar'] - rk['en'])[:5]}; only en: {sorted(rk['en'] - rk['ar'])[:5]})")
arabic = [k for k in rk["ar"] if re.search(r"[A-Za-z]{3}", re.sub(r"\{[a-z_]+\}|BCP-47|WP6-D03|none|r\{revision\}", "", cats["ar"][k])) and not re.search(r"[؀-ۿ]", cats["ar"][k])]
check(not arabic, f"Arabic research labels are Arabic ({arabic[:5]})")
ph = [k for k in rk["ar"] & rk["en"] if set(re.findall(r"\{(\w+)\}", cats["ar"][k])) != set(re.findall(r"\{(\w+)\}", cats["en"][k]))]
check(not ph, f"placeholders match across languages ({ph[:5]})")
for lang, c in cats.items():
    have = set(rv.label_slots(c))
    for name, path in templates.items():
        missing = {i for i in ids(path) if i.startswith("l_")} - have
        check(not missing, f"{lang} {name}: every $l_ label resolves ({sorted(missing)})")

# 3–4. render every view from API-shaped fixtures, plain and hostile
H = '<script>alert(1)</script>"\' & $x «مرحبا» RTL‮'


def source(sid, rev, cat_, value=None, pred=None):
    s = {"source_id": sid, "revision": rev, "family": sid, "category": cat_, "owner": "fixture-editor", "market": "AE", "language": "en",
         "observed_from": "2026-12-01", "observed_to": "2026-12-01", "published_on": "2026-12-02", "ingested_at": "2026-12-02T00:00:00Z",
         "locator": "spring/core/price", "excerpt": "Forty fixture units per pack.", "rights": "synthetic_fixture",
         "provenance_mode": "synthetic_fixture", "predecessor": pred, "valid_until_exclusive": "2026-12-08", "digest": "a" * 64,
         "policy_digest": "b" * 64, "citation_url": f"/brands/royal-fit-hub/research/sources/{sid}/revisions/{rev}",
         "freshness_policy": {"basis": "observation_end", "category": cat_, "jurisdiction": "AE", "provenance_mode": "synthetic_fixture",
                              "revision": 1, "validity_days": 7}}
    if value:
        s["value"] = value
    return s


def option(key, en, ar, primary=()):
    return {"key": key, "labels": {"en": en, "ar": ar}, "primary_languages": list(primary)}


# Shape of the WP6-D05 catalog vocabulary (docs/FRONTEND_CONTRACTS.md on the candidate); labels here are fixture text.
VOCABULARY = {"revision": 1, "custom_limits": {"dialect": 64, "intended_use": 240}, "options": {
    "dialect": [option("none", "No specific dialect", "دون لهجة محددة"), option("gulf", "Gulf Arabic", "اللهجة الخليجية", ["ar"]),
                option("other", "Other dialect", "لهجة أخرى")],
    "intended_use": [option("discovery", "Discovery", "بحث استكشافي"), option("other", "Other intended use", "غرض آخر")]}}
CATALOG = {"vocabulary": VOCABULARY, "evaluated_at": "2026-12-05", "provenance_mode": "synthetic_fixture", "products": ["audience", "brand", "competitors", "market"],
           "sources": [source("catalog", 1, "offer", {"coefficient": 3000, "exponent": -2, "unit": "fixture-currency/pack"}),
                       source("catalog", 2, "offer", {"coefficient": 4000, "exponent": -2, "unit": "fixture-currency/pack"}, 1),
                       source("guide", 1, "positioning")]}
BRIEF = {"brief_id": "rb-1", "revision": 2, "question": "ما الأدلة؟", "vocabulary_revision": 1, "intended_use": "other",
         "intended_use_custom": "مقارنة داخلية", "market": "AE", "language": "ar-AE", "dialect": "gulf", "register": "mixed", "observed_from": "2026-11-01", "observed_to": "2026-12-01", "products": ["brand", "competitors"]}
LEGACY = {k: v for k, v in BRIEF.items() if k not in ("vocabulary_revision", "intended_use_custom")}
LEGACY.update(intended_use="اكتشاف قبل المقترح", dialect="خليجية")
PREVIEW = {"digest": "c" * 64, "evaluated_at": "2026-12-05", "plan": {"brief": BRIEF, "brief_digest": "d" * 64, "manifest_digest": "e" * 64, "sources": CATALOG["sources"][1:],
           "graph": [{"node": "brand", "capability": "brand-intelligence", "parents": [], "actor_role": "market-performance-analyst"},
                     {"node": "competitors", "capability": "competitor-comparison", "parents": ["brand"], "actor_role": "market-performance-analyst"}],
           "registry_revision": "research-registry-v1", "adapter_revision": "local-research-v1",
           "limits": {"max_nodes": 2, "max_tokens": 10000, "ttl_seconds": 3600, "actual_spend_microusd": 0},
           "requires_human_authorization": True, "provenance_mode": "synthetic_fixture"}}


def hostile(obj):
    """Replace every user-text string with hostile text (keys, codes and URLs stay valid)."""
    o = copy.deepcopy(obj)
    for k in ("question", "intended_use_custom", "dialect_custom", "excerpt", "locator", "owner", "family", "unit"):
        for d in (o if isinstance(o, list) else [o]):
            if isinstance(d, dict) and k in d:
                d[k] = H
    return o


def history(*revs):
    return {"items": [{"revision": r, "digest": d * 64, "saved_at": t} for r, d, t in revs], "page": 1, "next_page": None}


def views(cat, data_catalog, preview):
    b = preview["plan"]["brief"]
    yield rv.briefs_view(cat, "royal-fit-hub", {"items": [dict(b, saved_at="2026-12-14T10:00:00.123Z"), dict(b, saved_at=None)], "page": 2, "next_page": 3})
    yield rv.briefs_view(cat, "royal-fit-hub", {"items": [], "page": 1, "next_page": None})
    yield rv.form_view(cat, "royal-fit-hub", data_catalog, values=dict(b, brief_id=H, dialect_custom=H, sources=["catalog@2"]),
                       errors={f: "invalid_text" for f in rv.FORM_FIELDS}, note=rv.notice(cat, "unavailable"))
    yield rv.form_view(cat, "royal-fit-hub", data_catalog, values=dict(b), current_revision=2, brief_id="rb-1",
                       note=rv.notice(cat, "conflict", revision=3, current_url="/x"))
    yield rv.brief_view(cat, "royal-fit-hub", preview, history((2, "d", "2026-12-14T10:00:00Z"), (1, "f", None)), data_catalog,
                        note=rv.notice(cat, "saved", revision=2))
    legacy = copy.deepcopy(preview)
    legacy["plan"]["brief"] = dict(LEGACY, **{k: b[k] for k in ("question",)})
    legacy["plan"]["sources"] = []
    yield rv.brief_view(cat, "royal-fit-hub", legacy, history((1, "f", None)), data_catalog, note=rv.notice(cat, "invalid"))
    for s in data_catalog["sources"]:
        yield rv.source_view(cat, "royal-fit-hub", s, data_catalog, back=("rb-1", "/back"))


for lang, cat in cats.items():
    n = 0
    for title, body in views(cat, CATALOG, PREVIEW):
        n += 1
        check("$" not in re.sub(r"\$[0-9]|\$x", "", body), f"{lang} view {n}: no unresolved $slot")
    check(n == 9, f"{lang}: all 9 view states render")
    errs = [rv.errors_from(r) for r in ({"error": "invalid_dialect", "field": "dialect"}, {"error": "revision_conflict", "field": "expected_revision"},
                                        {"error": "invalid_document", "field": "document"}, {"error": "invalid_vocabulary_revision", "field": "vocabulary_revision"},
                                        {"error": "denied", "field": None})]
    check(errs == [({"dialect": "invalid_dialect"}, None), ({}, "conflict"), ({}, "invalid"), ({}, "outdated"), ({}, "refused")],
          f"{{error, field}} refusals map to a field or a notice ({errs})")
    _, gb = rv.brief_view(cat, "royal-fit-hub", PREVIEW, history((2, "d", None)), CATALOG)
    label = VOCABULARY["options"]["intended_use"][1]["labels"][lang]
    check(label in gb and "مقارنة داخلية" in gb and VOCABULARY["options"]["dialect"][1]["labels"][lang] in gb,
          f"{lang}: structured choices show the catalog label for this language, plus custom text")
    _, fb = rv.form_view(cat, "royal-fit-hub", CATALOG, values=dict(BRIEF), errors={"intended_use": "invalid_intended_use"})
    check('value="1"' in fb and 'name="vocabulary_revision"' in fb and 'href="#intended_use-discovery"' in fb and 'id="dialect"' in fb
          and '<option value="gulf" selected>' in fb, f"{lang}: form carries vocabulary_revision, keyed choices and a summary link to the first choice")
    hc = {**CATALOG, "sources": [hostile(s) for s in CATALOG["sources"]]}
    hp = copy.deepcopy(PREVIEW)
    hp["plan"]["brief"] = hostile(hp["plan"]["brief"])
    hp["plan"]["sources"] = [hostile(s) for s in hp["plan"]["sources"]]
    bodies = [body for _, body in views(cat, hc, hp)]
    joined = "".join(bodies)
    check("<script>" not in joined and "&lt;script&gt;alert(1)&lt;/script&gt;" in joined, f"{lang}: hostile text escaped, never markup")
    check("&amp;lt;" not in joined, f"{lang}: no double escaping")
    check(all(b.count("data-focus") <= 2 for b in bodies), f"{lang}: focus targets bounded per view")
    # D05 migration: a legacy revision prefills the revise form the way the server migrates it on append.
    _, lb = rv.form_view(cat, "royal-fit-hub", CATALOG, values=dict(LEGACY, dialect="GULF", intended_use="اكتشاف قبل المقترح"), current_revision=1, brief_id="rb-1")
    check('<option value="gulf" selected>' in lb and 'id="intended_use-other" value="other" checked' in lb and 'value="اكتشاف قبل المقترح"' in lb,
          f"{lang}: legacy free text prefills as its migrated key, or as other with the text kept")
    # D05 extensibility: a key added by a later vocabulary revision renders with no template change; limits come
    # from the catalog; primary_languages restrictions are stated on the option.
    ext = copy.deepcopy(CATALOG)
    ext["vocabulary"]["custom_limits"] = {"dialect": 32, "intended_use": 120}
    ext["vocabulary"]["options"]["dialect"].insert(2, option("maghrebi", "Maghrebi Arabic", "اللهجة المغاربية", ["ar"]))
    _, xb = rv.form_view(cat, "royal-fit-hub", ext, values=dict(BRIEF, dialect="maghrebi"), errors={"dialect_custom": "invalid_dialect_custom"})
    check('<option value="maghrebi" selected>' in xb and 'maxlength="32"' in xb and 'maxlength="120"' in xb and "1–32" in xb
          and cat["research.language_primary.ar"] in xb, f"{lang}: new vocabulary keys, limits and language restrictions bind without template changes")
    fixed = [rv.fixed_point(v) for v in ({"coefficient": 4000, "exponent": -2}, {"coefficient": 5, "exponent": -3}, {"coefficient": -125, "exponent": -1}, {"coefficient": 7, "exponent": 2})]
    check(fixed == ["40.00", "0.005", "-12.5", "700"], f"fixed-point rendering without floats ({fixed})")
    st = [rv.freshness(CATALOG["sources"][0], CATALOG["sources"]), rv.freshness(CATALOG["sources"][1], CATALOG["sources"]),
          rv.freshness(CATALOG["sources"][1], CATALOG["sources"], "2026-12-01"), rv.freshness(CATALOG["sources"][1], CATALOG["sources"], "2026-12-06"),
          rv.freshness(CATALOG["sources"][1], CATALOG["sources"], "2026-12-08")]
    check(st == ["superseded", "unevaluated", "fresh", "expiring", "stale"], f"freshness states incl. exclusive expiry ({st})")

# PR18-03: live templates use #17's schema tokens (underscore provenance, server categories), never prototype ones.
live = "".join(Path(f).read_text(encoding="utf-8") for f in templates.values()) + (HERE / "research_view.py").read_text(encoding="utf-8")
check("synthetic-fixture" not in live and "competitor_price" not in live, "PR18-03: no prototype fixture tokens in live templates or renderer")
check(all(f"research.category.{c}" in cats["en"] for c in ("positioning", "offer", "audience", "market")), "PR18-03: labels cover the server's source categories")
# PR18-01: no label or value is interpolated into markup by string formatting; scalars are escaped once in render().
check("format(" not in "".join(Path(f).read_text(encoding="utf-8") for f in templates.values()), "PR18-01: templates hold no formatting calls")
print(f"{passed} passed, {len(failed)} failed")
sys.exit(1 if failed else 0)
