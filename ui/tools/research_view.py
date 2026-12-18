"""Reference slot builder for the WP6 research templates (owner: Claude, ui/).

This is the executable form of the named-slot proposal in ui/docs/wp6-templates.md. It turns the JSON that the
merged Increment 1 API returns (research.catalog / preview / citation, docs/WP6_DISCOVERY_HTTP.md) into the slots
that each ui/research_*.html template binds, and renders them with string.Template exactly as server.render does:

* every scalar slot is HTML-escaped once here; only the slots listed in FRAGMENTS are trusted rendered fragments;
* labels come from the workspace catalog: key "research.<a>.<b>" binds as "$l_<a>_<b>" (the same rule server.render
  applies to "director." keys).

It is used by ui/tools/check_wp6_templates.py and check_wp6_http.py. It reads no database and opens no socket;
server.py stays the only HTTP owner. Codex may port it into the server or call it; the slot names are the contract.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from html import escape
from pathlib import Path
from string import Template

UI = Path(__file__).resolve().parents[1]
ROOT = UI.parent

# Trusted rendered fragments per template. Every other identifier is an escaped scalar or a label.
FRAGMENTS = {
    "research_briefs": {"notice", "briefs", "pager"},
    "research_briefs_table": {"rows"},
    "research_brief_row": {"saved_at"},
    "research_revision_item": {"saved_at"},
    "research_brief_form": {"notice", "form_errors", "brief_id_field", "product_choices", "market_options",
                            "language_options", "register_choices", "source_choices", "intended_use_choices",
                            "dialect_options"},
    "research_form_errors": {"items"},
    "research_brief": {"notice", "revisions", "history_pager", "evidence", "preview", "execution", "intended_use_display",
                       "dialect_display"},
    "research_evidence_table": {"rows"},
    "research_source_row": {"value"},
    "research_preview": {"nodes"},
    "research_source": {"back_link", "superseded", "value_row", "predecessor_row"},
    "research_notice": {"action"},
}
# Attribute fragments: server constants, never user text (same convention as WP5's *_invalid_attr).
ATTRS = {"selected_attr": ("", " selected"), "checked_attr": ("", " checked"), "prev_attr": ("", " hidden"),
         "next_attr": ("", " hidden"), "custom_attr": (" hidden", ""), "cited_attr": ("", ' data-cited="true" data-focus'), "invalid_attr": ("", ' aria-invalid="true"')}
FORM_FIELDS = ("brief_id", "question", "intended_use", "intended_use_custom", "products", "market", "language", "dialect",
               "dialect_custom", "register", "observed_from", "observed_to", "sources")
VOCABULARY = ("intended_use", "dialect")  # WP6-D05 keyed choices; "other" requires <field>_custom
# A field-level refusal ({"error": code, "field": f}) maps to the form field f; these fields have no control and
# map to a page notice instead.
NOTICE_FIELDS = {"expected_revision": "conflict", "document": "invalid", "vocabulary_revision": "outdated"}
MARKETS = ("AE", "SA", "EG", "KW", "QA", "BH", "OM", "JO")
LANGUAGES = ("ar", "ar-AE", "ar-SA", "ar-EG", "ar-KW", "ar-001", "en", "en-AE", "en-GB")
REGISTERS = ("formal", "colloquial", "mixed")


def catalog_for(lang):
    """The label catalog the server holds for a workspace language (server.WorkspaceServer.catalog)."""
    name = "labels.en.json" if lang == "en" else "labels.json"
    return json.loads((UI / name).read_text(encoding="utf-8"))


def lang_of(cat):
    return "en" if cat.get("research.synthetic.chip") == "Synthetic" else "ar"


def label_slots(cat):
    return {"l_" + k[9:].replace(".", "_").replace("-", "_"): escape(v) for k, v in cat.items() if k.startswith("research.")}


def text(cat, key, **values):
    """A localized string with {placeholders} filled; returned unescaped (the caller escapes once)."""
    return cat.get("research." + key, key).format(**values)


def render(cat, name, /, **slots):
    """Render ui/<name>.html. Scalars are escaped here; FRAGMENTS and *_attr slots are passed through."""
    trusted = FRAGMENTS.get(name, set())
    fields = label_slots(cat)
    for k, v in slots.items():
        if k.endswith("_attr"):
            attr = "invalid_attr" if k.endswith("_invalid_attr") else k
            if v not in ATTRS.get(attr, ()):
                raise ValueError(f"Invalid template attribute {k}")
            fields[k] = v
        else:
            fields[k] = v if k in trusted else escape(str(v))
    return Template((UI / f"{name}.html").read_text(encoding="utf-8")).substitute(fields)


def page(lang, title, body, nav=""):
    """Full page exactly as server.Handler.page composes it."""
    sys.path.insert(0, str(ROOT))
    from page_locale import SHELL
    return Template((UI / "page.html").read_text(encoding="utf-8")).substitute(
        **SHELL[lang], title=escape(title), body=body, brand_nav=nav)


# ---------- URLs (proposed HTML routes; JSON routes from #17 unchanged) ----------
def urls(brand):
    base = f"/brands/{brand}/research"
    return {"list": f"{base}/briefs", "new": f"{base}/briefs/new",
            "brief": lambda b: f"{base}/briefs/{b}" + ("/latest" if b=="new" else ""), "revision": lambda b, r: f"{base}/briefs/{b}/revisions/{r}",
            "revise": lambda b: f"{base}/briefs/{b}/revise", "post": lambda b: f"{base}/briefs/{b}",
            "source": lambda s, r: f"{base}/sources/{s}/revisions/{r}"}


# ---------- value helpers ----------
def fixed_point(value):
    """coefficient × 10^exponent as a decimal string, by string arithmetic (no floats)."""
    c, e = value["coefficient"], value["exponent"]
    digits, sign = str(abs(c)), "-" if c < 0 else ""
    if e >= 0:
        return sign + digits + "0" * e
    digits = digits.rjust(-e + 1, "0")
    return sign + digits[:e] + "." + digits[e:]


def known(cat, group, key):
    return cat.get(f"research.{group}.{key}", "")


def freshness(source, catalog_sources, evaluated_at=None):
    """superseded when the catalog holds a higher revision; otherwise needs an evaluation date (R9)."""
    if any(o["source_id"] == source["source_id"] and o["revision"] > source["revision"] for o in catalog_sources):
        return "superseded"
    if not evaluated_at:
        return "unevaluated"
    until = source["valid_until_exclusive"]
    if evaluated_at >= until:
        return "stale"
    return "expiring" if (date.fromisoformat(until) - date.fromisoformat(evaluated_at)).days <= 3 else "fresh"


def policy_text(cat, policy):
    return text(cat, "policy", days=policy["validity_days"], basis=known(cat, "basis", policy["basis"]) or policy["basis"],
                jurisdiction=policy["jurisdiction"], revision=policy["revision"])


def saved_time(cat, saved_at):
    """UTC save time from the listing (null for legacy rows)."""
    if not saved_at:
        return escape(text(cat, "unknown"))
    return render(cat, "research_time", datetime=saved_at, display=saved_at[:16].replace("T", " ") + " UTC")


def options(catalog, field):
    return (catalog.get("vocabulary") or {}).get("options", {}).get(field, [])


def limits(catalog):
    """Custom-text bounds per field, from the catalog vocabulary (D05 custom_limits)."""
    return (catalog.get("vocabulary") or {}).get("custom_limits", {})


def option_text(cat, o):
    """An option label; options restricted to primary languages say so (D05 primary_languages)."""
    label = o["labels"][lang_of(cat)]
    if not o.get("primary_languages"):
        return label
    names = " / ".join(known(cat, "language_primary", x) or x for x in o["primary_languages"])
    return text(cat, "vocab.requires", label=label, languages=names)


def option_label(cat, catalog, field, key):
    return next((o["labels"][lang_of(cat)] for o in options(catalog, field) if o["key"] == key), key)


def vocab_display(cat, catalog, brief, field):
    """Structured revisions show the localized label (plus custom text for other); legacy ones show their text."""
    if "vocabulary_revision" not in brief:
        return render(cat, "research_legacy_text", legacy_text=brief[field])
    custom = brief.get(field + "_custom", "")
    return render(cat, "research_vocab_value", label=option_label(cat, catalog, field, brief[field]), custom_text=custom,
                  custom_attr=ATTRS["custom_attr"][bool(custom)])


def errors_from(refusal):
    """JSON {error, field} → ({field: code}, notice kind or None)."""
    field, code = refusal.get("field"), refusal.get("error")
    if field in NOTICE_FIELDS:
        return {}, NOTICE_FIELDS[field]
    return ({field: code}, None) if field else ({}, "refused")


def notice(cat, kind, **values):
    """kind: conflict | refused | unavailable | saved | invalid | outdated."""
    tone = {"conflict": "warning", "refused": "danger", "unavailable": "danger", "saved": "success", "invalid": "danger",
            "outdated": "warning"}[kind]
    action = ""
    if kind == "conflict":
        action = render(cat, "research_notice_action", action_url=values["current_url"], action_label=text(cat, "notice.conflict_action"))
    return render(cat, "research_notice", tone=tone, notice_code=kind, heading=text(cat, f"notice.{kind}_title", **values),
                  message=text(cat, f"notice.{kind}_body", **values), action=action)


# ---------- views ----------
def pager(cat, base, page_no, next_page, label):
    if page_no <= 1 and not next_page:
        return ""
    return render(cat, "research_pager", pager_label=label, prev_url=f"{base}?page={max(page_no - 1, 1)}", next_url=f"{base}?page={next_page or page_no}",
                  prev_attr=ATTRS["prev_attr"][page_no <= 1], next_attr=ATTRS["next_attr"][not next_page],
                  page_label=text(cat, "pager.page", page=page_no))


def briefs_view(cat, brand, listing, note=None):
    """listing: GET .../research/briefs?page=N JSON {items, page, next_page} (WP6-D04)."""
    rows = listing["items"]
    u = urls(brand)
    if rows:
        body_rows = "".join(render(cat, "research_brief_row", brief_url=u["brief"](r["brief_id"]), brief_id=r["brief_id"],
                                   revision=r["revision"], question=r["question"], market=r["market"],
                                   market_label=known(cat, "market", r["market"]), language=r["language"],
                                   language_label=known(cat, "language", r["language"]),
                                   register_label=known(cat, "register", r["register"]) or r["register"],
                                   observed_to=r["observed_to"], saved_at=saved_time(cat, r.get("saved_at")))
                            for r in rows)
        briefs = render(cat, "research_briefs_table", rows=body_rows)
    else:
        briefs = render(cat, "research_briefs_empty", new_url=u["new"])
    body = render(cat, "research_briefs", new_url=u["new"], briefs=briefs, notice=note or "",
                  pager=pager(cat, u["list"], listing["page"], listing["next_page"], text(cat, "pager.label")))
    return text(cat, "title.briefs"), body


def form_view(cat, brand, catalog, values=None, errors=None, current_revision=0, brief_id=None, note=None):
    """values: submitted or current field values; errors: {field: code}. brief_id given → revision mode."""
    u, v, errors = urls(brand), dict(values or {}), dict(errors or {})
    revise = brief_id is not None
    if "vocabulary_revision" not in v:
        # A legacy revision (free text) prefills as the server will migrate it on the next append (D05): a
        # case-insensitive match becomes that key; anything else becomes "other" with the text kept as custom text.
        for f in VOCABULARY:
            keys = {o["key"] for o in options(catalog, f)} - {"other"}
            raw = v.get(f)
            if isinstance(raw, str) and raw and raw not in keys:
                if raw.casefold() in keys:
                    v[f] = raw.casefold()
                else:
                    v[f], v[f + "_custom"] = "other", raw
    slots = {}
    for f in FORM_FIELDS:
        code = errors.get(f)
        msg = (cat.get(f"research.error.{f}.{code}") or cat.get(f"research.error.{code}") or text(cat, "error.required")) if code else ""
        msg = msg.replace("{max}", str(limits(catalog).get(f.removesuffix("_custom"), "")))
        slots[f + "_error"], slots[f + "_invalid_attr"] = msg, ATTRS["invalid_attr"][bool(code)]
    chosen_products = set(v.get("products", []))
    product_choices = "".join(render(cat, "research_choice", input_type="checkbox", name="products", choice_id=f"product-{p}", value=p,
                                     checked_attr=ATTRS["checked_attr"][p in chosen_products], label=known(cat, "product", p))
                              for p in ("brand", "competitors", "audience", "market"))
    intended_use_choices = "".join(render(cat, "research_choice", input_type="radio", name="intended_use", choice_id=f"intended_use-{o['key']}",
                                          value=o["key"], checked_attr=ATTRS["checked_attr"][v.get("intended_use") == o["key"]],
                                          label=option_text(cat, o)) for o in options(catalog, "intended_use"))
    dialect_options = render(cat, "research_option", value="", selected_attr=ATTRS["selected_attr"][not v.get("dialect")], label=text(cat, "dialect.choose"))
    dialect_options += "".join(render(cat, "research_option", value=o["key"], selected_attr=ATTRS["selected_attr"][v.get("dialect") == o["key"]],
                                      label=option_text(cat, o)) for o in options(catalog, "dialect"))
    register_choices = "".join(render(cat, "research_choice", input_type="radio", name="register", choice_id=f"register-{r}", value=r,
                                      checked_attr=ATTRS["checked_attr"][v.get("register") == r], label=known(cat, "register", r))
                               for r in REGISTERS)
    markets = MARKETS + ((v["market"],) if v.get("market") and v["market"] not in MARKETS else ())  # keep a saved market outside the list
    market_options = render(cat, "research_option", value="", selected_attr=ATTRS["selected_attr"][not v.get("market")], label=text(cat, "market.choose"))
    market_options += "".join(render(cat, "research_option", value=m, selected_attr=ATTRS["selected_attr"][v.get("market") == m],
                                     label=f"{known(cat, 'market', m) or m} ({m})") for m in markets)
    langs = LANGUAGES if v.get("language", "ar-AE") in LANGUAGES else LANGUAGES + (v["language"],)
    language_options = "".join(render(cat, "research_option", value=t, selected_attr=ATTRS["selected_attr"][v.get("language", "ar-AE") == t],
                                      label=f"{known(cat, 'language', t) or t} ({t})") for t in langs)
    srcs = catalog["sources"]
    ev = catalog.get("evaluated_at")
    current = [s for s in srcs if freshness(s, srcs) != "superseded"]
    pinned = {f"{s['source_id']}@{s['revision']}" for s in v.get("sources", [])} if v.get("sources") and isinstance(v["sources"][0], dict) else set(v.get("sources", []))
    source_choices = "".join(render(cat, "research_source_choice", choice_id=f"source-{s['source_id']}-{s['revision']}", value=f"{s['source_id']}@{s['revision']}",
                                    checked_attr=ATTRS["checked_attr"][f"{s['source_id']}@{s['revision']}" in pinned], source_id=s["source_id"],
                                    revision=s["revision"], category_label=known(cat, "category", s["category"]) or s["category"],
                                    freshness_state=freshness(s, srcs, ev), freshness_label=known(cat, "freshness", freshness(s, srcs, ev)),
                                    valid_until=s["valid_until_exclusive"]) for s in current)
    if revise:
        id_field = render(cat, "research_brief_id_fixed", brief_id=brief_id, next_revision=current_revision + 1)
    else:
        id_field = render(cat, "research_brief_id_new", brief_id_value=v.get("brief_id", ""), brief_id_error=slots["brief_id_error"],
                          brief_id_invalid_attr=slots["brief_id_invalid_attr"])
    order = [f for f in FORM_FIELDS if f in errors and not (revise and f == "brief_id")]
    first = {"products": "product-brand", "register": "register-formal",
             "intended_use": "intended_use-" + (options(catalog, "intended_use") or [{"key": ""}])[0]["key"]}
    items = "".join(render(cat, "research_error_item", field_id=first.get(f, f),
                           message=text(cat, "form.error_item", field=cat.get(f"research.field.{f}", f), message=slots[f + "_error"])) for f in order)
    form_errors = render(cat, "research_form_errors", items=items) if order else ""
    heading = text(cat, "form.heading_revise", brief_id=brief_id) if revise else text(cat, "form.heading_new")
    body = render(cat, "research_brief_form", form_mode="revise" if revise else "create", list_url=u["list"], form_heading=heading,
                  notice=note or "", form_errors=form_errors, form_action=u["post"](brief_id) if revise else u["list"],
                  expected_revision=current_revision, brief_id_field=id_field,
                  vocabulary_revision=(catalog.get("vocabulary") or {}).get("revision", ""),
                  question_value=v.get("question", ""), intended_use_custom_value=v.get("intended_use_custom", ""),
                  dialect_custom_value=v.get("dialect_custom", ""),
                  **{f"{f}_custom_max": limits(catalog).get(f, "") for f in VOCABULARY},
                  **{f"{f}_custom_hint": text(cat, f"field.{f}_custom_hint", max=limits(catalog).get(f, "")) for f in VOCABULARY},
                  intended_use_choices=intended_use_choices, dialect_options=dialect_options,
                  observed_from_value=v.get("observed_from", ""), observed_to_value=v.get("observed_to", ""),
                  product_choices=product_choices, market_options=market_options, language_options=language_options,
                  register_choices=register_choices, source_choices=source_choices,
                  submit_label=text(cat, "form.submit_revise", revision=current_revision + 1) if revise else text(cat, "form.submit_create"),
                  cancel_url=u["brief"](brief_id) if revise else u["list"],
                  **{k: s for k, s in slots.items() if k not in ("brief_id_error", "brief_id_invalid_attr")})
    return (text(cat, "title.revise", brief_id=brief_id) if revise else text(cat, "title.new")), body


def source_rows(cat, brand, sources, catalog_sources, evaluated_at=None):
    u = urls(brand)
    out = []
    for s in sources:
        st = freshness(s, catalog_sources, evaluated_at)
        value = render(cat, "research_value", amount=fixed_point(s["value"]), unit=s["value"]["unit"]) if s.get("value") else ""
        out.append(render(cat, "research_source_row", citation_url=s["citation_url"], source_id=s["source_id"], revision=s["revision"],
                          family=s["family"], category_label=known(cat, "category", s["category"]) or s["category"], value=value,
                          market=s["market"], market_label=known(cat, "market", s["market"]), language=s["language"],
                          language_label=known(cat, "language", s["language"]), observed_from=s["observed_from"],
                          observed_to=s["observed_to"], valid_until=s["valid_until_exclusive"],
                          policy_label=policy_text(cat, s["freshness_policy"]), freshness_state=st, freshness_label=known(cat, "freshness", st)))
    return "".join(out)


def brief_view(cat, brand, preview, history, catalog, note=None, execution=None):
    """preview: GET .../revisions/{n}/preview JSON (with evaluated_at); history: GET .../briefs/{id}?page=N JSON."""
    u, plan = urls(brand), preview["plan"]
    b = plan["brief"]
    evaluated_at = preview.get("evaluated_at")
    revisions = "".join(render(cat, "research_revision_item", revision=r["revision"], digest_short=r["digest"][:12],
                               revision_url=u["revision"](b["brief_id"], r["revision"]), saved_at=saved_time(cat, r.get("saved_at")),
                               current="page" if r["revision"] == b["revision"] else "false") for r in history["items"])
    history_pager = pager(cat, u["brief"](b["brief_id"]), history["page"], history["next_page"], text(cat, "pager.history_label"))
    evidence = (render(cat, "research_evidence_table", rows=source_rows(cat, brand, plan["sources"], catalog["sources"], evaluated_at))
                if plan["sources"] else render(cat, "research_evidence_gap"))
    nodes = "".join(render(cat, "research_node", position=i + 1, node_label=known(cat, "product", g["node"]), capability=g["capability"],
                           actor_label=known(cat, "actor", g["actor_role"]) or g["actor_role"],
                           parents_label=text(cat, "node.parents", parents=", ".join(g["parents"])) if g["parents"] else text(cat, "node.parents_none"))
                    for i, g in enumerate(plan["graph"]))
    lim = plan["limits"]
    spend = lim["actual_spend_microusd"]
    preview_html = render(cat, "research_preview", plan_digest=preview["digest"], registry_revision=plan["registry_revision"],
                          adapter_revision=plan["adapter_revision"], max_nodes=lim["max_nodes"], max_tokens=f"{lim['max_tokens']:,}",
                          ttl_minutes=lim["ttl_seconds"] // 60, actual_spend=f"${spend // 1_000_000}.{spend % 1_000_000 // 10_000:02d}",
                          provenance_mode=plan["provenance_mode"],
                          authorization_label=text(cat, "authorization.required") if plan["requires_human_authorization"] else "—", nodes=nodes)
    sep = "، " if cat.get("research.synthetic.chip") == "اصطناعي" else ", "
    body = render(cat, "research_brief", revision=b["revision"], list_url=u["list"], brief_id=b["brief_id"], notice=note or "",
                  question=b["question"], revise_url=u["revise"](b["brief_id"]), preview_url="#preview",
                  intended_use_display=vocab_display(cat, catalog, b, "intended_use"), dialect_display=vocab_display(cat, catalog, b, "dialect"),
                  products_label=sep.join(known(cat, "product", p) for p in b["products"]), market=b["market"],
                  market_label=known(cat, "market", b["market"]), language=b["language"], language_label=known(cat, "language", b["language"]),
                  register_label=known(cat, "register", b["register"]) or b["register"],
                  observed_from=b["observed_from"], observed_to=b["observed_to"], brief_digest=plan["brief_digest"],
                  manifest_digest=plan["manifest_digest"], provenance_mode=plan["provenance_mode"], revisions=revisions, history_pager=history_pager,
                  evidence=evidence, preview=preview_html, execution=render(cat, "research_execution") if execution is None else execution)
    return text(cat, "title.brief", brief_id=b["brief_id"]), body


def source_view(cat, brand, source, catalog, back=None):
    """source: GET .../sources/{id}/revisions/{n} JSON; catalog carries evaluated_at; back: (brief_id, url) from a brief."""
    s, srcs, evaluated_at = source, catalog["sources"], catalog.get("evaluated_at")
    st = freshness(s, srcs, evaluated_at)
    newer = max((o for o in srcs if o["source_id"] == s["source_id"] and o["revision"] > s["revision"]), key=lambda o: o["revision"], default=None)
    pred = next((o for o in srcs if o["source_id"] == s["source_id"] and o["revision"] == s.get("predecessor")), None)
    body = render(cat, "research_source", freshness_state=st, list_url=urls(brand)["list"], source_id=s["source_id"], revision=s["revision"],
                  back_link=render(cat, "research_back_link", back_url=back[1], brief_id=back[0]) if back else "",
                  superseded=render(cat, "research_superseded", newer_url=newer["citation_url"], source_id=s["source_id"], newer_revision=newer["revision"]) if newer else "",
                  freshness_label=known(cat, "freshness", st), family=s["family"], category_label=known(cat, "category", s["category"]) or s["category"],
                  owner=s["owner"], market=s["market"], market_label=known(cat, "market", s["market"]), language=s["language"],
                  language_label=known(cat, "language", s["language"]), observed_from=s["observed_from"], observed_to=s["observed_to"],
                  published_on=s["published_on"], ingested_at=s["ingested_at"],
                  value_row=render(cat, "research_value_row", amount=fixed_point(s["value"]), unit=s["value"]["unit"], coefficient=s["value"]["coefficient"],
                                   exponent=s["value"]["exponent"]) if s.get("value") else "",
                  rights=s["rights"], provenance_mode=s["provenance_mode"], digest=s["digest"],
                  predecessor_row=render(cat, "research_predecessor_row", predecessor_url=pred["citation_url"], source_id=s["source_id"], predecessor=pred["revision"]) if pred else "",
                  citation_url=s["citation_url"], policy_label=policy_text(cat, s["freshness_policy"]), valid_until=s["valid_until_exclusive"],
                  policy_digest=s["policy_digest"], evaluated_at=evaluated_at or text(cat, "evaluated.none"),
                  freshness_note=known(cat, "freshness.note", st), locator=s["locator"], excerpt=s["excerpt"],
                  cited_attr=ATTRS["cited_attr"][bool(back)])
    return text(cat, "title.source", source_id=s["source_id"], revision=s["revision"]), body


SLUG = re.compile(r"[a-z][a-z0-9-]{0,47}")
