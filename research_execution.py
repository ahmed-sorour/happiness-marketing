"""Research context for the Director's local claim, settlement and receipt engine."""
import json
import re

import director_fixture as fixture
import research
import store
from director import Director, Refusal, require, validate_ids

CATEGORIES = {"brand-intelligence":"positioning", "competitor-comparison":"offer",
              "audience-segmentation":"audience", "market-research":"market"}


def sealed_preview(db,tenant,brand,brief_id,revision,max_tokens):
    require(type(max_tokens) is int and 1 <= max_tokens <= 10000,400,"invalid_budget")
    preview = research.preview_snapshot(db,tenant,brand,brief_id,revision)
    plan = preview["plan"]
    graph = plan["graph"]
    require(graph and all(n["capability"] in CATEGORIES and not n["parents"] and
                          n["actor_role"] == "market-performance-analyst" for n in graph),
            409,"unsupported_research_graph")
    require(plan["adapter_revision"] == "local-research-v1",409,"unsupported_research_adapter")
    plan.update(schema="research-execution-v1",tenant=tenant,brand=brand,brief_id=brief_id,revision=revision)
    plan["limits"].update(max_tokens=max_tokens,max_attempts=3,lease_seconds=30,output_tokens=512,
                          tariff="fixture-usd-v1",retry_policy="bounded-exponential-v1")
    preview["digest"] = fixture.digest(plan)
    return preview


def synthetic_artifact(content):
    """Return only pinned observations in the capability's evidence category."""
    category = CATEGORIES[content["capability"]]
    citations = [dict(source_id=s["source_id"], revision=s["revision"], digest=s["digest"],
                      locator=s["locator"], excerpt=s["excerpt"])
                 for s in content["sources"] if s["category"] == category]
    return dict(format=content["schema"], provenance_mode="synthetic_fixture",
                review_state="unreviewed", capability=content["capability"],
                evidence_gap=not citations, citations=citations)


class ResearchAdapter:
    def execute(self, content, *, deadline, output_tokens):
        return fixture.Result(synthetic_artifact(content), adapter_revision="local-research-v1")


class ResearchDirector(Director):
    ledger_prefix = "research_"

    def __init__(self, path, tenant, brand, **kwargs):
        super().__init__(path, tenant, brand, **kwargs)
        self.adapter = ResearchAdapter()

    def preview(self, brief, revision, budget=10000):
        with self.transaction("research_preview", write=False) as db:
            return sealed_preview(db,self.tenant,self.brand,brief,revision,budget)

    def latest(self, db, brief):
        return db.execute("""SELECT max(revision) FROM research_brief_revision
            WHERE tenant=? AND brand=? AND brief_id=?""",(self.tenant,self.brand,brief)).fetchone()[0]

    def command(self, db, op, key, payload, apply):
        require(self.actor == store.FIXTURES[self.tenant][0],403,"human_required")
        return super().command(db,op,key,payload,apply)

    def authorize(self, brief, revision, digest, key, budget=10000):
        with self.transaction("authorize") as db:
            latest = self.latest(db,brief)
            require(latest is not None and 1 <= revision <= latest,404,"unknown")
            require(isinstance(digest,str) and re.fullmatch("[0-9a-f]{64}",digest),400,"invalid_digest")
            def issue():
                require(revision == latest,409,"stale_preview")
                preview = sealed_preview(db,self.tenant,self.brand,brief,revision,budget)
                require(preview["digest"] == digest,409,"stale_preview")
                plan = preview["plan"]
                now = int(self.clock())
                return db.execute("""INSERT INTO research_execution_grant
                    (tenant,brand,brief_id,revision,manifest,actor,plan,digest,issued,expires)
                    VALUES(?,?,?,?,?,?,?,?,?,?)""",(self.tenant,self.brand,brief,revision,plan["manifest_digest"],
                    self.actor,fixture.canonical(plan),digest,now,now+plan["limits"]["ttl_seconds"])).lastrowid
            return self.command(db,"authorize",key,[brief,revision,digest,budget],issue)

    def grant(self, db, grant):
        validate_ids(grant)
        row = db.execute("""SELECT g.*, EXISTS(SELECT 1 FROM research_grant_revocation v
            WHERE v.grant_id=g.id) AS revoked FROM research_execution_grant g
            WHERE g.id=? AND g.tenant=? AND g.brand=?""",(grant,self.tenant,self.brand)).fetchone()
        require(row,404,"unknown")
        return row

    def execution_plan(self, grant):
        frozen = json.loads(grant["plan"])
        limits = frozen["limits"]
        return dict(frozen=frozen, ceiling=limits["max_tokens"],
                    policy=dict(attempts=limits["max_attempts"],lease=limits["lease_seconds"],
                                output_tokens=limits["output_tokens"],adapter=frozen["adapter_revision"],
                                tariff=limits["tariff"]),
                    nodes={n["node"]:dict(n,task_id=None) for n in frozen["graph"]})

    def validity(self, db, grant, plan):
        if grant["revoked"]:
            return "revoked"
        if int(self.clock()) >= grant["expires"]:
            return "expired"
        if self.latest(db,grant["brief_id"]) != grant["revision"]:
            return "brief_changed"
        try:
            current = sealed_preview(db,self.tenant,self.brand,grant["brief_id"],grant["revision"],plan["ceiling"])
        except Refusal as exc:
            if exc.status == 409:
                return "plan_changed"
            raise
        return "" if current["digest"] == grant["digest"] else "plan_changed"

    def content(self, db, run, plan, name):
        frozen = plan["frozen"]
        node = plan["nodes"][name]
        require(node["capability"] in CATEGORIES and not node["parents"],409,"unsupported_research_graph")
        return dict(tenant=self.tenant,brand=self.brand,brief_digest=frozen["brief_digest"],
                    manifest_digest=frozen["manifest_digest"],capability=node["capability"],
                    schema="research-observations-v1",sources=frozen["sources"],policy=plan["policy"])

    def valid_artifact(self, obj, content, cap):
        try:
            return fixture.canonical(obj) == fixture.canonical(synthetic_artifact(content))
        except (ValueError, RecursionError):
            return False

    def claim(self, run):
        require(self.actor=="local-worker",403,"worker_required")
        return super().claim(run)

    def complete(self, run, token, result):
        require(self.actor=="local-worker",403,"worker_required")
        return super().complete(run,token,result)

    def grant_receipt(self, grant_id):
        with self.transaction("receipt",write=False) as db:
            grant = self.grant(db,grant_id)
            plan = self.execution_plan(grant)
            run = db.execute("SELECT id,status FROM research_execution_run WHERE grant_id=?",(grant_id,)).fetchone()
            return dict(grant_id=grant_id, brief_id=grant["brief_id"], revision=grant["revision"],
                        actor=grant["actor"],digest=grant["digest"],manifest_digest=grant["manifest"],
                        budget=plan["ceiling"], issued=grant["issued"], expires=grant["expires"],
                        state=self.validity(db,grant,plan) or ("used" if run else "active"),
                        run=dict(run) if run else None,provenance_mode="synthetic_fixture")

    def history(self, brief, before=0, limit=50):
        with self.transaction("history",write=False) as db:
            require(self.latest(db,brief) is not None,404,"unknown")
            validate_ids(before,minimum=0)
            require(type(limit) is int and 1<=limit<=100,400,"pagination")
            rows = db.execute("""SELECT g.id AS grant_id,g.revision,g.digest,g.issued,g.expires,r.id AS run_id,r.status
                FROM research_execution_grant g LEFT JOIN research_execution_run r ON r.grant_id=g.id
                WHERE g.tenant=? AND g.brand=? AND g.brief_id=? AND (?=0 OR g.id<?)
                ORDER BY g.id DESC LIMIT ?""",(self.tenant,self.brand,brief,before,before,limit+1)).fetchall()
            return dict(items=[dict(r) for r in rows[:limit]],next_before=rows[limit-1][0] if len(rows)>limit else None)

    def inspect_snapshot(self, db, run, cursor, limit):
        data = super().inspect_snapshot(db,run,cursor,limit)
        for event in data["events"]:
            del event["correlation"]
        for attempt in data["attempts"]:
            del attempt["request_hash"]
        attempts = data["attempts"]
        grant = self.grant(db,data["run"]["grant_id"])
        data.update(reserved_tokens=sum(a["reserved"] for a in attempts if a["status"]=="running"),
                    settled_tokens=sum(a["charged"] for a in attempts),
                    unknown_attempts=sum(a["status"]!="running" and a["input_tokens"] is None for a in attempts),
                    ceiling=json.loads(grant["plan"])["limits"]["max_tokens"],provenance_mode="synthetic_fixture")
        return data
