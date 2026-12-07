from backend.graph.client import RelateGraphClient
from backend.graph.schema import NodeModel, RelationshipModel
from backend.simulation.engine import SimulationEngine


def test_agent_evidence_does_not_change_infrastructure_version(tmp_path):
    client = RelateGraphClient(str(tmp_path / 'context.relate'))
    try:
        client.add_node(NodeModel(id='SUB-X', name='Power', type='Substation'))
        client.add_node(NodeModel(id='WP-X', name='Water', type='WaterPump'))
        client.add_relationship(RelationshipModel(source_id='SUB-X', target_id='WP-X', type='POWERS'))
        nodes, edges = client.get_all_nodes(), client.get_all_relationships()
        before = SimulationEngine.graph_version_for(nodes, edges)
        trace = client.record_investigation({'query': 'Test', 'target_asset': {'id': 'SUB-X'},
                                             'evidence_chain': ['Power supplies water']})
        assert client.get_investigation(trace)['evidence']
        assert client.get_all_relationships() == edges
        assert before == SimulationEngine.graph_version_for(client.get_all_nodes(), client.get_all_relationships())
        assert before == SimulationEngine.graph_version_for(list(reversed(nodes)), list(reversed(edges)))
        changed = [dict(edge, is_active=False) for edge in edges]
        assert before != SimulationEngine.graph_version_for(nodes, changed)
    finally:
        client.close()
