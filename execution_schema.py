"""Additive WP4 migration. The caller owns the initialization transaction."""
TABLES = {
    "execution_grant": """id INTEGER PRIMARY KEY, tenant TEXT NOT NULL, brand TEXT NOT NULL REFERENCES brand,
        approval_id INTEGER NOT NULL REFERENCES approval, actor TEXT NOT NULL, plan TEXT NOT NULL,
        digest TEXT NOT NULL, issued INTEGER NOT NULL, expires INTEGER NOT NULL""",
    "grant_revocation": "grant_id INTEGER PRIMARY KEY REFERENCES execution_grant, at INTEGER NOT NULL",
    "execution_run": """id INTEGER PRIMARY KEY, grant_id INTEGER NOT NULL UNIQUE REFERENCES execution_grant,
        status TEXT NOT NULL CHECK(status IN ('running','succeeded','failed','cancelled')),
        created INTEGER NOT NULL, finished INTEGER""",
    "execution_node": """run INTEGER NOT NULL REFERENCES execution_run, name TEXT NOT NULL,
        task_id INTEGER REFERENCES production_task, status TEXT NOT NULL, generation INTEGER NOT NULL DEFAULT 0,
        available INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(run,name), UNIQUE(run,task_id)""",
    "execution_edge": """run INTEGER NOT NULL, parent TEXT NOT NULL, child TEXT NOT NULL,
        PRIMARY KEY(run,parent,child), FOREIGN KEY(run,parent) REFERENCES execution_node,
        FOREIGN KEY(run,child) REFERENCES execution_node""",
    "execution_attempt": """run INTEGER NOT NULL, node TEXT NOT NULL, generation INTEGER NOT NULL,
        claim TEXT NOT NULL UNIQUE, deadline INTEGER NOT NULL, request_hash TEXT NOT NULL,
        reserved INTEGER NOT NULL, charged INTEGER NOT NULL DEFAULT 0, input_tokens INTEGER, output_tokens INTEGER,
        estimated_microusd INTEGER, status TEXT NOT NULL, PRIMARY KEY(run,node,generation),
        FOREIGN KEY(run,node) REFERENCES execution_node""",
    "execution_artifact": """run INTEGER NOT NULL, node TEXT NOT NULL, generation INTEGER NOT NULL,
        content TEXT NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(run,node),
        FOREIGN KEY(run,node,generation) REFERENCES execution_attempt""",
    "execution_receipt": """tenant TEXT NOT NULL, brand TEXT NOT NULL REFERENCES brand, actor TEXT NOT NULL,
        operation TEXT NOT NULL, key TEXT NOT NULL, digest TEXT NOT NULL, result INTEGER NOT NULL,
        PRIMARY KEY(tenant,brand,actor,operation,key)""",
    "execution_event": """seq INTEGER PRIMARY KEY, tenant TEXT NOT NULL, brand TEXT NOT NULL REFERENCES brand,
        actor TEXT NOT NULL, run INTEGER REFERENCES execution_run, node TEXT, generation INTEGER,
        operation TEXT NOT NULL, reason TEXT NOT NULL, at INTEGER NOT NULL, correlation TEXT NOT NULL""",
}


def initialize(db):
    for name, columns in TABLES.items():
        db.execute(f"CREATE TABLE IF NOT EXISTS {name} ({columns})")
    db.execute("CREATE INDEX IF NOT EXISTS wp4_events_by_run ON execution_event(run,seq)")
    immutable = ("approval", "execution_grant", "grant_revocation", "execution_artifact",
                 "execution_event", "execution_receipt", "execution_edge")
    for table in (*immutable, "production_task", "execution_attempt"):
        for op in ("DELETE", "UPDATE"):
            operation = op
            when = ""
            if table == "production_task" and op == "UPDATE":
                when = "WHEN NEW.id != OLD.id OR NEW.approval_id != OLD.approval_id OR NEW.kind != OLD.kind"
            if table == "execution_attempt":
                when = "WHEN OLD.status != 'running'" if op == "UPDATE" else ""
            if table == "production_task" and op == "UPDATE":
                db.execute("DROP TRIGGER IF EXISTS wp4_production_task_UPDATE")
            db.execute(f"""CREATE TRIGGER IF NOT EXISTS wp4_{table}_{op} BEFORE {operation} ON {table}
                {when} BEGIN SELECT RAISE(ABORT,'Immutable execution identity or record'); END""")

    # REPLACE can suppress implicit DELETE triggers on connections with default pragmas.
    protect_replacements(db, (*immutable, "production_task", "execution_attempt"))


def protect_replacements(db, tables):
    for table in tables:
        columns = db.execute(f"PRAGMA table_info({table})").fetchall()
        keys = [[c[1] for c in columns if c[5]]]
        for index in db.execute(f"PRAGMA index_list({table})"):
            if index[2]:
                keys.append([r[2] for r in db.execute(f"PRAGMA index_info({index[1]})")])
        conditions = ["(" + " AND ".join(f"{col}=NEW.{col}" for col in key) + ")" for key in keys]
        db.execute(f"""CREATE TRIGGER IF NOT EXISTS wp5_{table}_replace BEFORE INSERT ON {table}
            WHEN EXISTS(SELECT 1 FROM {table} WHERE {' OR '.join(conditions)})
            BEGIN SELECT RAISE(ABORT,'Immutable execution identity or record'); END""")
