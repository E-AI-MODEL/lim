"""Replay observed, intentionally changed settings from a real UI (no training)."""
import json
from pathlib import Path
from longitudinal import digest
from observed_panel import assess_panel

source=Path(__file__).parent/"series-evidence"/"teachable-machine.json"
data=json.loads(source.read_text())
results=[]
for case in data["cases"]:
    rows=[]
    for i, observation in enumerate(case["observations"]):
        fields={"epochs":observation["epochs"],"batch_size":observation["batch_size"],
                "learning_rate":observation["learning_rate"],"rendered_release":observation["rendered_release"]}
        rows.append({"scope":case["id"],"method":data["method"],"id":str(i),
                     "at":observation["at"],"fields":fields,"receipt_sha256":digest(fields)})
    results.append({"case":case["id"],"prediction":assess_panel(rows)})
print(json.dumps(results,indent=2,sort_keys=True))
