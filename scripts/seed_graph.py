"""Load the deterministic synthetic city into the configured Relate store."""
import json
import os
from pathlib import Path

from backend.graph.client import RelateGraphClient

root = Path(__file__).resolve().parents[1]
db_path = os.getenv("RELATE_DB_PATH", str(root / "data" / "ripplecity.relate"))
dataset_path = Path(os.getenv("RIPPLECITY_DATASET", root / "datasets" / "synthetic" / "rippleford_160.json"))

with dataset_path.open(encoding="utf-8") as source:
    dataset = json.load(source)
client = RelateGraphClient(db_path=db_path)
try:
    client.init_schema()
    nodes, relationships = client.import_graph(dataset)
    client.flush()
    print(f"Loaded {nodes} nodes and {relationships} relationships from {dataset_path}")
    print(f"Relate store: {db_path}")
finally:
    client.close()
