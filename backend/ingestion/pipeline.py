"""
RippleCity Ingestion Pipeline
Parses JSON, CSV, structured infrastructure records, and unstructured text reports.
Extracts entities and relationships, detects conflicts, isolates uncertain inferences,
persists verified entities into Relate, and generates precision/recall/F1 metrics.
"""

import re
import csv
import io
import json
import logging
from typing import Dict, Any, List, Tuple, Optional, Set
from datetime import datetime, timezone

from backend.graph.schema import (
    InfrastructureType,
    OperationalStatus,
    RelationshipType,
    NodeModel,
    RelationshipModel,
    validate_relationship_integrity,
)
from backend.graph.client import RelateGraphClient

logger = logging.getLogger("ripplecity.ingestion")


class IngestionReport:
    """Structured report produced after ingesting data."""

    def __init__(self):
        self.timestamp = datetime.now(timezone.utc).isoformat()
        self.nodes_parsed = 0
        self.nodes_persisted = 0
        self.relationships_parsed = 0
        self.relationships_persisted = 0
        self.pending_inferred_relationships = 0
        self.conflicts_detected: List[Dict[str, Any]] = []
        self.errors: List[str] = []
        self.evaluation_metrics: Optional[Dict[str, float]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "nodes_parsed": self.nodes_parsed,
            "nodes_persisted": self.nodes_persisted,
            "relationships_parsed": self.relationships_parsed,
            "relationships_persisted": self.relationships_persisted,
            "pending_inferred_relationships": self.pending_inferred_relationships,
            "conflicts_count": len(self.conflicts_detected),
            "conflicts": self.conflicts_detected,
            "errors": self.errors,
            "metrics": self.evaluation_metrics
        }


class IngestionPipeline:
    """Multi-format infrastructure data ingestion and validation pipeline."""

    def __init__(self, graph_client: Optional[RelateGraphClient] = None):
        self.graph_client = graph_client

    # -------------------------------------------------------------
    # 1. JSON Ingestion
    # -------------------------------------------------------------
    def ingest_json(self, raw_json: str, auto_persist: bool = True) -> Tuple[List[NodeModel], List[RelationshipModel], IngestionReport]:
        report = IngestionReport()
        data = json.loads(raw_json)
        nodes: List[NodeModel] = []
        relationships: List[RelationshipModel] = []

        seen_node_ids: Dict[str, Dict[str, Any]] = {}

        for n_raw in data.get("nodes", []):
            report.nodes_parsed += 1
            nid = n_raw.get("id", "").strip().upper()
            if not nid:
                report.errors.append("Skipping node with missing ID")
                continue

            # Duplicate / Conflict detection
            if nid in seen_node_ids:
                prev = seen_node_ids[nid]
                if prev.get("type") != n_raw.get("type") or prev.get("capacity") != n_raw.get("capacity"):
                    report.conflicts_detected.append({
                        "node_id": nid,
                        "type": "PROPERTY_MISMATCH",
                        "existing": prev,
                        "new": n_raw
                    })
                continue

            seen_node_ids[nid] = n_raw
            try:
                # Normalize type
                ntype_str = n_raw.get("type", "PowerStation")
                ntype = None
                for t in InfrastructureType:
                    if t.value.lower() == ntype_str.lower() or t.name.lower() == ntype_str.lower():
                        ntype = t
                        break
                if not ntype:
                    ntype = InfrastructureType.POWER_STATION

                node_obj = NodeModel(
                    id=nid,
                    name=n_raw.get("name", f"Entity {nid}"),
                    type=ntype,
                    status=OperationalStatus(n_raw.get("status", "OPERATIONAL")),
                    capacity=float(n_raw.get("capacity", 100.0)),
                    demand=float(n_raw.get("demand", 80.0)),
                    lat=float(n_raw.get("lat", -1.286)),
                    lng=float(n_raw.get("lng", 36.817)),
                    criticality=float(n_raw.get("criticality", 0.5)),
                    has_backup=bool(n_raw.get("has_backup", False)),
                    backup_duration_minutes=float(n_raw.get("backup_duration_minutes", 0.0)),
                    backup_fuel_level=float(n_raw.get("backup_fuel_level", 1.0)),
                    failure_propagation_delay_minutes=float(n_raw.get("failure_propagation_delay_minutes", 15.0)),
                    service_threshold=float(n_raw.get("service_threshold", 0.6)),
                    population_served=int(n_raw.get("population_served", 0)),
                    district=n_raw.get("district"),
                    source=n_raw.get("source", "json_import"),
                    confidence=float(n_raw.get("confidence", 1.0))
                )
                nodes.append(node_obj)
            except Exception as e:
                report.errors.append(f"Failed to parse node {nid}: {e}")

        # Parse relationships
        for r_raw in data.get("relationships", []):
            report.relationships_parsed += 1
            sid = r_raw.get("source_id", "").strip().upper()
            tid = r_raw.get("target_id", "").strip().upper()
            rtype_str = r_raw.get("type", "CONNECTED_TO")

            rtype = None
            for rt in RelationshipType:
                if rt.value.lower() == rtype_str.lower() or rt.name.lower() == rtype_str.lower():
                    rtype = rt
                    break
            if not rtype:
                report.errors.append(f"Invalid relationship type '{rtype_str}'")
                continue

            conf = float(r_raw.get("confidence", 1.0))
            is_inferred = conf < 0.9 or r_raw.get("status") == "PENDING_REVIEW"
            status = "PENDING_REVIEW" if is_inferred else "ACCEPTED"

            if is_inferred:
                report.pending_inferred_relationships += 1

            rel_obj = RelationshipModel(
                source_id=sid,
                target_id=tid,
                type=rtype,
                capacity=float(r_raw.get("capacity", 100.0)),
                flow=float(r_raw.get("flow", 80.0)),
                propagation_delay_minutes=float(r_raw.get("propagation_delay_minutes", 0.0)),
                redundancy_level=int(r_raw.get("redundancy_level", 1)),
                is_active=bool(r_raw.get("is_active", True)),
                source=r_raw.get("source", "json_import"),
                confidence=conf,
                status=status
            )
            relationships.append(rel_obj)

        if auto_persist and self.graph_client:
            self._persist_accepted(nodes, relationships, report)

        return nodes, relationships, report

    # -------------------------------------------------------------
    # 2. CSV Ingestion
    # -------------------------------------------------------------
    def ingest_csv(self, nodes_csv_text: str, rels_csv_text: Optional[str] = None, auto_persist: bool = True) -> Tuple[List[NodeModel], List[RelationshipModel], IngestionReport]:
        report = IngestionReport()
        nodes: List[NodeModel] = []
        relationships: List[RelationshipModel] = []

        reader = csv.DictReader(io.StringIO(nodes_csv_text.strip()))
        for row in reader:
            report.nodes_parsed += 1
            nid = row.get("id", "").strip().upper()
            if not nid:
                continue

            ntype_raw = row.get("type", "PowerStation").strip()
            ntype = None
            for t in InfrastructureType:
                if t.value.lower() == ntype_raw.lower() or t.name.lower() == ntype_raw.lower():
                    ntype = t
                    break
            if not ntype:
                ntype = InfrastructureType.POWER_STATION

            node_obj = NodeModel(
                id=nid,
                name=row.get("name", nid),
                type=ntype,
                status=OperationalStatus(row.get("status", "OPERATIONAL")),
                capacity=float(row.get("capacity", 100.0)),
                demand=float(row.get("demand", 80.0)),
                lat=float(row.get("lat", -1.286)),
                lng=float(row.get("lng", 36.817)),
                criticality=float(row.get("criticality", 0.5)),
                has_backup=row.get("has_backup", "false").lower() in ("true", "1", "yes"),
                backup_duration_minutes=float(row.get("backup_duration_minutes", 0.0)),
                backup_fuel_level=float(row.get("backup_fuel_level", 1.0)),
                failure_propagation_delay_minutes=float(row.get("failure_propagation_delay_minutes", 15.0)),
                service_threshold=float(row.get("service_threshold", 0.6)),
                population_served=int(row.get("population_served", 0)),
                district=row.get("district"),
                source="csv_import",
                confidence=1.0
            )
            nodes.append(node_obj)

        if rels_csv_text:
            rel_reader = csv.DictReader(io.StringIO(rels_csv_text.strip()))
            for row in rel_reader:
                report.relationships_parsed += 1
                sid = row.get("source_id", "").strip().upper()
                tid = row.get("target_id", "").strip().upper()
                rtype_raw = row.get("type", "CONNECTED_TO").strip()

                rtype = None
                for rt in RelationshipType:
                    if rt.value.lower() == rtype_raw.lower() or rt.name.lower() == rtype_raw.lower():
                        rtype = rt
                        break
                if not rtype:
                    continue

                conf = float(row.get("confidence", 1.0))
                status = "ACCEPTED" if conf >= 0.9 else "PENDING_REVIEW"
                if status == "PENDING_REVIEW":
                    report.pending_inferred_relationships += 1

                rel_obj = RelationshipModel(
                    source_id=sid,
                    target_id=tid,
                    type=rtype,
                    capacity=float(row.get("capacity", 100.0)),
                    flow=float(row.get("flow", 80.0)),
                    propagation_delay_minutes=float(row.get("propagation_delay_minutes", 0.0)),
                    redundancy_level=int(row.get("redundancy_level", 1)),
                    is_active=row.get("is_active", "true").lower() in ("true", "1", "yes"),
                    source="csv_import",
                    confidence=conf,
                    status=status
                )
                relationships.append(rel_obj)

        if auto_persist and self.graph_client:
            self._persist_accepted(nodes, relationships, report)

        return nodes, relationships, report

    # -------------------------------------------------------------
    # 3. Semi-Structured & Text Report Ingestion (NLP / Rule-based)
    # -------------------------------------------------------------
    def ingest_text_report(self, text: str, auto_persist: bool = True) -> Tuple[List[NodeModel], List[RelationshipModel], IngestionReport]:
        """
        Extracts infrastructure entities and dependency relations from textual engineering reports.
        Explicit statements produce verified relations (confidence 1.0).
        Uncertain or inferred statements produce pending relations (confidence 0.65).
        """
        report = IngestionReport()
        nodes: Dict[str, NodeModel] = {}
        relationships: List[RelationshipModel] = []

        # Regex patterns for common infrastructure entities
        # e.g. "Substation SUB-04", "Hospital H-02", "Water Pump WP-03"
        entity_pattern = re.compile(
            r"\b(Substation|Power Station|Transformer|Water Pump|Water Treatment Plant|Reservoir|Hospital|Emergency Facility|Telecom Tower|Generator)\s+([A-Z0-9\-]+)",
            re.IGNORECASE
        )

        type_map = {
            "substation": InfrastructureType.SUBSTATION,
            "power station": InfrastructureType.POWER_STATION,
            "transformer": InfrastructureType.TRANSFORMER,
            "water pump": InfrastructureType.WATER_PUMP,
            "water treatment plant": InfrastructureType.WATER_TREATMENT_PLANT,
            "reservoir": InfrastructureType.WATER_RESERVOIR,
            "hospital": InfrastructureType.HOSPITAL,
            "emergency facility": InfrastructureType.EMERGENCY_FACILITY,
            "telecom tower": InfrastructureType.TELECOM_TOWER,
            "generator": InfrastructureType.BACKUP_GENERATOR
        }

        # 1. Extract entities mentioned
        for match in entity_pattern.finditer(text):
            etype_str, eid = match.group(1).lower(), match.group(2).upper()
            ntype = type_map.get(etype_str, InfrastructureType.SUBSTATION)
            if eid not in nodes:
                nodes[eid] = NodeModel(
                    id=eid,
                    name=f"{match.group(1)} {eid}",
                    type=ntype,
                    status=OperationalStatus.OPERATIONAL,
                    capacity=100.0,
                    demand=80.0,
                    source="text_report_nlp",
                    confidence=0.95
                )
                report.nodes_parsed += 1

        # 2. Extract explicit relationships using known node IDs and context verbs
        # Sentence-by-sentence parsing
        sentences = re.split(r"[\n\.\;]", text)
        for sent in sentences:
            sent_str = sent.strip()
            if not sent_str:
                continue

            # Check if sentence has known power verbs
            is_power = bool(re.search(r"\b(powers|feeds power to|supplies electricity to|energizes|receives power from)\b", sent_str, re.IGNORECASE))
            is_water = bool(re.search(r"\b(supplies water to|feeds water to|pumps water to|receives water from)\b", sent_str, re.IGNORECASE))
            is_inferred = bool(re.search(r"\b(likely|possibly|believed to|might)\b", sent_str, re.IGNORECASE))

            # Find all node IDs in this sentence in order
            found_ids = [nid for nid in nodes.keys() if re.search(r"\b" + re.escape(nid) + r"\b", sent_str)]
            # Preserve order of appearance in sentence
            found_ids.sort(key=lambda nid: sent_str.find(nid))

            if len(found_ids) >= 2:
                # Determine direction: "receives from" reverses source and target
                is_reversed = bool(re.search(r"\breceives (?:power|water) from\b", sent_str, re.IGNORECASE))
                first_id = found_ids[0]
                other_ids = found_ids[1:]

                for target_candidate in other_ids:
                    sid = target_candidate if is_reversed else first_id
                    tid = first_id if is_reversed else target_candidate

                    if is_inferred:
                        report.relationships_parsed += 1
                        report.pending_inferred_relationships += 1
                        relationships.append(RelationshipModel(
                            source_id=sid,
                            target_id=tid,
                            type=RelationshipType.DEPENDS_ON,
                            source="text_report_inferred",
                            confidence=0.65,
                            status="PENDING_REVIEW"
                        ))
                    elif is_power:
                        report.relationships_parsed += 1
                        relationships.append(RelationshipModel(
                            source_id=sid,
                            target_id=tid,
                            type=RelationshipType.POWERS,
                            source="text_report_explicit",
                            confidence=1.0,
                            status="ACCEPTED"
                        ))
                    elif is_water:
                        report.relationships_parsed += 1
                        relationships.append(RelationshipModel(
                            source_id=sid,
                            target_id=tid,
                            type=RelationshipType.SUPPLIES_WATER_TO,
                            source="text_report_explicit",
                            confidence=1.0,
                            status="ACCEPTED"
                        ))

        node_list = list(nodes.values())
        if auto_persist and self.graph_client:
            self._persist_accepted(node_list, relationships, report)

        return node_list, relationships, report

    # -------------------------------------------------------------
    # 4. Persistence & Review Helpers
    # -------------------------------------------------------------
    def _persist_accepted(self, nodes: List[NodeModel], relationships: List[RelationshipModel], report: IngestionReport):
        if not self.graph_client:
            return

        for n in nodes:
            try:
                self.graph_client.add_node(n)
                report.nodes_persisted += 1
            except Exception as e:
                report.errors.append(f"Failed to persist node {n.id}: {e}")

        for r in relationships:
            # Rule: NEVER automatically promote uncertain relationships to the trusted graph
            if r.status != "ACCEPTED" or r.confidence < 0.9:
                continue

            try:
                ok, msg = self.graph_client.add_relationship(r, validate_domain=True)
                if ok:
                    report.relationships_persisted += 1
                else:
                    report.errors.append(f"Skipped relationship {r.source_id}->{r.target_id}: {msg}")
            except Exception as e:
                report.errors.append(f"Failed to persist relationship: {e}")

    # -------------------------------------------------------------
    # 5. Scientific Extraction Evaluation (Precision, Recall, F1)
    # -------------------------------------------------------------
    @staticmethod
    def evaluate_extraction(
        extracted_rels: List[RelationshipModel],
        ground_truth_rels: List[Tuple[str, str, str]]
    ) -> Dict[str, float]:
        """
        Computes Precision, Recall, and F1 score against a set of ground truth triples.
        Triple format: (source_id, rel_type, target_id)
        """
        extracted_set: Set[Tuple[str, str, str]] = set()
        for r in extracted_rels:
            # Only count accepted / high confidence extractions
            if r.status == "ACCEPTED" and r.confidence >= 0.8:
                extracted_set.add((r.source_id, r.type.value, r.target_id))

        ground_set = set(ground_truth_rels)

        true_positives = len(extracted_set.intersection(ground_set))
        false_positives = len(extracted_set - ground_set)
        false_negatives = len(ground_set - extracted_set)

        precision = true_positives / (true_positives + false_positives) if (true_positives + false_positives) > 0 else 0.0
        recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) > 0 else 0.0
        f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0

        return {
            "true_positives": true_positives,
            "false_positives": false_positives,
            "false_negatives": false_negatives,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1_score": round(f1, 4)
        }
