"""
Persistence and Restart Recovery Test Suite
Validates that graph nodes and relationships in Relate DB survive process restarts and store reloads.
"""

import os
import shutil
import tempfile
import pytest

from backend.graph.client import RelateGraphClient
from backend.graph.schema import (
    InfrastructureType,
    OperationalStatus,
    RelationshipType,
    NodeModel,
    RelationshipModel,
)


def test_relate_persistence_across_restart():
    """
    Mandatory Acceptance Test:
    1. Start the graph store.
    2. Insert a new hospital node.
    3. Connect the hospital to a water pump.
    4. Confirm the relationship exists.
    5. Stop the application completely (close client).
    6. Restart using the existing persisted store.
    7. Query the graph again.
    8. Confirm that both the node and relationship survived.
    """
    temp_dir = tempfile.mkdtemp(prefix="ripplecity_persist_test_")
    db_file = os.path.join(temp_dir, "test_store.relate")

    try:
        # Step 1: Open store
        client1 = RelateGraphClient(db_path=db_file)
        client1.init_schema()

        # Step 2: Insert hospital node and water pump node
        pump = NodeModel(
            id="WP-TEST-99",
            name="Emergency Aux Pump 99",
            type=InfrastructureType.WATER_PUMP,
            status=OperationalStatus.OPERATIONAL,
            capacity=150.0,
            demand=100.0,
            criticality=0.8
        )
        hosp = NodeModel(
            id="H-TEST-42",
            name="St. Jude Memorial Hospital",
            type=InfrastructureType.HOSPITAL,
            status=OperationalStatus.OPERATIONAL,
            capacity=500.0,
            demand=350.0,
            criticality=0.95
        )
        assert client1.add_node(pump) is True
        assert client1.add_node(hosp) is True

        # Step 3: Connect water pump -> supplies water to -> hospital
        rel = RelationshipModel(
            source_id="WP-TEST-99",
            target_id="H-TEST-42",
            type=RelationshipType.SUPPLIES_WATER_TO,
            capacity=120.0,
            flow=95.0,
            source="acceptance_test",
            confidence=1.0
        )
        success, msg = client1.add_relationship(rel)
        assert success is True, f"Failed to add relationship: {msg}"

        # Step 4: Confirm relationship exists before shutdown
        rels_before = client1.get_all_relationships()
        matching_before = [r for r in rels_before if r["source_id"] == "WP-TEST-99" and r["target_id"] == "H-TEST-42"]
        assert len(matching_before) == 1
        assert matching_before[0]["type"] == "SUPPLIES_WATER_TO"
        assert matching_before[0]["capacity"] == 120.0

        # Step 5: Stop the application completely
        client1.close()
        del client1

        # Step 6: Restart using the existing persisted store
        client2 = RelateGraphClient(db_path=db_file)

        # Step 7: Query the graph again
        retrieved_pump = client2.get_node("WP-TEST-99")
        retrieved_hosp = client2.get_node("H-TEST-42")
        rels_after = client2.get_all_relationships()

        # Step 8: Confirm both nodes and the relationship survived
        assert retrieved_pump is not None, "Water pump node failed to survive restart!"
        assert retrieved_pump["name"] == "Emergency Aux Pump 99"
        assert retrieved_pump["capacity"] == 150.0

        assert retrieved_hosp is not None, "Hospital node failed to survive restart!"
        assert retrieved_hosp["name"] == "St. Jude Memorial Hospital"
        assert retrieved_hosp["criticality"] == 0.95

        matching_after = [r for r in rels_after if r["source_id"] == "WP-TEST-99" and r["target_id"] == "H-TEST-42"]
        assert len(matching_after) == 1, "Relationship failed to survive restart!"
        assert matching_after[0]["type"] == "SUPPLIES_WATER_TO"
        assert matching_after[0]["capacity"] == 120.0
        assert matching_after[0]["source"] == "acceptance_test"

        # Traversal check after restart
        neighbors = client2.get_neighbors("H-TEST-42")
        assert len(neighbors["upstream_suppliers"]) == 1
        assert neighbors["upstream_suppliers"][0]["id"] == "WP-TEST-99"

        client2.close()

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
