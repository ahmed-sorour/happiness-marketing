"""Local worker. Each pass rediscovers active runs from the verified workspace."""
import logging
import threading

import store
from director import Director, Refusal


def tick(path, tenant):
    with store.database(path) as db:
        db.execute("BEGIN")
        store.verify_identity(db, tenant)
        active = db.execute("""SELECT p.brand_id, r.id FROM execution_run r
            JOIN execution_grant g ON g.id=r.grant_id JOIN approval a ON a.id=g.approval_id
            JOIN proposal p ON p.id=a.proposal_id WHERE r.status='running'
            AND p.brand_id=g.brand AND g.tenant=? ORDER BY r.id""", (tenant,)).fetchall()
    delay = 1
    for brand, run in active:
        worker = Director(path, tenant, brand)
        worker.actor = "local-worker"
        state = worker.step(run)
        if any(n["status"] == "ready" for n in state["nodes"]):
            delay = 0
    return delay


class Worker(threading.Thread):
    def __init__(self, path, tenant):
        super().__init__(name="local-director", daemon=True)
        self.path, self.tenant = path, tenant
        self.stopped = threading.Event()

    def run(self):
        while not self.stopped.is_set():
            try:
                delay = tick(self.path, self.tenant)
            except (Refusal, ValueError, store.sqlite3.DatabaseError):
                logging.warning("Director workspace unavailable")
                delay = 1
            self.stopped.wait(delay)
