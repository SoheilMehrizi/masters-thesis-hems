"""Host worker that runs the pinned CityLearn environment."""

import os
from time import sleep

from hems_sim.controllers.agent_workflow import Topology
from hems_sim.experiments.coordination_runtime import run_ev_coordination

from .queue import PostgresQueue
from .api import StoredManifest
from .model_profiles import endpoint, profile_version
from hems_sim.controllers.model_protocol import ProviderError
from .workflow import run_checkpointed


def work_once(queue, *, checkpoint_path=None):
    job = queue.claim()
    if job is None:
        return False

    def execute(record):
        manifest = StoredManifest.model_validate(record)
        if manifest.fixture == 'rule_based_development_v1':
            from .development import run_development
            return run_development(manifest.development.scenario)
        gain = manifest.preference.ev_gain_kwh if manifest.preference is not None else .5
        model_provider = None
        if manifest.provider == 'gapgpt':
            try:
                profile = manifest.provider_profile
                if not profile or profile['version'] != profile_version(profile['settings']):
                    raise ProviderError('Model configuration version is invalid')
                provider = endpoint(profile['settings'])
            except (ProviderError, KeyError):
                return {'status': 'fallback', 'reason': 'provider_unavailable', 'delivery_attempts': 0}
            from langchain_core.runnables import RunnableLambda

            model = RunnableLambda(lambda request: provider(*request))

            def model_provider(prompt, body):
                return model.invoke((prompt, body))

        return run_ev_coordination(Topology(manifest.topology), condition=manifest.condition,
                                   call_budget=manifest.call_budget, ev_gain_kwh=gain, variant=manifest.variant,
                                   model_provider=model_provider)

    try:
        result = run_checkpointed(job, execute, checkpoint_path=checkpoint_path)
    except Exception as error:
        # Retain the failure state without exporting credentials, paths,
        # provider content or private evaluator fields.
        queue.finish(job['id'], job['attempt'], success=False, result={'error_type': type(error).__name__})
    else:
        if result is None:
            queue.pause(job['id'], job['attempt'])
        else:
            queue.finish(job['id'], job['attempt'], success=True, result=result)
    return True


def main():
    queue = PostgresQueue(os.environ['HEMS_PLATFORM_DSN'])
    while True:
        if not work_once(queue):
            sleep(1)


if __name__ == '__main__':
    main()
