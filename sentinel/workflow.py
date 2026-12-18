"""Diagnosis and policy planning. No mutating tools are exposed to the model."""
from typing import TypedDict
from agent import investigate


class State(TypedDict, total=False):
    report: dict
    plan: tuple
    guidance: str


def plan_for(cluster, i, status):
    if cluster.live:
        return ('observe', None)
    if hasattr(cluster, 'plan'):
        return cluster.plan(i, status)
    return ('reset lab fault', None)


def investigate_and_plan(cluster, i, rows, model='', graph=False):
    def diagnosis(state):
        return {'report': investigate(cluster, i, rows, model)}

    def planner(state):
        status = state['report']['evidence']['repeat']['status']
        action, source = plan_for(cluster, i, status)
        guide = {
            'observe': 'Read only. Inspect the cache server and local port.',
            'blocked': 'No safe automated action. Check peer health and checkpoint agreement.',
            'clear delay': 'Remove the injected delay and measure latency again.',
            'reset lab fault': 'Reset the lab fault and repeat both probes.',
        }
        if source is not None:
            guide[action] = (f'{action.capitalize()} using {cluster.names[source]}. '
                             'Only the lab checkpoint is copied. Restarting discards other keys.')
        return {'plan': (action, source), 'guidance': guide[action]}

    if graph:
        from langgraph.graph import StateGraph, START, END
        flow = StateGraph(State)
        flow.add_node('diagnosis', diagnosis)
        flow.add_node('planner', planner)
        flow.add_edge(START, 'diagnosis')
        flow.add_edge('diagnosis', 'planner')
        flow.add_edge('planner', END)
        state = flow.compile().invoke({'report': {}})
    else:
        state = diagnosis({})
        state.update(planner(state))
    return dict(**state['report'], plan=state['plan'], guidance=state['guidance'])
