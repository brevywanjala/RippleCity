"""
Unit and Scientific Validation Tests for Ingestion Pipeline
Verifies multi-format parsing (JSON, CSV, unstructured text), conflict detection,
isolation of uncertain inferences, and precision/recall/F1 evaluation against ground truth.
"""

import json
import pytest

from backend.ingestion.pipeline import IngestionPipeline, IngestionReport
from backend.graph.schema import InfrastructureType, RelationshipType
from backend.graph.client import RelateGraphClient


def test_json_ingestion_with_conflicts_and_uncertainty():
    pipeline = IngestionPipeline(graph_client=None)

    sample_json = json.dumps({
        "nodes": [
            {"id": "SUB-01", "name": "Substation 1", "type": "Substation", "capacity": 200.0},
            {"id": "WP-01", "name": "Pump 1", "type": "WaterPump", "capacity": 100.0},
            # Duplicate ID with conflicting capacity
            {"id": "SUB-01", "name": "Substation 1 Duplicate", "type": "Substation", "capacity": 999.0}
        ],
        "relationships": [
            {"source_id": "SUB-01", "target_id": "WP-01", "type": "POWERS", "confidence": 1.0, "status": "ACCEPTED"},
            {"source_id": "SUB-01", "target_id": "WP-02", "type": "POWERS", "confidence": 0.6, "status": "PENDING_REVIEW"}
        ]
    })

    nodes, rels, report = pipeline.ingest_json(sample_json, auto_persist=False)

    assert len(nodes) == 2  # duplicate SUB-01 ignored
    assert len(rels) == 2
    assert report.nodes_parsed == 3
    assert len(report.conflicts_detected) == 1
    assert report.conflicts_detected[0]["type"] == "PROPERTY_MISMATCH"
    assert report.pending_inferred_relationships == 1
    assert rels[1].status == "PENDING_REVIEW"


def test_csv_ingestion():
    pipeline = IngestionPipeline(graph_client=None)

    nodes_csv = """id,name,type,capacity,demand,has_backup,backup_duration_minutes
SUB-04,Westport Substation,Substation,250.0,200.0,false,0.0
WP-03,Westport Lift Pump,WaterPump,180.0,120.0,true,30.0
H-02,St. Jude Hospital,Hospital,500.0,350.0,true,180.0
"""
    rels_csv = """source_id,target_id,type,capacity,flow,confidence
SUB-04,WP-03,POWERS,25.0,15.0,1.0
WP-03,H-02,SUPPLIES_WATER_TO,60.0,35.0,1.0
SUB-04,H-02,POWERS,10.0,5.0,0.5
"""

    nodes, rels, report = pipeline.ingest_csv(nodes_csv, rels_csv, auto_persist=False)

    assert len(nodes) == 3
    assert len(rels) == 3
    assert nodes[1].has_backup is True
    assert nodes[1].backup_duration_minutes == 30.0
    assert report.pending_inferred_relationships == 1  # 0.5 confidence relation marked PENDING_REVIEW


def test_text_report_ingestion_and_f1_score():
    """
    Evaluates extraction precision, recall, and F1 on a synthetic engineering inspection report.
    """
    pipeline = IngestionPipeline(graph_client=None)

    report_text = """
    MUNICIPAL ENGINEERING SURVEY REPORT - SECTOR 4
    During the site inspection of Westport Utility Sector:
    - Substation SUB-04 powers Water Pump WP-03 and Transformer TR-02.
    - Water Pump WP-03 supplies water to Hospital H-02.
    - Power Station PS-01 feeds power to Substation SUB-04.
    - Substation SUB-04 possibly feeds Emergency Facility EM-02.
    - Substation SUB-02 powers Hospital H-01.
    """

    # Ground truth relationships that should be extracted
    ground_truth = [
        ("SUB-04", "POWERS", "WP-03"),
        ("SUB-04", "POWERS", "TR-02"),
        ("WP-03", "SUPPLIES_WATER_TO", "H-02"),
        ("PS-01", "POWERS", "SUB-04"),
        ("SUB-02", "POWERS", "H-01")
    ]

    nodes, rels, report = pipeline.ingest_text_report(report_text, auto_persist=False)

    # Calculate metrics
    metrics = IngestionPipeline.evaluate_extraction(rels, ground_truth)
    print("Ingestion evaluation metrics:", metrics)

    assert metrics["precision"] >= 0.90, f"Precision was {metrics['precision']}, expected >= 0.90"
    assert metrics["recall"] >= 0.80, f"Recall was {metrics['recall']}, expected >= 0.80"
    assert metrics["f1_score"] >= 0.85, f"F1 was {metrics['f1_score']}, expected >= 0.85"

    # Verify that the uncertain "possibly feeds" was quarantined as PENDING_REVIEW
    uncertain_rels = [r for r in rels if r.status == "PENDING_REVIEW"]
    assert len(uncertain_rels) >= 1
    assert any(r.target_id == "EM-02" for r in uncertain_rels)
