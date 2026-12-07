"""
Unit and Grounding Tests for AI Incident Investigator
Verifies tool execution, evidence retrieval, traceability, and zero fabrication guardrails.
"""

import tempfile
import os
import shutil
import pytest

from backend.graph.client import RelateGraphClient
from backend.ingestion.synthetic_generator import generate_synthetic_city
from backend.agents.investigator import IncidentInvestigator, ToolRegistry


@pytest.fixture(scope="module")
def persistent_graph_client():
    temp_dir = tempfile.mkdtemp(prefix="investigator_test_")
    db_file = os.path.join(temp_dir, "investigator_city.relate")
    client = RelateGraphClient(db_path=db_file)
    client.init_schema()

    # Seed city data
    city = generate_synthetic_city(num_nodes=160, seed=42)
    client.import_graph(city)

    yield client

    client.close()
    shutil.rmtree(temp_dir, ignore_errors=True)


def test_investigator_tools(persistent_graph_client):
    tools = ToolRegistry(persistent_graph_client)

    # 1. Node details
    node_sub = tools.get_node_details("SUB-04")
    assert node_sub["id"] == "SUB-04"
    assert node_sub["type"] == "Substation"
    assert node_sub["capacity"] == 250.0

    # 2. Dependency tracing
    deps = tools.trace_dependencies("SUB-04", depth=2)
    assert len(deps["downstream_dependencies"]) > 0
    downstream_ids = [d["target_id"] for d in deps["downstream_dependencies"]]
    assert "WP-03" in downstream_ids or any("WP-03" in str(d["path"]) for d in deps["downstream_dependencies"])

    # 3. Deterministic simulation tool
    sim_res = tools.run_simulation("SUB-04", duration_hours=4.0)
    assert sim_res["events_count"] > 0
    assert len(sim_res["timeline_ticks"]) == 17  # 0 to 240 at 15m steps = 17 ticks

    # 4. Plan evaluation tool
    evals = tools.evaluate_recovery_plans("SUB-04", duration_hours=4.0)
    assert len(evals) == 4
    assert any(e["strategy_type"] == "RAPID_SWITCH" for e in evals)


def test_investigator_grounded_investigation(persistent_graph_client):
    investigator = IncidentInvestigator(persistent_graph_client)

    prompt = "What happens if Substation S-04 fails for six hours, and how can we prevent hospitals from losing water?"
    result = investigator.investigate(prompt, duration_hours=6.0)

    assert result.target_asset["id"] == "SUB-04"
    assert len(result.cascading_consequences) > 0
    assert len(result.evidence_chain) >= 4
    assert len(result.strategy_comparisons) == 4

    # Verify the 4 questions are explicitly answered in the synthesized explanation
    expl = result.synthesized_explanation
    assert "1. What failed?" in expl
    assert "2. What else will be affected, and why?" in expl
    assert "3. What can we do about it?" in expl
    assert "4. How do we know the proposed intervention actually improves the outcome?" in expl

    # Grounding check: verify that WP-03 and H-02 are correctly cited
    assert "WP-03" in expl
    assert "H-02" in expl
    assert "30 minutes" in expl or "30m" in expl
    assert "Relate" in expl
