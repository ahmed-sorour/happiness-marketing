import sqlite3
import unicodedata
import execution_schema
import research_schema
import research_ledger
from contextlib import contextmanager
from pathlib import Path

BRANDS = (("royal-fit-hub", "Royal Fit Hub"), ("maktab-almotakhasis", "مكتب المتخصص"))


@contextmanager
def database(path):
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    # Apply delete guards to implicit deletes performed by SQLite REPLACE.
    connection.execute("PRAGMA recursive_triggers = ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


# Each local process serves one synthetic tenant and one operator.
FIXTURES = {
    "pilot": ("fixture-pilot-operator", BRANDS),
    "sample": ("fixture-sample-operator", (("sample-studio", "Synthetic Studio"),)),
}


def verify_identity(db, tenant):
    rows = db.execute("SELECT singleton, tenant, operator FROM workspace").fetchall()
    if len(rows) != 1 or tuple(rows[0]) != (1, tenant, FIXTURES[tenant][0]):
        raise ValueError("Unexpected workspace identity")


def validate_legacy(db, objects, tenant):
    if tenant != "pilot" or objects not in ({"brand"}, {"brand", "proposal"}):
        raise ValueError("Unrecognized legacy database")
    expected = {"brand": ["id", "name"], "proposal": ["id", "brand_id", "title", "brief", "status"]}
    for table in objects:
        info = db.execute(f"PRAGMA table_xinfo({table})").fetchall()
        columns = [row[1] for row in info]
        kind = db.execute("SELECT type FROM sqlite_master WHERE name=?", (table,)).fetchone()
        if (kind[0] != "table" or columns != expected[table]
                or [row[1] for row in info if row[5]] != ["id"]):
            raise ValueError("Unexpected legacy schema")
    ids = {row[0] for row in db.execute("SELECT id FROM brand")}
    if not ids or not ids.issubset(dict(BRANDS)):
        raise ValueError("Unexpected legacy brands")
    if "proposal" in objects:
        references = {row[0] for row in db.execute("SELECT DISTINCT brand_id FROM proposal")}
        if not references.issubset(ids):
            raise ValueError("Unexpected legacy proposals")


def initialize_lifecycle(db):
    db.execute("""CREATE TABLE IF NOT EXISTS proposal_version(
        proposal_id INTEGER NOT NULL REFERENCES proposal(id), version INTEGER NOT NULL,
        title TEXT NOT NULL, brief TEXT NOT NULL, created_by TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(proposal_id,version))""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS immutable_version_insert
        BEFORE INSERT ON proposal_version WHEN EXISTS (
            SELECT 1 FROM proposal_version WHERE proposal_id=NEW.proposal_id AND version=NEW.version)
        BEGIN SELECT RAISE(ABORT,'Immutable proposal version'); END""")
    for operation in ("UPDATE", "DELETE"):
        db.execute(f"""CREATE TRIGGER IF NOT EXISTS immutable_version_{operation}
            BEFORE {operation} ON proposal_version BEGIN
            SELECT RAISE(ABORT,'Immutable proposal version'); END""")
    db.execute("""CREATE TABLE IF NOT EXISTS change_request(
        proposal_id INTEGER NOT NULL, version INTEGER NOT NULL, comment TEXT NOT NULL,
        requested_by TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('open','resolved')),
        PRIMARY KEY(proposal_id,version),
        FOREIGN KEY(proposal_id,version) REFERENCES proposal_version)""")
    if "created_at" not in {row["name"] for row in db.execute("PRAGMA table_info(change_request)")}:
        db.execute("ALTER TABLE change_request ADD COLUMN created_at TEXT")
    db.execute("""CREATE TABLE IF NOT EXISTS approval(
        id INTEGER PRIMARY KEY, proposal_id INTEGER NOT NULL, version INTEGER NOT NULL,
        approver TEXT NOT NULL, approved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(proposal_id,version), FOREIGN KEY(proposal_id,version) REFERENCES proposal_version)""")
    db.execute("""CREATE TABLE IF NOT EXISTS production_task(
        id INTEGER PRIMARY KEY, approval_id INTEGER NOT NULL REFERENCES approval(id),
        kind TEXT NOT NULL CHECK(kind IN ('copy','design','video','voice')), owner TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'todo' CHECK(status IN ('todo','in_progress','done')),
        UNIQUE(approval_id,kind))""")


def initialize(path, tenant="pilot"):
    operator, seed_brands = FIXTURES[tenant]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with database(path) as db:
        db.execute("BEGIN IMMEDIATE")
        objects = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE sql IS NOT NULL"
        )}
        if "workspace" in objects:
            verify_identity(db, tenant)
        else:
            if any(db.execute(f"PRAGMA {key}").fetchone()[0] for key in ("application_id", "user_version")):
                raise ValueError("Unrecognized database metadata")
            if objects:
                validate_legacy(db, objects, tenant)
            db.execute("""CREATE TABLE workspace(
                singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                tenant TEXT NOT NULL, operator TEXT NOT NULL)""")
        db.execute("INSERT OR IGNORE INTO workspace VALUES (1, ?, ?)", (tenant, operator))
        db.execute("""
            CREATE TABLE IF NOT EXISTS brand(id TEXT PRIMARY KEY, name TEXT NOT NULL);
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS proposal(
                id INTEGER PRIMARY KEY, brand_id TEXT NOT NULL REFERENCES brand(id),
                title TEXT NOT NULL, brief TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft'
            );
        """)
        initialize_lifecycle(db)
        execution_schema.initialize(db)
        db.executemany("INSERT INTO brand VALUES (?, ?) ON CONFLICT(id) DO NOTHING", seed_brands)
        research_schema.initialize(db, tenant, seed_brands)
        research_ledger.initialize(db)


def brands(db):
    return db.execute("SELECT * FROM brand ORDER BY rowid")


def proposals(db, brand_id):
    return db.execute("""SELECT p.*, coalesce((SELECT max(version) FROM proposal_version
        WHERE proposal_id=p.id),0) AS version FROM proposal p WHERE brand_id=? ORDER BY id DESC""", (brand_id,))


class FieldErrors(ValueError):
    def __init__(self, errors):
        self.errors = errors
        super().__init__(errors)


def validate_characters(field, value):
    for char in value:
        if field in ("brief", "comment") and char in "\r\n\t":
            continue
        if unicodedata.category(char) == "Cc" or unicodedata.bidirectional(char) in {"RLO", "LRO"}:
            raise ValueError("Unsafe character")


def validate_text(title, brief):
    errors = {}
    for field, value, limit in (("title", title, 120), ("brief", brief, 3000)):
        validate_characters(field, value)
        if not value.strip():
            errors[field] = field + "_required"
        elif len(value.strip()) > limit:
            errors[field] = field + "_too_long"
    if errors:
        raise FieldErrors(errors)
    return title.strip(), brief.strip()


def create_draft(db, brand_id, title, brief):
    title, brief = validate_text(title, brief)
    db.execute("INSERT INTO proposal(brand_id,title,brief) VALUES (?,?,?)", (brand_id, title, brief))
