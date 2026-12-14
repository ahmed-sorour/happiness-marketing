"""Additive WP6 discovery storage. All revisions belong to one workspace and brand."""
from datetime import date, timedelta

from director_fixture import canonical, digest

SYNTHETIC = "synthetic_fixture"
# Versioned local evidence. Dates, quantities, text and identifiers are invented.
CATALOG = (
    ("guide", 1, "positioning", "identity/position", "A synthetic refill brand.", None),
    ("catalog", 1, "offer", "spring/core/price", "Thirty fixture units per pack.", 3000),
    ("catalog", 2, "offer", "spring/core/price", "Forty fixture units per pack.", 4000),
    ("cohort", 1, "audience", "survey/needs", "Convenience is a fixture hypothesis.", None),
    ("season", 1, "market", "calendar/spring", "Synthetic seasonal observation.", None),
)
POLICIES = {"positioning": 180, "offer": 7, "audience": 90, "market": 90}


def initialize(db, tenant, brands):
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS research_workspace_tenant ON workspace(tenant)")
    db.execute("""CREATE TABLE IF NOT EXISTS research_scope(
        tenant TEXT REFERENCES workspace(tenant), brand TEXT REFERENCES brand(id),
        PRIMARY KEY(tenant,brand)) WITHOUT ROWID""")
    tables = {
        "freshness_policy_revision": ("category,revision", """
            category TEXT, revision INTEGER, payload TEXT NOT NULL, digest TEXT NOT NULL"""),
        "source_revision": ("source_id,revision", """
            source_id TEXT, revision INTEGER, category TEXT NOT NULL, policy_revision INTEGER NOT NULL,
            predecessor INTEGER, rights TEXT NOT NULL CHECK(rights='synthetic_fixture'),
            payload TEXT NOT NULL, digest TEXT NOT NULL,
            FOREIGN KEY(tenant,brand,category,policy_revision) REFERENCES freshness_policy_revision,
            FOREIGN KEY(tenant,brand,source_id,predecessor) REFERENCES source_revision"""),
        "corpus_manifest": ("digest", """
            digest TEXT, provenance_mode TEXT NOT NULL CHECK(provenance_mode='synthetic_fixture')"""),
        "research_manifest_entry": ("manifest,source_id", """
            manifest TEXT, source_id TEXT, revision INTEGER NOT NULL,
            FOREIGN KEY(tenant,brand,manifest) REFERENCES corpus_manifest DEFERRABLE INITIALLY DEFERRED,
            FOREIGN KEY(tenant,brand,source_id,revision) REFERENCES source_revision"""),
        "research_save_time": ("brief_id,revision", """
            brief_id TEXT, revision INTEGER, saved_at TEXT NOT NULL,
            FOREIGN KEY(tenant,brand,brief_id,revision) REFERENCES research_brief_revision"""),
        "research_brief_revision": ("brief_id,revision", """
            brief_id TEXT, revision INTEGER CHECK(revision>0), manifest TEXT NOT NULL,
            payload TEXT NOT NULL, digest TEXT NOT NULL,
            FOREIGN KEY(tenant,brand,manifest) REFERENCES corpus_manifest"""),
    }
    for name, (key, columns) in tables.items():
        db.execute(f"""CREATE TABLE IF NOT EXISTS {name}(tenant TEXT, brand TEXT, {columns},
            PRIMARY KEY(tenant,brand,{key}), FOREIGN KEY(tenant,brand) REFERENCES research_scope)
            WITHOUT ROWID""")
        identity = " AND ".join(f"{k}=NEW.{k}" for k in ("tenant,brand,"+key).split(","))
        for op in ("INSERT", "UPDATE", "DELETE"):
            guard = f"WHEN EXISTS(SELECT 1 FROM {name} WHERE {identity})" if op == "INSERT" else ""
            db.execute(f"""CREATE TRIGGER IF NOT EXISTS immutable_{name}_{op} BEFORE {op} ON {name}
                {guard} BEGIN SELECT RAISE(ABORT,'Immutable research revision'); END""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS sealed_research_manifest BEFORE INSERT ON research_manifest_entry
        WHEN EXISTS(SELECT 1 FROM corpus_manifest WHERE tenant=NEW.tenant AND brand=NEW.brand AND digest=NEW.manifest)
        BEGIN SELECT RAISE(ABORT,'Manifest already sealed'); END""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS research_save_timestamp AFTER INSERT ON research_brief_revision
        BEGIN INSERT INTO research_save_time VALUES(NEW.tenant,NEW.brand,NEW.brief_id,NEW.revision,
            strftime('%Y-%m-%dT%H:%M:%fZ','now')); END""")
    for brand, _ in brands:
        db.execute("INSERT OR IGNORE INTO research_scope VALUES(?,?)", (tenant, brand))
        for category, days in POLICIES.items():
            policy = dict(category=category, revision=1, jurisdiction="AE", validity_days=days,
                          basis="observation_end", provenance_mode=SYNTHETIC)
            insert_fixture(db, "freshness_policy_revision", tenant, brand, "category", category, 1,
                           (), policy)
        for source, revision, category, locator, excerpt, minor in CATALOG:
            policy = db.execute("""SELECT digest FROM freshness_policy_revision WHERE
                tenant=? AND brand=? AND category=? AND revision=1""", (tenant,brand,category)).fetchone()[0]
            payload = dict(source_id=source, revision=revision, family=source, owner="fixture-editor",
                           market="AE", language="en", observed_from="2026-12-01", observed_to="2026-12-01",
                           published_on="2026-12-02", ingested_at="2026-12-02T00:00:00Z",
                           category=category, policy_digest=policy, rights=SYNTHETIC, provenance_mode=SYNTHETIC,
                           locator=locator, excerpt=excerpt, predecessor=revision-1 or None)
            observed = date.fromisoformat(payload["observed_to"])
            payload["valid_until_exclusive"] = (observed + timedelta(days=POLICIES[category])).isoformat()
            if minor is not None:
                payload["value"] = dict(coefficient=minor, exponent=-2, unit="fixture-currency/pack")
            insert_fixture(db, "source_revision", tenant, brand, "source_id", source, revision,
                           (category,1,revision-1 or None,SYNTHETIC), payload)


def insert_fixture(db, table, tenant, brand, key, identifier, revision, extras, payload):
    identity = (tenant,brand,identifier,revision)
    fingerprint = digest(dict(tenant=tenant,brand=brand,record=payload))
    prior = db.execute(f"SELECT digest FROM {table} WHERE tenant=? AND brand=? AND {key}=? AND revision=?",
                       identity).fetchone()
    if prior:
        if prior[0] != fingerprint:
            raise ValueError("Changed immutable fixture requires a new revision")
        return
    values = (*identity,*extras,canonical(payload),fingerprint)
    db.execute(f"INSERT INTO {table} VALUES ({','.join('?' for _ in values)})", values)
