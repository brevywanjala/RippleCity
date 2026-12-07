#!/usr/bin/env python3
"""
RippleCity - Relate DB Inspector CLI
Inspect, query, and verify the persistent Relate infrastructure database directly from the terminal.
"""

import sys
import os
import argparse
import json

# Ensure repository root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.graph.client import RelateGraphClient


def print_header(title: str):
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


def cmd_summary(client: RelateGraphClient):
    print_header("Relate Database Infrastructure Summary")
    nodes = client.get_all_nodes()
    rels = client.get_all_relationships()

    type_counts = {}
    status_counts = {}
    for n in nodes:
        t = n.get("type", "Unknown")
        type_counts[t] = type_counts.get(t, 0) + 1
        s = n.get("status", "Unknown")
        status_counts[s] = status_counts.get(s, 0) + 1

    rel_counts = {}
    for r in rels:
        t = r.get("type", "Unknown")
        rel_counts[t] = rel_counts.get(t, 0) + 1

    print(f"Total Nodes: {len(nodes)}")
    print("Nodes by Type:")
    for k, v in sorted(type_counts.items(), key=lambda x: -x[1]):
        print(f"  - {k:<25}: {v}")

    print("\nNodes by Operational Status:")
    for k, v in sorted(status_counts.items()):
        print(f"  - {k:<20}: {v}")

    print(f"\nTotal Relationships: {len(rels)}")
    print("Relationships by Type:")
    for k, v in sorted(rel_counts.items(), key=lambda x: -x[1]):
        print(f"  - {k:<25}: {v}")


def cmd_get_node(client: RelateGraphClient, node_id: str):
    print_header(f"Inspecting Node: {node_id}")
    node = client.get_node(node_id)
    if not node:
        print(f"Node '{node_id}' not found in Relate store.")
        return
    print(json.dumps(node, indent=2))

    neighbors = client.get_neighbors(node_id)
    print("\nUpstream Suppliers (feeds this node):")
    for s in neighbors.get("upstream_suppliers", []):
        print(f"  <- [{s.get('rel_type')}] from {s.get('id')} ({s.get('name')}, type={s.get('type')}, status={s.get('status')})")

    print("\nDownstream Dependents (relies on this node):")
    for d in neighbors.get("downstream_dependents", []):
        print(f"  -> [{d.get('rel_type')}] to {d.get('id')} ({d.get('name')}, type={d.get('type')}, status={d.get('status')})")


def cmd_query(client: RelateGraphClient, cypher: str):
    print_header(f"Executing Cypher Query")
    print(f"Query: {cypher}\n")
    rows = client.execute_query(cypher)
    print(f"Returned {len(rows)} record(s):")
    for idx, r in enumerate(rows, 1):
        print(f"[{idx}] {json.dumps(r, default=str)}")


def main():
    parser = argparse.ArgumentParser(description="RippleCity Relate DB Inspector CLI")
    parser.add_argument("--db", default="./data/ripplecity.relate", help="Path to Relate DB file")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("summary", help="Show summary of all entities and relationships")

    node_parser = subparsers.add_parser("node", help="Inspect a specific node and its dependencies")
    node_parser.add_argument("node_id", help="Entity unique ID (e.g. SUB-04, H-01)")

    query_parser = subparsers.add_parser("query", help="Run a custom Cypher query")
    query_parser.add_argument("cypher", help="Cypher query string to execute")

    args = parser.parse_args()

    client = RelateGraphClient(db_path=args.db)
    try:
        if args.command == "summary":
            cmd_summary(client)
        elif args.command == "node":
            cmd_get_node(client, args.node_id)
        elif args.command == "query":
            cmd_query(client, args.cypher)
    finally:
        client.close()


if __name__ == "__main__":
    main()
