"""Version-bound local proposal workflow."""
import store

KINDS = ("copy", "design", "video", "voice")


class Conflict(Exception):
    pass


def transition(db, tenant, brand, proposal_id, version, action, fields, kind=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        store.verify_identity(db, tenant)
        proposal = db.execute("SELECT * FROM proposal WHERE id=? AND brand_id=?",
                              (proposal_id, brand)).fetchone()
        if proposal is None:
            raise LookupError
        current = db.execute("SELECT coalesce(max(version),0) FROM proposal_version WHERE proposal_id=?",
                             (proposal_id,)).fetchone()[0]
        if current != version:
            raise Conflict("stale_version")
        actor = store.FIXTURES[tenant][0]
        status = proposal["status"]
        key = (proposal_id, version)
        result = {}
        if action in ("submit", "resubmit"):
            if action == "submit" and status == "draft":
                title, brief = proposal["title"], proposal["brief"]
            elif action == "resubmit" and status == "changes_requested":
                title, brief = store.validate_text(fields["title"], fields["brief"])
                db.execute("UPDATE change_request SET status='resolved' WHERE proposal_id=? AND version=?", key)
            else:
                raise Conflict("invalid_transition")
            version += 1
            db.execute("""INSERT INTO proposal_version(proposal_id,version,title,brief,created_by)
                          VALUES (?,?,?,?,?)""", (proposal_id, version, title, brief, actor))
            db.execute("UPDATE proposal SET title=?, brief=? WHERE id=?", (title, brief, proposal_id))
            status = "in_review"
        elif action == "request-changes":
            if status != "in_review":
                raise Conflict("invalid_transition")
            store.validate_characters("comment", fields["comment"])
            comment = fields["comment"].strip()
            if not comment or len(comment) > 3000:
                raise store.FieldErrors({"comment": "comment_required" if not comment else "comment_too_long"})
            db.execute("INSERT INTO change_request(proposal_id,version,comment,requested_by,status,created_at) VALUES (?,?,?,?,'open',CURRENT_TIMESTAMP)", (*key, comment, actor))
            status = "changes_requested"
        elif action == "approve":
            if status == "approved":
                approval_id = db.execute("SELECT id FROM approval WHERE proposal_id=? AND version=?", key).fetchone()[0]
            elif status == "in_review":
                approval_id = db.execute("INSERT INTO approval(proposal_id,version,approver) VALUES (?,?,?)",
                                         (*key, actor)).lastrowid
                db.executemany("INSERT INTO production_task(approval_id,kind,owner) VALUES (?,?,?)",
                               [(approval_id, task_kind, actor) for task_kind in KINDS])
                status = "approved"
            else:
                raise Conflict("invalid_transition")
            result["approval_id"] = approval_id
        elif action == f"tasks/{kind}/advance" and kind in KINDS:
            target = fields["status"]
            previous = {"in_progress": "todo", "done": "in_progress"}.get(target)
            if previous is None:
                raise ValueError
            changed = db.execute("""UPDATE production_task SET status=? WHERE kind=? AND status=?
                AND approval_id=(SELECT id FROM approval WHERE proposal_id=? AND version=?)""",
                                 (target, kind, previous, *key))
            if status != "approved" or not changed.rowcount:
                raise Conflict("invalid_transition")
        else:
            raise ValueError("Unknown lifecycle action")
        if status != proposal["status"]:
            db.execute("UPDATE proposal SET status=? WHERE id=?", (status, proposal_id))
        return dict(result, version=version, status=status)
