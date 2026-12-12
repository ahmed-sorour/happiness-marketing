import sqlite3
from contextlib import contextmanager
from pathlib import Path

BRANDS = (("royal-fit-hub", "Royal Fit Hub"), ("maktab-almotakhasis", "مكتب المتخصص"))


@contextmanager
def database(path):
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with database(path) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS brand(id TEXT PRIMARY KEY, name TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS proposal(
                id INTEGER PRIMARY KEY, brand_id TEXT NOT NULL REFERENCES brand(id),
                title TEXT NOT NULL, brief TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft'
            );
        """)
        db.executemany("INSERT INTO brand VALUES (?, ?) ON CONFLICT(id) DO NOTHING", BRANDS)


def brands(db):
    return db.execute("SELECT * FROM brand ORDER BY rowid")


def proposals(db, brand_id):
    return db.execute("SELECT * FROM proposal WHERE brand_id=? ORDER BY id DESC", (brand_id,))


def create_draft(db, brand_id, title, brief):
    title, brief = title.strip(), brief.strip()
    if not (1 <= len(title) <= 120 and 1 <= len(brief) <= 3000):
        raise ValueError("أدخل عنوانًا حتى 120 حرفًا وموجزًا حتى 3000 حرف.")
    db.execute("INSERT INTO proposal(brand_id,title,brief) VALUES (?,?,?)", (brand_id, title, brief))
