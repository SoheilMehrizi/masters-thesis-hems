"""Fit, validate, authorize and activate isolated Operational Twin candidates."""

import hashlib
import hmac
import json
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass, replace
from math import isclose, isfinite
from pathlib import Path
from statistics import mean

from .operational import LIFECYCLE_FILE, OperationalTwin
from .reference import INDOOR
from .residuals import PredictionEvidence, ResidualEvidence, digest


@dataclass(frozen=True)
class CalibrationSample:
    prediction: PredictionEvidence
    residual: ResidualEvidence
    split: str


@dataclass(frozen=True)
class ValidationPolicy:
    minimum_samples: int
    minimum_mae_gain_c: float
    maximum_error_c: float

    def __post_init__(self):
        if (type(self.minimum_samples) is not int or self.minimum_samples < 1
                or not isfinite(self.minimum_mae_gain_c) or self.minimum_mae_gain_c <= 0
                or not isfinite(self.maximum_error_c) or self.maximum_error_c <= 0):
            raise ValueError('Invalid thermal validation policy')


@dataclass(frozen=True)
class ValidationReport:
    candidate_id: str
    base_version: str
    base_revision: int
    evaluated_step: int
    policy: ValidationPolicy
    evidence_ids: tuple[str, ...]
    baseline_mae_c: float
    candidate_mae_c: float
    candidate_max_error_c: float
    passed: bool

    @property
    def report_id(self):
        return digest(self)


@dataclass(frozen=True)
class Approval:
    action: str
    actor: str
    from_version: str
    to_version: str
    base_revision: int
    report_id: str | None
    issued_step: int
    expires_step: int
    signature: str = ''


def sign_approval(approval, signing_key):
    """Operator-side capability, separate from fitting and model inference."""
    if not isinstance(signing_key, bytes) or len(signing_key) < 32:
        raise ValueError('Approval requires a local signing key of at least 32 bytes')
    unsigned = digest(replace(approval, signature=''))
    return replace(approval, signature=hmac.new(signing_key, unsigned.encode(), hashlib.sha256).hexdigest())


def _samples(samples, *, mode, base, cutoff):
    data = tuple(samples)
    if not data or type(cutoff) is not int or cutoff < 0:
        raise ValueError('Calibration requires an eligible evidence cutoff and samples')
    keys = set()
    for sample in data:
        prediction, residual = sample.prediction, sample.residual
        observation = residual.observation
        key = (prediction.episode_id, prediction.target_step)
        if (sample.split != mode or key in keys or prediction.producer != 'operational_twin'
                or prediction.producer_version != base or prediction.quantity != 'indoor_temperature_c'
                or prediction.unit != '°C' or prediction.status != 'predicted'
                or not prediction.issued_step == prediction.captured_step == prediction.target_step
                or residual.status != 'computed' or residual.prediction_id != prediction.evidence_id
                or residual.episode_id != prediction.episode_id or residual.target_step != prediction.target_step
                or residual.quantity != prediction.quantity or residual.unit != prediction.unit
                or observation is None or observation.channel != INDOOR or observation.unit != '°C'
                or observation.source != 'controller_view' or observation.source_step != prediction.target_step + 1
                or not observation.source_step <= observation.available_at <= residual.evaluated_step <= cutoff
                or residual.observed_minus_predicted is None
                or not isclose(observation.value - prediction.value, residual.observed_minus_predicted, abs_tol=1e-9)):
            raise ValueError('Ineligible, duplicate, future, or mismatched calibration evidence')
        keys.add(key)
    return tuple(sorted(data, key=lambda sample: sample.residual.evidence_id))


class CalibrationRegistry:
    """Local transactional registry. Approval signatures are verified before activation."""

    def __init__(self, directory, *, verification_key, approvers):
        if not isinstance(verification_key, bytes) or len(verification_key) < 32 or not approvers:
            raise ValueError('Configure the local approval key and authorized reviewers')
        self._key = verification_key
        self._approvers = frozenset(approvers)
        root = Path(directory)
        root.mkdir(parents=True, exist_ok=True)
        self._db_path = root / LIFECYCLE_FILE
        self.twin = OperationalTwin(root)
        nominal = self.twin.nominal_version.version_id
        with self._transaction() as db:
            db.execute('CREATE TABLE IF NOT EXISTS activation (singleton INTEGER PRIMARY KEY CHECK(singleton=1), '
                       'nominal_id TEXT, active_id TEXT, revision INTEGER, step INTEGER)')
            db.execute('CREATE TABLE IF NOT EXISTS fits (candidate_id TEXT PRIMARY KEY, base_revision INTEGER, '
                       'episodes TEXT, target_steps TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS reports (id TEXT PRIMARY KEY, body TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS events (revision INTEGER PRIMARY KEY, kind TEXT, from_id TEXT, '
                       'to_id TEXT, step INTEGER, approval TEXT)')
            db.execute('INSERT OR IGNORE INTO activation VALUES (1, ?, ?, 0, 0)', (nominal, nominal))
            if db.execute('SELECT nominal_id FROM activation').fetchone()[0] != nominal:
                raise ValueError('Lifecycle registry belongs to a different nominal model')

    @contextmanager
    def _transaction(self):
        with closing(sqlite3.connect(self._db_path)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            yield db

    @staticmethod
    def _active(db):
        return db.execute('SELECT active_id, revision, step FROM activation WHERE singleton = 1').fetchone()

    def fit_thermal(self, samples, *, decision_step):
        with self._transaction() as db:
            active, revision, since = self._active(db)
            fitted = _samples(samples, mode='fit', base=active, cutoff=decision_step)
            if decision_step < since:
                raise ValueError('Calibration predates active model')
            parent = self.twin.version(active)
            correction = mean(row.residual.observed_minus_predicted for row in fitted)
            params = replace(parent.parameters, thermal_offset_c=parent.parameters.thermal_offset_c + correction)
            record = self.twin.create_candidate(params, evidence_ids=tuple(row.residual.evidence_id for row in fitted),
                                                decision_step=decision_step, parent_id=active)
            db.execute('INSERT OR IGNORE INTO fits VALUES (?, ?, ?, ?)',
                       (record.version_id, revision, json.dumps(sorted({row.prediction.episode_id for row in fitted})),
                        json.dumps(sorted({row.prediction.target_step for row in fitted}))))
            return record

    def validate_thermal(self, candidate_id, samples, policy, *, decision_step):
        with self._transaction() as db:
            active, revision, _ = self._active(db)
            candidate = self.twin.version(candidate_id)
            fit = db.execute('SELECT base_revision, episodes, target_steps FROM fits WHERE candidate_id = ?',
                             (candidate_id,)).fetchone()
            if not fit or fit[0] != revision or candidate.parent_id != active or decision_step < candidate.decision_step:
                raise ValueError('Candidate fit is missing, stale, or unavailable')
            examples = _samples(samples, mode='calibration', base=active, cutoff=decision_step)
            fitted_episodes, fitted_targets = (set(json.loads(value)) for value in fit[1:])
            if (any(row.prediction.episode_id in fitted_episodes or row.prediction.target_step in fitted_targets
                    for row in examples)
                    or set(candidate.evidence_ids) & {row.residual.evidence_id for row in examples}):
                raise ValueError('Calibration evidence overlaps fitting data')
            base = self.twin.version(active)
            offset = candidate.parameters.thermal_offset_c - base.parameters.thermal_offset_c
            initial = [row.residual.observed_minus_predicted for row in examples]
            candidate_errors = [abs(error - offset) for error in initial]
            baseline_mae, candidate_mae = mean(map(abs, initial)), mean(candidate_errors)
            worst = max(candidate_errors)
            passed = (len(examples) >= policy.minimum_samples and worst <= policy.maximum_error_c
                      and baseline_mae - candidate_mae >= policy.minimum_mae_gain_c)
            report = ValidationReport(candidate_id, active, revision, decision_step, policy,
                                      tuple(row.residual.evidence_id for row in examples), baseline_mae,
                                      candidate_mae, worst, passed)
            db.execute('INSERT OR IGNORE INTO reports VALUES (?, ?)', (report.report_id, json.dumps(asdict(report))))
            return report

    def promote(self, approval, *, decision_step):
        return self._change('promote', approval, decision_step)

    def rollback(self, approval, *, decision_step):
        return self._change('rollback', approval, decision_step)

    def _change(self, action, approval, step):
        expected = sign_approval(approval, self._key)
        if (approval.actor not in self._approvers or approval.action != action
                or not hmac.compare_digest(expected.signature, approval.signature)
                or any(type(value) is not int for value in (approval.issued_step, approval.expires_step,
                                                           approval.base_revision, step))
                or not approval.issued_step <= step <= approval.expires_step):
            raise PermissionError('Valid scoped operator approval required')
        with self._transaction() as db:
            active, revision, since = self._active(db)
            if (approval.from_version != active or approval.base_revision != revision or step < since
                    or approval.issued_step < since):
                raise PermissionError('Approval is stale for the active model')
            destination = self.twin.version(approval.to_version)
            if action == 'promote':
                raw = db.execute('SELECT body FROM reports WHERE id = ?', (approval.report_id,)).fetchone()
                if not raw:
                    raise ValueError('A passing validation report is required')
                body = json.loads(raw[0])
                body['policy'] = ValidationPolicy(**body['policy'])
                body['evidence_ids'] = tuple(body['evidence_ids'])
                report = ValidationReport(**body)
                if (not report.passed or report.report_id != approval.report_id or destination.parent_id != active
                        or report.candidate_id != destination.version_id or report.base_version != active
                        or report.base_revision != revision or report.evaluated_step > approval.issued_step):
                    raise ValueError('Approval does not match a passing current validation')
            elif approval.report_id is not None or self.twin.version(active).parent_id != destination.version_id:
                raise ValueError('Rollback must select the retained parent of the active version')
            db.execute('INSERT INTO events VALUES (?, ?, ?, ?, ?, ?)',
                       (revision + 1, action, active, destination.version_id, step, json.dumps(asdict(approval))))
            db.execute('UPDATE activation SET active_id = ?, revision = ?, step = ? WHERE singleton = 1',
                       (destination.version_id, revision + 1, step))
            return destination

    def audit_events(self):
        with closing(sqlite3.connect(self._db_path)) as db:
            return tuple(dict(revision=revision, kind=kind, from_id=source, to_id=target, step=step,
                              approval=json.loads(approval))
                         for revision, kind, source, target, step, approval in db.execute(
                             'SELECT revision, kind, from_id, to_id, step, approval FROM events ORDER BY revision'))
