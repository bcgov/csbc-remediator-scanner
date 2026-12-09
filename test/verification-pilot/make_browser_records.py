"""Produce demo-only approved browser records, never real authorizations."""
import json
from pathlib import Path
import sys
from verification.contracts import record_digest
from verification.browser import BROWSER_SCHEMA
from make_records import main

phase, directory = sys.argv[1:]
sys.argv = [sys.argv[0], phase, directory]
main()
root = Path(directory)
recipe = {"schema": BROWSER_SCHEMA, "recipe_ref": "lab-recipe-v1", "identity_ref": "lab-anonymous",
          "control": {"path": "/control", "check": {"selector": "#health", "property": "text", "contains": "lab ready"}},
          "actions": [{"type": "goto", "path": "/form"}, {"type": "fill", "selector": "#address", "value": "12<3 Main"},
                      {"type": "click", "selector": "#submit"}],
          "probe": {"selector": "#result", "property": "text", "vulnerable": "vulnerable-state:12<3 Main", "not_vulnerable": "fixed-state:12<3 Main"}}
approval_path = root / "approval.json"
approval = json.loads(approval_path.read_text())
approval["scope"]["routes"] = ["/control", "/form"]
approval["scope"]["max_seconds"] = 30
approval["scope"]["recipe_sha256"] = record_digest(recipe)
(root / "recipe.json").write_text(json.dumps(recipe, indent=2) + "\n")
approval_path.write_text(json.dumps(approval, indent=2) + "\n")
