"""PostgreSQL job persistence. Only public manifests and simulator results enter this queue."""

from pathlib import Path
from uuid import uuid4

from psycopg import connect
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from hems_sim.paths import ROOT


class QueueConflict(ValueError):
    """The proposed mutation conflicts with a saved job."""


class PostgresQueue:
    def __init__(self, dsn):
        self._dsn = dsn

    def migrate(self, path: Path = ROOT / 'environments/platform/001_runs.sql'):
        with connect(self._dsn) as db:
            db.execute("SELECT pg_advisory_xact_lock(73001)")
            db.execute(path.read_text(encoding='utf-8'))

    def enqueue(self, key, manifest, *, normalize=None):
        with connect(self._dsn, row_factory=dict_row) as db:
            db.execute("INSERT INTO hems_runtime.runs (id,request_key,manifest,state) VALUES (%s,%s,%s,'queued') "
                       "ON CONFLICT (request_key) DO NOTHING", (uuid4().hex, key, Jsonb(manifest)))
            row = db.execute('SELECT id,manifest,state,result FROM hems_runtime.runs WHERE request_key=%s',
                             (key,)).fetchone()
            saved, proposed = row['manifest'], manifest
            if normalize is not None:
                saved, proposed = normalize(saved), normalize(proposed)
            if saved != proposed:
                raise QueueConflict('Idempotency key is already bound to another manifest')
            return row

    def read(self, run_id):
        with connect(self._dsn, row_factory=dict_row) as db:
            return db.execute('SELECT id,manifest,state,result FROM hems_runtime.runs WHERE id=%s',
                              (run_id,)).fetchone()

    def list_runs(self, limit=50):
        with connect(self._dsn, row_factory=dict_row) as db:
            return db.execute(
                'SELECT id,manifest,state FROM hems_runtime.runs '
                'ORDER BY created_at DESC,id DESC LIMIT %s', (limit,)).fetchall()

    def ready(self):
        with connect(self._dsn) as db:
            db.execute('SELECT 1 FROM hems_runtime.runs LIMIT 1')
        return True

    def comparison(self, condition):
        with connect(self._dsn, row_factory=dict_row) as db:
            return db.execute("""
                SELECT manifest->>'topology' AS topology, count(*) AS submitted,
                    count(*) FILTER (WHERE state='completed') AS completed,
                    count(*) FILTER (WHERE state='failed') AS failed,
                    count(*) FILTER (WHERE state='cancelled') AS cancelled,
                    count(*) FILTER (WHERE state NOT IN ('completed','failed','cancelled')) AS pending,
                    count(*) FILTER (WHERE state='completed' AND result->>'verified_ev_fixture'='true') AS verified,
                    count(*) FILTER (WHERE state='completed' AND result->>'status'='fallback') AS fallback
                FROM hems_runtime.runs
                WHERE manifest->>'fixture'='isolated_ev_v1' AND manifest->>'condition'=%s
                  AND manifest->>'call_budget'='5' AND manifest->>'preference' IS NULL
                  AND coalesce(manifest->>'variant','core')='core'
                  AND coalesce(manifest->>'provider','scripted')='scripted'
                GROUP BY manifest->>'topology' ORDER BY topology
                """, (condition,)).fetchall()

    def development_results(self):
        with connect(self._dsn, row_factory=dict_row) as db:
            return db.execute("""
                SELECT id, state, manifest->'development'->>'scenario' AS scenario,
                       result->>'method' AS method, result->'metrics' AS metrics
                FROM hems_runtime.runs
                WHERE manifest->>'fixture'='rule_based_development_v1'
                ORDER BY created_at DESC,id DESC
                """).fetchall()

    def cancel(self, run_id):
        with connect(self._dsn) as db:
            result = db.execute("UPDATE hems_runtime.runs SET state='cancelled',lease_until=NULL "
                                "WHERE id=%s AND state IN ('queued','running','awaiting_approval')",
                                (run_id,))
            return bool(result.rowcount)

    def claim(self):
        attempt = uuid4().hex
        with connect(self._dsn, row_factory=dict_row) as db:
            # Expired workers may be replaced. Each run owns an isolated
            # simulator copy, and only its current attempt can publish.
            return db.execute("""
                WITH next AS (
                    SELECT id FROM hems_runtime.runs
                    WHERE state='queued' OR (state='running' AND lease_until <= now())
                    ORDER BY created_at,id FOR UPDATE SKIP LOCKED LIMIT 1
                )
                UPDATE hems_runtime.runs AS queue
                SET state='running', attempt=%s, lease_until=now()+interval '10 minutes'
                FROM next WHERE queue.id=next.id
                RETURNING queue.id, queue.manifest, queue.attempt, queue.approved
                """, (attempt,)).fetchone()

    def pause(self, run_id, attempt):
        with connect(self._dsn) as db:
            return bool(db.execute("UPDATE hems_runtime.runs SET state='awaiting_approval',lease_until=NULL "
                                   "WHERE id=%s AND attempt=%s AND state='running' AND lease_until>now()",
                                   (run_id, attempt)).rowcount)

    def approve(self, run_id):
        with connect(self._dsn) as db:
            return bool(db.execute("UPDATE hems_runtime.runs SET state='queued',approved=true "
                                   "WHERE id=%s AND state='awaiting_approval'", (run_id,)).rowcount)

    def finish(self, run_id, attempt, *, success, result):
        with connect(self._dsn) as db:
            row = db.execute("UPDATE hems_runtime.runs SET state=%s,result=%s,lease_until=NULL "
                             "WHERE id=%s AND state='running' AND attempt=%s AND lease_until>now()",
                             ('completed' if success else 'failed', Jsonb(result), run_id, attempt))
            return bool(row.rowcount)
