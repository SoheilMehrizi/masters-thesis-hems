"""Typed, versioned graph metadata for downstream consumers."""

from dataclasses import dataclass, replace
from hashlib import sha256
import json

from hems_sim.paths import ROOT


@dataclass(frozen=True)
class Node:
    id: str
    group: str
    phase: int
    access: str
    unit: str | None = None


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    lag: int
    mechanism: str
    condition: str | None = None
    evidence: str | None = None
    uncertainty: str = 'unquantified'


@dataclass(frozen=True)
class GraphMetadata:
    version: str
    metadata_version: str
    sha256: str
    interval_hours: int
    nodes: tuple[Node, ...]
    edges: tuple[Edge, ...]
    persistent_nodes: tuple[str, ...]


def load_graph(path=ROOT / 'configs/simulation/causal_graph_structure_v1.json'):
    raw = path.read_bytes()
    data = json.loads(raw)
    units = {
        'grid_exchange': 'kWh/interval', 'settled_meter': 'kWh/interval', 'energy_cost': 'currency',
        'battery_energy': 'kWh', 'ev_energy': 'kWh', 'temperature': 'degC',
        'battery_usable_capacity': 'kWh', 'battery_efficiency': 'fraction',
        'ev_arrival_energy': 'kWh', 'ev_charge_limit': 'kW', 'ev_delivery': 'kWh/interval',
        'pv_generation': 'kWh/interval', 'non_ev_net': 'kWh/interval', 'shared_limit': 'kW',
    }
    nodes = tuple(Node(**node, unit=units.get(node['id'])) for node in data['nodes'])
    by_id = {node.id: node for node in nodes}
    if (len(by_id) != len(nodes) or any(node.group not in data['groups'] for node in nodes)
            or not set(data['persistent_nodes']) <= by_id.keys()):
        raise ValueError('Invalid graph nodes or persistence declaration')
    witnesses = {
        ('grid_exchange', 'settled_meter'): 'reports/setup/energy_balance_validation.json',
        ('ev_charge_limit', 'ev_delivery'): 'reports/setup/isolated_probe_validation.json',
    }
    edges = tuple(Edge(source, item['to'], item['lag'], item['mechanism'], item.get('condition'),
                       witnesses.get((source, item['to'])),
                       'fixture_scope_only' if (source, item['to']) in witnesses else 'unquantified')
                  for item in data['edge_sets'] for source in item['from'])
    if len({(edge.source, edge.target, edge.lag) for edge in edges}) != len(edges):
        raise ValueError('Duplicate causal edge')
    for edge in edges:
        if (edge.source not in by_id or edge.target not in by_id or not edge.mechanism or edge.lag not in (0, 1)
                or by_id[edge.source].access == 'evaluator_only'
                or (edge.lag == 0 and by_id[edge.source].phase >= by_id[edge.target].phase)):
            raise ValueError('Invalid causal edge, temporal order or evaluator boundary')
    return GraphMetadata(data['version'], 'causal-dashboard-metadata-v1', sha256(raw).hexdigest(), data['interval_hours'],
                         nodes, edges, tuple(data['persistent_nodes']))


def public_graph():
    graph = load_graph()
    nodes = tuple(node for node in graph.nodes if node.access != 'evaluator_only')
    public_ids = {node.id for node in nodes}
    return replace(graph, nodes=nodes,
                   edges=tuple(edge for edge in graph.edges
                               if edge.source in public_ids and edge.target in public_ids),
                   persistent_nodes=tuple(node for node in graph.persistent_nodes if node in public_ids))
