"""Synthetic fixtures for the WP6 execution views (owner: Claude, ui/).

BASE_* are the shapes the Increment 2 API returned over real HTTP at #20 c687a71 on a temporary synthetic database
(captured once, values synthetic). states() derives every view state the checks render from them; nothing here is
a live result.
"""
import copy
import json

BASE_PLAN = {'plan': {'brief': {'brand': 'royal-fit-hub',
                    'brief_id': 'rb-x',
                    'dialect': 'none',
                    'intended_use': 'discovery',
                    'language': 'en-AE',
                    'manifest_digest': 'bf0a84c6daf8e77afdb84379ec3ae697f3fbffb2e3ace53eefc3dee4873434df',
                    'market': 'AE',
                    'observed_from': '2026-12-01',
                    'observed_to': '2026-12-02',
                    'products': ['brand'],
                    'provenance_mode': 'synthetic_fixture',
                    'question': 'Q',
                    'register': 'formal',
                    'revision': 1,
                    'tenant': 'pilot'},
          'brief_digest': 'd387ca288d5edf9feabbf75299de70fd5e001128133b0cdc4b40369ad7514a34',
          'manifest_digest': 'bf0a84c6daf8e77afdb84379ec3ae697f3fbffb2e3ace53eefc3dee4873434df',
          'sources': [{'category': 'positioning',
                       'excerpt': 'A synthetic refill brand.',
                       'family': 'guide',
                       'ingested_at': '2026-12-02T00:00:00Z',
                       'language': 'en',
                       'locator': 'identity/position',
                       'market': 'AE',
                       'observed_from': '2026-12-01',
                       'observed_to': '2026-12-01',
                       'owner': 'fixture-editor',
                       'policy_digest': 'bdf35dd620b5bf6aadaf6da0b0f40b01d0fcdeac9b47d48ee347dcc732213c26',
                       'predecessor': None,
                       'provenance_mode': 'synthetic_fixture',
                       'published_on': '2026-12-02',
                       'revision': 1,
                       'rights': 'synthetic_fixture',
                       'source_id': 'guide',
                       'valid_until_exclusive': '2027-05-30',
                       'digest': 'd303c2ecee60238477204ea1c90483ea3986c1ff01e90dc38bb50c36eded63f3',
                       'freshness_policy': {'basis': 'observation_end',
                                            'category': 'positioning',
                                            'jurisdiction': 'AE',
                                            'provenance_mode': 'synthetic_fixture',
                                            'revision': 1,
                                            'validity_days': 180},
                       'citation_url': '/brands/royal-fit-hub/research/sources/guide/revisions/1'}],
          'graph': [{'node': 'brand',
                     'capability': 'brand-intelligence',
                     'parents': [],
                     'actor_role': 'market-performance-analyst'}],
          'registry_revision': 'research-registry-v1',
          'adapter_revision': 'local-research-v1',
          'limits': {'max_nodes': 1,
                     'max_tokens': 5000,
                     'ttl_seconds': 3600,
                     'actual_spend_microusd': 0,
                     'max_attempts': 3,
                     'lease_seconds': 30,
                     'output_tokens': 512,
                     'tariff': 'fixture-usd-v1',
                     'retry_policy': 'bounded-exponential-v1'},
          'requires_human_authorization': True,
          'provenance_mode': 'synthetic_fixture',
          'schema': 'research-execution-v1',
          'tenant': 'pilot',
          'brand': 'royal-fit-hub',
          'brief_id': 'rb-x',
          'revision': 1},
 'digest': '6c860ae4404f47f03e6a7e617b4df867c022a4a4b6708b4eeccffe178e872543'}

BASE_GRANT = {'grant_id': 1,
 'brief_id': 'rb-x',
 'revision': 1,
 'actor': 'fixture-pilot-operator',
 'digest': '6c860ae4404f47f03e6a7e617b4df867c022a4a4b6708b4eeccffe178e872543',
 'manifest_digest': 'bf0a84c6daf8e77afdb84379ec3ae697f3fbffb2e3ace53eefc3dee4873434df',
 'budget': 5000,
 'issued': 1797322886,
 'expires': 1797326486,
 'state': 'active',
 'run': None,
 'provenance_mode': 'synthetic_fixture'}

BASE_HISTORY = {'items': [{'grant_id': 1,
            'revision': 1,
            'digest': '6c860ae4404f47f03e6a7e617b4df867c022a4a4b6708b4eeccffe178e872543',
            'issued': 1797322886,
            'expires': 1797326486,
            'run_id': 1,
            'status': 'succeeded'}],
 'next_before': None}

BASE_RUN = {'run': {'id': 1, 'grant_id': 1, 'status': 'succeeded', 'created': 1797322886, 'finished': 1797322887},
 'nodes': [{'run': 1,
            'name': 'brand',
            'task_id': None,
            'status': 'succeeded',
            'generation': 1,
            'available': 1797322887}],
 'attempts': [{'run': 1,
               'node': 'brand',
               'generation': 1,
               'deadline': 1797322917,
               'reserved': 823,
               'charged': 399,
               'input_tokens': 311,
               'output_tokens': 88,
               'estimated_microusd': 49,
               'status': 'success'}],
 'artifacts': [{'run': 1,
                'node': 'brand',
                'generation': 1,
                'content': '{"capability":"brand-intelligence","citations":[{"digest":"d303c2ecee60238477204ea1c90483ea3986c1ff01e90dc38bb50c36eded63f3","excerpt":"A '
                           'synthetic refill '
                           'brand.","locator":"identity/position","revision":1,"source_id":"guide"}],"evidence_gap":false,"format":"research-observations-v1","provenance_mode":"synthetic_fixture","review_state":"unreviewed"}',
                'digest': 'dfadcace3817e63c9f84531143ce96debbc2b13370e8d5b9ecfc7ddb09ca8d7a'}],
 'events': [{'seq': 1,
             'actor': 'fixture-pilot-operator',
             'run': 1,
             'node': None,
             'generation': None,
             'operation': 'start',
             'reason': 'running',
             'at': 1797322886},
            {'seq': 2,
             'actor': 'fixture-pilot-operator',
             'run': 1,
             'node': None,
             'generation': None,
             'operation': 'start',
             'reason': 'accepted',
             'at': 1797322886},
            {'seq': 3,
             'actor': 'fixture-pilot-operator',
             'run': 1,
             'node': None,
             'generation': None,
             'operation': 'start',
             'reason': 'accepted',
             'at': 1797322886},
            {'seq': 4,
             'actor': 'local-worker',
             'run': 1,
             'node': 'brand',
             'generation': 1,
             'operation': 'claim',
             'reason': 'leased',
             'at': 1797322887},
            {'seq': 5,
             'actor': 'local-worker',
             'run': 1,
             'node': 'brand',
             'generation': 1,
             'operation': 'settle',
             'reason': 'success',
             'at': 1797322887},
            {'seq': 6,
             'actor': 'local-worker',
             'run': 1,
             'node': None,
             'generation': None,
             'operation': 'finish',
             'reason': 'succeeded',
             'at': 1797322887}],
 'next_cursor': 6,
 'next_wake': None,
 'tariff': 'fixture-usd-v1',
 'actual_microusd': 0,
 'estimated_microusd': 49,
 'reserved_tokens': 0,
 'settled_tokens': 399,
 'unknown_attempts': 0,
 'ceiling': 5000,
 'provenance_mode': 'synthetic_fixture'}
BRAND = "royal-fit-hub"
KEYS = {c: f"{c}-{'0123456789abcdef' * 2}" for c in ("grant", "start", "revoke", "cancel")}  # server mints real ones


def _grant(base, **kw):
    g = copy.deepcopy(base)
    g.update(kw)
    return g


def running_run(base_run, events=20):
    """A run in progress: a retry pending, an attempt with unreported usage, an evidence gap, an unreadable artifact
    and a full audit page (so the pager offers the next page)."""
    r = copy.deepcopy(base_run)
    r["run"].update(status="running", finished=None)
    t0 = r["run"]["created"]
    r["nodes"] = [dict(r["nodes"][0], status="succeeded"),
                  dict(r["nodes"][0], name="competitors", status="retry_wait", generation=2, available=t0 + 3),
                  dict(r["nodes"][0], name="audience", status="running", generation=1, available=t0 + 1),
                  dict(r["nodes"][0], name="market", status="waiting", generation=0, available=None)]
    a0 = r["attempts"][0]
    r["attempts"] = [a0, dict(a0, node="competitors", generation=1, status="transient", input_tokens=None, output_tokens=None,
                              charged=a0["reserved"], estimated_microusd=0),
                     dict(a0, node="audience", generation=1, status="running", input_tokens=None, output_tokens=None, charged=0,
                          estimated_microusd=0)]
    gap = json.loads(r["artifacts"][0]["content"])
    gap.update(capability="audience-research", citations=[], evidence_gap=True)
    r["artifacts"] = [r["artifacts"][0],
                      dict(r["artifacts"][0], node="audience", content=json.dumps(gap, separators=(",", ":"), sort_keys=True),
                           digest="a" * 64),
                      dict(r["artifacts"][0], node="market", content="not-json", digest="b" * 64)]
    e0 = r["events"][0]
    r["events"] = [dict(e0, seq=i + 1, at=t0 + i, operation="claim" if i % 2 else "settle", reason="leased" if i % 2 else "success",
                        actor="local-worker", node="brand", generation=1) for i in range(events)]
    r["next_cursor"] = events
    r["next_wake"] = t0 + 3
    r["reserved_tokens"] = a0["reserved"]
    r["settled_tokens"] = a0["charged"] + a0["reserved"]
    r["unknown_attempts"] = 1
    return r


def states(base_plan=None, base_grant=None, base_history=None, base_run=None):
    """name → (view, kwargs without cat). The HTTP check passes live responses as the bases."""
    plan = base_plan or BASE_PLAN
    grant = base_grant or BASE_GRANT
    history = base_history or BASE_HISTORY
    run = base_run or BASE_RUN
    g = grant
    run_id = (g.get("run") or {}).get("id", 1)
    keys = {"start": KEYS["start"], "revoke": KEYS["revoke"]}
    no_sources = copy.deepcopy(plan)
    no_sources["plan"]["sources"] = []
    finished = copy.deepcopy(run)
    failed = copy.deepcopy(run)
    failed["run"]["status"] = "failed"
    failed["nodes"][0]["status"] = "failed"
    failed["attempts"][0].update(status="permanent")
    cancelled = copy.deepcopy(run)
    cancelled["run"]["status"] = "cancelled"
    cancelled["nodes"][0]["status"] = "cancelled"
    live = running_run(run)
    page2 = copy.deepcopy(live)
    page2["events"] = page2["events"][:5]
    page2["next_cursor"] = 25
    for i, e in enumerate(page2["events"]):
        e["seq"] = 21 + i
    two = copy.deepcopy(history)
    two["items"] = [dict(history["items"][0], grant_id=2, run_id=None, status=None)] + history["items"]
    paged = dict(copy.deepcopy(two), next_before=1)
    older = {"items": copy.deepcopy(history["items"]), "next_before": None}
    p = {"response": plan, "key": KEYS["grant"]}
    return {
        "plan": ("plan", p),
        "plan-confirm": ("plan", dict(p, refusal={"error": "confirmation_required", "field": "confirm"})),
        "plan-confirm-nofield": ("plan", dict(p, refusal={"error": "confirmation_required"})),
        "plan-budget": ("plan", dict(p, budget_value="0", refusal={"error": "invalid_budget", "field": "budget"})),
        "plan-stale": ("plan", dict(p, refusal={"error": "stale_preview", "field": None})),
        "plan-key-conflict": ("plan", dict(p, refusal={"error": "key_conflict", "field": None})),
        "plan-gap": ("plan", dict(p, response=no_sources)),
        "grant-active": ("grant", {"grant": _grant(g, state="active", run=None), "keys": keys}),
        "grant-authorized": ("grant", {"grant": _grant(g, state="active", run=None), "keys": keys, "note": "authorized"}),
        "grant-used-running": ("grant", {"grant": _grant(g, state="used", run={"id": run_id, "status": "running"}), "keys": keys}),
        "grant-used": ("grant", {"grant": _grant(g, state="used", run={"id": run_id, "status": "succeeded"}), "keys": keys}),
        "grant-revoked": ("grant", {"grant": _grant(g, state="revoked", run=None), "keys": keys, "note": "revoked"}),
        "grant-expired": ("grant", {"grant": _grant(g, state="expired", run=None), "keys": keys}),
        "grant-brief-changed": ("grant", {"grant": _grant(g, state="brief_changed", run=None), "keys": keys}),
        "grant-plan-changed": ("grant", {"grant": _grant(g, state="plan_changed", run=None), "keys": keys}),
        "grant-closed": ("grant", {"grant": _grant(g, state="revoked", run=None), "keys": keys, "refusal": {"error": "revoked", "field": None}}),
        "run": ("run", {"data": finished, "grant": g, "cancel_key": KEYS["cancel"]}),
        "run-running": ("run", {"data": live, "grant": g, "cancel_key": KEYS["cancel"], "note": "started", "limit": 20}),
        "run-audit-next": ("run", {"data": page2, "grant": g, "cancel_key": KEYS["cancel"], "cursor": 20, "limit": 20}),
        "run-failed": ("run", {"data": failed, "grant": g, "cancel_key": KEYS["cancel"]}),
        "run-cancelled": ("run", {"data": cancelled, "grant": g, "cancel_key": KEYS["cancel"], "note": "cancelled"}),
        "run-finished": ("run", {"data": finished, "grant": g, "cancel_key": KEYS["cancel"], "note": "finished"}),
        "grants": ("history", {"brief_id": g["brief_id"], "listing": two, "revision": g["revision"]}),
        "grants-paged": ("history", {"brief_id": g["brief_id"], "listing": paged, "revision": g["revision"]}),
        "grants-older": ("history", {"brief_id": g["brief_id"], "listing": older, "revision": g["revision"], "before": 2}),
        "grants-empty": ("history", {"brief_id": g["brief_id"], "listing": {"items": [], "next_before": None}, "revision": g["revision"]}),
    }
