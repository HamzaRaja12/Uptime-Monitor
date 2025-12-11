from typing import List, Dict, Any
from pathlib import Path
import json

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

SERVICES_FILE = DATA_DIR / "services.json"

def _load_services() -> List[Dict[str, str]]:
    if not SERVICES_FILE.exists():
        return []
    try:
        with SERVICES_FILE.open("r") as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []

def save_services(services: List[Dict[str, str]]) -> None:
    with SERVICES_FILE.open("w") as f:
        json.dump(services, f)

fake_services: List[Dict[str, str]] = _load_services()
checks: List[Dict[str, Any]] = []

