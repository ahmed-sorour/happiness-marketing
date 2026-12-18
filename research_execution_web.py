"""Scoped local research command and receipt JSON endpoints."""
import research_execution_view
import re
from urllib.parse import parse_qsl

from director import Refusal, require
from research import SLUG
from research_execution import ResearchDirector

NUMBER = r"[1-9][0-9]{0,17}"
ROUTE = re.compile(rf"/brands/(?P<brand>[a-z-]+)/research/(?:briefs/(?P<brief>{SLUG})/"
                   rf"(?:revisions/(?P<revision>{NUMBER})/(?P<version_action>execution-plan|grants)|grants)"
                   rf"|(?P<kind>grants|runs)/(?P<id>{NUMBER})(?:/(?P<action>runs|cancel|revoke))?)")


def number(raw):
    require(isinstance(raw,str) and re.fullmatch("[0-9]{1,18}",raw),400,"invalid_number")
    return int(raw)


def handle(handler, match, brands):
    brand, brief, revision, version_action, kind, identifier, action = match.groups()
    fields=None
    html="text/html" in handler.headers.get("Accept","") and not handler.wants_json()
    try:
        require(brand in brands,404,"unknown")
        engine = ResearchDirector(handler.server.db_path,handler.server.tenant,brand)
        raw=handler.path.partition("?")[2]
        require(not re.search(r"%(?![0-9A-Fa-f]{2})",raw),400,"invalid_query")
        pairs = parse_qsl(raw,strict_parsing=True,max_num_fields=2,keep_blank_values=True,errors="strict")
        query = dict(pairs)
        require(len(query)==len(pairs),400,"invalid_query")
        if handler.command=="POST":
            require(not query,400,"invalid_query")
        if handler.command == "GET":
            allowed = {"budget"} if version_action=="execution-plan" else {"before","limit"} if brief and not revision else {"cursor","limit"} if kind=="runs" and not action else set()
            require(query.keys() <= allowed,400,"invalid_query")
            if version_action == "execution-plan" and query.keys() <= {"budget"}:
                result = engine.preview(brief,int(revision),number(query.get("budget","10000")))
            elif brief and not revision and query.keys() <= {"before","limit"}:
                result = engine.history(brief,number(query.get("before","0")),number(query.get("limit","50")))
            elif kind == "grants" and not action and not query:
                result = engine.grant_receipt(int(identifier))
            elif kind == "runs" and not action and query.keys() <= {"cursor","limit"}:
                result = engine.inspect(int(identifier),number(query.get("cursor","0")),number(query.get("limit","100")))
            else:
                raise Refusal(404,"unknown")
        elif handler.command == "POST" and not query:
            if version_action == "grants":
                fields = handler.read_form(("digest","budget","key","confirm"))
                require(str(fields.get("budget","")).isascii() and str(fields.get("budget","")).isdigit() and len(fields["budget"])<=5,400,"invalid_budget")
                require(fields.get("confirm")=="authorize",400,"confirmation_required")
                receipt = engine.authorize(brief,int(revision),fields.get("digest"),fields.get("key"),number(fields.get("budget")))
                result = engine.grant_receipt(receipt)
            else:
                require((kind,action) in (("grants","runs"),("grants","revoke"),("runs","cancel")),404,"unknown")
                fields = handler.read_form(("key",))
                key = fields.get("key")
                if action == "runs":
                    result = dict(run_id=engine.start(int(identifier),key))
                elif action == "revoke":
                    result = engine.grant_receipt(engine.revoke(int(identifier),key))
                else:
                    result = engine.cancel(int(identifier),key)
        else:
            raise Refusal(404,"unknown")
        if html:
            if handler.command=="POST":
                target="runs" if action in ("runs","cancel") else "grants"
                rid=result.get("run_id") or result.get("grant_id") or identifier
                handler.send_response(303)
                handler.send_header("Location",f"/brands/{brand}/research/{target}/{rid}")
                handler.end_headers()
                return
            return research_execution_view.page(handler,match,brands,result)
        return handler.json_response(result)
    except Refusal as exc:
        code="unknown" if exc.status==404 else exc.reason
        payload=dict(error=code,field={"confirmation_required":"confirm","invalid_budget":"budget"}.get(code))
        if html and exc.status!=404:
            return research_execution_view.page(handler,match,brands,payload,fields,exc.status)
        if html:
            return handler.error_page(404)
        return handler.json_response(payload,exc.status)
    except ValueError:
        payload=dict(error="invalid_request",field=None)
        if html:
            return research_execution_view.page(handler,match,brands,payload,fields,400)
        return handler.json_response(payload,400)
