"""Server bindings for the reviewed WP6 discovery templates and browser commands."""
import re
import sqlite3
from html import escape
from urllib.parse import unquote

import research
from director import Refusal, require
from ui.tools import research_view as view

N = r"[1-9][0-9]{0,17}"
ROUTE = re.compile(rf"/brands/([a-z-]+)/research/(briefs(?:/({research.SLUG})(?:/(revise|latest|revisions/({N})(?:/preview)?))?)?|sources/({research.SLUG})/revisions/({N})|catalog)")


def submit(handler, db, brand, brief, catalog, brands):
    import research_pages as pages
    cat = handler.server.catalog
    tenant = handler.server.tenant
    values = {}
    expected = 0
    create = brief is None
    target = brief
    try:
        allowed = (*view.FORM_FIELDS,"expected_revision","vocabulary_revision","document")
        values = handler.read_form(allowed,repeated=("products","sources"))
        if "document" in values:
            require(not create and values.keys() <= {"document","expected_revision"},400,"invalid_fields")
            return pages.save_document(handler,db,brand,brief,values)
        raw_revision = values.get("expected_revision","")
        require(re.fullmatch("[0-9]{1,18}",raw_revision),400,"invalid_revision")
        expected = int(raw_revision)
        if create:
            target = values.get("brief_id","")
            require(re.fullmatch(research.SLUG,target),400,"invalid_id")
            require(expected==0,400,"invalid_revision")
        else:
            require("brief_id" not in values,400,"invalid_fields")
        raw_vocab = values.get("vocabulary_revision","")
        require(re.fullmatch("[1-9][0-9]{0,8}",raw_vocab),400,"invalid_vocabulary_revision")
        doc = {f:values.get(f,"") for f in research.BRIEF_FIELDS}
        doc["vocabulary_revision"] = int(raw_vocab)
        doc["products"] = values.get("products",[])
        doc["sources"] = []
        for item in values.get("sources",[]):
            match = re.fullmatch(rf"({research.SLUG})@({N})",item)
            require(match,400,"invalid_source_reference")
            doc["sources"].append(dict(source_id=match[1],revision=int(match[2])))
        for field in view.VOCABULARY:
            if doc[field]=="other":
                doc[field+"_custom"] = values.get(field+"_custom","")
        receipt = research.save(db,tenant,brand,target,expected,doc)
        db.commit()
        handler.send_response(303)
        handler.send_header("Location",view.urls(brand)["revision"](target,receipt["revision"]))
        handler.send_header("Content-Length","0")
        handler.end_headers()
        return
    except (Refusal,ValueError,sqlite3.DatabaseError) as exc:
        db.rollback()
        code,status = (exc.reason,exc.status) if isinstance(exc,Refusal) else (
            ("storage_unavailable",503) if isinstance(exc,sqlite3.DatabaseError) else ("invalid_document",400))
        if status == 404:
            return handler.error_page(404)
        field = pages.FIELDS.get(code)
        if create and code=="revision_conflict":
            field,code="brief_id","brief_exists"
        errors,kind = view.errors_from(dict(error=code,field=field))
        if status==503:
            kind="unavailable"
        url=view.urls(brand)["brief"](target or "unknown")
        current = None
        if kind=="conflict" and target:
            current=db.execute("SELECT max(revision) FROM research_brief_revision WHERE tenant=? AND brand=? AND brief_id=?",
                               (tenant,brand,target)).fetchone()[0]
        note=view.notice(cat,kind,current_url=url,revision=current or expected) if kind else None
        title,body=view.form_view(cat,brand,catalog,values,errors,expected,brief,note)
        return handler.page(title,body,status,handler.brand_nav(brand,brands))


def handle(handler,db,route,brands):
    import research_pages as pages
    brand,resource,brief,suffix,number,source,source_rev=route.groups()
    if brand not in brands:
        return handler.error_page(404)
    tenant=handler.server.tenant
    cat=handler.server.catalog
    path,sep,query=handler.path.partition("?")
    args=(db,tenant,brand)
    if resource=="catalog":
        return pages.catalog_page(handler,db,brand,brands)
    try:
        catalog=research.catalog(*args)
        if handler.command=="POST":
            require(not sep and not suffix and not source,404,"unknown")
            db.commit()
            return submit(handler,db,brand,brief,catalog,brands)
        require(handler.command=="GET",404,"unknown")
        page=1
        back=None
        if sep:
            if source:
                match=re.fullmatch(rf"from=({research.SLUG})@({N})",unquote(query))
                require(match,400,"invalid_reference")
                origin=research.preview_snapshot(*args,match[1],int(match[2]))
                require(any(s["source_id"]==source and s["revision"]==int(source_rev)
                            for s in origin["plan"]["sources"]),404,"unknown")
                back=(match[1],view.urls(brand)["revision"](match[1],match[2]))
            else:
                paged_detail = suffix=="latest" or (not suffix and brief!="new")
                require(paged_detail and re.fullmatch(r"page=[1-9][0-9]{0,6}",query),400,"invalid_page")
                page=int(query[5:])
        if source:
            data=research.source(db,(tenant,brand),source,int(source_rev))
            title,body=view.source_view(cat,brand,data,catalog,back)
        elif brief=="new" and not suffix:
            title,body=view.form_view(cat,brand,catalog)
        elif brief:
            history=research.listing(*args,brief,page)
            latest=db.execute("SELECT max(revision) FROM research_brief_revision WHERE tenant=? AND brand=? AND brief_id=?",
                              (tenant,brand,brief)).fetchone()[0]
            preview=research.preview_snapshot(*args,brief,int(number) if number else latest)
            if suffix=="revise":
                values=dict(preview["plan"]["brief"],sources=preview["plan"]["sources"])
                title,body=view.form_view(cat,brand,catalog,values,current_revision=latest,brief_id=brief)
            else:
                for s in preview["plan"]["sources"]:
                    s["citation_url"]+=f"?from={brief}@{preview['plan']['brief']['revision']}"
                revision=preview["plan"]["brief"]["revision"]
                root=f"/brands/{brand}/research/briefs/{brief}"
                plan_label,history_label=(("Review execution plan","Research grant history") if handler.server.lang=="en"
                                           else ("مراجعة خطة التنفيذ","سجل تفويضات البحث"))
                links=(f'<p><a href="{escape(root)}/revisions/{revision}/execution-plan">{plan_label}</a> · '
                       f'<a href="{escape(root)}/grants">{history_label}</a></p>')
                title,body=view.brief_view(cat,brand,preview,history,catalog,execution=links)
        else:
            title,body=view.briefs_view(cat,brand,research.listing(*args,None,page))
        return handler.page(title,body,nav=handler.brand_nav(brand,brands))
    except Refusal as exc:
        return pages.fail(handler,exc.status,exc.reason)
