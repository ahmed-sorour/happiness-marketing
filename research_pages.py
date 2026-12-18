"""Named representations for local research routes. Dynamic template scalars are escaped once."""
import json
import re
import sqlite3
from html import escape

import research
from director import Refusal

ROUTE = re.compile(r"/brands/([a-z-]+)/research/(catalog|briefs|briefs/("+research.SLUG+
                   r")(?:/revisions/([1-9][0-9]{0,17})/preview)?|sources/("+research.SLUG+
                   r")/revisions/([1-9][0-9]{0,17}))")
FORM = ('<p role="alert">$error_text</p><form action="$action_url" method="post">'
        '<label>$revision_label<input name="expected_revision" value="$expected_revision"></label>'
        '<label>$document_label<textarea name="document" aria-describedby="field">$document_value</textarea></label>'
        '<span id="field">$field</span><button>$save_label</button></form>')
DEFAULTS={"research_catalog":'<pre class="raw">$content</pre>',"research_form":FORM}
FIELDS={"invalid_id":"brief_id","invalid_question":"question","invalid_intended_use":"intended_use","invalid_dialect_custom":"dialect_custom",
        "invalid_intended_use_custom":"intended_use_custom","invalid_vocabulary_revision":"vocabulary_revision",
        "invalid_market":"market","invalid_language":"language","invalid_register":"register","invalid_dialect":"dialect",
        "future_observation":"observed_to","invalid_interval":"observed_from","invalid_products":"products",
        "invalid_sources":"sources","invalid_source_reference":"sources","superseded_source":"sources",
        "invalid_revision":"expected_revision","revision_conflict":"expected_revision","invalid_fields":"document",
        "invalid_text":"document","duplicate_field":"document","invalid_document":"document"}
MESSAGES={400:("Review the indicated field.","راجع الحقل المحدد."),403:("Request denied.","الطلب غير مسموح."),
          409:("Reload the latest revision before saving.","راجع أحدث إصدار قبل الحفظ."),
          503:("Workspace unavailable.","المساحة غير متاحة.")}


def html(handler):
    accept=handler.headers.get("Accept","")
    return "text/html" in accept and not handler.wants_json()


def fail(handler,status,code,fields=None):
    if status==404:
        return handler.error_page(404)
    field=FIELDS.get(code)
    if not html(handler):
        return handler.json_response(dict(error=code,field=field),status)
    en=handler.server.lang=="en"
    message=MESSAGES[status][0 if en else 1]
    if fields is None:
        return handler.page(message,"<p role='alert'>"+message+"</p>",status)
    from server import render
    title="Research brief" if en else "موجز البحث"
    body=render("research_form",action_url=escape(handler.path.partition("?")[0]),error_text=message,
                field=escape(field or ""),document_value=escape(fields.get("document","")),
                expected_revision=escape(fields.get("expected_revision","")),revision_label="Revision" if en else "الإصدار",
                document_label="Brief document" if en else "وثيقة البحث",save_label="Save" if en else "حفظ")
    return handler.page(title,body,status)


def handle(handler,db,route,brands):
    brand,resource,brief,revision,source_id,source_revision=route.groups()
    if brand not in brands:
        return handler.error_page(404)
    tenant=handler.server.tenant
    fields=None
    path,sep,raw=handler.path.partition("?")
    listing=resource=="briefs" or (brief and not revision and handler.command=="GET")
    try:
        if sep and not (listing and handler.command=="GET" and re.fullmatch(r"page=[1-9][0-9]{0,6}",raw)):
            raise Refusal(400,"invalid_page")
        if handler.command=="GET" and listing:
            result=research.listing(db,tenant,brand,brief,int(raw[5:]) if sep else 1)
        elif handler.command=="GET" and resource=="catalog":
            result=research.catalog(db,tenant,brand)
        elif handler.command=="GET" and source_id:
            result=research.citation(db,tenant,brand,source_id,int(source_revision))
        elif handler.command=="GET" and revision:
            result=research.preview(db,tenant,brand,brief,int(revision))
        elif handler.command=="POST" and brief and not revision:
            fields=handler.read_form(("expected_revision","document"))
            if not re.fullmatch(r"[0-9]{1,18}",fields.get("expected_revision","")):
                raise Refusal(400,"invalid_revision")
            result=research.save(db,tenant,brand,brief,int(fields["expected_revision"]),research.parse_document(fields.get("document","")))
        else:
            return handler.error_page(404)
        db.commit()
    except sqlite3.DatabaseError:
        db.rollback()
        return fail(handler,503,"storage_unavailable",fields)
    except Refusal as exc:
        db.rollback()
        return fail(handler,exc.status,exc.reason,fields)
    except (ValueError,RecursionError):
        db.rollback()
        return fail(handler,400,"invalid_document",fields)
    return handler.json_response(result)


def catalog_page(handler,db,brand,brands):
    if handler.command != "GET" or "?" in handler.path:
        return fail(handler,400,"invalid_request")
    from server import render
    result=research.catalog(db,handler.server.tenant,brand)
    title="Research catalog" if handler.server.lang=="en" else "دليل البحث"
    return handler.page(title,render("research_catalog",content=escape(json.dumps(result,ensure_ascii=False,indent=2))),
                        nav=handler.brand_nav(brand,brands))


def save_document(handler,db,brand,brief,fields):
    """Compatibility for previously served document forms and their retries."""
    try:
        if not re.fullmatch(r"[0-9]{1,18}",fields.get("expected_revision","")):
            raise Refusal(400,"invalid_revision")
        receipt=research.save(db,handler.server.tenant,brand,brief,int(fields["expected_revision"]),
                              research.parse_document(fields["document"]))
        db.commit()
    except (Refusal,ValueError,RecursionError,sqlite3.DatabaseError) as exc:
        db.rollback()
        if isinstance(exc,Refusal):
            return fail(handler,exc.status,exc.reason,fields)
        if isinstance(exc,sqlite3.DatabaseError):
            return fail(handler,503,"storage_unavailable",fields)
        return fail(handler,400,"invalid_document",fields)
    handler.send_response(303)
    handler.send_header("Location",f"/brands/{brand}/research/briefs/{brief}/revisions/{receipt['revision']}")
    handler.send_header("Content-Length","0")
    handler.end_headers()
