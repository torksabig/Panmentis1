import json
from pathlib import Path

def load_custom_processes(root_path="."):
    """Load custom process catalog from custom_processes.json if present."""
    root = Path(root_path)
    custom_path = root / "company_brain" / "custom_processes.json"
    
    if not custom_path.exists():
        return []
    
    data = json.loads(custom_path.read_text())
    return [
        {
            "id": p["id"],
            "name": p["name"],
            "description": p.get("description", ""),
            "trigger": p.get("trigger", ""),
            "custom": True,
            "registrar": p.get("status", "unregistered"),
            "rules": p.get("rules", [])
        }
        for p in data.get("processes", [])
    ]