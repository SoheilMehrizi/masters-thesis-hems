"""Restartable LangGraph workflow for independently reset simulator jobs."""

from pathlib import Path
from typing import TypedDict

from hems_sim.paths import ROOT


class JobState(TypedDict, total=False):
    manifest: dict
    approved: bool
    result: dict


def run_checkpointed(job, execute, *, checkpoint_path=None):
    from langchain_core.runnables import RunnableLambda
    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.graph import END, START, StateGraph
    from langgraph.types import Command, interrupt

    def authorization(state):
        if state['manifest'].get('require_approval') and not state['approved']:
            if interrupt({'reason': 'simulator_approval_required'}) is not True:
                raise ValueError('Approval was not granted')
        return {'approved': True}

    def run(state):
        return {'result': execute(state['manifest'])}

    path = Path(checkpoint_path or ROOT / 'outputs/platform/checkpoints.sqlite')
    path.parent.mkdir(parents=True, exist_ok=True)
    graph = StateGraph(JobState)
    graph.add_node('authorization', authorization)
    graph.add_node('simulate', RunnableLambda(run))
    graph.add_edge(START, 'authorization')
    graph.add_edge('authorization', 'simulate')
    graph.add_edge('simulate', END)
    config = {'configurable': {'thread_id': job['id']}}
    with SqliteSaver.from_conn_string(str(path)) as checkpointer:
        workflow = graph.compile(checkpointer=checkpointer)
        saved = workflow.get_state(config)
        if 'result' in saved.values:
            return saved.values['result']
        paused = any(task.interrupts for task in saved.tasks)
        if paused and not job['approved']:
            return None
        payload = (Command(resume=True) if paused else None if saved.next else
                   {'manifest': job['manifest'], 'approved': job['approved']})
        result = workflow.invoke(payload, config)
        return result.get('result')
