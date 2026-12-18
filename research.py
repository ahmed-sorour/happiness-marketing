"""Scoped synthetic research discovery. The last operation in this increment is preview."""
import json
import re
import unicodedata
from datetime import date

import research_vocabulary as vocabulary
import store
from director import Refusal, require
from director_fixture import canonical, digest
from research_schema import SYNTHETIC

EVALUATED_AT = "2026-12-05"
REGISTRY_REVISION = "research-registry-v1"
PRODUCTS = {"brand": "brand-intelligence", "competitors": "competitor-comparison",
            "audience": "audience-segmentation", "market": "market-research"}
SLUG = r"[a-z][a-z0-9-]{0,47}"
BRIEF_FIELDS = {"question","intended_use","market","language","dialect","register",
                "observed_from","observed_to","products","sources"}


def check_scope(db, tenant, brand):
    try:
        store.verify_identity(db, tenant)
    except ValueError:
        raise Refusal(503,"workspace_unavailable") from None
    require(db.execute("SELECT 1 FROM research_scope WHERE tenant=? AND brand=?", (tenant,brand)).fetchone(),
            404,"unknown")


def normalized_text(value, maximum):
    require(isinstance(value,str) and 0 < len(value.strip()) <= maximum,400,"invalid_text")
    value = unicodedata.normalize("NFC",value.strip())
    require(not any(unicodedata.category(c) in ("Cc","Cs") for c in value),400,"invalid_text")
    return value


def brief_fields(document):
    require(isinstance(document,dict),400,"invalid_fields")
    structured = "vocabulary_revision" in document
    optional = {"dialect_custom","intended_use_custom"} if structured else set()
    required = BRIEF_FIELDS | ({"vocabulary_revision"} if structured else set())
    require(required <= document.keys() <= required | optional,400,"invalid_fields")
    if structured:
        revision = document["vocabulary_revision"]
        require(type(revision) is int and revision == vocabulary.REVISION,400,"invalid_vocabulary_revision")
    try:
        question = normalized_text(document["question"],1000)
    except Refusal:
        raise Refusal(400,"invalid_question") from None
    data = {k:normalized_text(document[k],1000 if k in ("question","intended_use") else 64)
            for k in BRIEF_FIELDS - {"products","sources","question"}
            if not structured or k not in vocabulary.LABELS}
    data["question"] = question
    require(re.fullmatch("[A-Z]{2}",data["market"]),400,"invalid_market")
    # Supported BCP-47 subset: primary language, optional script, optional territory.
    require(re.fullmatch(r"[a-z]{2,3}(?:-[A-Z][a-z]{3})?(?:-[A-Z]{2}|-[0-9]{3})?",data["language"]),
            400,"invalid_language")
    require(data["register"] in ("formal","colloquial","mixed"),400,"invalid_register")
    if structured:
        data.update(vocabulary.selection(document,data["language"].split("-")[0],legacy=False))
    try:
        dates = [date.fromisoformat(data[k]) for k in ("observed_from","observed_to")]
    except ValueError:
        raise Refusal(400,"invalid_interval") from None
    require(dates[0]<=dates[1],400,"invalid_interval")
    data["observed_from"],data["observed_to"] = (d.isoformat() for d in dates)
    products=document["products"]
    require(isinstance(products,list) and 1<=len(products)<=len(PRODUCTS)
            and all(isinstance(p,str) and p in PRODUCTS for p in products)
            and len(set(products))==len(products),400,"invalid_products")
    data["products"]=sorted(products)
    return data


def source(db, scope, key, revision):
    row=db.execute("""SELECT s.payload,s.digest,p.payload AS policy,p.digest AS policy_digest
        FROM source_revision s JOIN freshness_policy_revision p
        ON (s.tenant,s.brand,s.category,s.policy_revision)=(p.tenant,p.brand,p.category,p.revision)
        WHERE s.tenant=? AND s.brand=? AND s.source_id=? AND s.revision=?""",(*scope,key,revision)).fetchone()
    require(row,404,"unknown")
    return dict(**json.loads(row["payload"]), digest=row["digest"], freshness_policy=json.loads(row["policy"]),
                citation_url=f"/brands/{scope[1]}/research/sources/{key}/revisions/{revision}")


def citation(db, tenant, brand, source_id, revision):
    db.execute("BEGIN")
    check_scope(db,tenant,brand)
    require(type(revision) is int and 0<revision<2**63,400,"invalid_revision")
    return source(db,(tenant,brand),source_id,revision)


def parse_document(encoded):
    def unique_keys(pairs):
        values = dict(pairs)
        require(len(values) == len(pairs),400,"duplicate_field")
        return values
    return json.loads(encoded,object_pairs_hook=unique_keys)


def catalog(db, tenant, brand):
    db.execute("BEGIN")
    check_scope(db,tenant,brand)
    scope=(tenant,brand)
    rows=db.execute("SELECT source_id,revision FROM source_revision WHERE tenant=? AND brand=? ORDER BY source_id,revision",scope)
    return dict(vocabulary=vocabulary.catalog(),evaluated_at=EVALUATED_AT,provenance_mode=SYNTHETIC,products=sorted(PRODUCTS),
                sources=[source(db,scope,*r) for r in rows])


def manifest_entries(db, scope, refs):
    require(isinstance(refs,list) and len(refs)<=64,400,"invalid_sources")
    entries={}
    for ref in refs:
        require(isinstance(ref,dict) and set(ref)=={"source_id","revision"},400,"invalid_source_reference")
        key,rev=ref["source_id"],ref["revision"]
        require(isinstance(key,str) and re.fullmatch(SLUG,key) and key not in entries
                and type(rev) is int and 1<=rev<2**63,400,"invalid_source_reference")
        evidence=source(db,scope,key,rev)
        require(evidence["rights"]==SYNTHETIC and evidence["provenance_mode"]==SYNTHETIC,403,"rights_denied")
        entries[key]=dict(source_id=key,revision=rev,digest=evidence["digest"],
                          family=evidence["family"],rights=evidence["rights"],observed_from=evidence["observed_from"],
                          observed_to=evidence["observed_to"],valid_until_exclusive=evidence["valid_until_exclusive"],
                          policy_revision=evidence["freshness_policy"]["revision"],policy_digest=evidence["policy_digest"])
    return [entries[k] for k in sorted(entries)]


def save(db, tenant, brand, brief_id, expected_revision, document):
    """Caller supplies a fresh store.database context; it commits or rolls back the entire append."""
    db.execute("BEGIN IMMEDIATE")
    check_scope(db,tenant,brand)
    require(isinstance(brief_id,str) and re.fullmatch(SLUG,brief_id),400,"invalid_id")
    require(type(expected_revision) is int and 0<=expected_revision<2**63-1,400,"invalid_revision")
    scope=(tenant,brand)
    fields=brief_fields(document)
    entries=manifest_entries(db,scope,document["sources"])
    manifest=digest(dict(tenant=tenant,brand=brand,provenance_mode=SYNTHETIC,entries=entries))
    revision=expected_revision+1
    payload=dict(**fields,tenant=tenant,brand=brand,brief_id=brief_id,revision=revision,
                 manifest_digest=manifest,provenance_mode=SYNTHETIC)
    fingerprint=digest(payload)
    receipt=dict(brief_id=brief_id,revision=revision,digest=fingerprint,manifest_digest=manifest)
    prior=db.execute("""SELECT revision,digest FROM research_brief_revision
        WHERE tenant=? AND brand=? AND brief_id=? AND revision>=? ORDER BY revision LIMIT 1""",
        (*scope,brief_id,revision)).fetchone()
    if prior and prior["digest"] == fingerprint:
        return receipt
    if "vocabulary_revision" not in fields:
        # Preserve original v1 receipts above. Append new legacy submissions in structured form.
        require(fields["language"].split("-")[0]=="ar" or fields["dialect"].casefold()=="none",
                400,"invalid_dialect")
        payload.update(vocabulary.selection(fields,fields["language"].split("-")[0],legacy=True))
        fingerprint = digest(payload)
        receipt["digest"] = fingerprint
    if prior:
        require(prior["digest"]==fingerprint,409,"revision_conflict")
        return receipt
    require(fields["observed_to"]<=EVALUATED_AT,400,"future_observation")
    require(not any(e["revision"] < db.execute("SELECT max(revision) FROM source_revision WHERE tenant=? AND brand=? AND source_id=?",
                (*scope,e["source_id"])).fetchone()[0] for e in entries),400,"superseded_source")
    current=db.execute("""SELECT coalesce(max(revision),0) FROM research_brief_revision
        WHERE tenant=? AND brand=? AND brief_id=?""",(*scope,brief_id)).fetchone()[0]
    require(current==expected_revision,409,"revision_conflict")
    if not db.execute("SELECT 1 FROM corpus_manifest WHERE tenant=? AND brand=? AND digest=?",(*scope,manifest)).fetchone():
        db.executemany("INSERT INTO research_manifest_entry VALUES(?,?,?,?,?)",
                       [(*scope,manifest,e["source_id"],e["revision"]) for e in entries])
        db.execute("INSERT INTO corpus_manifest VALUES(?,?,?,?)",(*scope,manifest,SYNTHETIC))
    db.execute("INSERT INTO research_brief_revision VALUES(?,?,?,?,?,?,?)",
               (*scope,brief_id,revision,manifest,canonical(payload),fingerprint))
    return receipt


def preview(db, tenant, brand, brief_id, revision):
    db.execute("BEGIN")
    return preview_snapshot(db, tenant, brand, brief_id, revision)


def preview_snapshot(db, tenant, brand, brief_id, revision):
    check_scope(db,tenant,brand)
    require(type(revision) is int and 0<revision<2**63,400,"invalid_revision")
    scope=(tenant,brand)
    row=db.execute("""SELECT * FROM research_brief_revision
        WHERE tenant=? AND brand=? AND brief_id=? AND revision=?""",(*scope,brief_id,revision)).fetchone()
    require(row,404,"unknown")
    brief=json.loads(row["payload"])
    refs=db.execute("""SELECT source_id,revision FROM research_manifest_entry
        WHERE tenant=? AND brand=? AND manifest=? ORDER BY source_id""",(*scope,row["manifest"]))
    evidence=[source(db,scope,*ref) for ref in refs]
    graph=[dict(node=p,capability=PRODUCTS[p],parents=[],actor_role="market-performance-analyst")
           for p in brief["products"]]
    plan=dict(brief=brief,brief_digest=row["digest"],manifest_digest=row["manifest"],sources=evidence,
              graph=graph,registry_revision=REGISTRY_REVISION,adapter_revision="local-research-v1",
              limits=dict(max_nodes=len(graph),max_tokens=10000,ttl_seconds=3600,actual_spend_microusd=0),
              requires_human_authorization=True,provenance_mode=SYNTHETIC)
    return dict(plan=plan,digest=digest(plan),evaluated_at=EVALUATED_AT)

def listing(db, tenant, brand, brief_id, page):
    require(type(page) is int and 1 <= page <= 1+(2**63-1)//25,400,"invalid_page")
    if not db.in_transaction:
        db.execute("BEGIN")
    check_scope(db,tenant,brand)
    where="r.tenant=? AND r.brand=?"
    args=[tenant,brand]
    if brief_id:
        where+=" AND r.brief_id=?"
        args.append(brief_id)
        require(db.execute("SELECT 1 FROM research_brief_revision r WHERE "+where,args).fetchone(),404,"unknown")
    else:
        where+=" AND r.revision=(SELECT max(x.revision) FROM research_brief_revision x WHERE (x.tenant,x.brand,x.brief_id)=(r.tenant,r.brand,r.brief_id))"
    records=db.execute("""SELECT r.*,s.saved_at FROM research_brief_revision r
        LEFT JOIN research_save_time s USING(tenant,brand,brief_id,revision) WHERE """+where+
        " ORDER BY s.saved_at DESC,r.revision DESC,r.brief_id LIMIT 26 OFFSET ?",(*args,(page-1)*25)).fetchall()
    items=[]
    for row in records[:25]:
        payload=json.loads(row["payload"])
        items.append({**{k:payload[k] for k in ("brief_id","revision","question","market","language","register","observed_to")},
                      "digest":row["digest"],"saved_at":row["saved_at"]})
    return dict(items=items,page=page,next_page=page+1 if len(records)>25 else None)
