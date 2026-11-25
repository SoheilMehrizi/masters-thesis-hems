"""Exercise P4.6 with synthetic residuals in a disposable local registry."""

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from secrets import token_bytes
from tempfile import TemporaryDirectory

from hems_sim.paths import ROOT
from hems_sim.twins.calibration import (Approval, CalibrationRegistry, CalibrationSample,
                                       ValidationPolicy, sign_approval)
from hems_sim.twins.operational import OperationalTwin
from hems_sim.twins.reference import INDOOR, ReferenceTwin
from hems_sim.twins.residuals import PredictionEvidence, ResidualEvidence
from hems_sim.twins.synchronization import Observation


def rejects(call, expected):
    try:
        call()
    except (ValueError, PermissionError) as error:
        assert expected in str(error), error
    else:
        raise AssertionError(f'Expected rejection: {expected}')


def sample(version, split, episode, episode_start, step, error):
    forecast = PredictionEvidence(episode, episode_start, 'operational_twin', version,
                                  'synthetic-complete-fixture', 'indoor_temperature_c', '°C',
                                  step, step, step, 'predicted', 20.0)
    observation = Observation(INDOOR, step + 1, step + 1, 20.0 + error, '°C')
    residual = ResidualEvidence(forecast.evidence_id, episode, forecast.quantity, '°C',
                                step, step + 1, 'computed', observation, error)
    return CalibrationSample(forecast, residual, split)


def run(directory):
    key = token_bytes(32)
    reviewer = 'synthetic-reviewer'
    registry = CalibrationRegistry(directory, verification_key=key, approvers=(reviewer,))
    observer = OperationalTwin(directory)
    reference = ReferenceTwin()
    frozen = reference.snapshot(0, ())
    baseline_reference = reference.predict_temperature(frozen)
    nominal = observer.active_version.version_id
    assert observer.activation() == (nominal, 0, 0)
    old_snapshot = observer.snapshot(24, ())

    training = [sample(nominal, 'fit', 'fit-fixture', 0, 20 + i, 1.0) for i in range(2)]
    validation = [sample(nominal, 'calibration', 'calibration-fixture', 30, 50 + i, value)
                  for i, value in enumerate((0.9, 1.1))]
    adverse = [sample(nominal, 'calibration', 'calibration-fixture', 30, 53 + i, value)
               for i, value in enumerate((-1.0, -1.2))]
    policy = ValidationPolicy(minimum_samples=2, minimum_mae_gain_c=0.5, maximum_error_c=0.2)
    rejects(lambda: registry.fit_thermal(training, decision_step=20), 'future')
    bad = replace(training[0], residual=replace(training[0].residual, prediction_id='wrong'))
    rejects(lambda: registry.fit_thermal([bad], decision_step=24), 'mismatched')
    candidate = registry.fit_thermal(training, decision_step=24)
    assert candidate.parameters.thermal_offset_c == 1.0 and observer.active_version.version_id == nominal
    assert registry.fit_thermal(reversed(training), decision_step=24) == candidate
    rejects(lambda: registry.validate_thermal(candidate.version_id, [replace(row, split='calibration')
                                                                   for row in training], policy,
                                              decision_step=60), 'overlaps')
    failure = registry.validate_thermal(candidate.version_id, adverse, policy, decision_step=60)
    passed = registry.validate_thermal(candidate.version_id, validation, policy, decision_step=60)
    assert passed.passed and not failure.passed and passed.candidate_mae_c < passed.baseline_mae_c
    assert observer.active_version.version_id == nominal

    def permit(kind, source, target, revision, report_id=None, issued=60, expires=65, actor=reviewer):
        return sign_approval(Approval(kind, actor, source, target, revision, report_id, issued, expires), key)

    approval = permit('promote', nominal, candidate.version_id, 0, passed.report_id)
    rejects(lambda: registry.promote(replace(approval, signature=''), decision_step=61), 'operator approval')
    rejects(lambda: registry.promote(approval, decision_step=66), 'operator approval')
    rejects(lambda: registry.promote(permit('promote', nominal, candidate.version_id, 0, passed.report_id,
                                            actor='unauthorized'), decision_step=61), 'operator approval')
    rejects(lambda: registry.promote(permit('promote', nominal, candidate.version_id, 0, failure.report_id),
                                     decision_step=61), 'passing current validation')
    rejects(lambda: registry.promote(permit('promote', nominal, nominal, 0, passed.report_id),
                                     decision_step=61), 'passing current validation')
    assert registry.audit_events() == () and observer.active_version.version_id == nominal

    def promote_once():
        try:
            assert registry.promote(approval, decision_step=61) == candidate
            return 'promoted'
        except PermissionError as error:
            assert 'stale' in str(error)
            return 'stale'

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: promote_once(), range(2))) == ['promoted', 'stale']
    assert observer.activation() == (candidate.version_id, 1, 61)
    rejects(lambda: observer.snapshot(60, ()), 'unavailable')
    rejects(lambda: observer.predict_temperature(old_snapshot), 'unavailable')
    assert observer.snapshot(61, ()).version_id == candidate.version_id
    assert observer.predict_temperature(old_snapshot, version_id=nominal).model_id == nominal
    rejects(lambda: registry.promote(approval, decision_step=62), 'stale')

    rollback = permit('rollback', candidate.version_id, nominal, 1, issued=62)
    rejects(lambda: registry.rollback(replace(rollback, signature=''), decision_step=63), 'operator approval')
    assert registry.rollback(rollback, decision_step=63).version_id == nominal
    assert observer.activation() == (nominal, 2, 63) and observer.snapshot(63, ()).version_id == nominal
    rejects(lambda: registry.promote(approval, decision_step=64), 'stale')
    restarted = CalibrationRegistry(directory, verification_key=key, approvers=(reviewer,))
    assert restarted.twin.activation() == observer.activation()
    assert reference.predict_temperature(frozen) == baseline_reference
    events = restarted.audit_events()
    assert [row['kind'] for row in events] == ['promote', 'rollback']
    # The receipts preserve authorization metadata without copying bearer permits.
    safe_events = [dict(row, approval={k: v for k, v in row['approval'].items() if k != 'signature'})
                   for row in events]
    return dict(candidate=dict(version_id=candidate.version_id, **asdict(candidate)),
                validation=dict(report_id=passed.report_id, **asdict(passed)),
                failed_validation=dict(report_id=failure.report_id, **asdict(failure)),
                events=safe_events, final_activation=observer.activation(),
                reference_unchanged=True)


def main():
    output = ROOT / 'outputs'
    output.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=output) as directory:
        result = run(directory)
    checks = ['eligible evidence and cutoff', 'order-independent fit', 'disjoint calibration data',
              'independent passing and failing reports', 'validation without activation',
              'approval signature and reviewer', 'expiry and report binding', 'transactional promotion',
              'historical version pinning', 'authorized rollback', 'stale approval after rollback',
              'restart persistence and frozen reference']
    (ROOT / 'reports/setup/twin_calibration_validation.json').write_text(
        json.dumps(dict(status='PASS', scope='synthetic thermal residuals, temporary registry', checks=checks,
                        **result), indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f'PASS {len(checks)} calibration lifecycle checks')


if __name__ == '__main__':
    main()
