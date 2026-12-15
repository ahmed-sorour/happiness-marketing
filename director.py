"""WP4 local application service. Construct from trusted workspace configuration."""
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager

import director_fixture as fixture
import store


class Refusal(Exception):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status = status
        self.reason = reason


def require(condition, status, reason):
    if not condition:
        raise Refusal(status, reason)


def validate_ids(*values, minimum=1):
    require(all(type(v) is int and minimum <= v <= 2**63-1 for v in values),400,"invalid_reference")


class Director:
    ledger_prefix = ""  # Trusted class constant; never derived from a request.

    def __init__(self, path, tenant, brand, *, clock=time.time):
        self.path, self.tenant, self.brand = path, tenant, brand
        self.actor = store.FIXTURES[tenant][0]
        self.clock = clock
        self.adapter = fixture.FixtureAdapter()

    @contextmanager
    def transaction(self, operation, *, write=True):
        try:
            with store.database(self.path) as db:
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                try:
                    store.verify_identity(db, self.tenant)
                except ValueError:
                    raise Refusal(503, "workspace_unavailable") from None
                require(db.execute("SELECT 1 FROM brand WHERE id=?", (self.brand,)).fetchone(), 404, "unknown")
                try:
                    yield db
                except Refusal as error:
                    db.rollback()
                    if write:
                        db.execute("BEGIN IMMEDIATE")
                        store.verify_identity(db, self.tenant)
                        self.event(db, operation, "denied:" + error.reason)
                        db.commit()
                    raise
        except sqlite3.DatabaseError as error:
            raise Refusal(503, "storage_unavailable") from error

    def event(self, db, operation, reason, run=None, node=None, generation=None, correlation=None):
        db.execute(f"""INSERT INTO {self.ledger_prefix}execution_event
            (tenant,brand,actor,run,node,generation,operation,reason,at,correlation)
            VALUES(?,?,?,?,?,?,?,?,?,?)""", (self.tenant, self.brand, self.actor, run, node,
                generation, operation, reason, int(self.clock()), correlation or uuid.uuid4().hex))

    def plan(self, db, proposal, version, approval, ceiling):
        validate_ids(proposal,approval)
        validate_ids(version,minimum=0)
        require(type(ceiling) is int and 0 < ceiling <= 1_000_000, 400, "invalid_ceiling")
        row = db.execute("SELECT status FROM proposal WHERE id=? AND brand_id=?", (proposal,self.brand)).fetchone()
        require(row, 404, "unknown")
        require(row["status"] == "approved", 403, "approval_required")
        scoped_approval = db.execute("""SELECT a.proposal_id FROM approval a JOIN proposal p ON p.id=a.proposal_id
            WHERE a.id=? AND p.brand_id=?""",(approval,self.brand)).fetchone()
        require(scoped_approval,404,"unknown")
        snap = db.execute("""SELECT v.* FROM proposal_version v JOIN approval a USING(proposal_id,version)
            WHERE v.proposal_id=? AND v.version=? AND a.id=?
            AND v.version=(SELECT max(version) FROM proposal_version WHERE proposal_id=?)""",
                          (proposal,version,approval,proposal)).fetchone()
        require(snap, 409, "approval_mismatch")
        tasks = dict(db.execute("SELECT kind,id FROM production_task WHERE approval_id=?", (approval,)))
        try:
            policy = fixture.resolve_policy()
            nodes = fixture.graph(fixture.REGISTRY, tasks)
        except ValueError as error:
            raise Refusal(403, "invalid_graph") from error
        return dict(tenant=self.tenant, brand=self.brand, proposal=proposal, version=version, approval=approval,
                    snapshot=dict(snap), nodes=nodes, policy=policy, ceiling=ceiling, ttl=3600)

    def preview(self, proposal, version, approval, ceiling=100_000):
        with self.transaction("preview", write=False) as db:
            plan = self.plan(db, proposal, version, approval, ceiling)
            return dict(plan=plan, digest=fixture.digest(plan))

    def command(self, db, op, key, payload, apply):
        require(isinstance(key,str) and not any(0xd800 <= ord(c) <= 0xdfff for c in key) and 0 < len(key) <= 128, 400, "invalid_key")
        identity = (self.tenant,self.brand,self.actor,op,key)
        fingerprint = fixture.digest(payload)
        prior = db.execute(f"""SELECT digest,result FROM {self.ledger_prefix}execution_receipt WHERE
            tenant=? AND brand=? AND actor=? AND operation=? AND key=?""", identity).fetchone()
        if prior:
            require(prior["digest"] == fingerprint, 409, "key_conflict")
            self.event(db, op, "replay", run=prior["result"] if op in ("start","cancel") else None,
                       correlation=fixture.digest(identity))
            return prior["result"]
        result = apply()
        db.execute(f"INSERT INTO {self.ledger_prefix}execution_receipt VALUES(?,?,?,?,?,?,?)", (*identity,fingerprint,result))
        self.event(db, op, "accepted", run=result if op in ("start","cancel") else None,
                   correlation=fixture.digest(identity))
        return result

    def authorize(self, proposal, version, approval, digest, key, ceiling=100_000):
        with self.transaction("authorize") as db:
            require(isinstance(digest,str) and len(digest)<=128,400,"invalid_digest")
            validate_ids(proposal,approval)
            validate_ids(version,minimum=0)
            require(type(ceiling) is int and 0<ceiling<=1_000_000,400,"invalid_ceiling")
            def issue():
                plan = self.plan(db,proposal,version,approval,ceiling)
                require(fixture.digest(plan) == digest, 409, "stale_preview")
                now = int(self.clock())
                return db.execute(f"""INSERT INTO {self.ledger_prefix}execution_grant
                    (tenant,brand,approval_id,actor,plan,digest,issued,expires) VALUES(?,?,?,?,?,?,?,?)""",
                    (self.tenant,self.brand,approval,self.actor,fixture.canonical(plan),digest,now,
                     now+plan["ttl"])).lastrowid
            grant_id = self.command(db,"authorize",key,[proposal,version,approval,digest,ceiling],issue)
            grant = self.grant(db,grant_id)
            plan = self.execution_plan(grant)
            return dict(grant_id=grant_id,expires=grant["expires"],ceiling=plan["ceiling"],
                        attempt_limit=plan["policy"]["attempts"])

    def grant(self, db, grant):
        validate_ids(grant)
        row = db.execute(f"""SELECT g.*, EXISTS(SELECT 1 FROM {self.ledger_prefix}grant_revocation WHERE grant_id=g.id) revoked
            FROM {self.ledger_prefix}execution_grant g JOIN approval a ON a.id=g.approval_id JOIN proposal p ON p.id=a.proposal_id
            WHERE g.id=? AND g.tenant=? AND g.brand=? AND p.brand_id=g.brand""",
                         (grant,self.tenant,self.brand)).fetchone()
        require(row,404,"unknown")
        return row

    def execution_plan(self, grant):
        return json.loads(grant["plan"])

    def validity(self, db, grant, plan):
        if grant["revoked"]:
            return "revoked"
        if int(self.clock()) >= grant["expires"]:
            return "expired"
        try:
            current = self.plan(db,plan["proposal"],plan["version"],plan["approval"],plan["ceiling"])
        except Refusal:
            return "approval_changed"
        return "" if fixture.digest(current) == grant["digest"] else "plan_changed"

    def start(self, grant_id, key):
        with self.transaction("start") as db:
            grant = self.grant(db,grant_id)
            def create():
                plan = self.execution_plan(grant)
                reason = self.validity(db,grant,plan)
                require(not reason,409,reason)
                prior = db.execute(f"SELECT id,status FROM {self.ledger_prefix}execution_run WHERE grant_id=?", (grant_id,)).fetchone()
                if prior:
                    require(prior["status"] == "running",409,"closed")
                    return prior["id"]
                run = db.execute(f"INSERT INTO {self.ledger_prefix}execution_run(grant_id,status,created) VALUES(?,'running',?)",
                                 (grant_id,int(self.clock()))).lastrowid
                for name, node in plan["nodes"].items():
                    status = "waiting" if node["parents"] else "ready"
                    db.execute(f"INSERT INTO {self.ledger_prefix}execution_node(run,name,task_id,status) VALUES(?,?,?,?)",
                               (run,name,node["task_id"],status))
                for name,node in plan["nodes"].items():
                    db.executemany(f"INSERT INTO {self.ledger_prefix}execution_edge VALUES(?,?,?)", [(run,p,name) for p in node["parents"]])
                self.event(db,"start","running",run)
                return run
            return self.command(db,"start",key,grant_id,create)

    def context(self, db, run):
        validate_ids(run)
        row = db.execute(f"""SELECT r.* FROM {self.ledger_prefix}execution_run r JOIN {self.ledger_prefix}execution_grant g ON g.id=r.grant_id
            WHERE r.id=? AND g.tenant=? AND g.brand=?""",(run,self.tenant,self.brand)).fetchone()
        require(row,404,"unknown")
        grant = self.grant(db,row["grant_id"])
        return row, grant, self.execution_plan(grant)

    def close(self, db, run, reason):
        db.execute(f"""UPDATE {self.ledger_prefix}execution_attempt SET status=?, charged=reserved
            WHERE run=? AND status='running'""",(reason,run))
        db.execute(f"""UPDATE {self.ledger_prefix}execution_node SET status='cancelled' WHERE run=?
            AND status NOT IN ('succeeded','failed','skipped','cancelled')""",(run,))
        db.execute(f"UPDATE {self.ledger_prefix}execution_run SET status='cancelled',finished=? WHERE id=?",(int(self.clock()),run))
        self.event(db,"close",reason,run)

    def cancel(self, run, key):
        with self.transaction("cancel") as db:
            row,_,_ = self.context(db,run)
            def stop():
                if row["status"] == "running":
                    self.close(db,run,"cancelled")
                return run
            self.command(db,"cancel",key,run,stop)
            return dict(db.execute(f"SELECT id,status,finished FROM {self.ledger_prefix}execution_run WHERE id=?", (run,)).fetchone())

    def revoke(self, grant_id, key):
        with self.transaction("revoke") as db:
            grant = self.grant(db,grant_id)
            def withdraw():
                if not grant["revoked"]:
                    db.execute(f"INSERT INTO {self.ledger_prefix}grant_revocation VALUES(?,?)",(grant_id,int(self.clock())))
                    row = db.execute(f"SELECT id FROM {self.ledger_prefix}execution_run WHERE grant_id=? AND status='running'",
                                     (grant_id,)).fetchone()
                    if row:
                        self.close(db,row["id"],"revoked")
                return grant_id
            return self.command(db,"revoke",key,grant_id,withdraw)

    def refresh(self, db, run):
        # At most six passes propagate a failed ancestor through this fixed DAG.
        while db.execute(f"""UPDATE {self.ledger_prefix}execution_node AS n SET status='skipped' WHERE run=? AND status='waiting'
            AND EXISTS(SELECT 1 FROM {self.ledger_prefix}execution_edge e JOIN {self.ledger_prefix}execution_node p ON p.run=e.run AND p.name=e.parent
            WHERE e.run=n.run AND e.child=n.name AND p.status IN ('failed','skipped'))""",(run,)).rowcount:
            pass
        db.execute(f"""UPDATE {self.ledger_prefix}execution_node AS n SET status='ready' WHERE run=? AND status='waiting'
            AND NOT EXISTS(SELECT 1 FROM {self.ledger_prefix}execution_edge e JOIN {self.ledger_prefix}execution_node p ON p.run=e.run AND p.name=e.parent
            WHERE e.run=n.run AND e.child=n.name AND p.status!='succeeded')""",(run,))
        statuses = {r[0] for r in db.execute(f"SELECT status FROM {self.ledger_prefix}execution_node WHERE run=?",(run,))}
        if statuses <= {"succeeded","skipped","failed"}:
            status = "failed" if "failed" in statuses else "succeeded"
            db.execute(f"UPDATE {self.ledger_prefix}execution_run SET status=?,finished=? WHERE id=?",(status,int(self.clock()),run))
            self.event(db,"finish",status,run)

    def content(self, db, run, plan, name):
        node = plan["nodes"][name]
        dependencies = [dict(row) for row in db.execute(f"""SELECT a.node,a.content,a.digest
            FROM {self.ledger_prefix}execution_edge e JOIN {self.ledger_prefix}execution_artifact a ON a.run=e.run AND a.node=e.parent
            WHERE e.run=? AND e.child=? ORDER BY a.node""",(run,name))]
        require(len(dependencies)==len(node["parents"]),409,"missing_dependency")
        snapshot = {k: plan["snapshot"][k] for k in ("proposal_id","version","title","brief")}
        return dict(tenant=self.tenant,brand=self.brand,snapshot=snapshot,approval=plan["approval"],
                    dependencies=dependencies, role=node["role"], operation=node["operation"], schema=node["schema"],
                    policy=plan["policy"])

    def settle(self, db, attempt, reason, usage, policy):
        run,node,generation = (attempt[k] for k in ("run","node","generation"))
        retry = reason in ("deadline","transient") and generation < policy["attempts"]
        state = "retry_wait" if retry else ("succeeded" if reason == "success" else "failed")
        charged = attempt["reserved"] if usage is None else sum(usage)
        inp,out = usage if usage is not None else (None,None)
        cost = fixture.estimate(inp,out) if usage is not None else None
        db.execute(f"""UPDATE {self.ledger_prefix}execution_attempt SET status=?,charged=?,input_tokens=?,output_tokens=?,
            estimated_microusd=? WHERE claim=?""",(reason,charged,inp,out,cost,attempt["claim"]))
        db.execute(f"UPDATE {self.ledger_prefix}execution_node SET status=?,available=? WHERE run=? AND name=?",
                   (state,int(self.clock())+(2**(generation-1) if retry else 0),run,node))
        self.event(db,"retry" if retry else "settle",reason,run,node,generation,fixture.digest(attempt["claim"]))

    def claim(self, run):
        with self.transaction("claim") as db:
            row,grant,plan = self.context(db,run)
            if row["status"] != "running":
                return None
            reason = self.validity(db,grant,plan)
            if reason:
                self.close(db,run,reason)
                return None
            now = int(self.clock())
            policy = plan["policy"]
            for old in db.execute(f"SELECT * FROM {self.ledger_prefix}execution_attempt WHERE run=? AND status='running' AND deadline<=?",
                                  (run,now)).fetchall():
                self.settle(db,old,"deadline",None,policy)
            self.refresh(db,run)
            node = db.execute(f"""SELECT * FROM {self.ledger_prefix}execution_node WHERE run=? AND status IN ('ready','retry_wait')
                AND available<=? ORDER BY name LIMIT 1""",(run,now)).fetchone()
            if not node:
                return None
            name = node["name"]
            content = self.content(db,run,plan,name)
            reserved = fixture.tokens(content) + policy["output_tokens"]
            used = db.execute(f"""SELECT coalesce(sum(CASE WHEN status='running' THEN reserved ELSE charged END),0)
                FROM {self.ledger_prefix}execution_attempt WHERE run=?""",(run,)).fetchone()[0]
            if used+reserved > plan["ceiling"]:
                db.execute(f"UPDATE {self.ledger_prefix}execution_node SET status='failed' WHERE run=? AND name=?",(run,name))
                self.event(db,"deny","budget",run,name)
                self.refresh(db,run)
                return None
            generation = node["generation"]+1
            token = uuid.uuid4().hex
            deadline = now+policy["lease"]
            db.execute(f"""INSERT INTO {self.ledger_prefix}execution_attempt(run,node,generation,claim,deadline,request_hash,reserved,status)
                VALUES(?,?,?,?,?,?,?,'running')""",(run,name,generation,token,deadline,fixture.digest(content),reserved))
            db.execute(f"UPDATE {self.ledger_prefix}execution_node SET status='running',generation=? WHERE run=? AND name=?",
                       (generation,run,name))
            self.event(db,"claim","leased",run,name,generation,fixture.digest(token))
            return token, content, deadline

    def valid_artifact(self, obj, content, cap):
        return (isinstance(obj,dict) and set(obj)=={"synthetic","text","format"} and obj["synthetic"] is True
                and obj["format"]==content["schema"] and isinstance(obj["text"],str) and len(obj["text"])<=4*cap)

    def complete(self, run, token, result):
        with self.transaction("complete") as db:
            require(isinstance(token,str) and token.isascii() and 0<len(token)<=128,400,"invalid_claim")
            row,grant,plan = self.context(db,run)
            a = db.execute(f"SELECT * FROM {self.ledger_prefix}execution_attempt WHERE run=? AND claim=?",(run,token)).fetchone()
            require(a,404,"unknown")
            if row["status"] == "running":
                reason = self.validity(db,grant,plan)
                if reason:
                    self.close(db,run,reason)
                    return False
            if row["status"] != "running" or a["status"] != "running":
                self.event(db,"discard","stale_completion",run,a["node"],a["generation"],fixture.digest(token))
                return False
            if int(self.clock()) >= a["deadline"]:
                self.settle(db,a,"deadline",None,plan["policy"])
                self.refresh(db,run)
                return False
            content = self.content(db,run,plan,a["node"])
            require(fixture.digest(content)==a["request_hash"],409,"input_changed")
            reason,usage = "invalid_output",None
            if isinstance(result,fixture.TypedFailure):
                reason = result.code if result.code in ("transient","deadline","invalid_input","invalid_output","denied") else "invalid_output"
                observed = result.observed_usage
                if observed is not None:
                    if (isinstance(observed,tuple) and len(observed)==2 and
                        all(type(v) is int and v>=0 for v in observed) and
                        observed[0] <= fixture.tokens(content) and observed[1] <= plan["policy"]["output_tokens"]):
                        usage = observed
                    else:
                        reason = "invalid_output"
            elif isinstance(result,fixture.Result) and result.adapter_revision == plan["policy"]["adapter"]:
                obj = result.artifact
                cap = plan["policy"]["output_tokens"]
                if self.valid_artifact(obj, content, cap):
                    try:
                        out = fixture.tokens(obj)
                    except UnicodeError:
                        out = cap+1
                    if out<=cap:
                        reason,usage = "success",(fixture.tokens(content),out)
                        db.execute(f"INSERT INTO {self.ledger_prefix}execution_artifact VALUES(?,?,?,?,?)",
                                   (run,a["node"],a["generation"],fixture.canonical(obj),fixture.digest(obj)))
            self.settle(db,a,reason,usage,plan["policy"])
            self.refresh(db,run)
            return reason=="success"

    def step(self, run):
        claim = self.claim(run)
        if claim:
            token, content, deadline = claim
            result = self.adapter.execute(content,deadline=deadline,output_tokens=content["policy"]["output_tokens"])
            self.complete(run,token,result)
        return self.inspect(run)

    def inspect(self, run, cursor=0, limit=100):
        with self.transaction("inspect",write=False) as db:
            return self.inspect_snapshot(db, run, cursor, limit)

    def inspect_snapshot(self, db, run, cursor, limit):
        require(type(cursor) is int and 0<=cursor<=2**63-1 and type(limit) is int and 1<=limit<=100,400,"pagination")
        row,grant,plan = self.context(db,run)
        def records(table, order):
            return [dict(r) for r in db.execute(f"SELECT * FROM {self.ledger_prefix}{table} WHERE run=? ORDER BY {order}",(run,))]
        attempts = records("execution_attempt","node,generation")
        for attempt in attempts:
            del attempt["claim"]
        nodes = records("execution_node","name")
        wakes = [a["deadline"] for a in attempts if a["status"]=="running"]
        wakes.extend(n["available"] for n in nodes if n["status"]=="retry_wait")
        if row["status"]=="running":
            wakes.append(grant["expires"])
        if any(n["status"] == "ready" for n in nodes):
            wakes.append(int(self.clock()))
        # Append-only events have stable per-run ordinals. Global IDs never leave this read.
        events = db.execute(f"""SELECT * FROM (SELECT row_number() OVER (ORDER BY seq) AS seq,
            actor,run,node,generation,operation,reason,at,correlation FROM {self.ledger_prefix}execution_event WHERE run=?)
            WHERE seq>? ORDER BY seq LIMIT ?""",
                            (run,cursor,limit)).fetchall()
        return dict(run=dict(row),nodes=nodes,attempts=attempts,artifacts=records("execution_artifact","node"),
                    events=[dict(e) for e in events], next_cursor=events[-1]["seq"] if events else cursor,
                    next_wake=min(wakes,default=None),tariff=plan["policy"]["tariff"],actual_microusd=0,
                    estimated_microusd=sum(a["estimated_microusd"] or 0 for a in attempts))
