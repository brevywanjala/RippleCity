"""
RippleCity Deterministic Cascading Failure Simulation Engine
Evaluates multi-utility infrastructure cascading failures over time using graph topology,
redundancy checks, backup durations, capacity thresholds, and propagation delays.
Guarantees 100% deterministic replay from identical initial states.
"""

import copy
import hashlib
import json
import logging
from typing import Dict, Any, List, Optional, Set, Tuple
from datetime import datetime, timezone

from backend.graph.schema import (
    InfrastructureType,
    OperationalStatus,
    RelationshipType,
    NodeModel,
    RelationshipModel,
)

logger = logging.getLogger("ripplecity.simulation")


class SimulationEvent:
    """Represents a discrete status transition or threshold crossing event in the simulation."""

    def __init__(
        self,
        time_minutes: float,
        node_id: str,
        node_name: str,
        node_type: str,
        previous_status: str,
        new_status: str,
        reason: str,
        evidence_chain: List[str]
    ):
        self.time_minutes = time_minutes
        self.node_id = node_id
        self.node_name = node_name
        self.node_type = node_type
        self.previous_status = previous_status
        self.new_status = new_status
        self.reason = reason
        self.evidence_chain = evidence_chain

    def to_dict(self) -> Dict[str, Any]:
        return {
            "time_minutes": self.time_minutes,
            "node_id": self.node_id,
            "node_name": self.node_name,
            "node_type": self.node_type,
            "previous_status": self.previous_status,
            "new_status": self.new_status,
            "reason": self.reason,
            "evidence_chain": self.evidence_chain
        }


class NodeSimState:
    """Dynamic simulation state for a single infrastructure component."""

    def __init__(self, node_data: Dict[str, Any]):
        self.id: str = node_data["id"]
        self.name: str = node_data.get("name", self.id)
        self.type: str = node_data.get("type", "Unknown")
        self.status: OperationalStatus = OperationalStatus(node_data.get("status", "OPERATIONAL"))
        self.capacity: float = float(node_data.get("capacity", 100.0))
        self.demand: float = float(node_data.get("demand", 80.0))
        self.criticality: float = float(node_data.get("criticality", 0.5))
        self.has_backup: bool = bool(node_data.get("has_backup", False))
        self.backup_duration_minutes: float = float(node_data.get("backup_duration_minutes", 0.0))
        self.backup_fuel_level: float = float(node_data.get("backup_fuel_level", 1.0))
        self.failure_propagation_delay_minutes: float = float(node_data.get("failure_propagation_delay_minutes", 15.0))
        self.service_threshold: float = float(node_data.get("service_threshold", 0.6))
        self.population_served: int = int(node_data.get("population_served", 0))
        self.district: Optional[str] = node_data.get("district")
        self.lat: float = float(node_data.get("lat", -1.286))
        self.lng: float = float(node_data.get("lng", 36.817))

        # Dynamic runtime attributes
        self.backup_active: bool = False
        self.backup_minutes_left: float = self.backup_duration_minutes * self.backup_fuel_level
        # Buffer storage for hospitals (e.g. 60 min internal water tank reserve)
        self.water_buffer_minutes_left: float = 60.0 if self.type == InfrastructureType.HOSPITAL.value else 0.0
        self.power_in_ratio: float = 1.0
        self.water_in_ratio: float = 1.0
        self.last_state_change_minute: float = 0.0
        self.manual_override: bool = False
        self.evidence: List[str] = []

    def to_snapshot(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "status": self.status.value,
            "power_in_ratio": round(self.power_in_ratio, 2),
            "water_in_ratio": round(self.water_in_ratio, 2),
            "backup_active": self.backup_active,
            "backup_minutes_left": round(self.backup_minutes_left, 1),
            "water_buffer_minutes_left": round(self.water_buffer_minutes_left, 1),
            "population_served": self.population_served if self.status in [OperationalStatus.FAILED, OperationalStatus.AT_RISK, OperationalStatus.DEGRADED] else 0
        }


class SimulationScenario:
    """Defines a failure and recovery simulation scenario."""

    def __init__(
        self,
        name: str = "Infrastructure Incident",
        description: str = "",
        duration_hours: float = 6.0,
        time_step_minutes: float = 15.0,
        initial_failures: Optional[List[Dict[str, Any]]] = None,
        interventions: Optional[List[Dict[str, Any]]] = None
    ):
        self.name = name
        self.description = description
        self.duration_hours = duration_hours
        self.time_step_minutes = time_step_minutes
        # List of {"node_id": str, "fail_at_minute": float, "duration_minutes": float}
        self.initial_failures = initial_failures or []
        # List of {"node_id": str, "action": str, "apply_at_minute": float, "params": dict}
        self.interventions = interventions or []


class SimulationEngine:
    """Deterministic simulation engine for cascade propagation and recovery evaluation."""

    def __init__(self, nodes: List[Dict[str, Any]], relationships: List[Dict[str, Any]]):
        self.raw_nodes = sorted(nodes, key=lambda node: node["id"])
        self.raw_relationships = sorted(
            relationships,
            key=lambda rel: (rel["source_id"], rel["target_id"], rel["type"], not rel.get("is_active", True)),
        )
        self._build_graph_indices()

    def _build_graph_indices(self):
        """Indexes relationships by source and target for rapid deterministic lookup."""
        self.power_suppliers: Dict[str, List[Dict[str, Any]]] = {}
        self.water_suppliers: Dict[str, List[Dict[str, Any]]] = {}
        self.backup_links: Dict[str, List[Dict[str, Any]]] = {}
        self.connected_links: Dict[str, List[Dict[str, Any]]] = {}

        for r in self.raw_relationships:
            if not r.get("is_active", True):
                continue
            sid = r["source_id"]
            tid = r["target_id"]
            rtype = r["type"]

            if rtype == RelationshipType.POWERS.value:
                self.power_suppliers.setdefault(tid, []).append(r)
            elif rtype == RelationshipType.SUPPLIES_WATER_TO.value:
                self.water_suppliers.setdefault(tid, []).append(r)
            elif rtype == RelationshipType.HAS_BACKUP.value:
                self.backup_links.setdefault(sid, []).append(r)
            elif rtype == RelationshipType.CONNECTED_TO.value:
                self.connected_links.setdefault(sid, []).append(r)
                self.connected_links.setdefault(tid, []).append(r)

    @staticmethod
    def graph_version_for(nodes: List[Dict[str, Any]], relationships: List[Dict[str, Any]]) -> str:
        # Database traversal order is not part of the modeled city state.
        canonical = lambda value: json.dumps(value, sort_keys=True, default=str)
        return hashlib.sha256(json.dumps(
            {"nodes": sorted(nodes, key=canonical), "relationships": sorted(relationships, key=canonical)},
            sort_keys=True, separators=(",", ":"), default=str,
        ).encode("utf-8")).hexdigest()

    def run(self, scenario: SimulationScenario) -> Dict[str, Any]:
        """Executes deterministic time-stepped simulation."""
        # Initialize node states
        states: Dict[str, NodeSimState] = {
            n["id"]: NodeSimState(n) for n in self.raw_nodes
        }

        step = int(scenario.time_step_minutes)
        if step <= 0 or float(step) != float(scenario.time_step_minutes):
            raise ValueError("Simulation timestep must be a positive whole number of minutes")
        total_minutes = int(scenario.duration_hours * 60)
        if total_minutes <= 0:
            raise ValueError("Simulation duration must include at least one minute")

        timeline_ticks: List[Dict[str, Any]] = []
        events: List[SimulationEvent] = []

        # Track applied interventions and failures to ensure none are missed due to step boundaries
        applied_failure_indices: Set[int] = set()
        applied_intervention_indices: Set[int] = set()
        active_tie_lines: Dict[str, Dict[str, Any]] = {}

        current_minute = 0
        while current_minute <= total_minutes:
            # 1. Apply any pending initial failures whose time has arrived
            for f_idx, f in enumerate(scenario.initial_failures):
                if f_idx not in applied_failure_indices and current_minute >= float(f.get("fail_at_minute", 0.0)):
                    applied_failure_indices.add(f_idx)
                    nid = f["node_id"]
                    if nid in states:
                        st = states[nid]
                        prev_st = st.status.value
                        st.status = OperationalStatus.FAILED
                        st.manual_override = True
                        ev = SimulationEvent(
                            time_minutes=float(current_minute),
                            node_id=nid,
                            node_name=st.name,
                            node_type=st.type,
                            previous_status=prev_st,
                            new_status=OperationalStatus.FAILED.value,
                            reason=f"Scenario trigger: Primary failure initiated at t={current_minute}m",
                            evidence_chain=[f"Direct scenario intervention on node {nid}"]
                        )
                        events.append(ev)

            # 2. Apply any pending recovery interventions whose time has arrived
            for itv_idx, itv in enumerate(scenario.interventions):
                if itv_idx not in applied_intervention_indices and current_minute >= float(itv.get("apply_at_minute", 0.0)):
                    applied_intervention_indices.add(itv_idx)
                    nid = itv.get("node_id")
                    action = itv.get("action", "")
                    params = itv.get("params", {})
                    if nid and nid in states:
                        st = states[nid]
                        prev_st = st.status.value
                        if action == "SWITCH_TIE_LINE":
                            candidates = []
                            for link in self.connected_links.get(nid, []):
                                other_id = link["target_id"] if link["source_id"] == nid else link["source_id"]
                                other_state = states.get(other_id)
                                if (st.type == InfrastructureType.SUBSTATION.value
                                        and other_state and other_state.type == InfrastructureType.SUBSTATION.value
                                        and link.get("is_active", True)
                                        and other_state.status == OperationalStatus.OPERATIONAL
                                        and float(link.get("capacity", 0.0)) > 0.0):
                                    candidates.append((other_id, link))
                            if candidates:
                                source_id, link = sorted(candidates, key=lambda item: item[0])[0]
                                active_tie_lines[nid] = {"source_id": source_id, "link": link}
                                st.status = OperationalStatus.RECOVERING
                                st.manual_override = False
                                st.power_in_ratio = 1.0
                                ratio = min(1.0, float(link.get("capacity", 0.0)) / max(st.demand, 1.0))
                                reason = (f"Intervention: switched {source_id} → {nid} tie-line; "
                                          f"capacity serves {ratio:.0%} of demand")
                                evidence = [f"CONNECTED_TO {source_id} → {nid}",
                                            f"tie capacity {link.get('capacity', 0):g} / demand {st.demand:g}"]
                            else:
                                reason = "Tie-line switch rejected: no active connected source has sufficient capacity and operational status"
                                evidence = [f"No eligible CONNECTED_TO source for {nid}"]
                            events.append(SimulationEvent(float(current_minute), nid, st.name, st.type,
                                                          prev_st, st.status.value, reason, evidence))
                        elif action == "RESTORE_POWER":
                            st.status = OperationalStatus.RECOVERING
                            st.manual_override = False
                            st.power_in_ratio = 1.0
                            events.append(SimulationEvent(
                                time_minutes=float(current_minute),
                                node_id=nid,
                                node_name=st.name,
                                node_type=st.type,
                                previous_status=prev_st,
                                new_status=OperationalStatus.RECOVERING.value,
                                reason=f"Intervention: {action} applied ({params.get('description', '')})",
                                evidence_chain=[f"Recovery action: {action}"]
                            ))
                        elif action == "ACTIVATE_BACKUP_FUEL":
                            st.backup_active = True
                            st.backup_minutes_left += float(params.get("refuel_minutes", 180.0))
                            if st.status in [OperationalStatus.FAILED, OperationalStatus.AT_RISK]:
                                st.status = OperationalStatus.RECOVERING
                            events.append(SimulationEvent(
                                time_minutes=float(current_minute),
                                node_id=nid,
                                node_name=st.name,
                                node_type=st.type,
                                previous_status=prev_st,
                                new_status=st.status.value,
                                reason=f"Intervention: Refueled backup system with +{params.get('refuel_minutes', 180.0)}m capacity",
                                evidence_chain=[f"Emergency refuel on node {nid}"]
                            ))
                        elif action == "REROUTE_WATER":
                            st.water_in_ratio = 1.0
                            if st.status in [OperationalStatus.AT_RISK, OperationalStatus.DEGRADED]:
                                st.status = OperationalStatus.RECOVERING
                            events.append(SimulationEvent(
                                time_minutes=float(current_minute),
                                node_id=nid,
                                node_name=st.name,
                                node_type=st.type,
                                previous_status=prev_st,
                                new_status=st.status.value,
                                reason=f"Intervention: Water rerouted from auxiliary bypass",
                                evidence_chain=[f"Water supply restored to {nid}"]
                            ))

            # 3. Deterministic Cascade Propagation Step
            self._propagate_tick(states, step, current_minute, events, active_tie_lines)

            # 4. Record Snapshot for Timeline Playback
            tick_snapshot = {
                "minute": current_minute,
                "node_states": {nid: s.to_snapshot() for nid, s in states.items()},
                "summary": self._compute_summary(states)
            }
            timeline_ticks.append(tick_snapshot)

            current_minute += step

        # Final outcome aggregation
        final_summary = self._compute_summary(states)

        serialized_events = [e.to_dict() for e in events]
        graph_version = self.graph_version_for(self.raw_nodes, self.raw_relationships)
        scenario_payload = {
            "name": scenario.name, "duration_hours": scenario.duration_hours,
            "time_step_minutes": scenario.time_step_minutes,
            "initial_failures": scenario.initial_failures, "interventions": scenario.interventions,
            "graph_version": graph_version,
        }
        scenario_id = hashlib.sha256(json.dumps(
            scenario_payload, sort_keys=True, separators=(",", ":"), default=str,
        ).encode("utf-8")).hexdigest()[:24]
        event_ids_by_node: Dict[str, List[str]] = {}
        adverse_event_by_node: Dict[str, str] = {}
        for index, event in enumerate(serialized_events):
            event_id = f"{scenario_id}:E{index:05d}"
            upstream_sources = {rel["source_id"] for rel in self.raw_relationships
                                if rel.get("is_active", True) and rel.get("target_id") == event["node_id"]}
            triggering = []
            if event["new_status"] in {OperationalStatus.FAILED.value, OperationalStatus.DEGRADED.value,
                                        OperationalStatus.AT_RISK.value}:
                for source_id in sorted(upstream_sources):
                    upstream_event = adverse_event_by_node.get(source_id)
                    if upstream_event:
                        triggering.append(upstream_event)
            input_state = {
                "node_id": event["node_id"],
                "status_before": event["previous_status"],
                "status_after": event["new_status"],
                "time_minutes": event["time_minutes"],
                "reason": event["reason"],
                "evidence_chain": event["evidence_chain"],
            }
            event.update({
                "event_id": event_id,
                "scenario_id": scenario_id,
                "graph_version": graph_version,
                "affected_node_ids": [event["node_id"]],
                "rule_id": self._rule_id(event["reason"], event["node_type"]),
                "triggering_event_ids": triggering,
                "input_state": input_state,
                "input_state_hash": hashlib.sha256(json.dumps(input_state, sort_keys=True).encode("utf-8")).hexdigest(),
                "output_state_change": {"from": event["previous_status"], "to": event["new_status"]},
                "evidence_references": list(event["evidence_chain"]),
            })
            if event["new_status"] in {OperationalStatus.FAILED.value, OperationalStatus.DEGRADED.value,
                                        OperationalStatus.AT_RISK.value}:
                adverse_event_by_node[event["node_id"]] = event_id
            else:
                adverse_event_by_node.pop(event["node_id"], None)

        return {
            "scenario_name": scenario.name,
            "scenario_id": scenario_id,
            "graph_version": graph_version,
            "duration_hours": scenario.duration_hours,
            "time_step_minutes": scenario.time_step_minutes,
            "events_count": len(events),
            "events": serialized_events,
            "timeline_ticks": timeline_ticks,
            "final_summary": final_summary
        }

    @staticmethod
    def _rule_id(reason: str, node_type: str) -> str:
        lowered = reason.casefold()
        if "scenario trigger" in lowered:
            return "SCENARIO_INITIAL_FAILURE"
        if "backup" in lowered or "refuel" in lowered:
            return "BACKUP_POWER_RULE"
        if "water" in lowered or "pressure" in lowered:
            return "WATER_SERVICE_RULE"
        if "power" in lowered or "electrical" in lowered or "tie_line" in lowered:
            return "POWER_SERVICE_RULE"
        if "intervention" in lowered:
            return "RECOVERY_INTERVENTION_RULE"
        return f"STATUS_TRANSITION_{node_type.upper()}"

    def _propagate_tick(
        self,
        states: Dict[str, NodeSimState],
        step_minutes: int,
        current_minute: int,
        events: List[SimulationEvent],
        active_tie_lines: Dict[str, Dict[str, Any]],
    ):
        """Propagates power and water flows and evaluates threshold crossings."""

        # Evaluation order:
        # Generation -> Substations -> Water Plants -> Water Pumps -> Transformers -> Critical Facilities -> Districts

        # Step A: Evaluate Power Supply
        for nid, st in states.items():
            if st.manual_override:
                continue

            # Power stations generate power unless failed
            if st.type == InfrastructureType.POWER_STATION.value:
                continue

            # Check upstream grid power suppliers (exclude standby generators)
            all_suppliers = self.power_suppliers.get(nid, [])
            grid_suppliers = [
                s for s in all_suppliers
                if states.get(s["source_id"]) and states[s["source_id"]].type != InfrastructureType.BACKUP_GENERATOR.value
            ]

            # Pumps and treatment plants require electrical service even when a graph
            # edit removes their final supplier edge; absence of an edge is not supply.
            requires_grid_power = bool(grid_suppliers) or st.type in {
                InfrastructureType.WATER_PUMP.value,
                InfrastructureType.WATER_TREATMENT_PLANT.value,
            }
            if requires_grid_power:
                # Calculate available power from operational upstream suppliers
                operational_suppliers = [
                    s for s in grid_suppliers
                    if states[s["source_id"]].status in [
                        OperationalStatus.OPERATIONAL,
                        OperationalStatus.RECOVERING,
                        OperationalStatus.DEGRADED
                    ]
                ]

                # Check if redundant alternate tie-lines are active
                tie = active_tie_lines.get(nid)
                tie_lines = ([tie] if tie and states.get(tie["source_id"])
                             and states[tie["source_id"]].status == OperationalStatus.OPERATIONAL
                             and float(tie["link"].get("capacity", 0.0)) > 0 else [])

                if operational_suppliers or tie_lines:
                    tie_ratio = min(1.0, float(tie_lines[0]["link"].get("capacity", 0.0)) / max(st.demand, 1.0)) if tie_lines else 1.0
                    st.power_in_ratio = tie_ratio
                    if st.status == OperationalStatus.RECOVERING and tie_ratio >= st.service_threshold:
                        st.status = OperationalStatus.OPERATIONAL
                else:
                    st.power_in_ratio = 0.0

            # Evaluate backup power if primary power lost
            if st.power_in_ratio < 0.1:
                if st.has_backup and st.backup_minutes_left > 0:
                    st.backup_active = True
                    st.backup_minutes_left = max(0.0, st.backup_minutes_left - step_minutes)

                    if st.status not in [OperationalStatus.DEGRADED, OperationalStatus.AT_RISK]:
                        prev_st = st.status.value
                        st.status = OperationalStatus.DEGRADED
                        events.append(SimulationEvent(
                            time_minutes=float(current_minute),
                            node_id=nid,
                            node_name=st.name,
                            node_type=st.type,
                            previous_status=prev_st,
                            new_status=OperationalStatus.DEGRADED.value,
                            reason=f"Lost primary power; activated on-site backup generator ({st.backup_minutes_left:.0f}m remaining)",
                            evidence_chain=[f"Power feed lost from upstream; backup fuel engaged"]
                        ))
                else:
                    # Backup exhausted or nonexistent
                    st.backup_active = False
                    if st.status != OperationalStatus.FAILED:
                        prev_st = st.status.value
                        st.status = OperationalStatus.FAILED
                        events.append(SimulationEvent(
                            time_minutes=float(current_minute),
                            node_id=nid,
                            node_name=st.name,
                            node_type=st.type,
                            previous_status=prev_st,
                            new_status=OperationalStatus.FAILED.value,
                            reason=f"Zero electrical supply and backup exhausted",
                            evidence_chain=[f"All upstream power lines disconnected/failed, backup duration=0m"]
                        ))

        # Step B: Evaluate Water Supply
        for nid, st in states.items():
            if st.manual_override or st.status == OperationalStatus.FAILED:
                continue

            # Water pumps and treatment facilities stop if they lack power, or restart if power is restored
            if st.type in [InfrastructureType.WATER_PUMP.value, InfrastructureType.WATER_TREATMENT_PLANT.value]:
                if st.power_in_ratio == 0.0 and not st.backup_active:
                    st.water_in_ratio = 0.0
                    if st.status != OperationalStatus.FAILED:
                        prev_st = st.status.value
                        st.status = OperationalStatus.FAILED
                        events.append(SimulationEvent(
                            time_minutes=float(current_minute),
                            node_id=nid,
                            node_name=st.name,
                            node_type=st.type,
                            previous_status=prev_st,
                            new_status=OperationalStatus.FAILED.value,
                            reason="Water facility stopped due to loss of electrical pump power",
                            evidence_chain=[f"Pump motor power 0.0 MW"]
                        ))
                elif st.power_in_ratio > 0.5 or st.backup_active:
                    st.water_in_ratio = 1.0
                    if st.status == OperationalStatus.FAILED:
                        prev_st = st.status.value
                        st.status = OperationalStatus.RECOVERING
                        events.append(SimulationEvent(
                            time_minutes=float(current_minute),
                            node_id=nid,
                            node_name=st.name,
                            node_type=st.type,
                            previous_status=prev_st,
                            new_status=OperationalStatus.RECOVERING.value,
                            reason="Water facility restarted following restoration of electrical power feed",
                            evidence_chain=[f"Electrical feed active, water flow normalized"]
                        ))
                continue

            # Downstream water consumers (Hospitals, Residential Districts, Industries)
            water_suppliers = self.water_suppliers.get(nid, [])
            # Hospitals require water service (with their modeled internal reserve)
            # even if a branch edit removes the last supplier relationship.
            if water_suppliers or st.type == InfrastructureType.HOSPITAL.value:
                active_water = [
                    w for w in water_suppliers
                    if states.get(w["source_id"]) and states[w["source_id"]].status in [
                        OperationalStatus.OPERATIONAL,
                        OperationalStatus.RECOVERING,
                        OperationalStatus.DEGRADED
                    ]
                ]
                if active_water:
                    st.water_in_ratio = 1.0
                    # Refill buffer if operational, capped at max on-site reserve capacity (60 minutes)
                    if st.type == InfrastructureType.HOSPITAL.value:
                        st.water_buffer_minutes_left = min(60.0, st.water_buffer_minutes_left + step_minutes)
                        if st.status in [OperationalStatus.AT_RISK, OperationalStatus.DEGRADED]:
                            prev_st = st.status.value
                            st.status = OperationalStatus.RECOVERING
                            events.append(SimulationEvent(
                                time_minutes=float(current_minute),
                                node_id=nid,
                                node_name=st.name,
                                node_type=st.type,
                                previous_status=prev_st,
                                new_status=OperationalStatus.RECOVERING.value,
                                reason="Water supply restored; hospital clinical operations recovering",
                                evidence_chain=["Incoming water pressure normalized"]
                            ))
                else:
                    st.water_in_ratio = 0.0
                    # Deplete internal water buffer if hospital
                    if st.type == InfrastructureType.HOSPITAL.value:
                        if st.water_buffer_minutes_left > 0:
                            st.water_buffer_minutes_left = max(0.0, st.water_buffer_minutes_left - step_minutes)
                            if st.water_buffer_minutes_left == 0.0:
                                # Buffer just depleted! Transition immediately to AT_RISK
                                if st.status != OperationalStatus.AT_RISK and st.status != OperationalStatus.FAILED:
                                    prev_st = st.status.value
                                    st.status = OperationalStatus.AT_RISK
                                    events.append(SimulationEvent(
                                        time_minutes=float(current_minute),
                                        node_id=nid,
                                        node_name=st.name,
                                        node_type=st.type,
                                        previous_status=prev_st,
                                        new_status=OperationalStatus.AT_RISK.value,
                                        reason=f"Internal water reserve exhausted; critical clinical services at risk (threshold {st.service_threshold})",
                                        evidence_chain=[f"Water supply=0.0 L/s < threshold {st.service_threshold}; buffer reached 0.0m"]
                                    ))
                            elif st.status != OperationalStatus.DEGRADED:
                                prev_st = st.status.value
                                st.status = OperationalStatus.DEGRADED
                                events.append(SimulationEvent(
                                    time_minutes=float(current_minute),
                                    node_id=nid,
                                    node_name=st.name,
                                    node_type=st.type,
                                    previous_status=prev_st,
                                    new_status=OperationalStatus.DEGRADED.value,
                                    reason=f"Water supply lost; relying on internal buffer tank ({st.water_buffer_minutes_left:.0f}m remaining)",
                                    evidence_chain=[f"Connected water pump stopped; on-site reservoir in use"]
                                ))
                        else:
                            # Buffer was already exhausted
                            if st.status != OperationalStatus.AT_RISK and st.status != OperationalStatus.FAILED:
                                prev_st = st.status.value
                                st.status = OperationalStatus.AT_RISK
                                events.append(SimulationEvent(
                                    time_minutes=float(current_minute),
                                    node_id=nid,
                                    node_name=st.name,
                                    node_type=st.type,
                                    previous_status=prev_st,
                                    new_status=OperationalStatus.AT_RISK.value,
                                    reason=f"Internal water reserve exhausted; critical clinical services at risk (threshold {st.service_threshold})",
                                    evidence_chain=[f"Water supply=0.0 L/s < threshold {st.service_threshold}; buffer depleted"]
                                ))
                    else:
                        # Non-hospital facility losing water
                        if st.status not in [OperationalStatus.DEGRADED, OperationalStatus.AT_RISK]:
                            prev_st = st.status.value
                            st.status = OperationalStatus.DEGRADED
                            events.append(SimulationEvent(
                                time_minutes=float(current_minute),
                                node_id=nid,
                                node_name=st.name,
                                node_type=st.type,
                                previous_status=prev_st,
                                new_status=OperationalStatus.DEGRADED.value,
                                reason="Water pressure depleted below normal operating threshold",
                                evidence_chain=[f"Upstream water pump failed"]
                            ))

    def _compute_summary(self, states: Dict[str, NodeSimState]) -> Dict[str, Any]:
        """Calculates city-wide status counts and affected population."""
        counts = {
            OperationalStatus.OPERATIONAL.value: 0,
            OperationalStatus.DEGRADED.value: 0,
            OperationalStatus.AT_RISK.value: 0,
            OperationalStatus.FAILED.value: 0,
            OperationalStatus.RECOVERING.value: 0
        }
        pop_affected = 0
        critical_facilities_at_risk = []

        for nid, st in states.items():
            counts[st.status.value] = counts.get(st.status.value, 0) + 1
            if st.status in [OperationalStatus.FAILED, OperationalStatus.AT_RISK, OperationalStatus.DEGRADED]:
                pop_affected += st.population_served
                if st.criticality >= 0.8:
                    critical_facilities_at_risk.append({
                        "id": st.id,
                        "name": st.name,
                        "type": st.type,
                        "status": st.status.value,
                        "criticality": st.criticality
                    })

        return {
            "status_counts": counts,
            "total_nodes": len(states),
            "total_population_affected": pop_affected,
            "critical_facilities_at_risk_count": len(critical_facilities_at_risk),
            "critical_facilities_at_risk": critical_facilities_at_risk
        }
