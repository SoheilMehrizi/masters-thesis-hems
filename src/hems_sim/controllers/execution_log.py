"""Durable dispatch claims and separate acknowledgement and observation records."""

from contextlib import closing
from dataclasses import dataclass
import sqlite3
from math import isfinite

from hems_sim.diagnosis.joint_filter import digest

from .intervention import Operation, Stop, authorize_dispatch, validate_structure
from .mpc_validation import TOLERANCE


@dataclass(frozen=True)
class DispatchId:
    episode_id: str
    plan_id: str
    step_id: str

    def values(self):
        values = self.episode_id, self.plan_id, self.step_id
        if not all(isinstance(value, str) and value for value in values):
            raise ValueError('A dispatch needs episode, plan and step IDs')
        return values


class ExecutionLog:
    """Claim before sending; a crash after the claim requires reconciliation."""

    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS dispatch ('
                       'episode TEXT, plan TEXT, step TEXT, payload_id TEXT NOT NULL, '
                       'acknowledgement TEXT, verification TEXT, PRIMARY KEY (episode, plan, step))')
            db.execute('CREATE TABLE IF NOT EXISTS execution_plan ('
                       'episode TEXT, plan TEXT, digest TEXT NOT NULL, PRIMARY KEY (episode, plan))')
            if 'cutoff' not in {row[1] for row in db.execute('PRAGMA table_info(dispatch)')}:
                db.execute('ALTER TABLE dispatch ADD COLUMN cutoff INTEGER')
            index = db.execute("SELECT sql FROM sqlite_master WHERE type='index' AND name='dispatch_episode_cutoff'").fetchone()
            if index is not None and 'acknowledgement' not in index[0]:
                db.execute('DROP INDEX dispatch_episode_cutoff')
            db.execute('CREATE UNIQUE INDEX IF NOT EXISTS dispatch_episode_cutoff '
                       "ON dispatch(episode, cutoff) WHERE cutoff IS NOT NULL AND (acknowledgement IS NULL OR acknowledgement != 'rejected')")

    def bind_plan(self, plan):
        fingerprint = digest(plan)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('INSERT OR IGNORE INTO execution_plan VALUES (?, ?, ?)',
                       (plan.episode_id, plan.plan_id, fingerprint))
            row = db.execute('SELECT digest FROM execution_plan WHERE episode=? AND plan=?',
                             (plan.episode_id, plan.plan_id)).fetchone()
            if row[0] != fingerprint:
                raise ValueError('Plan ID reused for a different plan')

    def status(self, dispatch_id):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute('SELECT acknowledgement, verification FROM dispatch '
                             'WHERE episode=? AND plan=? AND step=?', dispatch_id.values()).fetchone()
        return None if row is None else row[1] or row[0] or 'reconciliation_required'

    def request_matches(self, dispatch_id, request):
        with closing(sqlite3.connect(self.path)) as db:
            payload_id, _, _ = self._read(db, dispatch_id.values())
        return payload_id.startswith(digest(request) + ':')

    def payload_id(self, dispatch_id):
        """Return the exact immutable claim identity for trace exports."""
        with closing(sqlite3.connect(self.path)) as db:
            return self._read(db, dispatch_id.values())[0]

    def cutoff(self, dispatch_id):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute('SELECT cutoff FROM dispatch WHERE episode=? AND plan=? AND step=?',
                             dispatch_id.values()).fetchone()
        return None if row is None else row[0]

    def claim(self, dispatch_id, payload_id, *, cutoff=None):
        if not isinstance(payload_id, str) or not payload_id:
            raise ValueError('Expected the validated payload identity')
        if cutoff is not None and (type(cutoff) is not int or cutoff < 0):
            raise ValueError('Expected a nonnegative dispatch cutoff')
        key = dispatch_id.values()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if cutoff is not None:
                prior = db.execute('SELECT plan,step FROM dispatch WHERE episode=? AND cutoff=? '
                                   "AND (acknowledgement IS NULL OR acknowledgement != 'rejected')",
                                   (dispatch_id.episode_id, cutoff)).fetchone()
                if prior is not None and prior != (dispatch_id.plan_id, dispatch_id.step_id):
                    raise ValueError('Episode cutoff already claimed by another plan or step')
                existing_key = db.execute('SELECT 1 FROM dispatch WHERE episode=? AND plan=? AND step=?', key).fetchone()
                latest = db.execute('SELECT max(cutoff) FROM dispatch WHERE episode=? '
                                    "AND (acknowledgement IS NULL OR acknowledgement != 'rejected')", (dispatch_id.episode_id,)).fetchone()[0]
                if existing_key is None and latest is not None and cutoff < latest:
                    raise ValueError('Stale dispatch cutoff predates another command')
            inserted = db.execute('INSERT OR IGNORE INTO dispatch '
                                  '(episode, plan, step, payload_id, cutoff) VALUES (?, ?, ?, ?, ?)',
                                  (*key, payload_id, cutoff)).rowcount
            if inserted:
                return 'claimed'
            existing, acknowledgement, verification = self._read(db, key)
            if existing != payload_id:
                raise ValueError('Dispatch ID reused for a different payload')
            return verification or acknowledgement or 'reconciliation_required'

    @staticmethod
    def _read(db, key):
        row = db.execute('SELECT payload_id, acknowledgement, verification FROM dispatch '
                         'WHERE episode=? AND plan=? AND step=?', key).fetchone()
        if row is None:
            raise ValueError('Dispatch was never claimed')
        return row

    def acknowledge(self, dispatch_id, outcome):
        if outcome not in ('accepted', 'rejected'):
            raise ValueError('Expected a definite delivery acknowledgement')
        self._record(dispatch_id, outcome, verification=False)

    def verify(self, dispatch_id, outcome):
        if outcome not in ('verified', 'failed_verification'):
            raise ValueError('Expected a definite observed outcome')
        self._record(dispatch_id, outcome, verification=True)

    def _record(self, dispatch_id, outcome, *, verification):
        key = dispatch_id.values()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            _, acknowledged, verified = self._read(db, key)
            if verification and acknowledged != 'accepted':
                raise ValueError('Observation verification requires acknowledged execution')
            existing = verified if verification else acknowledged
            if existing is not None and existing != outcome:
                raise ValueError('Conflicting outcome for the same dispatch')
            column = 'verification' if verification else 'acknowledgement'
            db.execute(f'UPDATE dispatch SET {column}=? WHERE episode=? AND plan=? AND step=?', (outcome, *key))


@dataclass(frozen=True)
class DispatchPayload:
    cutoff: int
    schema: str
    evidence_id: str
    commands: tuple[tuple[str, float], ...]


def _execute(log, plan, request, schedule, *, episode_id, evidence_id, allowed_actions, deliver, advance):
    reason = validate_structure(plan, episode_id=episode_id, preference_version=request.preference_version,
                                evidence_id=evidence_id, cutoff=request.step)
    if reason:
        return reason
    log.bind_plan(plan)
    steps = {step.step_id: step for step in plan.steps}
    step = plan.steps[0]
    if advance:
        while (status := log.status(DispatchId(episode_id, plan.plan_id, step.step_id))) is not None:
            branch = next_branch(step, status)
            if branch is None:
                return status
            if isinstance(branch, Stop):
                return branch.value
            if status in ('verified', 'failed_verification'):
                previous_cutoff = log.cutoff(DispatchId(episode_id, plan.plan_id, step.step_id))
                if previous_cutoff is None:
                    return 'reconciliation_required'
                if request.step < previous_cutoff + 1:
                    return 'observation_boundary_mismatch'
            step = steps[branch]
    if step.operation is not Operation.RESCHEDULE:
        return 'unsupported_dispatch_step'
    commands, reason = authorize_dispatch(request, schedule, allowed_actions=allowed_actions)
    if reason:
        return reason
    payload = DispatchPayload(request.step, 'normalized-citylearn-commands-v1', evidence_id,
                              tuple(sorted(commands.items())))
    key = DispatchId(episode_id, plan.plan_id, step.step_id)
    status = log.claim(key, digest(request) + ':' + digest(payload), cutoff=request.step)
    if status != 'claimed':
        return status
    try:
        acknowledgement = deliver(key, payload)
    except (OSError, TimeoutError):
        return 'reconciliation_required'
    if acknowledgement not in ('accepted', 'rejected'):
        return 'reconciliation_required'
    log.acknowledge(key, acknowledgement)
    return acknowledgement


def execute_entry_schedule(log, plan, request, schedule, **context):
    """Authorize the entry step and record its delivery outcome."""
    return _execute(log, plan, request, schedule, advance=False, **context)


def resume_schedule(log, plan, request, schedule, **context):
    """Consume recorded verified or rejected branches before authorizing a next step."""
    return _execute(log, plan, request, schedule, advance=True, **context)


def next_branch(step, status):
    """Select a configured branch only after a definitive observed or failed outcome."""
    if status == 'verified':
        return step.on_success
    if status in ('rejected', 'failed_verification'):
        return step.on_failure
    return None


def verify_interval(log, dispatch_id, request, *, observed_step, temperature_c=None, ev_energy_kwh=None):
    """Verify the first interval at its actual settled boundary."""
    if not log.request_matches(dispatch_id, request):
        return 'verification_request_mismatch'
    if type(observed_step) is not int or observed_step != request.step + 1:
        return 'observation_boundary_mismatch'
    band = request.comfort[1]
    ev_due = request.ev_deadline == observed_step
    if ((band is not None and (temperature_c is None or not isfinite(temperature_c)))
            or (ev_due and (ev_energy_kwh is None or not isfinite(ev_energy_kwh)))):
        return 'awaiting_observation'
    within = band is None or band[0] - TOLERANCE <= temperature_c <= band[1] + TOLERANCE
    ev_met = not ev_due or request.ev_target_kwh - TOLERANCE <= ev_energy_kwh <= request.model.ev_kwh + TOLERANCE
    outcome = 'verified' if within and ev_met else 'failed_verification'
    log.verify(dispatch_id, outcome)
    return outcome
