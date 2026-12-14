"""Research ledger migration. Keep proposal and research IDs in independent namespaces."""
import execution_schema


def initialize(db):
    for name, definition in execution_schema.TABLES.items():
        if name == "execution_grant":
            definition = """id INTEGER PRIMARY KEY, tenant TEXT NOT NULL, brand TEXT NOT NULL,
                brief_id TEXT NOT NULL, revision INTEGER NOT NULL, manifest TEXT NOT NULL,
                actor TEXT NOT NULL, plan TEXT NOT NULL, digest TEXT NOT NULL,
                issued INTEGER NOT NULL, expires INTEGER NOT NULL,
                FOREIGN KEY(tenant,brand,brief_id,revision) REFERENCES research_brief_revision,
                FOREIGN KEY(tenant,brand,manifest) REFERENCES corpus_manifest"""
        else:
            definition = definition.replace("REFERENCES execution_", "REFERENCES research_execution_")
            definition = definition.replace("task_id INTEGER REFERENCES production_task", "task_id INTEGER CHECK(task_id IS NULL)")
            if name in ("execution_receipt", "execution_event"):
                definition += ", FOREIGN KEY(tenant,brand) REFERENCES research_scope"
        db.execute(f"CREATE TABLE IF NOT EXISTS research_{name} ({definition})")
    db.execute("""CREATE INDEX IF NOT EXISTS research_events_by_run ON research_execution_event(run,seq)""")
    db.execute("""CREATE INDEX IF NOT EXISTS research_grants_by_brief
        ON research_execution_grant(tenant,brand,brief_id,id)""")
    immutable = ("execution_grant", "grant_revocation", "execution_artifact",
                 "execution_edge", "execution_receipt", "execution_event")
    for suffix in (*immutable, "execution_attempt"):
        table = "research_" + suffix
        for operation in ("UPDATE", "DELETE"):
            guard = "WHEN OLD.status!='running'" if suffix == "execution_attempt" and operation=="UPDATE" else ""
            db.execute(f"""CREATE TRIGGER IF NOT EXISTS {table}_{operation} BEFORE {operation} ON {table}
                {guard} BEGIN SELECT RAISE(ABORT,'Immutable research ledger record'); END""")
    execution_schema.protect_replacements(db, ["research_"+name for name in execution_schema.TABLES])
