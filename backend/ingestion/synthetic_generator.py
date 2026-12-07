"""
Deterministic Synthetic City Generator for RippleCity
Generates realistic, physically-constrained, multi-utility infrastructure networks
with known cascades, redundancy configurations, and verifiable ground truth.
All generated data is strictly synthetic and labeled as fictional.
"""

import random
import math
import json
import os
import sys
from typing import Dict, Any, List, Tuple
from datetime import datetime, timezone

# Ensure project root is in path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from backend.graph.schema import (
    InfrastructureType,
    OperationalStatus,
    RelationshipType,
    NodeModel,
    RelationshipModel,
)


def generate_synthetic_city(
    num_nodes: int = 160,
    seed: int = 42,
    city_name: str = "New Rippleford (Synthetic Metropolis)"
) -> Dict[str, Any]:
    """
    Generates a deterministic synthetic infrastructure graph.
    Default (~160 nodes) includes the verified Six-Hour Substation Cascade topology.
    """
    rng = random.Random(seed)

    center_lat = -1.286389
    center_lng = 36.817223

    nodes: List[Dict[str, Any]] = []
    relationships: List[Dict[str, Any]] = []

    # Helper to add node
    def add_n(
        nid: str,
        name: str,
        ntype: InfrastructureType,
        cap: float,
        dem: float,
        crit: float,
        lat_offset: float,
        lng_offset: float,
        has_backup: bool = False,
        backup_dur: float = 0.0,
        fuel: float = 1.0,
        delay: float = 15.0,
        threshold: float = 0.6,
        pop: int = 0,
        district: str = "Central"
    ):
        nodes.append({
            "id": nid,
            "name": f"{name} [SYNTHETIC]",
            "type": ntype.value,
            "status": OperationalStatus.OPERATIONAL.value,
            "capacity": cap,
            "demand": dem,
            "lat": round(center_lat + lat_offset, 6),
            "lng": round(center_lng + lng_offset, 6),
            "criticality": crit,
            "has_backup": has_backup,
            "backup_duration_minutes": backup_dur,
            "backup_fuel_level": fuel,
            "failure_propagation_delay_minutes": delay,
            "service_threshold": threshold,
            "population_served": pop,
            "district": district,
            "source": "synthetic_generator_v1",
            "confidence": 1.0,
            "last_updated": datetime.now(timezone.utc).isoformat()
        })

    def add_r(
        sid: str,
        tid: str,
        rtype: RelationshipType,
        cap: float,
        flow: float,
        delay: float = 0.0,
        redundancy: int = 1,
        source: str = "synthetic_generator_v1"
    ):
        relationships.append({
            "source_id": sid,
            "target_id": tid,
            "type": rtype.value,
            "capacity": cap,
            "flow": flow,
            "propagation_delay_minutes": delay,
            "redundancy_level": redundancy,
            "is_active": True,
            "source": source,
            "confidence": 1.0,
            "status": "ACCEPTED",
            "last_updated": datetime.now(timezone.utc).isoformat()
        })

    # =========================================================================
    # 1. DISTRICTS (8 Urban Sectors)
    # =========================================================================
    districts = [
        ("DIST-01", "Downtown Civic & Financial District", 85000, 0.01, 0.01),
        ("DIST-02", "Northridge Heights Residential", 110000, 0.035, -0.01),
        ("DIST-03", "Westport Commercial & Light Industrial", 65000, -0.01, -0.035),
        ("DIST-04", "Riverdale Health & University Corridor", 90000, -0.025, 0.015),
        ("DIST-05", "Eastgate Residential & Logistics", 125000, 0.015, 0.04),
        ("DIST-06", "Southfield Green Residential", 75000, -0.04, -0.015),
        ("DIST-07", "Midtown Tech & Innovation Park", 55000, 0.0, -0.01),
        ("DIST-08", "Harbor Industrial Complex", 45000, -0.035, 0.045)
    ]
    for did, dname, pop, la, lo in districts:
        add_n(did, dname, InfrastructureType.RESIDENTIAL_DISTRICT, cap=pop, dem=pop, crit=0.5,
              lat_offset=la, lng_offset=lo, pop=pop, district=dname)

    # =========================================================================
    # 2. POWER INFRASTRUCTURE
    # =========================================================================
    # 2 Power Generation Stations
    add_n("PS-01", "North Hydro Generation Plant", InfrastructureType.POWER_STATION,
          cap=800.0, dem=0.0, crit=0.9, lat_offset=0.06, lng_offset=-0.02,
          has_backup=False, district="Northridge Heights Residential")
    add_n("PS-02", "South Gas & Thermal Plant", InfrastructureType.POWER_STATION,
          cap=750.0, dem=0.0, crit=0.9, lat_offset=-0.06, lng_offset=0.03,
          has_backup=False, district="Southfield Green Residential")

    # 8 Primary Substations
    # Note: SUB-04 is the pivotal substation for the Six-Hour Failure Scenario!
    substations = [
        ("SUB-01", "Northridge Primary Substation", 0.04, -0.015, "Northridge Heights Residential", 220.0),
        ("SUB-02", "Downtown Central Substation", 0.015, 0.005, "Downtown Civic & Financial District", 280.0),
        ("SUB-03", "Eastgate Transmission Substation", 0.02, 0.035, "Eastgate Residential & Logistics", 200.0),
        ("SUB-04", "Westport Utility Substation [SCENARIO TARGET]", -0.015, -0.025, "Westport Commercial & Light Industrial", 250.0),
        ("SUB-05", "Riverdale Metro Substation", -0.02, 0.01, "Riverdale Health & University Corridor", 230.0),
        ("SUB-06", "Southfield Distribution Substation", -0.045, -0.01, "Southfield Green Residential", 180.0),
        ("SUB-07", "Midtown Power Hub Substation", -0.005, -0.008, "Midtown Tech & Innovation Park", 190.0),
        ("SUB-08", "Harbor Industrial Substation", -0.03, 0.04, "Harbor Industrial Complex", 210.0)
    ]
    for sid, sname, la, lo, sdist, cap in substations:
        add_n(sid, sname, InfrastructureType.SUBSTATION, cap=cap, dem=cap*0.8, crit=0.85,
              lat_offset=la, lng_offset=lo, delay=10.0, district=sdist)

    # Power transmission links PS -> SUB
    add_r("PS-01", "SUB-01", RelationshipType.POWERS, cap=300.0, flow=180.0, redundancy=2)
    add_r("PS-01", "SUB-02", RelationshipType.POWERS, cap=350.0, flow=240.0, redundancy=2)
    add_r("PS-01", "SUB-03", RelationshipType.POWERS, cap=250.0, flow=160.0, redundancy=1)
    add_r("PS-01", "SUB-04", RelationshipType.POWERS, cap=280.0, flow=200.0, redundancy=1)  # SUB-04 feed

    add_r("PS-02", "SUB-05", RelationshipType.POWERS, cap=300.0, flow=190.0, redundancy=2)
    add_r("PS-02", "SUB-06", RelationshipType.POWERS, cap=250.0, flow=150.0, redundancy=1)
    add_r("PS-02", "SUB-07", RelationshipType.POWERS, cap=250.0, flow=160.0, redundancy=1)
    add_r("PS-02", "SUB-08", RelationshipType.POWERS, cap=300.0, flow=180.0, redundancy=2)

    # Inter-substation tie-lines (Redundant re-routing lines)
    add_r("SUB-02", "SUB-07", RelationshipType.CONNECTED_TO, cap=100.0, flow=30.0)
    add_r("SUB-05", "SUB-02", RelationshipType.CONNECTED_TO, cap=120.0, flow=40.0)
    # Alternate backup feed from SUB-07 to SUB-04 is available but initially open/inactive!
    # (Used for recovery planning!)
    add_r("SUB-07", "SUB-04", RelationshipType.CONNECTED_TO, cap=150.0, flow=0.0, redundancy=1)

    # 32 Distribution Transformers
    for i in range(1, 33):
        tid = f"TR-{i:02d}"
        sub_parent = substations[(i - 1) % len(substations)][0]
        la = rng.uniform(-0.045, 0.045)
        lo = rng.uniform(-0.045, 0.045)
        add_n(tid, f"Step-Down Transformer {i:02d}", InfrastructureType.TRANSFORMER,
              cap=50.0, dem=35.0, crit=0.6, lat_offset=la, lng_offset=lo, delay=5.0)
        add_r(sub_parent, tid, RelationshipType.POWERS, cap=60.0, flow=35.0)

    # =========================================================================
    # 3. WATER INFRASTRUCTURE
    # =========================================================================
    # 2 Reservoirs
    add_n("RES-01", "Highland Mountain Reservoir", InfrastructureType.WATER_RESERVOIR,
          cap=500000.0, dem=0.0, crit=0.95, lat_offset=0.055, lng_offset=-0.04, district="Northridge Heights Residential")
    add_n("RES-02", "Eastern Aquifer Basin", InfrastructureType.WATER_RESERVOIR,
          cap=450000.0, dem=0.0, crit=0.9, lat_offset=0.03, lng_offset=0.055, district="Eastgate Residential & Logistics")

    # 4 Water Treatment Plants
    wtps = [
        ("WTP-01", "Highland ClearWater Treatment Facility", 0.038, -0.03, "RES-01", "SUB-01", 350.0),
        ("WTP-02", "Westport Purification Works", -0.005, -0.035, "RES-01", "SUB-04", 400.0),
        ("WTP-03", "Riverdale Metro Water Plant", -0.02, 0.025, "RES-02", "SUB-05", 380.0),
        ("WTP-04", "Eastgate Filtration Station", 0.02, 0.045, "RES-02", "SUB-03", 320.0)
    ]
    for wid, wname, la, lo, rsource, sparent, cap in wtps:
        add_n(wid, wname, InfrastructureType.WATER_TREATMENT_PLANT, cap=cap, dem=cap*0.75, crit=0.88,
              lat_offset=la, lng_offset=lo, delay=15.0)
        add_r(rsource, wid, RelationshipType.SUPPLIES_WATER_TO, cap=cap*1.2, flow=cap*0.75)
        add_r(sparent, wid, RelationshipType.POWERS, cap=40.0, flow=25.0)

    # 10 Water Pumping Stations
    # Note: WP-03 is the pivotal water pump powered by SUB-04 with 30min backup!
    pumps = [
        ("WP-01", "Northridge Booster Pump", 0.03, -0.02, "WTP-01", "SUB-01", 120.0, False, 0.0),
        ("WP-02", "Downtown Pressure Pump", 0.01, 0.002, "WTP-01", "SUB-02", 150.0, True, 60.0),
        # PIVOTAL SCENARIO PUMP: Powered by SUB-04, 30 min backup fuel, feeds Hospital H-02!
        ("WP-03", "Westport Critical Lift Pump 3 [CASCADE LINK]", -0.012, -0.022, "WTP-02", "SUB-04", 180.0, True, 30.0),
        ("WP-04", "Riverdale Southern Booster", -0.028, 0.015, "WTP-03", "SUB-05", 140.0, True, 120.0),
        ("WP-05", "Eastgate Supply Pump", 0.012, 0.035, "WTP-04", "SUB-03", 130.0, False, 0.0),
        ("WP-06", "Midtown Auxiliary Pump", -0.002, -0.015, "WTP-02", "SUB-07", 100.0, True, 45.0),
        ("WP-07", "Southfield Ridge Pump", -0.038, -0.02, "WTP-03", "SUB-06", 110.0, False, 0.0),
        ("WP-08", "Harbor Industrial Pump", -0.032, 0.038, "WTP-03", "SUB-08", 160.0, False, 0.0),
        ("WP-09", "Central Reservoir Transfer Pump", 0.02, -0.01, "WTP-01", "SUB-02", 140.0, True, 90.0),
        ("WP-10", "Cross-Town Emergency Interconnect Pump", -0.015, 0.005, "WTP-03", "SUB-05", 150.0, True, 180.0)
    ]
    for pid, pname, la, lo, wtp_src, sub_pwr, cap, has_bk, bk_dur in pumps:
        add_n(pid, pname, InfrastructureType.WATER_PUMP, cap=cap, dem=cap*0.7, crit=0.82,
              lat_offset=la, lng_offset=lo, has_backup=has_bk, backup_dur=bk_dur,
              delay=10.0, threshold=0.6)
        add_r(wtp_src, pid, RelationshipType.SUPPLIES_WATER_TO, cap=cap*1.1, flow=cap*0.7)
        add_r(sub_pwr, pid, RelationshipType.POWERS, cap=25.0, flow=15.0)

    # Redundant water link between WP-06 and WP-03's supply corridor (can be rerouted in recovery)
    add_r("WP-06", "WP-03", RelationshipType.CONNECTED_TO, cap=100.0, flow=0.0)

    # =========================================================================
    # 4. HOSPITALS & HEALTHCARE (6 Facilities)
    # =========================================================================
    # Hospital H-02 is the key indirectly affected hospital!
    # H-02 gets its power from SUB-05 (which remains operational!), but gets water from WP-03!
    # When SUB-04 fails -> WP-03 loses power -> runs on backup for 30 min -> WP-03 fails ->
    # H-02 loses water feed -> after water buffer (60 min) H-02 drops below service threshold!
    hospitals = [
        ("H-01", "New Rippleford General Hospital", 0.012, 0.008, "SUB-02", "WP-02", 650, 0.98, True, 240.0, 95000),
        ("H-02", "St. Jude Trauma & Children's Medical Center [SCENARIO TARGET]", -0.018, -0.012, "SUB-05", "WP-03", 520, 0.99, True, 180.0, 110000),
        ("H-03", "Riverdale University Teaching Hospital", -0.026, 0.018, "SUB-05", "WP-04", 450, 0.95, True, 180.0, 80000),
        ("H-04", "Northridge Community Hospital", 0.032, -0.012, "SUB-01", "WP-01", 280, 0.90, True, 120.0, 60000),
        ("H-05", "Eastgate Emergency Medical Center", 0.018, 0.038, "SUB-03", "WP-05", 310, 0.92, True, 120.0, 75000),
        ("H-06", "Southfield Mercy Hospital", -0.042, -0.018, "SUB-06", "WP-07", 240, 0.88, True, 90.0, 50000)
    ]
    for hid, hname, la, lo, spwr, wpump, beds, crit, has_bk, bk_dur, pop in hospitals:
        add_n(hid, hname, InfrastructureType.HOSPITAL, cap=float(beds), dem=float(beds*0.85), crit=crit,
              lat_offset=la, lng_offset=lo, has_backup=has_bk, backup_dur=bk_dur,
              delay=20.0, threshold=0.7, pop=pop)
        add_r(spwr, hid, RelationshipType.POWERS, cap=35.0, flow=20.0, redundancy=2)
        add_r(wpump, hid, RelationshipType.SUPPLIES_WATER_TO, cap=60.0, flow=35.0, redundancy=1)

    # Connect hospitals to the districts they serve
    add_r("H-01", "DIST-01", RelationshipType.SERVES, cap=500.0, flow=300.0)
    add_r("H-02", "DIST-03", RelationshipType.SERVES, cap=400.0, flow=250.0)
    add_r("H-02", "DIST-04", RelationshipType.SERVES, cap=400.0, flow=250.0)
    add_r("H-03", "DIST-04", RelationshipType.SERVES, cap=350.0, flow=220.0)
    add_r("H-04", "DIST-02", RelationshipType.SERVES, cap=250.0, flow=180.0)
    add_r("H-05", "DIST-05", RelationshipType.SERVES, cap=280.0, flow=200.0)
    add_r("H-06", "DIST-06", RelationshipType.SERVES, cap=200.0, flow=150.0)

    # =========================================================================
    # 5. EMERGENCY RESPONSE FACILITIES (8 Stations)
    # =========================================================================
    emergencies = [
        ("EM-01", "Central Fire & Rescue HQ", 0.009, 0.004, "SUB-02", "DIST-01"),
        ("EM-02", "Westport Emergency Services Depot", -0.016, -0.028, "SUB-04", "DIST-03"),  # Also affected by SUB-04!
        ("EM-03", "Riverdale Police & EMS Station", -0.022, 0.012, "SUB-05", "DIST-04"),
        ("EM-04", "Northridge Rapid Response Station", 0.034, -0.014, "SUB-01", "DIST-02"),
        ("EM-05", "Eastgate Fire Station 5", 0.016, 0.036, "SUB-03", "DIST-05"),
        ("EM-06", "Harbor Maritime & Hazmat Response", -0.033, 0.042, "SUB-08", "DIST-08"),
        ("EM-07", "Midtown Disaster Operations Center", -0.004, -0.009, "SUB-07", "DIST-07"),
        ("EM-08", "Southfield Paramedic Outpost", -0.043, -0.016, "SUB-06", "DIST-06")
    ]
    for eid, ename, la, lo, spwr, dist_tgt in emergencies:
        add_n(eid, ename, InfrastructureType.EMERGENCY_FACILITY, cap=50.0, dem=30.0, crit=0.88,
              lat_offset=la, lng_offset=lo, has_backup=True, backup_dur=120.0, delay=15.0)
        add_r(spwr, eid, RelationshipType.POWERS, cap=20.0, flow=12.0)
        add_r(eid, dist_tgt, RelationshipType.PROVIDES_SERVICE_TO, cap=50.0, flow=30.0)

    # =========================================================================
    # 6. TELECOMMUNICATIONS (16 Cellular / Fiber Towers)
    # =========================================================================
    for i in range(1, 17):
        tid = f"TEL-{i:02d}"
        sub_p = substations[(i - 1) % len(substations)][0]
        la = rng.uniform(-0.045, 0.045)
        lo = rng.uniform(-0.045, 0.045)
        dist_choice = districts[(i - 1) % len(districts)][0]
        has_b = (i % 2 == 0)
        b_dur = 90.0 if has_b else 0.0
        add_n(tid, f"Cellular & Fiber Node {i:02d}", InfrastructureType.TELECOM_TOWER,
              cap=10000.0, dem=6500.0, crit=0.75, lat_offset=la, lng_offset=lo,
              has_backup=has_b, backup_dur=b_dur, delay=10.0, pop=25000)
        add_r(sub_p, tid, RelationshipType.POWERS, cap=15.0, flow=8.0)
        add_r(tid, dist_choice, RelationshipType.PROVIDES_SERVICE_TO, cap=10000.0, flow=6500.0)

    # =========================================================================
    # 7. BACKUP GENERATORS (15 Physical On-Site Generators)
    # =========================================================================
    generator_targets = [
        ("GEN-01", "WP-03 Backup Diesel Generator", -0.0122, -0.0222, "WP-03", 30.0, 75.0),
        ("GEN-02", "H-02 Hospital Emergency Turbine", -0.0182, -0.0122, "H-02", 180.0, 150.0),
        ("GEN-03", "H-01 General Hospital Generator", 0.0122, 0.0082, "H-01", 240.0, 200.0),
        ("GEN-04", "EM-02 Depot Emergency Genset", -0.0162, -0.0282, "EM-02", 120.0, 60.0),
        ("GEN-05", "WP-02 Booster Generator", 0.0102, 0.0022, "WP-02", 60.0, 50.0),
        ("GEN-06", "H-03 University Med Generator", -0.0262, 0.0182, "H-03", 180.0, 120.0),
        ("GEN-07", "H-04 Northridge Generator", 0.0322, -0.0122, "H-04", 120.0, 90.0),
        ("GEN-08", "H-05 Eastgate Generator", 0.0182, 0.0382, "H-05", 120.0, 100.0),
        ("GEN-09", "EM-01 Central HQ Generator", 0.0092, 0.0042, "EM-01", 120.0, 60.0),
        ("GEN-10", "TEL-04 Communications Generator", -0.015, -0.025, "TEL-04", 90.0, 40.0),
        ("GEN-11", "WP-04 Riverdale Generator", -0.0282, 0.0152, "WP-04", 120.0, 70.0),
        ("GEN-12", "WP-06 Auxiliary Generator", -0.0022, -0.0152, "WP-06", 45.0, 40.0),
        ("GEN-13", "WP-10 Interconnect Generator", -0.0152, 0.0052, "WP-10", 180.0, 80.0),
        ("GEN-14", "EM-03 Police Generator", -0.0222, 0.0122, "EM-03", 120.0, 50.0),
        ("GEN-15", "H-06 Mercy Generator", -0.0422, -0.0182, "H-06", 90.0, 75.0)
    ]
    for gid, gname, la, lo, target_fac, run_time, cap in generator_targets:
        add_n(gid, gname, InfrastructureType.BACKUP_GENERATOR, cap=cap, dem=cap*0.8, crit=0.7,
              lat_offset=la, lng_offset=lo, has_backup=True, backup_dur=run_time, fuel=1.0)
        # Facility HAS_BACKUP Generator, and Generator POWERS Facility
        add_r(target_fac, gid, RelationshipType.HAS_BACKUP, cap=cap, flow=cap)
        add_r(gid, target_fac, RelationshipType.POWERS, cap=cap, flow=0.0)  # standby

    # =========================================================================
    # 8. TRAFFIC JUNCTIONS & ROADS (36 Junctions, 45 Road Segments)
    # =========================================================================
    for j in range(1, 37):
        jid = f"TJ-{j:02d}"
        la = rng.uniform(-0.045, 0.045)
        lo = rng.uniform(-0.045, 0.045)
        sub_p = substations[(j - 1) % len(substations)][0]
        add_n(jid, f"Arterial Intersection {j:02d}", InfrastructureType.TRAFFIC_JUNCTION,
              cap=3500.0, dem=2200.0, crit=0.55, lat_offset=la, lng_offset=lo, delay=5.0)
        add_r(sub_p, jid, RelationshipType.POWERS, cap=10.0, flow=5.0)

    # Road network connectivity
    for j in range(1, 36):
        j1 = f"TJ-{j:02d}"
        j2 = f"TJ-{j+1:02d}"
        add_r(j1, j2, RelationshipType.CONNECTED_TO, cap=2000.0, flow=1200.0)

    # Cross grid connections
    for j in range(1, 28):
        add_r(f"TJ-{j:02d}", f"TJ-{j+8:02d}", RelationshipType.CONNECTED_TO, cap=1800.0, flow=900.0)

    # Connect junctions to hospitals and districts for evacuation / emergency access
    add_r("TJ-03", "H-02", RelationshipType.TRANSPORTS_TO, cap=1500.0, flow=800.0)
    add_r("TJ-01", "H-01", RelationshipType.TRANSPORTS_TO, cap=1800.0, flow=1000.0)
    add_r("TJ-07", "H-03", RelationshipType.TRANSPORTS_TO, cap=1400.0, flow=750.0)

    # Connect substations and pumps to districts they supply
    for sid, sname, la, lo, sdist, cap in substations:
        for did, dname, pop, _, _ in districts:
            if sdist == dname:
                add_r(sid, did, RelationshipType.SERVES, cap=cap*0.7, flow=cap*0.5)

    for pid, pname, la, lo, wtp_src, sub_pwr, cap, _, _ in pumps[:8]:
        target_dist = districts[rng.randint(0, len(districts)-1)][0]
        add_r(pid, target_dist, RelationshipType.SUPPLIES_WATER_TO, cap=cap*0.6, flow=cap*0.4)

    # =========================================================================
    # 9. INDUSTRIAL FACILITIES (6 Major Hubs)
    # =========================================================================
    industries = [
        ("IND-01", "Westport Cold-Chain Logistics Hub", -0.017, -0.032, "SUB-04", "WP-03", "DIST-03"),
        ("IND-02", "Harbor Container Terminal", -0.036, 0.048, "SUB-08", "WP-08", "DIST-08"),
        ("IND-03", "Riverdale Bio-Pharma Laboratory", -0.024, 0.02, "SUB-05", "WP-04", "DIST-04"),
        ("IND-04", "Northridge Steel & Fabrication", 0.036, -0.022, "SUB-01", "WP-01", "DIST-02"),
        ("IND-05", "Eastgate E-Commerce Fulfillment Center", 0.014, 0.042, "SUB-03", "WP-05", "DIST-05"),
        ("IND-06", "Midtown Semiconductor Research Lab", -0.003, -0.012, "SUB-07", "WP-06", "DIST-07")
    ]
    for iid, iname, la, lo, spwr, wpump, dist_loc in industries:
        add_n(iid, iname, InfrastructureType.INDUSTRIAL_FACILITY, cap=150.0, dem=110.0, crit=0.72,
              lat_offset=la, lng_offset=lo, delay=15.0)
        add_r(spwr, iid, RelationshipType.POWERS, cap=40.0, flow=25.0)
        add_r(wpump, iid, RelationshipType.SUPPLIES_WATER_TO, cap=50.0, flow=30.0)
        add_r(iid, dist_loc, RelationshipType.LOCATED_IN, cap=1.0, flow=1.0)

    # Return full graph dataset
    city_data = {
        "city_name": city_name,
        "is_synthetic": True,
        "disclaimer": "All entities, coordinates, and network topology in this dataset are fictional and generated strictly for research, simulation, and demonstration purposes.",
        "seed": seed,
        "node_count": len(nodes),
        "relationship_count": len(relationships),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "key_scenario_targets": {
            "critical_substation": "SUB-04",
            "dependent_water_pump": "WP-03",
            "indirectly_affected_hospital": "H-02",
            "backup_generator": "GEN-01",
            "redundant_tie_lines": ["SUB-07 -> SUB-04", "WP-06 -> WP-03"]
        },
        "nodes": nodes,
        "relationships": relationships
    }
    return city_data


def generate_and_save_seed(filepath: str = "./datasets/synthetic/rippleford_160.json", seed: int = 42) -> Dict[str, Any]:
    """Generates synthetic city and saves to disk."""
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    city_data = generate_synthetic_city(num_nodes=160, seed=seed)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(city_data, f, indent=2)
    return city_data


if __name__ == "__main__":
    data = generate_and_save_seed()
    print(f"Generated synthetic city with {data['node_count']} nodes and {data['relationship_count']} relationships.")
